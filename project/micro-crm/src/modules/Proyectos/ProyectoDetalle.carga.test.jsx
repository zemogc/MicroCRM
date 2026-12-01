import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, act, within } from "@testing-library/react";
import api from "../../services/api";
import ProyectoDetalle from "./ProyectoDetalle";

vi.mock("../../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));
vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({ user: { id: 1, name: "Ana" } })
}));

const PROYECTO = {
  id: 10,
  id_user: 1,
  name: "Web",
  description: "",
  client_id: null,
  client_name: null,
  creator_name: "Ana",
  creator_email: "ana@x.com",
  created_at: "2026-01-01T12:00:00"
};

const task = (id, title) => ({ id, title, description: "", status: "pending", project_id: 10, assigned_to: null });

// Promesa que la prueba resuelve o rechaza cuando quiere
const deferred = () => {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
};

let taskLoads;

beforeEach(() => {
  vi.clearAllMocks();
  taskLoads = [];
  api.get.mockImplementation((url) => {
    if (url === "/api/project-members/project/10") return Promise.resolve({ data: [] });
    if (url === "/api/project-roles/project/10") return Promise.resolve({ data: [] });
    if (url === "/api/users/") {
      return Promise.resolve({ data: { items: [{ id: 1, name: "Ana", email: "ana@x.com" }], total: 1, has_more: false } });
    }
    if (url === "/api/tasks/project/10") {
      const load = deferred();
      taskLoads.push(load);
      return load.promise;
    }
    return Promise.reject(new Error(`GET inesperado: ${url}`));
  });
  vi.spyOn(window, "confirm").mockReturnValue(true);
  vi.spyOn(window, "alert").mockImplementation(() => {});
});

const deleteButtonOf = (title) =>
  within(screen.getByText(title).closest(".task-card")).getByTitle("Eliminar");

describe("ProyectoDetalle: recargas en desorden", () => {
  it("al borrar dos tareas seguidas, la recarga de la primera no devuelve la segunda al tablero", async () => {
    const deletes = {};
    api.delete.mockImplementation((url) => {
      deletes[url] = deferred();
      return deletes[url].promise;
    });

    render(<ProyectoDetalle proyecto={PROYECTO} onClose={() => {}} />);
    await act(async () => taskLoads[0].resolve({ data: [task(1, "Maquetar"), task(2, "Diseño")] }));
    await screen.findByText("Tareas del Proyecto");

    // Dos borrados casi a la vez: ninguno ha respondido cuando se pide el segundo
    fireEvent.click(deleteButtonOf("Maquetar"));
    fireEvent.click(deleteButtonOf("Diseño"));

    // Responde el primer borrado: su recarga sale antes de que el servidor borre "Diseño"
    await act(async () => deletes["/api/tasks/1"].resolve({}));
    expect(taskLoads).toHaveLength(2);
    // Responde el segundo borrado: su recarga ya ve ambas tareas borradas
    await act(async () => deletes["/api/tasks/2"].resolve({}));
    expect(taskLoads).toHaveLength(3);

    // La recarga nueva llega primero y la vieja (con "Diseño" todavía) llega al final
    await act(async () => taskLoads[2].resolve({ data: [] }));
    await act(async () => taskLoads[1].resolve({ data: [task(2, "Diseño")] }));

    expect(screen.getByText("Tareas del Proyecto")).toBeTruthy();
    expect(screen.queryByText("Diseño")).toBeNull();
    expect(screen.getByRole("button", { name: /Tareas \(0\)/ })).toBeTruthy();
  });

  it("el error de una recarga vieja no tapa la recarga más reciente", async () => {
    const deletes = {};
    api.delete.mockImplementation((url) => {
      deletes[url] = deferred();
      return deletes[url].promise;
    });

    render(<ProyectoDetalle proyecto={PROYECTO} onClose={() => {}} />);
    await act(async () => taskLoads[0].resolve({ data: [task(1, "Maquetar"), task(2, "Diseño")] }));
    await screen.findByText("Tareas del Proyecto");

    fireEvent.click(deleteButtonOf("Maquetar"));
    fireEvent.click(deleteButtonOf("Diseño"));
    await act(async () => deletes["/api/tasks/1"].resolve({}));
    await act(async () => deletes["/api/tasks/2"].resolve({}));

    await act(async () => taskLoads[2].resolve({ data: [] }));
    await act(async () => taskLoads[1].reject({ message: "Network Error" }));

    expect(screen.queryByText("Error al cargar los datos")).toBeNull();
    expect(screen.getByRole("button", { name: /Tareas \(0\)/ })).toBeTruthy();
  });
});
