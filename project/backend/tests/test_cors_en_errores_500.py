"""Un 500 inesperado lleva las cabeceras CORS: la web puede leer el estado y el detalle."""
from fastapi.testclient import TestClient

from app.api.routes import clients as clients_routes
from app.main import app

WEB_ORIGIN = "http://localhost:5173"


def test_un_error_inesperado_responde_500_con_cors(owner, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("fallo no previsto")

    # Cualquier excepción que no sea HTTPException ni de la base de datos
    monkeypatch.setattr(clients_routes, "get_own_client", boom)

    with TestClient(app, raise_server_exceptions=False) as c:
        response = c.get("/api/clients/1", headers={**owner.headers, "Origin": WEB_ORIGIN})

    assert response.status_code == 500
    assert response.json()["detail"] == "An unexpected error occurred"
    # Sin esta cabecera el navegador descarta la respuesta y la web ve un "Network Error"
    assert response.headers.get("access-control-allow-origin") == WEB_ORIGIN


def test_los_errores_http_siguen_igual(client, owner):
    response = client.get("/api/clients/999", headers={**owner.headers, "Origin": WEB_ORIGIN})
    assert response.status_code == 404
    assert response.headers.get("access-control-allow-origin") == WEB_ORIGIN
