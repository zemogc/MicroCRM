import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act, within } from "@testing-library/react";
import api from "../../services/api";
import { deferred } from "../../test/deferred";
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

describe("Equipo", () => {
  it("una respuesta vieja del directorio no pisa la de la búsqueda más reciente", async () => {
    const searches = {};
    api.get.mockImplementation((url, config = {}) => {
      const term = config.params?.search ?? "";
      searches[term] = deferred();
      return searches[term].promise;
    });

    render(<Equipo />);
    await waitFor(() => expect(searches[""]).toBeDefined());
    await act(async () => searches[""].resolve({ data: { items: [person(1, "Ana")], total: 1 } }));

    const input = screen.getByLabelText("Buscar personas");
    fireEvent.change(input, { target: { value: "be" } });
    await waitFor(() => expect(searches.be).toBeDefined());
    fireEvent.change(input, { target: { value: "bet" } });
    await waitFor(() => expect(searches.bet).toBeDefined());

    await act(async () => searches.bet.resolve({ data: { items: [person(2, "Beto")], total: 1 } }));
    await act(async () => searches.be.resolve({ data: { items: [person(3, "Benito")], total: 1 } }));

    expect(screen.getByText("Beto")).toBeTruthy();
    expect(screen.queryByText("Benito")).toBeNull();
  });
  it("al cambiar la contraseña guarda el token nuevo que devuelve la API", async () => {
    api.get.mockResolvedValue({ data: { items: [], total: 0 } });
    api.post.mockResolvedValue({ data: { access_token: "token-nuevo", token_type: "bearer" } });
    localStorage.setItem("token", "token-viejo");

    render(<Equipo />);
    fireEvent.change(screen.getByLabelText("Contraseña actual"), { target: { value: "Vieja1234" } });
    fireEvent.change(screen.getByLabelText("Nueva contraseña"), { target: { value: "Nueva1234" } });
    fireEvent.change(screen.getByLabelText("Confirmar nueva contraseña"), { target: { value: "Nueva1234" } });
    fireEvent.click(screen.getByRole("button", { name: /Actualizar contraseña/ }));

    await waitFor(() => expect(screen.getByText("Contraseña actualizada")).toBeTruthy());
    expect(localStorage.getItem("token")).toBe("token-nuevo");
  });

  it("al guardar el perfil, tu fila del directorio muestra el nombre y el correo nuevos", async () => {
    api.get.mockResolvedValue({ data: { items: [person(1, "Ana"), person(2, "Beto")], total: 2 } });
    api.put.mockResolvedValue({
      data: { id: 1, name: "Ana María", email: "anamaria@x.com", active: true, created_at: "2026-01-01T15:00:00" }
    });

    render(<Equipo />);
    const directory = await screen.findByRole("list");
    expect(within(directory).getByText("ana@x.com")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Ana María" } });
    fireEvent.change(screen.getByLabelText("Correo"), { target: { value: "anamaria@x.com" } });
    fireEvent.click(screen.getByRole("button", { name: /Guardar perfil/ }));
    await screen.findByText("Perfil actualizado");

    expect(within(directory).getByText("anamaria@x.com")).toBeTruthy();
    expect(within(directory).queryByText("ana@x.com")).toBeNull();
    expect(within(directory).getByText("Ana María")).toBeTruthy();
  });

  it("el formulario del perfil queda con el valor que guardó la API (correo normalizado)", async () => {
    api.get.mockResolvedValue({ data: { items: [], total: 0 } });
    // La API normaliza el dominio del correo a minúsculas
    api.put.mockResolvedValue({
      data: { id: 1, name: "Ana", email: "Ana@example.com", active: true, created_at: "2026-01-01T15:00:00" }
    });

    render(<Equipo />);
    fireEvent.change(screen.getByLabelText("Correo"), { target: { value: "Ana@EXAMPLE.com" } });
    fireEvent.click(screen.getByRole("button", { name: /Guardar perfil/ }));
    await screen.findByText("Perfil actualizado");

    expect(screen.getByLabelText("Correo").value).toBe("Ana@example.com");
  });
});
