import { fetchAllPages } from "./fetchAllPages";

// Todos los clientes (la API devuelve máximo 100 por página)
export const fetchAllClients = (params = {}) =>
  fetchAllPages("/api/clients/", { order_by: "name", order_dir: "asc", ...params });
