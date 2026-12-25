import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { apiErrorMessage, dateInputToIso, formatDate, relativeDue, toLocalDateInput } from "./format";

// vite.config.js fija TZ=America/Bogota (UTC-5, sin horario de verano)

describe("fechas del backend (UTC sin zona) en la hora local", () => {
  it("toma como UTC una fecha sin zona y respeta la que trae zona", () => {
    // 02:00 UTC del 1 de marzo es aún 28 de febrero a las 21:00 en Bogotá
    expect(toLocalDateInput("2026-03-01T02:00:00")).toBe("2026-02-28");
    expect(toLocalDateInput("2026-03-01T02:00:00Z")).toBe("2026-02-28");
    expect(toLocalDateInput("2026-03-01T02:00:00+00:00")).toBe("2026-02-28");
    expect(toLocalDateInput("2026-03-01T02:00:00-05:00")).toBe("2026-03-01");
  });

  it("sin fecha devuelve el texto de reemplazo o vacío", () => {
    expect(formatDate(null)).toBe("Sin fecha");
    expect(formatDate("", "—")).toBe("—");
    expect(toLocalDateInput(undefined)).toBe("");
    expect(dateInputToIso("")).toBeNull();
  });

  it("formatDate muestra el día local, no el UTC", () => {
    expect(formatDate("2026-03-01T02:00:00")).toBe(
      new Date(2026, 1, 28).toLocaleDateString("es-ES", { year: "numeric", month: "short", day: "numeric" })
    );
  });

  it("un día elegido en el calendario vence al final de ese día local y vuelve igual", () => {
    const iso = dateInputToIso("2026-12-31");
    expect(iso).toBe("2027-01-01T04:59:59.000Z");
    expect(toLocalDateInput(iso)).toBe("2026-12-31");
  });
});

describe("relativeDue", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    // 23:30 en Bogotá: en UTC ya es el día siguiente
    vi.setSystemTime(new Date("2026-06-11T04:30:00Z"));
  });

  afterEach(() => vi.useRealTimers());

  it.each([
    ["2026-06-11T04:59:59Z", "Vence hoy"],
    ["2026-06-11T05:00:00Z", "Vence mañana"],
    ["2026-06-14T12:00:00Z", "Vence en 4 días"],
    ["2026-06-10T04:59:59Z", "Venció hace 1 día"],
    ["2026-06-01T12:00:00", "Venció hace 9 días"],
  ])("%s -> %s", (due, texto) => {
    expect(relativeDue(due)).toBe(texto);
  });
});

describe("apiErrorMessage", () => {
  it("usa el detalle de texto del backend", () => {
    expect(apiErrorMessage({ response: { data: { detail: "Email already exists" } } })).toBe("Email already exists");
  });

  it("une los errores de validación sin el prefijo de Pydantic", () => {
    const error = {
      response: {
        data: {
          detail: [{ msg: "Value error, La contraseña es débil" }, { msg: "Field required" }],
        },
      },
    };
    expect(apiErrorMessage(error)).toBe("La contraseña es débil; Field required");
  });

  it("sin respuesta del servidor o con un detalle de otro tipo usa el mensaje de reemplazo", () => {
    expect(apiErrorMessage(new Error("Network Error"))).toBe("Ocurrió un error inesperado");
    expect(apiErrorMessage({ response: { data: { detail: { code: 1 } } } }, "No se pudo guardar")).toBe(
      "No se pudo guardar"
    );
    expect(apiErrorMessage(undefined)).toBe("Ocurrió un error inesperado");
  });
});
