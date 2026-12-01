import { toLocalDateInput } from "./format";

// Separador ";" porque Excel en español (coma decimal) lo usa para abrir el CSV en columnas
const SEPARATOR = ";";

const escapeCell = (value) => {
  if (value === null || value === undefined) return "";
  let text = String(value);
  // Excel evalúa las celdas que empiezan con = + - @ (p. ej. "+57 300..." o "=HYPERLINK(...)")
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[";\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
};

// columns: [{ header: "Nombre", value: (row) => row.name }, ...]
export const toCsv = (columns, rows) => {
  const lines = [columns.map((c) => escapeCell(c.header)).join(SEPARATOR)];
  for (const row of rows) {
    lines.push(columns.map((c) => escapeCell(c.value(row))).join(SEPARATOR));
  }
  return lines.join("\r\n");
};

export const downloadCsv = (filename, columns, rows) => {
  // BOM para que Excel reconozca UTF-8 (tildes y eñes)
  const blob = new Blob(["﻿" + toCsv(columns, rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  // Fecha local: toISOString() da el día UTC y en Bogotá, desde las 19:00, ya es el día siguiente
  link.download = `${filename}-${toLocalDateInput(new Date().toISOString())}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};
