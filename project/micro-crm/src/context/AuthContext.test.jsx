import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import api from "../services/api";
import { AuthProvider, useAuth } from "./AuthContext";
import { ThemeProvider } from "./ThemeContext";
import Register from "../modules/Auth/Register";

vi.mock("../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));

const STORED = { id: 1, name: "Ana", email: "ana@x.com" };

const WhoAmI = () => {
  const { user, loading } = useAuth();
  if (loading) return <p>cargando</p>;
  return <p>{user ? `sesión: ${user.name}` : "sin sesión"}</p>;
};

const renderWithSession = () => {
  localStorage.setItem("token", "t0k3n");
  localStorage.setItem("user", JSON.stringify(STORED));
  render(
    <AuthProvider>
      <WhoAmI />
    </AuthProvider>
  );
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("AuthProvider al recargar la página", () => {
  it("un 500 de /api/auth/me no cierra la sesión", async () => {
    api.get.mockRejectedValue({ response: { status: 500, data: { detail: "Internal Server Error" } } });
    renderWithSession();
    expect(await screen.findByText("sesión: Ana")).toBeTruthy();
    expect(localStorage.getItem("token")).toBe("t0k3n");
  });

  it("sin conexión con la API (backend reiniciando) no cierra la sesión", async () => {
    api.get.mockRejectedValue({ message: "Network Error" });
    renderWithSession();
    expect(await screen.findByText("sesión: Ana")).toBeTruthy();
    expect(localStorage.getItem("token")).toBe("t0k3n");
  });

  it("un 401 sí cierra la sesión", async () => {
    api.get.mockRejectedValue({ response: { status: 401, data: { detail: "Could not validate credentials" } } });
    renderWithSession();
    expect(await screen.findByText("sin sesión")).toBeTruthy();
    expect(localStorage.getItem("token")).toBeNull();
  });

  it("un 403 (usuario desactivado) también cierra la sesión", async () => {
    api.get.mockRejectedValue({ response: { status: 403, data: { detail: "Inactive user" } } });
    renderWithSession();
    expect(await screen.findByText("sin sesión")).toBeTruthy();
    expect(localStorage.getItem("token")).toBeNull();
  });
});

describe("Registro", () => {
  it("muestra el mensaje de validación de la API (422) en vez de uno genérico", async () => {
    api.post.mockRejectedValue({
      response: {
        status: 422,
        data: { detail: [{ loc: ["body", "name"], msg: "Value error, El nombre no puede estar vacío", type: "value_error" }] }
      }
    });
    render(
      <MemoryRouter>
        <ThemeProvider>
          <AuthProvider>
            <Register />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );

    // Un nombre de solo espacios pasa la validación del formulario pero la API lo rechaza
    fireEvent.change(screen.getByLabelText("Nombre Completo"), { target: { name: "name", value: "   " } });
    fireEvent.change(screen.getByLabelText("Correo Electrónico"), { target: { name: "email", value: "ana@x.com" } });
    fireEvent.change(screen.getByLabelText("Contraseña"), { target: { name: "password", value: "Secreta123" } });
    fireEvent.change(screen.getByLabelText(/Confirmar/), { target: { name: "confirmPassword", value: "Secreta123" } });
    fireEvent.click(screen.getByRole("button", { name: /Crear cuenta|Registrar/i }));

    expect(await screen.findByText("El nombre no puede estar vacío")).toBeTruthy();
  });
});
