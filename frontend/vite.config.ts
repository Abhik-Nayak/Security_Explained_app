import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Any request to /auth/... from React is forwarded to FastAPI
      "/auth": "http://localhost:8000",
      // Database viewer API (separate feature)
      "/admin": "http://localhost:8000",
    },
  },
});
