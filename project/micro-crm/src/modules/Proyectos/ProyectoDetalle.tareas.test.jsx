import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import api from "../../services/api";
import { deferred } from "../../test/deferred";
import ProyectoDetalle from "./ProyectoDetalle";

vi.mock("../../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));
vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({ user: { id: 1, name: "Ana" } })
}));

// El usuario autenticado (id 1) es el propietario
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

const TAREA = {
  id: 5,
  project_id: 10,
  title: "Maquetar",
  description: "Portada",
  status: "in_review",
  assigned_to: 1,
  due_date: "2026-12-02T04:59:59"
};

let tasks;

beforeEach(() => {
  vi.clearAllMocks();
  tasks = [TAREA];
  api.get.mockImplementation((url) => {
    if (url === "/api/project-members/project/10") return Promise.resolve({ data: [] });
    if (url === "/api/tasks/project/10") return Promise.resolve({ data: tasks });
    if (url === "/api/project-roles/project/10") return Promise.resolve({ data: [] });
    if (url === "/api/users/") {
      return Promise.resolve({ data: { items: [{ id: 1, name: "Ana", email: "ana@x.com" }], total: 1, has_more: false } });
    }
    return Promise.reject(new Error(`GET inesperado: ${url}`));
  });
  vi.spyOn(window, "alert").mockImplementation(() => {});
});

const renderDetalle = async () => {
  render(<ProyectoDetalle proyecto={PROYECTO} onClose={() => {}} />);
  await screen.findByText("Tareas del Proyecto");
};

const expectEmptyNewTaskForm = () => {
  expect(screen.getByRole("heading", { name: /Nueva Tarea/ })).toBeTruthy();
  expect(screen.getByLabelText(/Título/).value).toBe("");
  expect(screen.getByLabelText(/Descripción/).value).toBe("");
  expect(screen.getByLabelText("Fecha de vencimiento").value).toBe("");
};

describe("ProyectoDetalle: Nueva Tarea después de editar otra", () => {
  it("tras cancelar la edición de una tarea, Nueva Tarea abre el formulario vacío", async () => {
    await renderDetalle();
    fireEvent.click(screen.getByTitle("Editar"));
    expect(screen.getByLabelText(/Título/).value).toBe("Maquetar");
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    fireEvent.click(screen.getByRole("button", { name: /Nueva Tarea/ }));
    expectEmptyNewTaskForm();
  });

  it("tras guardar la edición de una tarea, Nueva Tarea no crea una copia de ella", async () => {
    api.put.mockResolvedValue({ data: TAREA });
    api.post.mockResolvedValue({ data: {} });
    await renderDetalle();
    fireEvent.click(screen.getByTitle("Editar"));
    fireEvent.click(screen.getByRole("button", { name: /Actualizar/ }));
    await waitFor(() => expect(screen.queryByRole("button", { name: /Actualizar/ })).toBeNull());
    await screen.findByText("Tareas del Proyecto");

    fireEvent.click(screen.getByRole("button", { name: /Nueva Tarea/ }));
    expectEmptyNewTaskForm();
    fireEvent.change(screen.getByLabelText(/Título/), { target: { value: "Pruebas" } });
    fireEvent.click(screen.getByRole("button", { name: /Crear Tarea/ }));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(api.post.mock.calls[0][1]).toEqual({
      project_id: 10,
      title: "Pruebas",
      description: "",
      status: "pending",
      assigned_to: null,
      due_date: null
    });
  });
});

const columnOf = (title) => screen.getByText(title).closest(".kanban-column").querySelector("h4").textContent;

describe("ProyectoDetalle: cambios de estado seguidos en el Kanban", () => {
  it("no manda un segundo cambio de la misma tarea mientras el primero sigue en vuelo", async () => {
    tasks = [{ ...TAREA, status: "pending", due_date: null }];
    const iniciar = deferred();
    api.put.mockReturnValueOnce(iniciar.promise);
    await renderDetalle();

    // Iniciar y, sin esperar la respuesta, Completar: si la respuesta de Iniciar llegaba después
    // (o fallaba y se revertía), la tarjeta quedaba en "En desarrollo" o "Por hacer" aunque la
    // tarea estuviera completada
    fireEvent.click(screen.getByTitle("Iniciar tarea"));
    expect(columnOf("Maquetar")).toBe("En desarrollo");
    fireEvent.click(screen.getByTitle("Completar tarea"));
    expect(api.put).toHaveBeenCalledTimes(1);

    await act(async () => iniciar.resolve({ data: { ...tasks[0], status: "in_progress" } }));
    expect(columnOf("Maquetar")).toBe("En desarrollo");

    // Ya sin nada en vuelo, el siguiente cambio sí se envía
    api.put.mockResolvedValueOnce({ data: { ...tasks[0], status: "completed" } });
    fireEvent.click(screen.getByTitle("Completar tarea"));
    await waitFor(() => expect(columnOf("Maquetar")).toBe("Hecho"));
    expect(api.put).toHaveBeenCalledTimes(2);
    expect(api.put.mock.calls[1]).toEqual(["/api/tasks/5", { status: "completed" }]);
  });
});
