import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs on :8010; requests to /api are proxied so the
// browser only talks to one origin.
export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 1200 },
  server: {
    port: 5190,
    proxy: {
      "/api": process.env.VITE_API_PROXY || "http://127.0.0.1:8010",
    },
  },
});
