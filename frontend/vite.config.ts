import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Dentro do Compose o alvo é o serviço `api`; fora dele, localhost.
      "/api": {
        target: process.env.PHARMAGEN_API_URL ?? "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
