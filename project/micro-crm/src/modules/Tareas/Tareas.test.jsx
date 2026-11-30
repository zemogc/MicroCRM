import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, act } from "@testing-library/react";
import api from "../../services/api";
import { downloadCsv } from "../../utils/csv";
import { deferred } from "../../test/deferred";
import Tareas from "./Tareas";

vi.mock("../../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));
vi.mock("../../utils/csv", () => ({ downloadCsv: vi.fn() }));
vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({ user: { id: 1, name: "Ana" } })
}));

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Tareas", () => {
  it("el CSV usa el día local de vencimiento y de creación, no el día UTC", async () => {
    api.get.mockResolvedValue({
      data: [{
        id: 5,
        project_id: 10,
        project_name: "Web",
        title: "Diseño",
        status: "pending",
        assigned_to: 1,
        // Vence el 30 nov (fin del día en Bogotá) y se creó el 29 nov a las 21:00 de Bogotá
        due_date: "2026-12-01T04:59:59",
        created_at: "2026-11-30T02:00:00"
      }]
    });

    render(<Tareas />);
    await screen.findAllByText("Diseño");
    fireEvent.click(screen.getByRole("button", { name: /Exportar CSV/ }));

    const [, columns, rows] = downloadCsv.mock.calls[0];
    const value = (header) => columns.find((c) => c.header === header).value(rows[0]);
    expect(value("Vencimiento")).toBe("2026-11-30");
    expect(value("Creada")).toBe("2026-11-29");
  });
});

describe("Tareas: avanzar varias tareas seguidas", () => {
  const tarea = (id, title) => ({
    id,
    project_id: 10,
    project_name: "Web",
    title,
    status: "pending",
    assigned_to: 1,
    due_date: null,
    created_at: "2026-11-01T15:00:00"
  });

  it("avanzar una segunda tarea no rehabilita el botón de la primera, que sigue en vuelo", async () => {
    api.get.mockResolvedValue({ data: [tarea(1, "Diseño"), tarea(2, "Maqueta")] });
    const puts = {};
    api.put.mockImplementation((url, body) => {
      const id = Number(url.split("/").filter(Boolean).pop());
      puts[id] = deferred();
      return puts[id].promise.then(() => ({ data: { ...tarea(id, id === 1 ? "Diseño" : "Maqueta"), status: body.status } }));
    });

    render(<Tareas />);
    await screen.findByText("Diseño");
    const [iniciarDiseno, iniciarMaqueta] = screen.getAllByRole("button", { name: /Iniciar/ });

    fireEvent.click(iniciarDiseno);
    fireEvent.click(iniciarMaqueta);
    expect(iniciarDiseno.disabled).toBe(true);

    // Un segundo clic en la primera no envía el mismo paso otra vez
    fireEvent.click(iniciarDiseno);
    expect(api.put).toHaveBeenCalledTimes(2);

    // Al terminar la primera, la segunda sigue bloqueada hasta que responda
    await act(async () => puts[1].resolve());
    expect(screen.getAllByRole("button", { name: /Iniciar/ })[0].disabled).toBe(true);
    fireEvent.click(screen.getAllByRole("button", { name: /Iniciar/ })[0]);
    expect(api.put).toHaveBeenCalledTimes(2);

    await act(async () => puts[2].resolve());
    expect(screen.getAllByRole("button", { name: /A revisión/ })).toHaveLength(2);
  });
});
