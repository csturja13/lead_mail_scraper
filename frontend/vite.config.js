import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend only accepts browser requests from port 5173 (CORS),
// so do not let Vite silently pick another port.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
});
