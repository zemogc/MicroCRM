import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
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

const user = (id, name) => ({ id, name, email: `${name.toLowerCase()}@x.com`, active: true });

let tasks;
let members;
let usersPages;

const mockGet = () =>
  api.get.mockImplementation((url, config = {}) => {
    if (url === "/api/project-members/project/10") return Promise.resolve({ data: members });
    if (url === "/api/tasks/project/10") return Promise.resolve({ data: tasks });
    if (url === "/api/project-roles/project/10") return Promise.resolve({ data: [] });
    if (url === "/api/users/") {
      const skip = config.params?.skip ?? 0;
      const page = usersPages[skip / 100] ?? [];
      return Promise.resolve({
        data: { items: page, total: usersPages.flat().length, has_more: skip / 100 < usersPages.length - 1 }
      });
    }
    return Promise.reject(new Error(`GET inesperado: ${url}`));
  });

const renderDetalle = async () => {
  render(<ProyectoDetalle proyecto={PROYECTO} onClose={() => {}} />);
  await screen.findByText("Tareas del Proyecto");
};

const openNewTask = () => {
  fireEvent.click(screen.getByRole("button", { name: /Nueva Tarea/ }));
  fireEvent.change(screen.getByLabelText(/Título/), { target: { value: "Maquetar" } });
};

const validationError = (field, msg) => ({
  response: { status: 422, data: { detail: [{ loc: ["body", field], msg: `Value error, ${msg}`, type: "value_error" }] } }
});

beforeEach(() => {
  vi.clearAllMocks();
  tasks = [];
  members = [];
  usersPages = [[user(1, "Ana")]];
  mockGet();
  vi.spyOn(window, "alert").mockImplementation(() => {});
});

describe("ProyectoDetalle: fechas de vencimiento", () => {
  it("una fecha elegida en el formulario se envía como el final de ese día en la hora local", async () => {
    api.post.mockResolvedValue({ data: {} });
    await renderDetalle();
    openNewTask();
    fireEvent.change(screen.getByLabelText("Fecha de vencimiento"), { target: { value: "2026-11-30" } });
    fireEvent.click(screen.getByRole("button", { name: /Crear Tarea/ }));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    // 30 nov 23:59:59 en Bogotá (UTC-5) = 1 dic 04:59:59 UTC. Enviar "2026-11-30" a secas la
    // guardaba como medianoche UTC: vencía el 29 a las 19:00 y Mis tareas mostraba "29 nov".
    expect(api.post.mock.calls[0][1].due_date).toBe("2026-12-01T04:59:59.000Z");
  });

  it("al editar, el campo de fecha muestra el día local y no el día UTC", async () => {
    tasks = [{ id: 5, project_id: 10, title: "Diseño", status: "pending", assigned_to: null, due_date: "2026-12-01T04:59:59" }];
    api.put.mockResolvedValue({ data: tasks[0] });
    await renderDetalle();
    fireEvent.click(screen.getByTitle("Editar"));

    expect(screen.getByLabelText("Fecha de vencimiento").value).toBe("2026-11-30");

    fireEvent.click(screen.getByRole("button", { name: /Actualizar/ }));
    await waitFor(() => expect(api.put).toHaveBeenCalled());
    // Guardar sin tocar la fecha no la corre un día
    expect(api.put.mock.calls[0][1].due_date).toBe("2026-12-01T04:59:59.000Z");
  });

  it("la tarjeta muestra la fecha en la hora local (el backend la devuelve en UTC sin zona)", async () => {
    // 30 nov 02:00 UTC = 29 nov 21:00 en Bogotá
    tasks = [{ id: 5, project_id: 10, title: "Diseño", status: "pending", assigned_to: null, due_date: "2026-11-30T02:00:00" }];
    await renderDetalle();
    expect(screen.getByText("29 nov 2026")).toBeTruthy();
  });
});

