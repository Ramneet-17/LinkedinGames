/* Frontend controller for Puzzle Desk (LinkedIn Games Solvers).
 * Zero browser persistence: NO localStorage, NO sessionStorage, NO cookies, NO IndexedDB.
 * Board renderers live under ./renderers/*.ts and share ./shared.
 */

import type { CacheResponse } from "./types/api";
import type { AppState, Profile, Solution } from "./types/app";
import type { PlayableGame, PuzzleResult } from "./types/games";
import type { RendererContext } from "./types/ui";
import {
  GAME_ICONS,
  MOON_SVG,
  SUN_SVG,
  accentFor,
  requiredAt,
  byId,
  requireElement,
  el,
} from "./shared";
import { RENDERERS } from "./renderers/index";

const state: AppState = {
  games: [],
  activeGameId: null,
  cardStatus: {},
  solutions: {}, // Mirrors server RAM-only session cache (or static snapshot) while tab is open.
  snapshotErrors: {},
  snapshotDates: [],
  snapshotDate: null,
  stepTimer: null,
  boardKeyHandler: null,
  inspectorOpen: false,
  theme: "light",
};

function stopStepTimer() {
  if (state.stepTimer !== null) {
    clearInterval(state.stepTimer);
    state.stepTimer = null;
  }
}

function clearBoardKeyHandler() {
  if (state.boardKeyHandler) {
    document.removeEventListener("keydown", state.boardKeyHandler);
    state.boardKeyHandler = null;
  }
}

function createRendererContext(): RendererContext {
  return {
    isInspectorOpen: () => state.inspectorOpen,
    getTimer: () => state.stepTimer,
    registerTimer: (id) => {
      stopStepTimer();
      state.stepTimer = id;
    },
    stopTimer: stopStepTimer,
    setKeyHandler: (handler) => {
      clearBoardKeyHandler();
      state.boardKeyHandler = handler;
      document.addEventListener("keydown", handler);
    },
  };
}

function applyTheme(theme: AppState["theme"]) {
  state.theme = theme;
  if (theme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    byId("theme-icon").innerHTML = SUN_SVG;
  } else {
    document.documentElement.removeAttribute("data-theme");
    byId("theme-icon").innerHTML = MOON_SVG;
  }
}

function getGame(gameId: PlayableGame) {
  return state.games.find((g) => g.id === gameId);
}

function playableGames() {
  return state.games.filter((g) => !g.coming_soon);
}

function updateProgress() {
  const playable = playableGames();
  const total = playable.length || 7;
  const solvedCount = playable.filter((g) => Boolean(state.solutions[g.id])).length;
  byId("progress-label").textContent = `${solvedCount} of ${total} solved`;
  byId("progress-fill").style.width = `${Math.round(
    (solvedCount / total) * 100
  )}%`;
}

function renderStageTabs() {
  const tabs = byId("stage-tabs");
  tabs.innerHTML = "";
  for (const game of playableGames()) {
    const active = state.activeGameId === game.id;
    const solved = Boolean(state.solutions[game.id]);
    tabs.appendChild(
      el(
        "button",
        {
          className: `stage-tab${active ? " active" : ""}`,
          type: "button",
          role: "tab",
          "aria-selected": active ? "true" : "false",
          onClick: () => openStage(game.id, { showCached: true }),
        },
        [
          el("span", { className: `tab-dot${solved ? " solved" : ""}`, "aria-hidden": "true" }),
          el("span", { text: game.name }),
        ]
      )
    );
  }
}

