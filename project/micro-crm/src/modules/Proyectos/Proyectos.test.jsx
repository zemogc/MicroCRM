import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import api from "../../services/api";
import Proyectos from "./Proyectos";
import ProyectoVer from "./ProyectoVer";

vi.mock("../../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));
vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({ user: { id: 1, name: "Ana" } })
}));

const project = (id, idUser, name, updatedAt = "2026-06-01T15:00:00") => ({
  id,
  id_user: idUser,
  name,
  description: null,
  creator_email: idUser === 1 ? "ana@x.com" : "otro@x.com",
  created_at: "2026-01-01T15:00:00",
  updated_at: updatedAt
});

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Proyectos", () => {
  it("muestra los proyectos propios aunque no quepan en la primera página de la API", async () => {
    // La API lista los proyectos propios y en los que colaboro; 100 por página como máximo
    const firstPage = Array.from({ length: 100 }, (_, i) => project(500 + i, 2, `Ajeno ${i}`));
    api.get.mockImplementation((url, config = {}) => {
      if (url === "/api/projects/") {
        const skip = config.params?.skip ?? 0;
        const own = [project(1, 1, "Mi proyecto 101")];
        const pool = config.params?.creator_id === 1 ? own : [...firstPage, ...own];
        const items = pool.slice(skip, skip + (config.params?.limit ?? 10));
        return Promise.resolve({ data: { items, total: pool.length, has_more: skip + items.length < pool.length } });
      }
      if (url === "/api/project-members/user/1") return Promise.resolve({ data: [] });
      return Promise.reject(new Error(`GET inesperado: ${url}`));
    });

    render(<Proyectos />);
    expect(await screen.findByText("Mi proyecto 101")).toBeTruthy();
  });

  it("la fecha de actualización se muestra en la hora local (la API la da en UTC sin zona)", async () => {
    // 30 nov 02:00 UTC = 29 nov 21:00 en Bogotá
    api.get.mockImplementation((url) => {
      if (url === "/api/projects/") {
        return Promise.resolve({ data: { items: [project(1, 1, "Web", "2026-11-30T02:00:00")], total: 1, has_more: false } });
      }
      if (url === "/api/project-members/user/1") return Promise.resolve({ data: [] });
      return Promise.reject(new Error(`GET inesperado: ${url}`));
    });

    render(<Proyectos />);
    await screen.findByText("Web");
    expect(screen.getByText("29 nov 2026")).toBeTruthy();
  });
});

describe("Proyectos: crear", () => {
  it("un 422 al crear muestra el mensaje en vez de romper la página", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/api/projects/" || url === "/api/clients/") {
        return Promise.resolve({ data: { items: [], total: 0, has_more: false } });
      }
      if (url === "/api/project-members/user/1") return Promise.resolve({ data: [] });
      return Promise.reject(new Error(`GET inesperado: ${url}`));
    });
    api.post.mockRejectedValue({
      response: { status: 422, data: { detail: [{ loc: ["body", "name"], msg: "Value error, Nombre no válido", type: "value_error" }] } }
    });

    render(<Proyectos />);
    fireEvent.click(await screen.findByRole("button", { name: /Nuevo Proyecto/ }));
    const name = screen.getByLabelText(/Nombre del Proyecto/);
    fireEvent.change(name, { target: { name: "name", value: "Web" } });
    fireEvent.submit(name.closest("form"));

    expect(await screen.findByText("Nombre no válido")).toBeTruthy();
  });
});

describe("ProyectoVer", () => {
  it("la fecha de vencimiento de la tarjeta se muestra en la hora local", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/api/tasks/project/1") {
        return Promise.resolve({
          data: [{ id: 5, project_id: 1, title: "Diseño", status: "pending", due_date: "2026-11-30T02:00:00" }]
        });
      }
      if (url === "/api/project-members/project/1") return Promise.resolve({ data: [] });
      if (url === "/api/users/") return Promise.resolve({ data: { items: [], total: 0, has_more: false } });
      return Promise.reject(new Error(`GET inesperado: ${url}`));
    });

    render(<ProyectoVer proyecto={project(1, 1, "Web")} onClose={() => {}} />);
    await screen.findByText("Diseño");
    expect(screen.getByText("29 nov 2026")).toBeTruthy();
  });

  it("la pestaña Miembros muestra a los colaboradores del proyecto, no solo al creador", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/api/tasks/project/1") return Promise.resolve({ data: [] });
      if (url === "/api/project-members/project/1") {
        return Promise.resolve({
          data: [{
            id: 7, project_id: 1, user_id: 3, project_role_id: 2, created_at: "2026-02-01T15:00:00",
            user_name: "Luis Pérez", user_email: "luis@x.com", role_name: "Desarrollador"
          }]
        });
      }
      // El código anterior buscaba al creador en la primera página de usuarios
      if (url === "/api/users/") return Promise.resolve({ data: { items: [], total: 0, has_more: false } });
      return Promise.reject(new Error(`GET inesperado: ${url}`));
    });

    render(<ProyectoVer proyecto={{ ...project(1, 1, "Web"), creator_name: "Ana Gómez" }} onClose={() => {}} />);
    fireEvent.click(await screen.findByRole("button", { name: /Miembros \(2\)/ }));

    expect(screen.getByText("Ana Gómez")).toBeTruthy();
    expect(screen.getByText("Luis Pérez")).toBeTruthy();
    expect(screen.getByText("Desarrollador")).toBeTruthy();
  });
});
