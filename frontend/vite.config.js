import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs on :8010; requests to /api are proxied so the
// browser only talks to one origin.
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        // Keep the big libraries in their own cacheable chunks.
        manualChunks(id) {
          if (id.includes("node_modules/recharts") || id.includes("node_modules/d3-")) return "charts";
          if (id.includes("node_modules/leaflet") || id.includes("node_modules/react-leaflet")) return "maps";
          if (id.includes("node_modules/react") || id.includes("node_modules/scheduler")) return "react";
          return undefined;
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.js"],
  },
  server: {
    port: 5190,
    proxy: {
      "/api": process.env.VITE_API_PROXY || "http://127.0.0.1:8010",
    },
  },
});