function renderGamesGrid() {
  const grid = byId("games-grid");
  grid.innerHTML = "";
  for (const game of state.games) {
    const accent = accentFor(game.id);
    if (game.coming_soon) {
      grid.appendChild(
        el(
          "article",
          {
            className: "game-card coming-soon",
            style: `--card-accent:${accent}`,
          },
          [
            el("div", { className: "card-top" }, [
              el("div", {
                className: "game-icon",
                style: `background:${accent};opacity:0.7`,
                html: GAME_ICONS[game.id] || "",
              }),
              el("div", { className: "card-meta" }, [
                el("h3", { text: game.name }),
                el("p", { text: game.tagline }),
              ]),
            ]),
            el("div", { className: "card-foot" }, [
              el("span", { className: "coming-soon-pill", text: "Coming soon" }),
              el("a", {
                className: "link-btn",
                href: game.url,
                target: "_blank",
                rel: "noopener noreferrer",
                text: "Play on LinkedIn",
              }),
            ]),
          ]
        )
      );
      continue;
    }

    const isActive = state.activeGameId === game.id;
    const cached = state.solutions[game.id];
    const status = state.cardStatus[game.id];

    const statusKind = status ? status.kind : cached ? "ok" : "";
    const statusText = status
      ? status.text
      : cached
      ? `Solved in ${cached.result.elapsed_ms} ms`
      : profile.idleText;
    const isLoading = Boolean(status && status.loading);

    const statusIndicator = isLoading
      ? el("span", { className: "spinner", "aria-hidden": "true" })
      : el("span", { className: "status-dot", "aria-hidden": "true" });

    grid.appendChild(
      el(
        "article",
        {
          className: `game-card${isActive ? " active" : ""}${cached ? " solved" : ""}`,
          style: `--card-accent:${accent}`,
          role: "button",
          tabindex: "0",
          "aria-label": cached ? `Open solution for ${game.name}` : `Open ${game.name}`,
          onClick: () => openStage(game.id, { showCached: true }),
          onKeydown: (e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              openStage(game.id, { showCached: true });
            }
          },
        },
        [
          el("div", { className: "card-top" }, [
            el("div", {
              className: "game-icon",
              style: `background:${accent}`,
              html: GAME_ICONS[game.id] || "",
            }),
            el("div", { className: "card-meta" }, [
              el("h3", {}, [
                document.createTextNode(game.name),
                ...(cached?.number != null
                  ? [el("span", { className: "card-num", text: `#${cached.number}` })]
                  : []),
              ]),
              el("p", { text: game.tagline }),
            ]),
          ]),
          el("div", { className: `card-status ${statusKind}` }, [
            statusIndicator,
            el("span", { text: statusText }),
          ]),
          el("div", { className: "card-foot" }, [
            ...profile.cardActions(game, cached, isLoading),
          ]),
        ]
      )
    );
  }
}

function showNotice(kind: "warn" | "ok" | "error" | null, message: string) {
  const node = byId("ws-notice");
  if (!message) {
    node.className = "notice hidden";
    node.textContent = "";
    return;
  }
  node.className = `notice ${kind}`;
  node.textContent = message;
}

function setBadges(
  { source, verified, unique }: {
    source?: Solution["source"];
    verified?: boolean;
    unique?: boolean | null;
  } = {},
) {
  const srcEl = byId("ws-source-badge");
  const verEl = byId("ws-verified-badge");
  const uniqEl = byId("ws-unique-badge");

  if (source) {
    const labelMap = {
      sample: "Sample",
      custom: "Custom input",
      linkedin_live: "Live fetch",
    };
    srcEl.textContent = labelMap[source] || source;
    srcEl.className = "badge";
  } else {
    srcEl.className = "badge hidden";
  }

  if (verified === true) {
    verEl.textContent = "Verified";
    verEl.className = "badge badge-ok";
  } else if (verified === false) {
    verEl.textContent = "Unverified";
    verEl.className = "badge badge-warn";
  } else {
    verEl.className = "badge hidden";
  }

  if (unique === true) {
    uniqEl.textContent = "Unique";
    uniqEl.className = "badge badge-ok";
  } else if (unique === false) {
    uniqEl.textContent = "Multiple solutions";
    uniqEl.className = "badge badge-warn";
  } else {
    uniqEl.className = "badge hidden";
  }
}

