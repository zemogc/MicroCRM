import { describe, it, expect, vi, beforeEach } from "vitest";
import { useState } from "react";
import { render, screen, act } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import api from "../services/api";
import { AuthProvider, useAuth } from "./AuthContext";
import PrivateRoute from "../components/PrivateRoute";

vi.mock("../services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}));

const ANA = { id: 1, name: "Ana", email: "ana@x.com" };
const BETO = { id: 2, name: "Beto", email: "beto@x.com" };

// Un formulario que, como el de perfil en Equipo, toma su valor inicial de la cuenta actual
const PerfilStub = () => {
  const { user } = useAuth();
  const [name, setName] = useState(user.name);
  return (
    <label>
      Nombre
      <input value={name} onChange={(e) => setName(e.target.value)} />
    </label>
  );
};

const renderApp = () => {
  localStorage.setItem("token", "token-ana");
  localStorage.setItem("user", JSON.stringify(ANA));
  render(
    <AuthProvider>
      <MemoryRouter initialEntries={["/equipo"]}>
        <Routes>
          <Route path="/login" element={<p>pantalla de login</p>} />
          <Route path="/equipo" element={<PrivateRoute><PerfilStub /></PrivateRoute>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
};

// Lo que ve esta pestaña cuando otra escribe en localStorage
const otherTabWrites = async (key, value) => {
  await act(async () => {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
    window.dispatchEvent(new StorageEvent("storage", { key, newValue: value }));
  });
};

beforeEach(() => {
  vi.clearAllMocks();
  api.get.mockResolvedValue({ data: ANA });
});

describe("AuthProvider con varias pestañas", () => {
  it("si otra pestaña cierra la sesión, esta también la cierra y va al login", async () => {
    renderApp();
    expect((await screen.findByLabelText("Nombre")).value).toBe("Ana");

    await otherTabWrites("token", null);
    await otherTabWrites("user", null);

    expect(screen.getByText("pantalla de login")).toBeTruthy();
  });

  it("si otra pestaña entra con otra cuenta, esta muestra la nueva y no conserva el formulario de la anterior", async () => {
    renderApp();
    expect((await screen.findByLabelText("Nombre")).value).toBe("Ana");

    await otherTabWrites("token", "token-beto");
    await otherTabWrites("user", JSON.stringify(BETO));

    // Antes seguía "Ana": al guardar el perfil, su nombre se escribía sobre la cuenta de Beto
    expect(screen.getByLabelText("Nombre").value).toBe("Beto");
  });

  it("los cambios de otras claves (como el tema) no tocan la sesión", async () => {
    renderApp();
    const input = await screen.findByLabelText("Nombre");

    await otherTabWrites("theme", "dark");

    expect(screen.getByLabelText("Nombre")).toBe(input);
    expect(input.value).toBe("Ana");
  });
});
