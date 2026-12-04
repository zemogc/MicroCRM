"""En produccion la API se niega a arrancar con la clave JWT de ejemplo o con la base de datos root/root.

Con la clave por defecto cualquiera podia firmar un JWT valido de cualquier usuario (hallazgo de la
auditoria del 4-dic-2026). Se construye `Settings` con valores explicitos: no depende del entorno.
"""
import pytest

from app.core.settings import Settings, validate_production_settings

FUERTE = "k8Jd93ksLq0aZxP71mNbVc4RtYhGfEw2UiOp"  # 36 caracteres, no esta en la lista de debiles


def settings(**kw) -> Settings:
    base = dict(environment="production", secret_key=FUERTE, database_url="sqlite:///x.db",
                mysql_user="app", mysql_password="una-clave-larga-y-propia")
    return Settings(**{**base, **kw})


def test_produccion_con_secretos_reales_arranca():
    assert settings().secret_key == FUERTE


@pytest.mark.parametrize("clave", ["devsecret", "change-me-in-production", "cambia-esta-clave-en-produccion",
                                   "", "corta", "x" * 31, "  SECRET  ", "Password"])
def test_produccion_rechaza_claves_de_ejemplo_o_cortas(clave):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        settings(secret_key=clave)


def test_produccion_sin_definir_el_entorno_tambien_exige_secretos():
    # "production" es el valor por defecto: olvidar ENVIRONMENT no deja la API abierta.
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        settings(environment="production", secret_key="devsecret")


@pytest.mark.parametrize("entorno", ["development", "dev", "local", "test", " Development "])
def test_desarrollo_permite_los_valores_de_ejemplo(entorno):
    s = settings(environment=entorno, secret_key="devsecret", database_url="", mysql_user="root", mysql_password="root")
    assert s.secret_key == "devsecret"


@pytest.mark.parametrize("entorno", ["production", "prod", "staging", "", "Produccion"])
def test_cualquier_otro_entorno_cuenta_como_produccion(entorno):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        settings(environment=entorno, secret_key="devsecret")


@pytest.mark.parametrize("clave", ["root", "", "password", "microcrm", "ADMIN", "app"])
def test_produccion_con_mysql_rechaza_contrasenas_de_ejemplo(clave):
    with pytest.raises(RuntimeError, match="MYSQL_PASSWORD"):
        settings(database_url="", mysql_user="app", mysql_password=clave)


def test_si_hay_database_url_no_se_exige_la_contrasena_mysql():
    assert settings(database_url="postgresql://u:p@h/db", mysql_password="root").database_url


def test_el_mensaje_dice_que_arreglar_y_como_seguir_en_local():
    with pytest.raises(RuntimeError) as e:
        validate_production_settings("production", "devsecret", "", "root", "root")
    texto = str(e.value)
    assert "SECRET_KEY" in texto and "MYSQL_PASSWORD" in texto and "ENVIRONMENT=development" in texto
    assert "devsecret" not in texto.replace("p.ej.", "")  # no repite el valor que se rechaza


def test_el_mensaje_nunca_incluye_el_valor_de_la_clave():
    secreto = "esta-clave-corta-no-debe-salir-en-el-log"[:20]
    with pytest.raises(RuntimeError) as e:
        validate_production_settings("production", secreto, "x", "u", "v")
    assert secreto not in str(e.value)
