"""El limitador en memoria no debe acumular para siempre una entrada por cada IP o usuario visto."""
import pytest
from fastapi import HTTPException

from app.core import rate_limit


@pytest.fixture
def reloj(monkeypatch):
    ahora = {"t": 1_000_000.0}
    monkeypatch.setattr(rate_limit.time, "time", lambda: ahora["t"])
    return ahora


def test_las_claves_vencidas_se_descartan(reloj):
    bucket: dict[str, list[float]] = {}
    for ip in ("10.0.0.1", "10.0.0.2", "10.0.0.3"):
        rate_limit._allow(bucket, ip, 5)

    # Pasada la ventana de un minuto, esas IP ya no tienen peticiones que contar
    reloj["t"] += 61
    rate_limit._allow(bucket, "10.0.0.9", 5)

    assert set(bucket) == {"10.0.0.9"}


def test_las_claves_dentro_de_la_ventana_se_conservan(reloj):
    bucket: dict[str, list[float]] = {}
    for _ in range(5):
        rate_limit._allow(bucket, "10.0.0.1", 5)

    reloj["t"] += 61
    rate_limit._allow(bucket, "10.0.0.2", 5)
    reloj["t"] += 30
    rate_limit._allow(bucket, "10.0.0.3", 5)

    # 10.0.0.2 pidió hace 30 s: sigue contando; la purga no le devuelve cupo a nadie
    assert set(bucket) == {"10.0.0.2", "10.0.0.3"}
    for _ in range(4):
        rate_limit._allow(bucket, "10.0.0.2", 5)
    with pytest.raises(HTTPException) as exc:
        rate_limit._allow(bucket, "10.0.0.2", 5)
    assert exc.value.status_code == 429