function formatAnswerForCopy(result: PuzzleResult) {
  if (!result) return "";
  if (result.game === "queens") {
    return result.queens.map(([r, c]) => `(${r + 1}, ${c + 1})`).join(", ");
  }
  if (result.game === "zip") {
    return result.path.map(([r, c]) => `(${r + 1},${c + 1})`).join(" -> ");
  }
  if (result.game === "mini-sudoku") {
    return result.solution.map((row) => row.join(" ")).join("\n");
  }
  if (result.game === "patches") {
    const code = { square: "S", wide: "W", tall: "T", any: "A" };
    return result.rects
      .map(
        (r) =>
          `${r.area == null ? "?" : r.area}${code[r.shape] || ""}: r${r.r0 + 1}..${r.r1 + 1}, c${
            r.c0 + 1
          }..${r.c1 + 1}`
      )
      .join("\n");
  }
  if (result.game === "wend") {
    return result.words
      .map((w) => `${w.word}: ${w.path.map(([r, c]) => `(${r + 1},${c + 1})`).join(" -> ")}`)
      .join("\n");
  }
  if (result.game === "sumbreak") {
    return result.steps
      .flatMap(({ step, move }) => {
        if (!move) return [];
        const { from, to, src_label, tgt_label, result } = move;
        return [`${step}. ${src_label} (${from[0] + 1},${from[1] + 1}) -> ${tgt_label} (${to[0] + 1},${to[1] + 1}) = ${result}`];
      })
      .join("\n");
  }
  if (result.game === "tango") {
    return result.solution
      .map((row) => row.map((ch) => (ch === "S" ? "☀" : "☾")).join(" "))
      .join("\n");
  }
  return "";
}

function renderSolution(source: Solution["source"], result: PuzzleResult) {
  stopStepTimer();
  clearBoardKeyHandler();
  byId("ws-summary").textContent = result.summary || "";
  const timing = document.getElementById("ws-timing");
  if (timing) timing.textContent = `${result.elapsed_ms} ms`;
  byId("ws-copy-btn").classList.remove("hidden");
  setBadges({ source, verified: result.verified, unique: result.unique });

  const container = byId("solution-visual");
  container.innerHTML = "";
  const ctx = createRendererContext();
  switch (result.game) {
    case "queens": return RENDERERS.queens(container, result, ctx);
    case "zip": return RENDERERS.zip(container, result, ctx);
    case "mini-sudoku": return RENDERERS["mini-sudoku"](container, result, ctx);
    case "patches": return RENDERERS.patches(container, result);
    case "wend": return RENDERERS.wend(container, result);
    case "sumbreak": return RENDERERS.sumbreak(container, result, ctx);
    case "tango": return RENDERERS.tango(container, result, ctx);
  }
}

