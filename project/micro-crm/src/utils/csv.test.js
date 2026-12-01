import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { downloadCsv } from "./csv";

describe("downloadCsv: nombre del archivo", () => {
  let downloaded;

  beforeEach(() => {
    downloaded = [];
    URL.createObjectURL = vi.fn(() => "blob:csv");
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function () {
      downloaded.push(this.download);
    });
    vi.useFakeTimers({ toFake: ["Date"] });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("lleva la fecha local, no la UTC (en Bogotá, de noche ya es el día siguiente en UTC)", () => {
    // 30 nov 2026, 21:00 en Bogotá = 1 dic 02:00 UTC
    vi.setSystemTime(new Date("2026-12-01T02:00:00Z"));
    downloadCsv("clientes", [{ header: "Nombre", value: (r) => r.name }], [{ name: "Ana" }]);
    expect(downloaded).toEqual(["clientes-2026-11-30.csv"]);
  });
});
