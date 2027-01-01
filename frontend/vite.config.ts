import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";

const api = "http://127.0.0.1:8000";
const proxy = { "/api/": api, "^/docs(?:$|[/?])": api, "/openapi.json": api };

function profileHtml(pages: boolean): Plugin {
  return {
    name: "puzzle-desk-profile",
    transformIndexHtml: {
      // Choose the entry before Vite follows any module imports.
      order: "pre",
      handler(html) {
        if (pages) {
          html = html
            .replace(/<!-- local -->[\s\S]*?<!-- \/local -->/g, "")
            .replace("./src/profiles/local/main.ts", "./src/profiles/static/main.ts");
          if (!html.includes("./src/profiles/static/main.ts") ||
              /<(textarea|input|form)\b|<!-- local -->|\/docs|profiles\/local\//i.test(html)) {
            throw new Error("Unexpected local controls or entry in Pages template");
          }
        }
        return html
          .replace("{{mode}}", pages ? "Static daily snapshot" : "FastAPI RAM-only server")
          .replace("{{storage}}", pages ? "Daily snapshots" : "RAM only (0 B)")
          .replace("{{privacy}}", pages ? "Read-only snapshots" :
            "Held only in server RAM — cleared on restart, hard refresh, or Clear cache.");
      },
    },
  };
}

export default defineConfig(({ mode }) => {
  const pages = mode === "static";
  const server = { host: "127.0.0.1", strictPort: true, cors: false, proxy: pages ? undefined : proxy };
  return {
    base: "./",
    plugins: [profileHtml(pages)],
    publicDir: pages ? "public" : false,
    server,
    preview: server,
    build: {
      outDir: fileURLToPath(new URL(pages ? "../dist/pages" : "../dist/local", import.meta.url)),
      emptyOutDir: true,
    },
  };
});
