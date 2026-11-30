import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import api from "../../services/api";
import { downloadCsv } from "../../utils/csv";
import { deferred } from "../../test/deferred";
import Clientes from "./Clientes";

vi.mock("../../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));
vi.mock("../../utils/csv", () => ({ downloadCsv: vi.fn() }));

const client = (id, name, extra = {}) => ({
  id,
  name,
  company: null,
  email: null,
  phone: null,
  status: "lead",
  notes: null,
  projects_count: 0,
  created_at: "2026-06-01T15:00:00",
  updated_at: "2026-06-01T15:00:00",
  ...extra
});

const page = (items) => Promise.resolve({ data: { items, total: items.length, has_more: false } });
const SUMMARY = Promise.resolve({ data: { clients: { by_status: { lead: 3, active: 0, inactive: 0 } } } });

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Clientes", () => {
  it("una respuesta vieja de la búsqueda no pisa la de la búsqueda más reciente", async () => {
    const searches = {};
    api.get.mockImplementation((url, config = {}) => {
      if (url === "/api/dashboard/summary") return SUMMARY;
      const term = config.params?.search;
      if (!term) return page([client(1, "Inicial")]);
      searches[term] = deferred();
      return searches[term].promise;
    });

    render(<Clientes />);
    await screen.findByText("Inicial");
    const input = screen.getByLabelText("Buscar clientes");

    fireEvent.change(input, { target: { value: "ma" } });
    await waitFor(() => expect(searches.ma).toBeDefined());
    fireEvent.change(input, { target: { value: "mar" } });
    await waitFor(() => expect(searches.mar).toBeDefined());

    // La búsqueda nueva responde primero; la vieja (más lenta) llega después
    await act(async () => searches.mar.resolve({ data: { items: [client(2, "Mariana")], total: 1, has_more: false } }));
    await act(async () => searches.ma.resolve({ data: { items: [client(3, "Mario")], total: 1, has_more: false } }));

    expect(screen.getByText("Mariana")).toBeTruthy();
    expect(screen.queryByText("Mario")).toBeNull();
  });

  it("el CSV usa el día local de creación y actualización, no el día UTC", async () => {
    // 30 nov 02:00 UTC = 29 nov 21:00 en Bogotá
    const row = client(1, "Ana", { created_at: "2026-11-30T02:00:00", updated_at: "2026-11-30T02:00:00" });
    api.get.mockImplementation((url) => (url === "/api/dashboard/summary" ? SUMMARY : page([row])));

    render(<Clientes />);
    await screen.findByText("Ana");
    fireEvent.click(screen.getByRole("button", { name: /Exportar CSV/ }));
    await waitFor(() => expect(downloadCsv).toHaveBeenCalled());

    const [, columns, rows] = downloadCsv.mock.calls[0];
    const value = (header) => columns.find((c) => c.header === header).value(rows[0]);
    expect(value("Creado")).toBe("2026-11-29");
    expect(value("Actualizado")).toBe("2026-11-29");
  });
});

describe("Clientes: paginación con filtro", () => {
  it("al sacar del filtro el único cliente de la última página, vuelve a la página anterior", async () => {
    // 9 prospectos: con 8 por página, el noveno queda solo en la página 2
    let db = Array.from({ length: 9 }, (_, i) => client(i + 1, `Cliente ${i + 1}`));
    const count = (status) => db.filter((c) => c.status === status).length;
    api.get.mockImplementation((url, config = {}) => {
      if (url === "/api/dashboard/summary") {
        return Promise.resolve({
          data: { clients: { by_status: { lead: count("lead"), active: count("active"), inactive: count("inactive") } } }
        });
      }
      const { skip = 0, limit = 10, status } = config.params ?? {};
      const pool = db.filter((c) => !status || c.status === status);
      const items = pool.slice(skip, skip + limit);
      return Promise.resolve({ data: { items, total: pool.length, has_more: skip + items.length < pool.length } });
    });
    api.put.mockImplementation((url, body) => {
      const id = Number(url.split("/").filter(Boolean).pop());
      db = db.map((c) => (c.id === id ? { ...c, ...body } : c));
      return Promise.resolve({ data: db.find((c) => c.id === id) });
    });

    render(<Clientes />);
    await screen.findByText("Cliente 1");
    // Deja pasar la espera de la búsqueda (300 ms), que vuelve a la página 1
    await act(() => new Promise((r) => setTimeout(r, 350)));

    fireEvent.change(screen.getByLabelText("Filtrar por estado"), { target: { value: "lead" } });
    await screen.findByText("Cliente 1");
    fireEvent.click(screen.getByLabelText("Página siguiente"));
    await screen.findByText("Cliente 9");

    // Se pasa a "Activo": deja de cumplir el filtro y la página 2 queda vacía
    fireEvent.click(screen.getByTitle("Editar"));
    fireEvent.change(screen.getByLabelText("Estado"), { target: { name: "status", value: "active" } });
    fireEvent.click(screen.getByRole("button", { name: /Guardar Cambios/ }));

    expect(await screen.findByText("Cliente 1")).toBeTruthy();
    expect(screen.queryByText("Sin resultados")).toBeNull();
    expect(screen.getByText("1 / 1")).toBeTruthy();
  });
});
