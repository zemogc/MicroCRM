"""Límite de peticiones: memoria acotada, reloj monotónico y límite 0 sin 500."""
from fastapi.testclient import TestClient

from app.core import rate_limit
from app.core.rate_limit import AUTH_BUCKET
from app.core.settings import get_settings
from app.main import app


class FakeClock:
    """Sustituye al módulo time de rate_limit: reloj de pared y monotónico por separado."""

    def __init__(self):
        self.wall = 1_800_000_000.0
        self.mono = 5_000.0

    def time(self):
        return self.wall

    def monotonic(self):
        return self.mono

    def advance(self, seconds):
        self.wall += seconds
        self.mono += seconds


def login_from(ip):
    with TestClient(app, client=(ip, 40000)) as c:
        return c.post("/api/auth/login", json={"email": "nadie@example.com", "password": "Secreta123"})


def test_las_ip_que_ya_no_piden_nada_no_se_quedan_en_memoria(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(rate_limit, "time", clock)
    monkeypatch.setattr(rate_limit, "_LAST_SWEEP", {})

    # Un barrido de bots: cada login viene de una IP distinta
    for i in range(40):
        assert login_from(f"10.0.0.{i}").status_code == 401
    assert len(AUTH_BUCKET) >= 40

    # Pasado el minuto, sus registros ya no sirven para nada y deben liberarse
    clock.advance(61)
    assert login_from("10.0.1.1").status_code == 401
    assert set(AUTH_BUCKET) == {"10.0.1.1"}


def test_un_salto_atras_del_reloj_no_bloquea_el_login(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(rate_limit, "time", clock)
    monkeypatch.setattr(rate_limit, "_LAST_SWEEP", {})
    monkeypatch.setattr(get_settings(), "rate_limit_auth_per_min", 2)

    for _ in range(2):
        assert login_from("10.0.0.7").status_code == 401
    assert login_from("10.0.0.7").status_code == 429

    # NTP corrige el reloj del servidor una hora hacia atrás y pasa el minuto de la ventana
    clock.wall -= 3600
    clock.advance(61)
    assert login_from("10.0.0.7").status_code == 401


def test_un_limite_de_cero_responde_429_y_no_500(owner, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_api_per_min", 0)
    response = owner.get("/api/clients/")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
