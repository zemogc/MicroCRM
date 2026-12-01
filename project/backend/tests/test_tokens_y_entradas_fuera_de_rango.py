import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import PASSWORD, ApiUser

NUEVA = "Nueva12345"
# Uno más que el mayor entero que SQLite puede guardar (y que el OFFSET acepta)
FUERA_DE_RANGO = 2**63


@pytest.fixture
def api():
    """Cliente que devuelve los 500 como respuesta en vez de relanzar la excepción"""
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# --- Contraseñas más largas de lo que acepta passlib (4096) ---

def test_login_con_contrasena_enorme_es_401_y_no_500(api):
    usuario = ApiUser(api, "Ana")
    response = api.post("/api/auth/login", json={"email": usuario.email, "password": "A1b" * 2000})
    assert response.status_code == 401


def test_cambiar_contrasena_con_actual_enorme_es_400_y_no_500(api):
    usuario = ApiUser(api, "Ana")
    response = usuario.post("/api/auth/change-password", json={"current_password": "A1b" * 2000, "new_password": NUEVA})
    assert response.status_code == 400


# --- Tokens que deberían dejar de valer ---

def test_cambiar_la_contrasena_invalida_los_tokens_anteriores(client, owner):
    token_robado = dict(owner.headers)

    response = owner.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": NUEVA})
    assert response.status_code == 200
    nuevo = {"Authorization": f"Bearer {response.json()['access_token']}"}

    assert client.get("/api/auth/me", headers=token_robado).status_code == 401
    assert client.get("/api/auth/me", headers=nuevo).json()["id"] == owner.id


def test_el_token_de_una_cuenta_borrada_no_sirve_para_quien_hereda_su_id(client, make_user):
    borrada = make_user("Borrada")
    token_viejo = dict(borrada.headers)
    assert borrada.delete(f"/api/users/{borrada.id}").status_code == 204

    # SQLite reutiliza el id más alto cuando se borra la última fila
    nueva = make_user("Nueva")
    assert nueva.id == borrada.id

    assert client.get("/api/auth/me", headers=token_viejo).status_code == 401
    assert client.get("/api/auth/me", headers=nueva.headers).json()["email"] == nueva.email


def test_un_token_sin_vencimiento_se_rechaza():
    import jwt
    from app.core.security import decode_token

    sin_exp = jwt.encode({"sub": "1"}, "test-secret-de-al-menos-32-bytes-ok", algorithm="HS256")
    assert decode_token(sin_exp) is None


# --- Ids fuera de rango en la ruta, en la query y en el cuerpo ---

@pytest.mark.parametrize("url", [
    f"/api/projects/{FUERA_DE_RANGO}",
    f"/api/tasks/{FUERA_DE_RANGO}",
    f"/api/tasks/project/{FUERA_DE_RANGO}",
    f"/api/clients/{FUERA_DE_RANGO}",
    f"/api/users/{FUERA_DE_RANGO}",
    f"/api/project-members/{FUERA_DE_RANGO}",
    f"/api/project-roles/{FUERA_DE_RANGO}",
    f"/api/tasks/?project_id={FUERA_DE_RANGO}",
    f"/api/projects/?client_id={FUERA_DE_RANGO}",
    f"/api/project-members/?user_id={FUERA_DE_RANGO}",
])
def test_id_fuera_de_rango_en_ruta_o_query_es_422(api, url):
    usuario = ApiUser(api, "Ana")
    assert usuario.get(url).status_code == 422


def test_id_fuera_de_rango_en_el_cuerpo_es_422(api):
    usuario = ApiUser(api, "Ana")
    proyecto = usuario.post("/api/projects/", json={"name": "Portal"}).json()

    tarea = usuario.post("/api/tasks/", json={"project_id": proyecto["id"], "title": "x", "assigned_to": FUERA_DE_RANGO})
    assert tarea.status_code == 422
    cliente = usuario.put(f"/api/projects/{proyecto['id']}", json={"client_id": FUERA_DE_RANGO})
    assert cliente.status_code == 422
