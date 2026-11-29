// El backend guarda fechas en UTC sin zona horaria; se marcan como UTC al leerlas
const parseDate = (value) => new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);

export const formatDate = (value, fallback = "Sin fecha") => {
  if (!value) return fallback;
  return parseDate(value).toLocaleDateString("es-ES", { year: "numeric", month: "short", day: "numeric" });
};

const pad = (n) => String(n).padStart(2, "0");

// Fecha del backend -> "AAAA-MM-DD" del día local (para <input type="date"> y para el CSV).
// Cortar el texto (value.slice(0, 10)) da el día UTC: en Bogotá, desde las 19:00 es el día siguiente.
export const toLocalDateInput = (value) => {
  if (!value) return "";
  const d = parseDate(value);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

// Valor de un <input type="date"> -> instante en que termina ese día en la hora local, en UTC.
// Enviar "AAAA-MM-DD" a secas lo guardaba como medianoche UTC: en Bogotá la tarea vencía
// el día anterior a las 19:00 y se mostraba con un día menos.
export const dateInputToIso = (value) => {
  if (!value) return null;
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day, 23, 59, 59).toISOString();
};

// Días hasta la fecha (negativo si ya pasó)
export const daysUntil = (value) => {
  const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const diff = startOfDay(parseDate(value)) - startOfDay(new Date());
  return Math.round(diff / 86400000);
};

export const relativeDue = (value) => {
  const days = daysUntil(value);
  if (days === 0) return "Vence hoy";
  if (days === 1) return "Vence mañana";
  if (days < 0) return `Venció hace ${-days} ${days === -1 ? "día" : "días"}`;
  return `Vence en ${days} días`;
};

// Mensaje legible a partir de un error de axios
export const apiErrorMessage = (error, fallback = "Ocurrió un error inesperado") => {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  // Errores de validación (422): Pydantic antepone "Value error, " al mensaje del validador
  if (Array.isArray(detail)) return detail.map((d) => String(d.msg).replace(/^Value error, /, "")).join("; ");
  return fallback;
};
