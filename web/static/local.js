import { el } from "./shared.js";
import {
  state, init, openStage, closeStage, showNotice, setBadges, renderSolution,
  playableGames, updateProgress, renderGamesGrid, renderStageTabs, hydrateEntries,
} from "./app.js";

function setInspectorOpen(open) {
  state.inspectorOpen = open;
  const body = document.getElementById("stage-body");
  const aside = document.getElementById("inspector");
  const btn = document.getElementById("ws-toggle-input-btn");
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

async function apiJson(url, options = {}) {
  const res = await fetch(url, {
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json();
  return { status: res.status, data };
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

function updateRamUsage(bytes) {
  const label = document.getElementById("ram-usage-label");
  if (!label) return;
  if (typeof bytes === "number" && Number.isFinite(bytes)) {
    label.textContent = `RAM only (${formatBytes(bytes)})`;
  }
}

function setCardStatus(gameId, kind, text, loading = false) {
  state.cardStatus[gameId] = { kind, text, loading };
  updateProgress();
  renderGamesGrid();
  renderStageTabs();
}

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

  const endpoint = force
    ? `/api/fetch-and-solve/${gameId}?force=true`
    : `/api/fetch-and-solve/${gameId}`;
  const { data } = await apiJson(endpoint, { method: "POST", body: JSON.stringify({}) });

  if (data.ok && data.result) {
    const source = data.source || "linkedin_live";
    const puzzleText = data.puzzle_text || "";
    state.solutions[gameId] = { source, result: data.result, inputText: puzzleText };
    if (puzzleText && state.activeGameId === gameId) {
      document.getElementById("ws-input").value = puzzleText;
    }
    if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
    setCardStatus(gameId, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
    showNotice(null, "");
    if (state.activeGameId === gameId) renderSolution(source, data.result);
    return;
  }

  const msg = data.message || "Could not read a puzzle board from LinkedIn.";
  setCardStatus(gameId, "warn", "Paste a board");
  showNotice("warn", msg);
  setBadges({});
  setInspectorOpen(true);
}

async function openAndSolveSample(gameId) {
  openStage(gameId, { showCached: false });
  const sampleRes = await apiJson(`/api/sample/${gameId}`);
  const sampleText = sampleRes.data.ok ? sampleRes.data.input : "";
  if (sampleText) document.getElementById("ws-input").value = sampleText;
  const { status, data } = await apiJson(`/api/solve/${gameId}`, {
    method: "POST",
    body: JSON.stringify({ sample: true }),
  });
  if (status >= 400 || !data.ok) {
    showNotice("error", data.error || "Could not solve the sample puzzle.");
    return;
  }
  state.solutions[gameId] = { source: data.source, result: data.result, inputText: sampleText };
  if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
  showNotice(null, "");
  setInspectorOpen(true);
  setCardStatus(gameId, "ok", `Sample solved in ${data.result.elapsed_ms} ms`);
  renderSolution(data.source, data.result);
}

async function solveCurrentInput() {
  const gameId = state.activeGameId;
  if (!gameId) return;
  const text = document.getElementById("ws-input").value;
  const btn = document.getElementById("ws-solve-btn");
  btn.disabled = true;
  try {
    const { status, data } = await apiJson(`/api/solve/${gameId}`, {
      method: "POST",
      body: JSON.stringify({ input: text }),
    });
    if (status >= 400 || !data.ok) {
      showNotice("error", data.error || "Invalid puzzle input.");
      return;
    }
    state.solutions[gameId] = { source: data.source, result: data.result, inputText: text };
    if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
    showNotice(null, "");
    setCardStatus(gameId, "ok", `Solved in ${data.result.elapsed_ms} ms`);
    renderSolution(data.source, data.result);
  } finally {
    btn.disabled = false;
  }
}

async function fetchAllLive() {
  const btn = document.getElementById("fetch-all-btn");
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
        const { data } = await apiJson(`/api/fetch-and-solve/${g.id}`, {
          method: "POST",
          body: JSON.stringify({}),
        });
        if (data.ok && data.result) {
          const source = data.source || "linkedin_live";
          const puzzleText = data.puzzle_text || "";
          state.solutions[g.id] = { source, result: data.result, inputText: puzzleText };
          if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
          setCardStatus(g.id, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
          if (state.activeGameId === g.id) {
            if (puzzleText) document.getElementById("ws-input").value = puzzleText;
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
  const { data } = await apiJson("/api/cache", { method: "DELETE" });
  updateRamUsage(data && typeof data.cache_bytes === "number" ? data.cache_bytes : 0);
  state.solutions = {};
  state.cardStatus = {};
  if (state.activeGameId) {
    closeStage();
  } else {
    updateProgress();
    renderGamesGrid();
    renderStageTabs();
  }
}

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
  document.querySelector(".intro p").textContent = "Fetch a live board, try a sample, or edit a puzzle.";
  document.querySelector("#stage-welcome p").textContent = "Choose Sample to solve an example and edit its input.";
  document.getElementById("clear-cache-btn").addEventListener("click", clearServerCache);
  document.getElementById("fetch-all-btn").addEventListener("click", fetchAllLive);
  document.getElementById("welcome-fetch-all").addEventListener("click", fetchAllLive);
  document.getElementById("ws-toggle-input-btn").addEventListener("click", () => {
    setInspectorOpen(!state.inspectorOpen);
  });
  document.getElementById("ws-fetch-btn").addEventListener("click", () => {
    if (state.activeGameId) openAndFetch(state.activeGameId, { force: true });
  });
  document.getElementById("ws-sample-btn").addEventListener("click", () => {
    if (state.activeGameId) openAndSolveSample(state.activeGameId);
  });
  document.getElementById("ws-clear-btn").addEventListener("click", () => {
    document.getElementById("ws-input").value = "";
    showNotice(null, "");
  });
  document.getElementById("ws-solve-btn").addEventListener("click", solveCurrentInput);

  document.addEventListener("keydown", (e) => {
    const isHardReload =
      ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "r") ||
      (e.ctrlKey && e.key === "F5");
    if (isHardReload && navigator.sendBeacon) {
      navigator.sendBeacon("/api/cache/clear");
      return;
    }
  });

  const [games, cache] = await Promise.all([apiJson("/api/games"), apiJson("/api/cache")]);
  if (!games.data.ok || !cache.data.ok) throw new Error("Local API unavailable");
  state.games = games.data.games;
  updateRamUsage(cache.data.cache_bytes);
  hydrateEntries(cache.data.entries);
}

function prepareBoard(game, cached, focusInput) {
  document.getElementById("ws-hint").textContent = game.input_hint;
  document.getElementById("ws-input").value = cached?.inputText || "";
  setInspectorOpen(focusInput);
  if (focusInput) document.getElementById("ws-input").focus();
}

init({ load, cardActions, prepareBoard, idleText: "Ready to fetch",
  emptyText: "Choose Fetch live, Sample, or Input to solve a board.",
  errorText: "Could not reach the local server. Check FastAPI and reload." });
