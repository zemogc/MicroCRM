"""Listados paginados: orden estable entre páginas, desplazamientos enormes y búsqueda literal."""
import pytest

LISTADOS = ["/api/clients/", "/api/projects/", "/api/tasks/", "/api/users/", "/api/project-members/"]


def test_empates_en_el_orden_se_desempatan_por_id(owner):
    # En MySQL las fechas guardan segundos: muchos registros comparten updated_at (la web pagina
    # por ese campo). Sin desempate, el motor puede repetir u omitir filas entre páginas.
    ids = [owner.post("/api/clients/", json={"name": "Igual"}).json()["id"] for _ in range(4)]

    def paginas(order_dir):
        vistos = []
        for skip in range(len(ids)):
            page = owner.get("/api/clients/", params={
                "order_by": "name", "order_dir": order_dir, "skip": skip, "limit": 1,
            }).json()
            vistos += [c["id"] for c in page["items"]]
        return vistos

    assert paginas("asc") == sorted(ids)
    assert paginas("desc") == sorted(ids, reverse=True)


@pytest.mark.parametrize("url", LISTADOS)
def test_skip_fuera_de_rango_es_422_y_no_500(owner, url):
    assert owner.get(url, params={"skip": 2**63}).status_code == 422
    response = owner.get(url, params={"skip": 2**63 - 1})
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_la_busqueda_trata_comodines_como_texto(owner, collaborator):
    owner.post("/api/clients/", json={"name": "Acme"})
    owner.post("/api/clients/", json={"name": "Beta_Co 100%"})
    project = owner.post("/api/projects/", json={"name": "Web", "description": "sin comodines"}).json()
    owner.post("/api/projects/", json={"name": "Plan_B"})
    owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Diseño"})
    owner.post("/api/tasks/", json={"project_id": project["id"], "title": "QA_final"})

    def nombres(url, search, campo):
        return [i[campo] for i in owner.get(url, params={"search": search}).json()["items"]]

    assert nombres("/api/clients/", "_", "name") == ["Beta_Co 100%"]
    assert nombres("/api/clients/", "%", "name") == ["Beta_Co 100%"]
    assert nombres("/api/projects/", "_", "name") == ["Plan_B"]
    assert nombres("/api/tasks/", "_", "title") == ["QA_final"]
    # Ningún correo ni nombre de usuario lleva "_" ni "%"
    assert nombres("/api/users/", "_", "email") == []
    assert nombres("/api/users/", "%", "email") == []
