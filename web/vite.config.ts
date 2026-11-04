import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// En desarrollo la web corre en :5173 y la API en :8000.
// El "proxy" reenvía /api a la API, así el navegador cree que todo es el mismo sitio.
// En Docker, la variable API_URL apunta al contenedor de la API.
const apiUrl = process.env.API_URL ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    proxy: { "/api": { target: apiUrl, changeOrigin: true } },
  },
  test: { environment: "node" },
});
