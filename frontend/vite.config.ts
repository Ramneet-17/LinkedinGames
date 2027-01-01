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
          const siteIcons = [
            '<link rel="icon" href="https://ramneet-17.github.io/LinkedinGames/favicon.ico" sizes="any">',
            '<link rel="icon" type="image/png" sizes="48x48" href="https://ramneet-17.github.io/LinkedinGames/favicon-48x48.png">',
            '<link rel="icon" type="image/png" sizes="192x192" href="https://ramneet-17.github.io/LinkedinGames/favicon-192x192.png">',
            '<link rel="apple-touch-icon" sizes="180x180" href="https://ramneet-17.github.io/LinkedinGames/apple-touch-icon.png">',
          ].join("\n  ");
          html = html
            .replace(/<!-- local -->[\s\S]*?<!-- \/local -->/g, "")
            .replace("./src/profiles/local/main.ts", "./src/profiles/static/main.ts")
            .replace(
              '<link rel="icon" type="image/svg+xml" href="./favicon.svg">',
              `<link rel="icon" type="image/svg+xml" href="./favicon.svg">\n  ${siteIcons}`,
            );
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
