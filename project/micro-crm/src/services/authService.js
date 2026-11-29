import api from './api';
import { apiErrorMessage } from '../utils/format';

// Servicio de autenticación
const authService = {
  // Registro de usuario
  register: async (userData) => {
    try {
      const response = await api.post('/api/auth/register', userData);
      if (response.data.access_token) {
        localStorage.setItem('token', response.data.access_token);
        localStorage.setItem('user', JSON.stringify(response.data.user));
      }
      return response.data;
    } catch (error) {
      // Un 422 trae detail como lista de errores: se convierte en texto para poder mostrarlo
      throw apiErrorMessage(error, 'Error al registrar usuario');
    }
  },

  // Login de usuario
  login: async (credentials) => {
    try {
      const response = await api.post('/api/auth/login', credentials);
      if (response.data.access_token) {
        localStorage.setItem('token', response.data.access_token);
        localStorage.setItem('user', JSON.stringify(response.data.user));
      }
      return response.data;
    } catch (error) {
      throw apiErrorMessage(error, 'Error al iniciar sesión');
    }
  },

  // Logout
  logout: () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');

    // Datos que versiones anteriores guardaban en el navegador
    localStorage.removeItem('clientes');
    localStorage.removeItem('proyectos');
    localStorage.removeItem('usuarios');
  },

  // Obtener información del usuario actual
  // Lanza el error de axios tal cual: quien llama necesita el código de estado
  getCurrentUser: async () => {
    const response = await api.get('/api/auth/me');
    return response.data;
  },

  // Obtener token almacenado
  getToken: () => {
    return localStorage.getItem('token');
  },

  // Obtener usuario almacenado
  getStoredUser: () => {
    const user = localStorage.getItem('user');
    return user ? JSON.parse(user) : null;
  },

  // Verificar si el usuario está autenticado
  isAuthenticated: () => {
    return !!localStorage.getItem('token');
  },
};

export default authService;

