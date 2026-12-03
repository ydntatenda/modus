import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `vite build --mode demo` (npm run build:demo) builds the hosted sample for
// GitHub Pages: served under /modus/, no backend, data read from public/demo/.
export default defineConfig(({ mode }) => {
  const staticDemo = mode === "demo";
  return {
    base: staticDemo ? "/modus/" : "/",
    define: staticDemo ? { "import.meta.env.VITE_STATIC_DEMO": JSON.stringify("1") } : {},
    plugins: [react()],
    server: {
      port: 5173,
    },
  };
});
