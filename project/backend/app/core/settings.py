from functools import lru_cache
from pydantic import BaseModel, model_validator
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()


def _env_bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


# Entornos de desarrollo: ahi se permiten los valores por defecto (clave y base de datos de ejemplo).
# Cualquier otro valor, o no definirla, se trata como produccion y se exigen secretos reales.
_DEV_ENVIRONMENTS = {"development", "dev", "local", "test"}
_MIN_SECRET_LENGTH = 32
_WEAK_SECRETS = {
    "devsecret", "secret", "changeme", "change-me", "change-me-in-production",
    "cambia-esta-clave-en-produccion", "cambia-esta-clave", "test", "password",
}
_WEAK_DB_PASSWORDS = {"", "root", "password", "microcrm", "changeme", "admin"}


def validate_production_settings(
    environment: str, secret_key: str, database_url: str, mysql_user: str, mysql_password: str
) -> None:
    """En produccion no se arranca con la clave de ejemplo ni con la base de datos root/root.

    Con la clave por defecto cualquiera puede firmar un JWT valido de cualquier usuario. Falla al
    arrancar, con un mensaje que dice que variable arreglar, en lugar de quedar abierto sin avisar.
    """
    if environment.strip().lower() in _DEV_ENVIRONMENTS:
        return
    problems = []
    if len(secret_key) < _MIN_SECRET_LENGTH or secret_key.strip().lower() in _WEAK_SECRETS:
        problems.append(
            f"SECRET_KEY falta, es de ejemplo o tiene menos de {_MIN_SECRET_LENGTH} caracteres "
            "(genera una: python -c \"import secrets; print(secrets.token_urlsafe(48))\")"
        )
    if not database_url and (mysql_password.strip().lower() in _WEAK_DB_PASSWORDS or mysql_password == mysql_user):
        problems.append("MYSQL_PASSWORD falta o es una contrasena de ejemplo (root, password, igual al usuario...)")
    if problems:
        raise RuntimeError(
            "Configuracion insegura para produccion: " + "; ".join(problems)
            + ". Para desarrollo local define ENVIRONMENT=development."
        )


class Settings(BaseModel):
    # "production" por defecto: sin ENVIRONMENT=development se exigen secretos reales (ver arriba).
    environment: str = os.getenv("ENVIRONMENT", "production")
    secret_key: str = os.getenv("SECRET_KEY", "devsecret")
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

    # Database settings
    database_url: str = os.getenv("DATABASE_URL", "")  # Empty by default to use MySQL config
    mysql_host: str = os.getenv("MYSQL_HOST", "localhost")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user: str = os.getenv("MYSQL_USER", "root")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "root")
    mysql_database: str = os.getenv("MYSQL_DATABASE", "microcrm_db")
    db_echo: bool = _env_bool("DB_ECHO")
    # Create missing tables on startup (does not alter existing ones)
    auto_create_tables: bool = _env_bool("AUTO_CREATE_TABLES", "true")
    # Run the hourly overdue-task scheduler
    enable_scheduler: bool = _env_bool("ENABLE_SCHEDULER", "true")

    cors_origins: list[str] = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]
    rate_limit_auth_per_min: int = int(os.getenv("RATE_LIMIT_AUTH_PER_MIN", "5"))
    rate_limit_api_per_min: int = int(os.getenv("RATE_LIMIT_API_PER_MIN", "60"))

    @model_validator(mode="after")
    def _reject_insecure_production(self) -> "Settings":
        validate_production_settings(
            self.environment, self.secret_key, self.database_url, self.mysql_user, self.mysql_password
        )
        return self

@lru_cache
def get_settings() -> Settings:
    return Settings()
