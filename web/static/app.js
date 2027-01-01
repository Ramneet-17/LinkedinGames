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
  staticMode: false,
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
    btn.textContent = "Input & OCR";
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

function getGame(gameId) {
  return state.games.find((g) => g.id === gameId);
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

function setCardStatus(gameId, kind, text, loading = false) {
  state.cardStatus[gameId] = { kind, text, loading };
  updateProgress();
  renderGamesGrid();
  renderStageTabs();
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
      : "Ready to fetch";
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
            state.staticMode && !cached
              ? el("a", {
                  className: "btn btn-sm btn-quiet",
                  href: game.url,
                  target: "_blank",
                  rel: "noopener noreferrer",
                  text: "Open on LinkedIn",
                  onClick: (e) => e.stopPropagation(),
                })
              : el("button", {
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
            state.staticMode
              ? cached
                ? el("div", { className: "card-quiet-links" }, [
                    el("a", {
                      className: "link-btn",
                      href: game.url,
                      target: "_blank",
                      rel: "noopener noreferrer",
                      text: "Play",
                      onClick: (e) => e.stopPropagation(),
                    }),
                  ])
                : null
              : el("div", { className: "card-quiet-links" }, [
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
      screenshot: "Screenshot OCR",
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
  document.getElementById("ws-timing").textContent = `${result.elapsed_ms} ms`;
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
  document.getElementById("ws-hint").textContent = game.input_hint;
  document.getElementById("ws-linkedin-link").href = game.url;

  const cached = state.solutions[gameId];
  if (showCached && cached) {
    document.getElementById("ws-input").value = cached.inputText || "";
    showNotice(null, "");
    renderSolution(cached.source, cached.result);
    if (!focusInput) setInspectorOpen(false);
  } else {
    document.getElementById("ws-copy-btn").classList.add("hidden");
    if (changed) {
      document.getElementById("ws-input").value = "";
      document.getElementById("ws-summary").textContent = "";
      document.getElementById("ws-timing").textContent = "";
      setBadges({});
      const snapErr = state.staticMode ? state.snapshotErrors[gameId] : null;
      if (snapErr) {
        showNotice("warn", snapErr.message || "Unavailable in today's snapshot.");
        document.getElementById("solution-visual").innerHTML =
          '<p class="empty-state">Today\'s board could not be fetched automatically by the daily GitHub Action. Open the game directly on LinkedIn using the button above.</p>';
      } else {
        showNotice(null, "");
        document.getElementById("solution-visual").innerHTML =
          '<p class="empty-state">Choose Fetch live, try a sample board, or open Input & OCR to view a solution.</p>';
      }
    }
  }

  if (focusInput && !state.staticMode) setInspectorOpen(true);

  renderGamesGrid();
  renderStageTabs();
  if (window.innerWidth <= 960) {
    document.getElementById("stage").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  if (focusInput) document.getElementById("ws-input").focus();
}

function stepStageGame(delta) {
  const list = playableGames();
  if (!list.length) return;
  const idx = list.findIndex((g) => g.id === state.activeGameId);
  const nextIdx = idx === -1 ? 0 : (idx + delta + list.length) % list.length;
  openStage(list[nextIdx].id, { showCached: true });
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
  setCardStatus(gameId, "warn", "Needs screenshot or paste");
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
  setInspectorOpen(false);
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

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read image file."));
    reader.readAsDataURL(file);
  });
}

async function handleScreenshotFile(file) {
  const gameId = state.activeGameId;
  if (!gameId || !file) return;
  if (!file.type || !file.type.startsWith("image/")) {
    showNotice("error", "Choose a PNG, JPG, or WEBP screenshot.");
    return;
  }

  const dropzone = document.getElementById("shot-dropzone");
  dropzone.classList.add("busy");
  showNotice("ok", "Reading screenshot locally with macOS Vision OCR.");
  try {
    const dataUrl = await readFileAsDataUrl(file);
    const { status, data } = await apiJson(`/api/ocr/${gameId}`, {
      method: "POST",
      body: JSON.stringify({ image: dataUrl }),
    });
    if (status >= 400 || !data.ok) {
      showNotice("error", data.error || "Could not read text from that screenshot.");
      return;
    }
    document.getElementById("ws-input").value = data.extracted_text || "";
    if (data.auto_solved && data.result) {
      state.solutions[gameId] = {
        source: "screenshot",
        result: data.result,
        inputText: data.extracted_text || "",
      };
      if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
      setCardStatus(gameId, "ok", `Screenshot solved in ${data.result.elapsed_ms} ms`);
      showNotice("ok", data.hint || "Screenshot read and solved in memory.");
      renderSolution("screenshot", data.result);
    } else {
      const detail = data.solve_error ? ` (${data.solve_error})` : "";
      showNotice(
        "warn",
        `${data.hint || "Check the extracted grid, then click Solve input."}${detail}`
      );
      setCardStatus(gameId, "", "Review extracted text");
      setInspectorOpen(true);
    }
  } catch (err) {
    showNotice("error", err.message || "Could not process screenshot.");
  } finally {
    dropzone.classList.remove("busy");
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
          setCardStatus(g.id, "warn", "Needs screenshot or paste");
        }
      })
    );
  } finally {
    btn.disabled = false;
    btn.textContent = "Fetch all live";
  }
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

function applyStaticModeChrome() {
  const ramLabel = document.getElementById("ram-usage-label");
  if (ramLabel) {
    ramLabel.textContent = state.snapshotDate
      ? `Snapshot (${state.snapshotDate})`
      : "Static snapshot";
  }
  const privacyChip = document.querySelector(".privacy-chip");
  if (privacyChip) {
    privacyChip.setAttribute(
      "title",
      "Static daily snapshot served from GitHub Pages. Zero cookies, zero trackers, zero storage."
    );
  }
  [
    "clear-cache-btn",
    "fetch-all-btn",
    "welcome-fetch-all",
    "ws-toggle-input-btn",
    "footer-docs-sep",
    "footer-docs-link",
  ].forEach((id) => {
    const node = document.getElementById(id);
    if (node) node.classList.add("hidden");
  });
  const welcomeCopy = document.querySelector("#stage-welcome p");
  if (welcomeCopy) {
    welcomeCopy.textContent = state.snapshotDate
      ? `Select any puzzle on the left to inspect verified solutions (${state.snapshotDate}) with step-by-step logical flows.`
      : "Select any puzzle on the left to inspect verified solutions with step-by-step logical flows.";
  }
  const footerMode = document.getElementById("footer-mode-label");
  if (footerMode) footerMode.textContent = "Static daily snapshot (GitHub Pages)";

  const histSelect = document.getElementById("history-select");
  if (histSelect && state.snapshotDates.length > 0) {
    histSelect.innerHTML = "";
    state.snapshotDates.forEach((d, idx) => {
      histSelect.appendChild(
        el("option", {
          value: d,
          text: idx === 0 ? `${d} (Latest)` : d,
          selected: d === state.snapshotDate,
        })
      );
    });
    histSelect.classList.remove("hidden");
  }
}

async function loadSnapshotForDate(dateStr, { openFirst = false } = {}) {
  const prevGameId = state.activeGameId;
  stopStepTimer();
  clearBoardKeyHandler();
  state.solutions = {};
  state.cardStatus = {};
  state.snapshotErrors = {};
  state.snapshotDate = dateStr;

  const snapRes = await fetch(`./data/history/${encodeURIComponent(dateStr)}.json`, {
    cache: "no-store",
  });
  if (!snapRes.ok) throw new Error(`HTTP ${snapRes.status}`);
  const snap = await snapRes.json();
  state.snapshotDate = snap.date || dateStr;
  state.snapshotErrors = snap.errors || {};
  hydrateEntries(snap.entries || {}, { cachedSuffix: "" });
  for (const [gid, err] of Object.entries(state.snapshotErrors)) {
    if (!state.solutions[gid]) {
      state.cardStatus[gid] = {
        kind: "warn",
        text: err.status === "blocked" ? "Blocked on CI" : "Unavailable today",
        loading: false,
      };
    }
  }
  applyStaticModeChrome();
  updateProgress();
  renderGamesGrid();
  renderStageTabs();

  if (prevGameId && !openFirst) {
    openStage(prevGameId, { showCached: true });
  } else if (openFirst) {
    const firstSolved = playableGames().find((g) => Boolean(state.solutions[g.id]));
    if (firstSolved) openStage(firstSolved.id, { showCached: true });
  }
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
          : entry.source === "screenshot"
          ? "Screenshot solved"
          : "Solved";
      state.cardStatus[gid] = {
        kind: "ok",
        text: `${srcLabel} in ${entry.result.elapsed_ms} ms${cachedSuffix}`,
        loading: false,
      };
    }
  }
}

