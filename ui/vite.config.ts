import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const api = process.env.MYCELIUM_API ?? "http://127.0.0.1:8765";

export default defineConfig({
  base: "./",
  plugins: [react()],
  build: { manifest: true },
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: { "/api": api },
  },
  preview: { host: "127.0.0.1", port: 5173, proxy: { "/api": api } },
});
