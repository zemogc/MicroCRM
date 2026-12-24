from tests.conftest import PASSWORD


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_register_returns_token_and_user(client):
    response = client.post("/api/auth/register", json={
        "name": "  Ana  ", "email": "ana@example.com", "password": PASSWORD
    })
    assert response.status_code == 201
    data = response.json()
    assert data["access_token"]
    assert data["user"]["name"] == "Ana"
    assert "password" not in data["user"]


def test_register_rejects_duplicate_email(client, owner):
    response = client.post("/api/auth/register", json={
        "name": "Otro", "email": owner.email, "password": PASSWORD
    })
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already exists"


def test_register_concurrente_con_el_mismo_correo_es_400(client):
    """Otra petición (doble clic en «Registrar») toma el correo entre la comprobación y el commit."""
    from sqlalchemy import event, insert
    from sqlalchemy.orm import Session as OrmSession
    from app.core.clock import utcnow
    from app.core.database import engine
    from app.models.user import User

    def otra_peticion_registra_el_correo(session, flush_context, instances):
        with engine.begin() as conn:
            now = utcnow()
            conn.execute(insert(User).values(
                name="Ana", email="ana@example.com", password="x", active=True,
                created_at=now, updated_at=now,
            ))

    event.listen(OrmSession, "before_flush", otra_peticion_registra_el_correo, once=True)
    try:
        response = client.post("/api/auth/register", json={
            "name": "Ana", "email": "ana@example.com", "password": PASSWORD
        })
    finally:
        if event.contains(OrmSession, "before_flush", otra_peticion_registra_el_correo):
            event.remove(OrmSession, "before_flush", otra_peticion_registra_el_correo)
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already exists"


def test_register_rejects_weak_password_with_readable_message(client):
    response = client.post("/api/auth/register", json={
        "name": "Ana", "email": "ana@example.com", "password": "corta"
    })
    assert response.status_code == 422
    assert response.json()["detail"] == "La contraseña debe tener al menos 8 caracteres"


def test_login_and_me(client, owner):
    response = client.post("/api/auth/login", json={"email": owner.email, "password": PASSWORD})
    assert response.status_code == 200
    token = response.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == owner.email


def test_login_wrong_password(client, owner):
    response = client.post("/api/auth/login", json={"email": owner.email, "password": "Incorrecta123"})
    assert response.status_code == 401


def test_missing_or_invalid_token_is_401(client):
    assert client.get("/api/projects/").status_code == 401
    response = client.get("/api/projects/", headers={"Authorization": "Bearer basura"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_auth_rate_limit_returns_retry_after(client, monkeypatch):
    from app.core.settings import get_settings
    monkeypatch.setattr(get_settings(), "rate_limit_auth_per_min", 2)

    payload = {"email": "nadie@example.com", "password": PASSWORD}
    for _ in range(2):
        assert client.post("/api/auth/login", json=payload).status_code == 401
    response = client.post("/api/auth/login", json=payload)
    assert response.status_code == 429
    assert "retry-after" in response.headers


def test_change_password(client, owner):
    wrong = owner.post("/api/auth/change-password", json={"current_password": "Otra12345", "new_password": "Nueva12345"})
    assert wrong.status_code == 400

    weak = owner.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "nueva"})
    assert weak.status_code == 422

    ok = owner.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "Nueva12345"})
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    assert client.post("/api/auth/login", json={"email": owner.email, "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": owner.email, "password": "Nueva12345"}).status_code == 200


# --- Tokens JWT (PyJWT): mismos claims y mismo comportamiento ante tokens inválidos ---

def _firmar(claims, key="test-secret-de-al-menos-32-bytes-ok", algorithm="HS256"):
    import jwt
    return jwt.encode(claims, key, algorithm=algorithm)


def test_token_conserva_los_claims_y_expira():
    from datetime import datetime, timezone
    from app.core.security import create_access_token, decode_token

    token = create_access_token({"sub": "7", "email": "ana@example.com"}, expires_minutes=5)
    payload = decode_token(token)
    assert payload["sub"] == "7"
    assert payload["email"] == "ana@example.com"
    assert payload["exp"] > datetime.now(tz=timezone.utc).timestamp()


def test_token_vencido_firmado_mal_o_sin_algoritmo_se_rechaza():
    from datetime import datetime, timedelta, timezone
    from app.core.security import decode_token

    ahora = datetime.now(tz=timezone.utc)
    assert decode_token(_firmar({"sub": "1", "exp": ahora - timedelta(minutes=1)})) is None
    assert decode_token(_firmar({"sub": "1", "exp": ahora + timedelta(minutes=5)}, key="otra-clave-distinta-de-32-bytes-o-mas!!")) is None
    # Ataque clásico: token sin firma (alg=none) no debe aceptarse.
    import jwt
    sin_firma = jwt.encode({"sub": "1", "exp": ahora + timedelta(minutes=5)}, key=None, algorithm="none")
    assert decode_token(sin_firma) is None
    assert decode_token("esto-no-es-un-jwt") is None


def test_me_rechaza_un_token_vencido(client, owner):
    from datetime import datetime, timedelta, timezone

    vencido = _firmar({"sub": str(owner.id), "exp": datetime.now(tz=timezone.utc) - timedelta(minutes=1)})
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {vencido}"})
    assert response.status_code == 401
