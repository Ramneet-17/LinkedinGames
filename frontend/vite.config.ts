import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const loopback = "127.0.0.1";
const api = "http://127.0.0.1:8000";
const proxy = { "/api/": api, "^/docs(?:$|[/?])": api, "/openapi.json": api };

export default defineConfig({
  base: "./",
  server: {
    host: loopback,
    strictPort: true,
    cors: false,
    proxy,
  },
  preview: {
    host: loopback,
    strictPort: true,
    cors: false,
    proxy,
  },
  build: {
    outDir: fileURLToPath(new URL("../dist/local", import.meta.url)),
    emptyOutDir: true,
  },
});