function setDrawerOpen(open: boolean) {
  const sidebar = document.getElementById("games-sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const toggle = document.getElementById("menu-toggle-btn");
  if (!sidebar || !backdrop || !toggle) return;
  sidebar.classList.toggle("open", open);
  backdrop.classList.toggle("hidden", !open);
  toggle.setAttribute("aria-expanded", open ? "true" : "false");
  toggle.setAttribute("aria-label", open ? "Close games menu" : "Open games menu");
  document.body.classList.toggle("drawer-open", open);
}

function openStage(gameId: PlayableGame, { focusInput = false, showCached = true } = {}) {
  stopStepTimer();
  clearBoardKeyHandler();
  const game = getGame(gameId);
  if (!game || game.coming_soon) return;
  const changed = state.activeGameId !== gameId;
  state.activeGameId = gameId;

  byId("stage-welcome").classList.add("hidden");
  byId("stage-content").classList.remove("hidden");
  byId("stage-dot").style.background = accentFor(gameId);
  byId("ws-title").textContent = game.name;
  requireElement("#ws-linkedin-link", HTMLAnchorElement).href = game.url;

  const cached = state.solutions[gameId];
  const numBadge = document.getElementById("ws-number-badge");
  if (numBadge) {
    if (showCached && cached?.number != null) {
      numBadge.textContent = `#${cached.number}`;
      numBadge.className = "badge badge-num";
    } else {
      numBadge.textContent = "";
      numBadge.className = "badge badge-num hidden";
    }
  }
  profile.prepareBoard?.(game, showCached ? cached : undefined, focusInput);
  if (showCached && cached) {
    showNotice(null, "");
    renderSolution(cached.source, cached.result);
  } else {
    byId("ws-copy-btn").classList.add("hidden");
    if (changed || !cached) {
      byId("ws-summary").textContent = "";
      const timing = document.getElementById("ws-timing");
      if (timing) timing.textContent = "";
      setBadges({});
      const error = state.snapshotErrors[gameId];
      showNotice(error ? "warn" : null, error?.message || "");
      byId("solution-visual").replaceChildren(
        el("p", { className: "empty-state", text: profile.emptyText })
      );
    }
  }

  renderGamesGrid();
  renderStageTabs();
  if (window.innerWidth <= 960) {
    setDrawerOpen(false);
    byId("stage").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function stepStageGame(delta: number) {
  const list = playableGames();
  if (!list.length) return;
  const idx = list.findIndex((g) => g.id === state.activeGameId);
  const nextIdx = idx === -1 ? 0 : (idx + delta + list.length) % list.length;
  openStage(requiredAt(list, nextIdx).id, { showCached: true });
}

function closeStage() {
  stopStepTimer();
  clearBoardKeyHandler();
  state.activeGameId = null;
  byId("stage-content").classList.add("hidden");
  byId("stage-welcome").classList.remove("hidden");
  renderGamesGrid();
  renderStageTabs();
}

function hydrateEntries(entries: CacheResponse["entries"], { cachedSuffix = " (cached)" } = {}) {
  for (const { id: gid } of playableGames()) {
    const entry = entries[gid];
    if (entry?.result.game === gid) {
      state.solutions[gid] = entry;
      const srcLabel =
        entry.source === "linkedin_live"
          ? "Solved live"
          : entry.source === "sample"
          ? "Sample solved"
          : "Solved";
      state.cardStatus[gid] = {
        kind: "ok",
        text: `${srcLabel} in ${entry.result.elapsed_ms} ms${cachedSuffix}`,
        loading: false,
      };
    }
  }
}

let profile: Profile;

async function init(selectedProfile: Profile) {
  profile = selectedProfile;
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(prefersDark ? "dark" : "light");

  try {
    await profile.load();
  } catch (error) {
    console.error(error);
    requireElement("#stage-welcome p", HTMLElement).textContent = profile.errorText;
  }

  updateProgress();
  renderGamesGrid();
  renderStageTabs();

  byId("theme-toggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
  document.getElementById("menu-toggle-btn")?.addEventListener("click", () => {
    const isOpen = document.getElementById("games-sidebar")?.classList.contains("open");
    setDrawerOpen(!isOpen);
  });
  document.getElementById("sidebar-close-btn")?.addEventListener("click", () => setDrawerOpen(false));
  document.getElementById("sidebar-backdrop")?.addEventListener("click", () => setDrawerOpen(false));
  window.addEventListener("resize", () => {
    if (window.innerWidth > 960) setDrawerOpen(false);
  });
  byId("ws-close-btn").addEventListener("click", closeStage);
  byId("stage-prev-btn").addEventListener("click", () => stepStageGame(-1));
  byId("stage-next-btn").addEventListener("click", () => stepStageGame(1));
  byId("ws-copy-btn").addEventListener("click", async () => {
    const cached = state.activeGameId && state.solutions[state.activeGameId];
    if (!cached) return;
    const text = formatAnswerForCopy(cached.result);
    const btn = byId("ws-copy-btn");
    try {
      await navigator.clipboard.writeText(text);
      btn.textContent = "Copied!";
      setTimeout(() => {
        btn.textContent = "Copy answer";
      }, 1400);
    } catch {
      showNotice("warn", "Could not access clipboard.");
    }
  });

  document.addEventListener("keydown", (e) => {
    const tag = e.target instanceof Element ? e.target.tagName : "";
    if (e.key === "Escape" && document.getElementById("games-sidebar")?.classList.contains("open")) {
      setDrawerOpen(false);
    } else if (e.key === "Escape" && state.activeGameId) {
      closeStage();
    } else if (tag !== "TEXTAREA" && tag !== "INPUT" && state.activeGameId) {
      if (e.key === "[") stepStageGame(-1);
      else if (e.key === "]") stepStageGame(1);
    }
  });
}

export {
  state, init, openStage, closeStage, showNotice, setBadges, renderSolution,
  playableGames, updateProgress, renderGamesGrid, renderStageTabs, hydrateEntries,
};
