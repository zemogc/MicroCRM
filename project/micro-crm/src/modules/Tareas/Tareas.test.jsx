import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import api from "../../services/api";
import { downloadCsv } from "../../utils/csv";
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
