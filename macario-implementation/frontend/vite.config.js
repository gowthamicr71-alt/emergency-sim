import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// The API address comes from VITE_API_URL (see .env.example); default http://localhost:8000.
// Tailwind is used only by the landing page (src/landing/landing.css); the dashboard keeps its own CSS.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The project sits behind a subst drive (X:) whose real path is longer than Windows' 260-character
  // limit. Keeping symlinks unresolved stops Vite from switching to that long path.
  resolve: {
    preserveSymlinks: true,
    // The landing page's "@/..." imports (kept from its Next.js source) point into src/landing.
    alias: { "@": fileURLToPath(new URL("./src/landing", import.meta.url)) },
  },
  server: { port: 5173, strictPort: true },
  test: { environment: "jsdom", setupFiles: ["./src/test-setup.js"] },
});