describe("ProyectoDetalle: envíos", () => {
  it("un doble clic en Crear Tarea crea una sola tarea", async () => {
    api.post.mockReturnValue(new Promise(() => {}));
    await renderDetalle();
    openNewTask();
    const submit = screen.getByRole("button", { name: /Crear Tarea/ });
    fireEvent.click(submit);
    fireEvent.click(submit);

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(api.post).toHaveBeenCalledTimes(1);
  });

  it("un doble clic en Agregar Miembro envía una sola petición", async () => {
    usersPages = [[user(1, "Ana"), user(2, "Beto")]];
    api.post.mockReturnValue(new Promise(() => {}));
    await renderDetalle();
    fireEvent.click(screen.getByRole("button", { name: /Miembros/ }));
    fireEvent.click(screen.getByRole("button", { name: /Agregar Miembro/ }));
    const dialog = screen.getByRole("heading", { name: /Agregar Miembro/ }).closest(".modal-content");
    fireEvent.change(within(dialog).getByLabelText(/Usuario/), { target: { value: "2" } });
    const submit = within(dialog).getByRole("button", { name: /Agregar Miembro/ });
    fireEvent.submit(submit.closest("form"));
    fireEvent.submit(submit.closest("form"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(api.post).toHaveBeenCalledTimes(1);
  });

  it("un 422 al crear muestra el mensaje de validación, no [object Object]", async () => {
    api.post.mockRejectedValue(validationError("title", "El título de la tarea no puede estar vacío"));
    await renderDetalle();
    openNewTask();
    fireEvent.click(screen.getByRole("button", { name: /Crear Tarea/ }));

    await waitFor(() => expect(window.alert).toHaveBeenCalled());
    expect(window.alert).toHaveBeenCalledWith("El título de la tarea no puede estar vacío");
  });

  it("un error al actualizar muestra el motivo que da la API", async () => {
    tasks = [{ id: 5, project_id: 10, title: "Diseño", status: "pending", assigned_to: null, due_date: null }];
    api.put.mockRejectedValue({
      response: { status: 400, data: { detail: "assigned_to user is not a member of the project" } }
    });
    await renderDetalle();
    fireEvent.click(screen.getByTitle("Editar"));
    fireEvent.click(screen.getByRole("button", { name: /Actualizar/ }));

    await waitFor(() => expect(window.alert).toHaveBeenCalled());
    expect(window.alert).toHaveBeenCalledWith("assigned_to user is not a member of the project");
  });
});

describe("ProyectoDetalle: usuarios más allá de la primera página", () => {
  const manyUsers = () => {
    // 100 usuarios en la primera página; el miembro (id 7) y otro usuario (id 8) están en la segunda
    const first = [user(1, "Ana"), ...Array.from({ length: 99 }, (_, i) => user(1000 + i, `Otro${i}`))];
    usersPages = [first, [user(7, "Carla"), user(8, "Diego")]];
    members = [{ id: 3, project_id: 10, user_id: 7, project_role_id: 1, user_name: "Carla", user_email: "carla@x.com", role_name: "Dev", created_at: "2026-01-02T12:00:00" }];
  };

  it("un miembro que no está entre los primeros 100 usuarios se puede asignar a una tarea", async () => {
    manyUsers();
    await renderDetalle();
    fireEvent.click(screen.getByRole("button", { name: /Nueva Tarea/ }));
    const options = within(screen.getByLabelText("Asignar a")).getAllByRole("option").map((o) => o.textContent);
    expect(options).toContain("Carla");
  });

  it("el selector de Agregar Miembro incluye usuarios de todas las páginas", async () => {
    manyUsers();
    await renderDetalle();
    fireEvent.click(screen.getByRole("button", { name: /Miembros/ }));
    fireEvent.click(screen.getByRole("button", { name: /Agregar Miembro/ }));
    const options = within(screen.getByLabelText(/Usuario/)).getAllByRole("option").map((o) => o.textContent);
    expect(options).toContain("Diego (diego@x.com)");
  });
});

describe("ProyectoDetalle: tareas cerradas por el propietario", () => {
  it("el colaborador no puede arrastrar su tarea completada (no la reabre), pero sí las abiertas", async () => {
    // El usuario autenticado (id 1) es colaborador: el proyecto es de otro usuario
    tasks = [
      { id: 5, project_id: 10, title: "Aprobada", status: "completed", assigned_to: 1, due_date: null },
      { id: 6, project_id: 10, title: "En curso", status: "in_progress", assigned_to: 1, due_date: null }
    ];
    render(<ProyectoDetalle proyecto={{ ...PROYECTO, id_user: 2 }} onClose={() => {}} />);
    await screen.findByText("Tareas del Proyecto");

    expect(screen.getByText("Aprobada").closest(".task-card").getAttribute("draggable")).toBe("false");
    expect(screen.getByText("En curso").closest(".task-card").getAttribute("draggable")).toBe("true");
  });

  it("el propietario sí puede mover una tarea completada", async () => {
    tasks = [{ id: 5, project_id: 10, title: "Aprobada", status: "completed", assigned_to: 1, due_date: null }];
    await renderDetalle();

    expect(screen.getByText("Aprobada").closest(".task-card").getAttribute("draggable")).toBe("true");
  });
});

// "Atrasado" lo asigna el sistema según la fecha de vencimiento: al colaborador la API le
// responde 403 si lo elige, y al propietario se lo devuelve a "Por hacer" si la fecha no ha pasado
describe("ProyectoDetalle: el estado Atrasado no se elige a mano", () => {
  const statusOptions = () => Array.from(screen.getByLabelText(/^Estado/).options).map((o) => o.value);

  it("el colaborador no ve Atrasado al gestionar su tarea en desarrollo", async () => {
    tasks = [{ id: 6, project_id: 10, title: "En curso", status: "in_progress", assigned_to: 1, due_date: null }];
    render(<ProyectoDetalle proyecto={{ ...PROYECTO, id_user: 2 }} onClose={() => {}} />);
    await screen.findByText("Tareas del Proyecto");

    fireEvent.click(screen.getByTitle("Gestionar mi tarea"));
    expect(statusOptions()).toEqual(["in_progress", "in_review"]);
  });

  it("el colaborador sigue viendo Atrasado cuando la tarea ya está atrasada", async () => {
    tasks = [{ id: 6, project_id: 10, title: "Tarde", status: "overdue", assigned_to: 1, due_date: null }];
    render(<ProyectoDetalle proyecto={{ ...PROYECTO, id_user: 2 }} onClose={() => {}} />);
    await screen.findByText("Tareas del Proyecto");

    fireEvent.click(screen.getByTitle("Gestionar mi tarea"));
    expect(statusOptions()).toEqual(["in_progress", "overdue", "in_review"]);
    expect(screen.getByLabelText(/^Estado/).value).toBe("overdue");
  });

  it("el propietario no ve Atrasado al crear una tarea ni al editar una que no lo está", async () => {
    tasks = [{ id: 5, project_id: 10, title: "Maquetar", status: "pending", assigned_to: null, due_date: null }];
    await renderDetalle();

    fireEvent.click(screen.getByRole("button", { name: /Nueva Tarea/ }));
    expect(statusOptions()).not.toContain("overdue");
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    fireEvent.click(screen.getByTitle("Editar"));
    expect(statusOptions()).toEqual(["pending", "in_progress", "in_review", "completed"]);
  });

  it("el propietario ve Atrasado al editar una tarea atrasada", async () => {
    tasks = [{ id: 5, project_id: 10, title: "Tarde", status: "overdue", assigned_to: null, due_date: null }];
    await renderDetalle();

    fireEvent.click(screen.getByTitle("Editar"));
    expect(statusOptions()).toContain("overdue");
    expect(screen.getByLabelText(/^Estado/).value).toBe("overdue");
  });
});
