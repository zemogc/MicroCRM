"""Tokens bien firmados pero con un sujeto que no sirve, y cuentas desactivadas por su dueño."""
from app.core.security import create_access_token


def _token(sub: str) -> dict:
    token = create_access_token({"sub": sub, "pwv": "x"}, expires_minutes=5)
    return {"Authorization": f"Bearer {token}"}


def test_token_con_sujeto_no_numerico_es_401(client):
    response = client.get("/api/auth/me", headers=_token("admin"))
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid user ID in token"
    assert response.headers["www-authenticate"] == "Bearer"


def test_token_de_un_usuario_que_no_existe_es_401(client, owner):
    response = client.get("/api/auth/me", headers=_token(str(owner.id + 1000)))
    assert response.status_code == 401
    assert response.json()["detail"] == "User not found"


def test_cuenta_desactivada_pierde_el_acceso_con_token_y_con_login(client, owner, collaborator):
    assert owner.put(f"/api/users/{owner.id}", json={"active": False}).status_code == 200

    # El token emitido antes sigue bien firmado, pero ya no da acceso a la API
    response = owner.get("/api/projects/")
    assert response.status_code == 403
    assert response.json()["detail"] == "Inactive user"

    login = client.post("/api/auth/login", json={"email": owner.email, "password": "Secreta123"})
    assert login.status_code == 401
    assert login.json()["detail"] == "User account is disabled"

    # Los demás usuarios siguen trabajando con normalidad
    assert collaborator.get("/api/projects/").status_code == 200
