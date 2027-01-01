import { byId, requireElement, el } from "./shared.js";
import {
  state, init, openStage, closeStage, showNotice, setBadges, renderSolution,
  playableGames, updateProgress, renderGamesGrid, renderStageTabs, hydrateEntries,
} from "./app.js";

/** @param {boolean} open */
function setInspectorOpen(open) {
  state.inspectorOpen = open;
  const body = byId("stage-body");
  const aside = byId("inspector");
  const btn = byId("ws-toggle-input-btn");
  if (open) {
    body.classList.remove("inspector-collapsed");
    aside.classList.remove("hidden");
    btn.setAttribute("aria-expanded", "true");
    btn.textContent = "Hide input";
  } else {
    body.classList.add("inspector-collapsed");
    aside.classList.add("hidden");
    btn.setAttribute("aria-expanded", "false");
    btn.textContent = "Input";
  }
}

/**
 * @template {keyof import("./src/types/api").ApiResponses} K
 * @param {K} route
 * @param {import("./src/types/api").ApiArguments[K]} args
 * @returns {Promise<import("./src/types/api").ApiResponses[K]>}
 */
async function apiJson(route, ...args) {
  const [game, option] = args;
  const force = route === "fetch" && option === true;
  const payload = route === "solve" ? option : undefined;
  const endpoint = route === "fetch" ? "fetch-and-solve" : route === "clear" ? "cache" : route;
  const path = game ? `${endpoint}/${game}` : endpoint;
  const url = `/api/${path}${force ? "?force=true" : ""}`;
  const method = route === "clear" ? "DELETE" : route === "solve" || route === "fetch" ? "POST" : "GET";
  const res = await fetch(url, {
    cache: "no-store",
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok && data.ok !== false) throw new Error(`HTTP ${res.status}`);
  if (game && data.ok && data.result && data.result.game !== game) {
    throw new Error("Received a solution for a different game");
  }
  return data;
}

/** @param {number} bytes */
function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

/** @param {number} bytes */
function updateRamUsage(bytes) {
  const label = byId("ram-usage-label");
  if (typeof bytes === "number" && Number.isFinite(bytes)) {
    label.textContent = `RAM only (${formatBytes(bytes)})`;
  }
}

/**
 * @param {import("./src/types/games").PlayableGame} gameId
 * @param {import("./src/types/app").CardStatus["kind"]} kind
 * @param {string} text
 */
function setCardStatus(gameId, kind, text, loading = false) {
  state.cardStatus[gameId] = { kind, text, loading };
  updateProgress();
  renderGamesGrid();
  renderStageTabs();
}

/** @param {import("./src/types/games").PlayableGame} gameId */
async function openAndFetch(gameId, { force = false } = {}) {
  const cached = state.solutions[gameId];
  if (!force && cached && cached.source === "linkedin_live") {
    openStage(gameId, { showCached: true });
    return;
  }

  openStage(gameId, { showCached: false });
  setInspectorOpen(false);
  setCardStatus(gameId, "", "Fetching from LinkedIn", true);
  showNotice("ok", "Opening anonymous incognito session to read the public puzzle board.");

  const data = await apiJson("fetch", gameId, force);

  if (data.ok) {
    const source = data.source || "linkedin_live";
    const puzzleText = data.puzzle_text || "";
    state.solutions[gameId] = { source, result: data.result, inputText: puzzleText };
    if (puzzleText && state.activeGameId === gameId) {
      requireElement("#ws-input", HTMLTextAreaElement).value = puzzleText;
    }
    if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
    setCardStatus(gameId, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
    if (state.activeGameId === gameId) {
      showNotice(null, "");
      renderSolution(source, data.result);
    }
    return;
  }

  const msg = data.message || "Could not read a puzzle board from LinkedIn.";
  setCardStatus(gameId, "warn", "Paste a board");
  if (state.activeGameId !== gameId) return;
  showNotice("warn", msg);
  setBadges({});
  setInspectorOpen(true);
}

/** @param {import("./src/types/games").PlayableGame} gameId */
async function openAndSolveSample(gameId) {
  openStage(gameId, { showCached: false });
  const sampleRes = await apiJson("sample", gameId);
  if (state.activeGameId !== gameId) return;
  if (!sampleRes.ok) {
    showNotice("error", sampleRes.error);
    return;
  }
  const sampleText = sampleRes.input;
  if (sampleText) requireElement("#ws-input", HTMLTextAreaElement).value = sampleText;
  const data = await apiJson("solve", gameId, { sample: true });
  if (!data.ok) {
    if (state.activeGameId !== gameId) return;
    showNotice("error", data.error || "Could not solve the sample puzzle.");
    return;
  }
  state.solutions[gameId] = { source: data.source, result: data.result, inputText: sampleText };
  if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
  setCardStatus(gameId, "ok", `Sample solved in ${data.result.elapsed_ms} ms`);
  if (state.activeGameId !== gameId) return;
  showNotice(null, "");
  setInspectorOpen(true);
  renderSolution(data.source, data.result);
}

async function solveCurrentInput() {
  const gameId = state.activeGameId;
  if (!gameId) return;
  const text = requireElement("#ws-input", HTMLTextAreaElement).value;
  const btn = requireElement("#ws-solve-btn", HTMLButtonElement);
  btn.disabled = true;
  try {
    const data = await apiJson("solve", gameId, { input: text });
    if (!data.ok) {
      if (state.activeGameId !== gameId) return;
      showNotice("error", data.error || "Invalid puzzle input.");
      return;
    }
    state.solutions[gameId] = { source: data.source, result: data.result, inputText: text };
    if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
    setCardStatus(gameId, "ok", `Solved in ${data.result.elapsed_ms} ms`);
    if (state.activeGameId !== gameId) return;
    showNotice(null, "");
    renderSolution(data.source, data.result);
  } finally {
    btn.disabled = false;
  }
}

async function fetchAllLive() {
  const btn = requireElement("#fetch-all-btn", HTMLButtonElement);
  btn.disabled = true;
  btn.textContent = "Fetching...";
  const playable = playableGames();
  try {
    playable.forEach((g) => {
      const cached = state.solutions[g.id];
      if (!cached || cached.source !== "linkedin_live") {
        setCardStatus(g.id, "", "Fetching from LinkedIn", true);
      }
    });
    await Promise.all(
      playable.map(async (g) => {
        const cached = state.solutions[g.id];
        if (cached && cached.source === "linkedin_live") {
          setCardStatus(g.id, "ok", `Solved live in ${cached.result.elapsed_ms} ms`);
          return;
        }
        const data = await apiJson("fetch", g.id);
        if (data.ok) {
          const source = data.source || "linkedin_live";
          const puzzleText = data.puzzle_text || "";
          state.solutions[g.id] = { source, result: data.result, inputText: puzzleText };
          if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
          setCardStatus(g.id, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
          if (state.activeGameId === g.id) {
            if (puzzleText) requireElement("#ws-input", HTMLTextAreaElement).value = puzzleText;
            showNotice(null, "");
            renderSolution(source, data.result);
          }
        } else {
          setCardStatus(g.id, "warn", "Paste a board");
        }
      })
    );
  } finally {
    btn.disabled = false;
    btn.textContent = "Fetch all live";
  }
}

async function clearServerCache() {
  const data = await apiJson("clear");
  updateRamUsage(data && typeof data.cache_bytes === "number" ? data.cache_bytes : 0);
  state.solutions = {};
  state.cardStatus = {};
  updateProgress();
  if (state.activeGameId) {
    closeStage();
  } else {
    renderGamesGrid();
    renderStageTabs();
  }
}

/** @type {import("./src/types/app").Profile["cardActions"]} */
function cardActions(game, cached, isLoading) {
  return [
    el("button", {
        className: `btn btn-sm ${cached ? "btn-quiet" : "btn-primary"}`,
        type: "button",
        disabled: isLoading,
        text: isLoading ? "Fetching..." : cached ? "View solution" : "Fetch live",
        onClick: (e) => {
          e.stopPropagation();
          if (cached) openStage(game.id, { showCached: true });
          else openAndFetch(game.id);
        },
      }),
    el("div", { className: "card-quiet-links" }, [
        el("button", {
          className: "link-btn",
          type: "button",
          text: "Sample",
          onClick: (e) => {
            e.stopPropagation();
            openAndSolveSample(game.id);
          },
        }),
        el("button", {
          className: "link-btn",
          type: "button",
          text: "Edit",
          onClick: (e) => {
            e.stopPropagation();
            openStage(game.id, { focusInput: true, showCached: true });
          },
        }),
      ]),
  ];
}

async function load() {
  requireElement(".intro p", HTMLElement).textContent = "Fetch a live board, try a sample, or edit a puzzle.";
  requireElement("#stage-welcome p", HTMLElement).textContent = "Choose Sample to solve an example and edit its input.";
  byId("clear-cache-btn").addEventListener("click", clearServerCache);
  requireElement("#fetch-all-btn", HTMLButtonElement).addEventListener("click", fetchAllLive);
  byId("welcome-fetch-all").addEventListener("click", fetchAllLive);
  byId("ws-toggle-input-btn").addEventListener("click", () => {
    setInspectorOpen(!state.inspectorOpen);
  });
  byId("ws-fetch-btn").addEventListener("click", () => {
    if (state.activeGameId) openAndFetch(state.activeGameId, { force: true });
  });
  byId("ws-sample-btn").addEventListener("click", () => {
    if (state.activeGameId) openAndSolveSample(state.activeGameId);
  });
  byId("ws-clear-btn").addEventListener("click", () => {
    requireElement("#ws-input", HTMLTextAreaElement).value = "";
    showNotice(null, "");
  });
  requireElement("#ws-solve-btn", HTMLButtonElement).addEventListener("click", solveCurrentInput);

  document.addEventListener("keydown", (e) => {
    const isHardReload =
      ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "r") ||
      (e.ctrlKey && e.key === "F5");
    if (isHardReload && navigator.sendBeacon) {
      navigator.sendBeacon("/api/cache/clear");
      return;
    }
  });

  const [games, cache] = await Promise.all([apiJson("games"), apiJson("cache")]);
  if (!games.ok || !cache.ok) throw new Error("Local API unavailable");
  state.games = games.games;
  updateRamUsage(cache.cache_bytes);
  hydrateEntries(cache.entries);
}

/** @type {NonNullable<import("./src/types/app").Profile["prepareBoard"]>} */
function prepareBoard(game, cached, focusInput) {
  byId("ws-hint").textContent = game.input_hint;
  requireElement("#ws-input", HTMLTextAreaElement).value = cached?.inputText || "";
  setInspectorOpen(focusInput);
  if (focusInput) requireElement("#ws-input", HTMLTextAreaElement).focus();
}

init({ load, cardActions, prepareBoard, idleText: "Ready to fetch",
  emptyText: "Choose Fetch live, Sample, or Input to solve a board.",
  errorText: "Could not reach the local server. Check FastAPI and reload." });