async function init() {
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(prefersDark ? "dark" : "light");

  let loadedBackend = false;
  try {
    const [gamesRes, cacheRes] = await Promise.all([apiJson("/api/games"), apiJson("/api/cache")]);
    if (gamesRes.status === 200 && gamesRes.data && Array.isArray(gamesRes.data.games)) {
      state.games = gamesRes.data.games;
      updateRamUsage(
        cacheRes.data && typeof cacheRes.data.cache_bytes === "number"
          ? cacheRes.data.cache_bytes
          : 0
      );
      hydrateEntries((cacheRes.data && cacheRes.data.entries) || {});
      loadedBackend = true;
    }
  } catch {
    loadedBackend = false;
  }

  if (!loadedBackend) {
    state.staticMode = true;
    try {
      const idxRes = await fetch("./data/index.json", { cache: "no-store" });
      if (!idxRes.ok) throw new Error(`HTTP ${idxRes.status}`);
      const index = await idxRes.json();
      state.games = index.games || [];
      state.snapshotDates = Array.isArray(index.dates) ? index.dates : [];
      const targetDate = index.latest || state.snapshotDates[0];
      if (targetDate) {
        await loadSnapshotForDate(targetDate, { openFirst: true });
      } else {
        applyStaticModeChrome();
      }
    } catch {
      applyStaticModeChrome();
      const welcomeCopy = document.querySelector("#stage-welcome p");
      if (welcomeCopy) {
        welcomeCopy.textContent = "Could not load today's static snapshot (./data/index.json).";
      }
    }
  }

  updateProgress();
  renderGamesGrid();
  renderStageTabs();

  const histSelect = document.getElementById("history-select");
  if (histSelect) {
    histSelect.addEventListener("change", () => {
      if (histSelect.value) {
        loadSnapshotForDate(histSelect.value).catch(() => {
          showNotice("error", `Could not load snapshot for ${histSelect.value}.`);
        });
      }
    });
  }

  document.getElementById("theme-toggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
  document.getElementById("clear-cache-btn").addEventListener("click", clearServerCache);
  document.getElementById("fetch-all-btn").addEventListener("click", fetchAllLive);
  document.getElementById("welcome-fetch-all").addEventListener("click", fetchAllLive);
  document.getElementById("ws-close-btn").addEventListener("click", closeStage);
  document.getElementById("stage-prev-btn").addEventListener("click", () => stepStageGame(-1));
  document.getElementById("stage-next-btn").addEventListener("click", () => stepStageGame(1));
  document.getElementById("ws-toggle-input-btn").addEventListener("click", () => {
    setInspectorOpen(!state.inspectorOpen);
  });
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
      showNotice("warn", "Could not access clipboard. Copy from the input box instead.");
    }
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
    const tag = (e.target && e.target.tagName) || "";
    const isHardReload =
      ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "r") ||
      (e.ctrlKey && e.key === "F5");
    if (!state.staticMode && isHardReload && navigator.sendBeacon) {
      navigator.sendBeacon("/api/cache/clear");
      return;
    }
    if (e.key === "Escape" && state.activeGameId) {
      closeStage();
    } else if (tag !== "TEXTAREA" && tag !== "INPUT" && state.activeGameId) {
      if (e.key === "[") stepStageGame(-1);
      else if (e.key === "]") stepStageGame(1);
    }
  });

  const dropzone = document.getElementById("shot-dropzone");
  const fileInput = document.getElementById("shot-file-input");
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files[0]) {
      handleScreenshotFile(fileInput.files[0]);
      fileInput.value = "";
    }
  });
  ["dragenter", "dragover"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    });
  });
  dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) handleScreenshotFile(file);
  });
  document.addEventListener("paste", (e) => {
    if (!state.activeGameId || !e.clipboardData) return;
    const items = Array.from(e.clipboardData.items || []);
    const imgItem = items.find((item) => item.type && item.type.startsWith("image/"));
    if (imgItem) {
      e.preventDefault();
      const file = imgItem.getAsFile();
      if (file) handleScreenshotFile(file);
    }
  });
}

init();
