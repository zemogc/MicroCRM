import api from "./api";

// Recorre todas las páginas de un listado paginado de la API (máximo 100 por página)
export const fetchAllPages = async (path, params = {}) => {
  const rows = [];
  for (let skip = 0; ; skip += 100) {
    const res = await api.get(path, { params: { ...params, skip, limit: 100 } });
    rows.push(...res.data.items);
    if (!res.data.has_more) return rows;
  }
};
