import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import api from "../../services/api";
import Equipo from "./Equipo";

vi.mock("../../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));
vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 1, name: "Ana", email: "ana@x.com", created_at: "2026-01-01T15:00:00" },
    updateUser: vi.fn()
  })
}));

const person = (id, name) => ({ id, name, email: `${name.toLowerCase()}@x.com`, active: true });

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Equipo: errores del directorio", () => {
  it("si el directorio no carga, lo dice en vez de mostrar una lista vacía", async () => {
    api.get.mockRejectedValue({ response: { status: 500, data: { detail: "An unexpected error occurred" } } });

    render(<Equipo />);

    expect(await screen.findByText("An unexpected error occurred")).toBeTruthy();
    expect(screen.queryByText("No se encontraron personas.")).toBeNull();
    // Sin datos no se afirma un total
    expect(screen.queryByText(/Directorio \(0\)/)).toBeNull();
  });

  it("sin conexión con la API muestra un mensaje propio", async () => {
    api.get.mockRejectedValue({ message: "Network Error" });

    render(<Equipo />);

    expect(await screen.findByText("No se pudo cargar el directorio")).toBeTruthy();
  });

  it("si una búsqueda falla, no deja a la vista el total ni la lista de la anterior", async () => {
    api.get.mockResolvedValueOnce({ data: { items: [person(1, "Ana"), person(2, "Beto")], total: 2 } });
    render(<Equipo />);
    expect(await screen.findByText("Beto")).toBeTruthy();
    expect(screen.getByText(/Directorio \(2\)/)).toBeTruthy();

    api.get.mockRejectedValueOnce({ response: { status: 429, data: { detail: "Too many requests. Please try again in 30 seconds." } } });
    fireEvent.change(screen.getByLabelText("Buscar personas"), { target: { value: "car" } });

    expect(await screen.findByText("Too many requests. Please try again in 30 seconds.")).toBeTruthy();
    expect(screen.queryByText("Beto")).toBeNull();
    expect(screen.queryByText(/Directorio \(2\)/)).toBeNull();

    // La siguiente búsqueda que sí responde quita el error
    api.get.mockResolvedValueOnce({ data: { items: [person(3, "Carla")], total: 1 } });
    fireEvent.change(screen.getByLabelText("Buscar personas"), { target: { value: "carla" } });

    expect(await screen.findByText("Carla")).toBeTruthy();
    expect(screen.queryByText(/Too many requests/)).toBeNull();
    expect(screen.getByText(/Directorio \(1\)/)).toBeTruthy();
  });
});
