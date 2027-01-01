/* Frontend controller for Puzzle Desk (LinkedIn Games Solvers).
 * Zero browser persistence: NO localStorage, NO sessionStorage, NO cookies, NO IndexedDB.
 * Board renderers live under ./renderers/*.js and share ./shared.js.
 */

import {
  GAME_ICONS,
  MOON_SVG,
  SUN_SVG,
  accentFor,
  el,
} from "./shared.js";
import { renderMiniSudoku } from "./renderers/mini_sudoku.js";
import { renderPatches } from "./renderers/patches.js";
import { renderQueens } from "./renderers/queens.js";
import { renderSumbreak } from "./renderers/sumbreak.js";
import { renderTango } from "./renderers/tango.js";
import { renderWend } from "./renderers/wend.js";
import { renderZip } from "./renderers/zip.js";

const RENDERERS = {
  queens: renderQueens,
  zip: renderZip,
  "mini-sudoku": renderMiniSudoku,
  patches: renderPatches,
  wend: renderWend,
  sumbreak: renderSumbreak,
  tango: renderTango,
};

const state = {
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

function createRendererContext() {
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

function applyTheme(theme) {
  state.theme = theme;
  if (theme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    document.getElementById("theme-icon").innerHTML = SUN_SVG;
  } else {
    document.documentElement.removeAttribute("data-theme");
    document.getElementById("theme-icon").innerHTML = MOON_SVG;
  }
}

function getGame(gameId) {
  return state.games.find((g) => g.id === gameId);
}

function playableGames() {
  return state.games.filter((g) => !g.coming_soon);
}

function updateProgress() {
  const playable = playableGames();
  const total = playable.length || 7;
  const solvedCount = playable.filter((g) => Boolean(state.solutions[g.id])).length;
  document.getElementById("progress-label").textContent = `${solvedCount} of ${total} solved`;
  document.getElementById("progress-fill").style.width = `${Math.round(
    (solvedCount / total) * 100
  )}%`;
}

function renderStageTabs() {
  const tabs = document.getElementById("stage-tabs");
  if (!tabs) return;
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
  const grid = document.getElementById("games-grid");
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
              el("h3", { text: game.name }),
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

function showNotice(kind, message) {
  const node = document.getElementById("ws-notice");
  if (!message) {
    node.className = "notice hidden";
    node.textContent = "";
    return;
  }
  node.className = `notice ${kind}`;
  node.textContent = message;
}

function setBadges({ source, verified, unique } = {}) {
  const srcEl = document.getElementById("ws-source-badge");
  const verEl = document.getElementById("ws-verified-badge");
  const uniqEl = document.getElementById("ws-unique-badge");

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

function formatAnswerForCopy(result) {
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
      .filter((s) => s.move)
      .map(
        (s) =>
          `${s.step}. ${s.move.src_label} (${s.move.from[0] + 1},${s.move.from[1] + 1}) -> ${
            s.move.tgt_label
          } (${s.move.to[0] + 1},${s.move.to[1] + 1}) = ${s.move.result}`
      )
      .join("\n");
  }
  if (result.game === "tango") {
    return result.solution
      .map((row) => row.map((ch) => (ch === "S" ? "☀" : "☾")).join(" "))
      .join("\n");
  }
  return result.summary || "";
}

function renderSolution(source, result) {
  stopStepTimer();
  clearBoardKeyHandler();
  document.getElementById("ws-summary").textContent = result.summary || "";
  const timing = document.getElementById("ws-timing");
  if (timing) timing.textContent = `${result.elapsed_ms} ms`;
  document.getElementById("ws-copy-btn").classList.remove("hidden");
  setBadges({ source, verified: result.verified, unique: result.unique });

  const container = document.getElementById("solution-visual");
  container.innerHTML = "";
  const renderer = RENDERERS[result.game];
  if (renderer) renderer(container, result, createRendererContext());
}

function openStage(gameId, { focusInput = false, showCached = true } = {}) {
  stopStepTimer();
  clearBoardKeyHandler();
  const game = getGame(gameId);
  if (!game) return;
  const changed = state.activeGameId !== gameId;
  state.activeGameId = gameId;

  document.getElementById("stage-welcome").classList.add("hidden");
  document.getElementById("stage-content").classList.remove("hidden");
  document.getElementById("stage-dot").style.background = accentFor(gameId);
  document.getElementById("ws-title").textContent = game.name;
  document.getElementById("ws-linkedin-link").href = game.url;

  const cached = state.solutions[gameId];
  profile.prepareBoard?.(game, showCached && cached, focusInput);
  if (showCached && cached) {
    showNotice(null, "");
    renderSolution(cached.source, cached.result);
  } else {
    document.getElementById("ws-copy-btn").classList.add("hidden");
    if (changed || !cached) {
      document.getElementById("ws-summary").textContent = "";
      const timing = document.getElementById("ws-timing");
      if (timing) timing.textContent = "";
      setBadges({});
      const error = state.snapshotErrors[gameId];
      showNotice(error ? "warn" : null, error?.message || "");
      document.getElementById("solution-visual").replaceChildren(
        el("p", { className: "empty-state", text: profile.emptyText })
      );
    }
  }

  renderGamesGrid();
  renderStageTabs();
  if (window.innerWidth <= 960) {
    document.getElementById("stage").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function stepStageGame(delta) {
  const list = playableGames();
  if (!list.length) return;
  const idx = list.findIndex((g) => g.id === state.activeGameId);
  const nextIdx = idx === -1 ? 0 : (idx + delta + list.length) % list.length;
  openStage(list[nextIdx].id, { showCached: true });
}

function closeStage() {
  stopStepTimer();
  clearBoardKeyHandler();
  state.activeGameId = null;
  document.getElementById("stage-content").classList.add("hidden");
  document.getElementById("stage-welcome").classList.remove("hidden");
  renderGamesGrid();
  renderStageTabs();
}

function hydrateEntries(entries, { cachedSuffix = " (cached)" } = {}) {
  for (const [gid, entry] of Object.entries(entries || {})) {
    if (entry && entry.result) {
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

let profile;

async function init(selectedProfile) {
  profile = selectedProfile;
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(prefersDark ? "dark" : "light");

  try {
    await profile.load();
  } catch (error) {
    console.error(error);
    document.querySelector("#stage-welcome p").textContent = profile.errorText;
  }

  updateProgress();
  renderGamesGrid();
  renderStageTabs();

  document.getElementById("theme-toggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
  document.getElementById("ws-close-btn").addEventListener("click", closeStage);
  document.getElementById("stage-prev-btn").addEventListener("click", () => stepStageGame(-1));
  document.getElementById("stage-next-btn").addEventListener("click", () => stepStageGame(1));
  document.getElementById("ws-copy-btn").addEventListener("click", async () => {
    const cached = state.activeGameId && state.solutions[state.activeGameId];
    if (!cached) return;
    const text = formatAnswerForCopy(cached.result);
    const btn = document.getElementById("ws-copy-btn");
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
    const tag = (e.target && e.target.tagName) || "";
    if (e.key === "Escape" && state.activeGameId) {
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
