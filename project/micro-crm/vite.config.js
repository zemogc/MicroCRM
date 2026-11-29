import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    // Zona horaria fija (UTC-5, sin horario de verano) para que las pruebas de fechas
    // fallen igual en cualquier máquina
    env: { TZ: 'America/Bogota' },
    setupFiles: ['./src/test/setup.js'],
  },
})
