/* Stateless frontend for Puzzle Desk (LinkedIn Games Solvers).
 * Intentionally uses NO localStorage, NO sessionStorage, NO cookies, and NO IndexedDB.
 */

const GAME_ACCENTS = {
  queens: "#6d4aff",
  zip: "#0066ff",
  "mini-sudoku": "#0b8a5b",
  patches: "#d97706",
  wend: "#dc4a2d",
  sumbreak: "#0284c7",
};

const PASTEL_PALETTE = [
  "#d8d4ff",
  "#fde7a6",
  "#c2f3d8",
  "#fbd0e8",
  "#c4e6ff",
  "#fed9b8",
  "#e2d5ff",
  "#fcc7c7",
  "#b8f0dc",
  "#ecd6ff",
  "#faf0a5",
  "#d3dce6",
];

const PATH_PALETTE = [
  "#0066ff",
  "#0b8a5b",
  "#dc4a2d",
  "#6d4aff",
  "#c26d06",
  "#0e7490",
  "#be123c",
];

const GAME_ICONS = {
  queens: `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M3 18h18v2H3v-2zm0-3L5 6l4.5 4L12 4l2.5 6L19 6l2 9H3z"/></svg>`,
  zip: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2"/><path d="M8 6h6a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2"/><circle cx="18" cy="18" r="2"/><path d="M6 8v8a2 2 0 0 0 2 2h8"/></svg>`,
  "mini-sudoku": `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/><line x1="15" y1="4" x2="15" y2="20"/><line x1="3" y1="12" x2="21" y2="12"/></svg>`,
  patches: `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><rect x="3" y="3" width="9" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5" opacity=".72"/><rect x="14" y="10" width="7" height="11" rx="1.5" opacity=".9"/><rect x="3" y="14" width="9" height="7" rx="1.5" opacity=".62"/></svg>`,
  wend: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7l3 10 3-7 3 7 3-10 4 4"/></svg>`,
  sumbreak: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/><path d="M7 5.5v3M5.5 7h3M15.5 17h3"/></svg>`,
};

const SUN_SVG = `<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>`;
const MOON_SVG = `<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>`;

const state = {
  games: [],
  activeGameId: null,
  cardStatus: {},
  solutions: {}, // Tab RAM only — cleared on reload or close.
  sbTimer: null,
  theme: "light",
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, val] of Object.entries(attrs)) {
    if (key === "className") {
      node.className = val;
    } else if (key === "text") {
      node.textContent = val;
    } else if (key === "html") {
      node.innerHTML = val;
    } else if (key.startsWith("on") && typeof val === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), val);
    } else if (typeof val === "boolean") {
      if (val) node.setAttribute(key, "");
    } else {
      node.setAttribute(key, String(val));
    }
  }
  for (const child of children) {
    if (child != null) node.appendChild(child);
  }
  return node;
}

function stopSumbreakTimer() {
  if (state.sbTimer !== null) {
    clearInterval(state.sbTimer);
    state.sbTimer = null;
  }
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

function accentFor(gameId) {
  return GAME_ACCENTS[gameId] || "#101828";
}

function updateProgress() {
  const total = state.games.length || 6;
  const solvedCount = state.games.filter((g) => Boolean(state.solutions[g.id])).length;
  document.getElementById("progress-label").textContent = `${solvedCount} of ${total} solved`;
  document.getElementById("progress-fill").style.width = `${Math.round(
    (solvedCount / total) * 100
  )}%`;
}

function setCardStatus(gameId, kind, text, loading = false) {
  state.cardStatus[gameId] = { kind, text, loading };
  updateProgress();
  renderGamesGrid();
}

function renderGamesGrid() {
  const grid = document.getElementById("games-grid");
  grid.innerHTML = "";
  for (const game of state.games) {
    const isActive = state.activeGameId === game.id;
    const cached = state.solutions[game.id];
    const status = state.cardStatus[game.id];
    const accent = accentFor(game.id);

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

    const card = el(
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
          el("button", {
            className: `btn btn-sm ${cached ? "btn-quiet" : "btn-primary"}`,
            type: "button",
            disabled: isLoading,
            text: isLoading ? "Fetching..." : cached ? "View solution" : "Fetch live",
            onClick: (e) => {
              e.stopPropagation();
              if (cached) {
                openStage(game.id, { showCached: true });
              } else {
                openAndFetch(game.id);
              }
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
        ]),
      ]
    );
    grid.appendChild(card);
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

function openStage(gameId, { focusInput = false, showCached = true } = {}) {
  stopSumbreakTimer();
  const game = getGame(gameId);
  if (!game) return;
  const changed = state.activeGameId !== gameId;
  state.activeGameId = gameId;

  document.getElementById("stage").classList.remove("hidden");
  document.getElementById("stage-dot").style.background = accentFor(gameId);
  document.getElementById("ws-title").textContent = game.name;
  document.getElementById("ws-hint").textContent = game.input_hint;
  document.getElementById("ws-linkedin-link").href = game.url;

  const cached = state.solutions[gameId];
  if (showCached && cached) {
    if (changed || cached.inputText !== undefined) {
      document.getElementById("ws-input").value = cached.inputText || "";
    }
    showNotice(null, "");
    renderSolution(cached.source, cached.result);
  } else if (changed) {
    document.getElementById("ws-input").value = "";
    document.getElementById("ws-summary").textContent = "";
    document.getElementById("ws-timing").textContent = "";
    showNotice(null, "");
    setBadges({});
    document.getElementById("solution-visual").innerHTML =
      '<p class="empty-state">Choose Fetch live, try a sample board, or paste a puzzle to view its solution.</p>';
  }

  renderGamesGrid();
  document.getElementById("stage").scrollIntoView({ behavior: "smooth", block: "nearest" });
  if (focusInput) {
    document.getElementById("ws-input").focus();
  }
}

async function openAndFetch(gameId, { force = false } = {}) {
  const cached = state.solutions[gameId];
  if (!force && cached && cached.source === "linkedin_live") {
    openStage(gameId, { showCached: true });
    return;
  }

  openStage(gameId, { showCached: false });
  setCardStatus(gameId, "", "Fetching from LinkedIn", true);
  showNotice("ok", "Opening anonymous incognito session to read the public puzzle board.");

  const { data } = await apiJson(`/api/fetch-and-solve/${gameId}`, {
    method: "POST",
    body: JSON.stringify({}),
  });

  if (data.ok && data.result) {
    const source = data.source || "linkedin_live";
    const puzzleText = data.puzzle_text || "";
    state.solutions[gameId] = { source, result: data.result, inputText: puzzleText };
    if (puzzleText && state.activeGameId === gameId) {
      document.getElementById("ws-input").value = puzzleText;
    }
    setCardStatus(gameId, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
    showNotice(null, "");
    if (state.activeGameId === gameId) {
      renderSolution(source, data.result);
    }
    return;
  }

  const msg = data.message || "Could not read a puzzle board from LinkedIn.";
  setCardStatus(gameId, "warn", "Needs screenshot or paste");
  showNotice("warn", msg);
  setBadges({});
}

async function openAndSolveSample(gameId) {
  openStage(gameId, { showCached: false });
  const sampleRes = await apiJson(`/api/sample/${gameId}`);
  const sampleText = sampleRes.data.ok ? sampleRes.data.input : "";
  if (sampleText) {
    document.getElementById("ws-input").value = sampleText;
  }
  const { status, data } = await apiJson(`/api/solve/${gameId}`, {
    method: "POST",
    body: JSON.stringify({ sample: true }),
  });
  if (status >= 400 || !data.ok) {
    showNotice("error", data.error || "Could not solve the sample puzzle.");
    return;
  }
  state.solutions[gameId] = {
    source: data.source,
    result: data.result,
    inputText: sampleText,
  };
  showNotice(null, "");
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
    state.solutions[gameId] = {
      source: data.source,
      result: data.result,
      inputText: text,
    };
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
      setCardStatus(gameId, "ok", `Screenshot solved in ${data.result.elapsed_ms} ms`);
      showNotice("ok", data.hint || "Screenshot read and solved in memory.");
      renderSolution("screenshot", data.result);
    } else {
      const detail = data.solve_error ? ` (${data.solve_error})` : "";
      showNotice("warn", `${data.hint || "Check the extracted grid, then click Solve input."}${detail}`);
      setCardStatus(gameId, "", "Review extracted text");
    }
  } catch (err) {
    showNotice("error", err.message || "Could not process screenshot.");
  } finally {
    dropzone.classList.remove("busy");
  }
}

function renderSolution(source, result) {
  stopSumbreakTimer();
  document.getElementById("ws-summary").textContent = result.summary || "";
  document.getElementById("ws-timing").textContent = `${result.elapsed_ms} ms`;
  setBadges({ source, verified: result.verified, unique: result.unique });

  const container = document.getElementById("solution-visual");
  container.innerHTML = "";

  if (result.game === "queens") renderQueens(container, result);
  else if (result.game === "zip") renderZip(container, result);
  else if (result.game === "mini-sudoku") renderMiniSudoku(container, result);
  else if (result.game === "patches") renderPatches(container, result);
  else if (result.game === "wend") renderWend(container, result);
  else if (result.game === "sumbreak") renderSumbreak(container, result);
}

function renderQueens(container, data) {
  const n = data.size;
  const regionColors = {};
  let idx = 0;
  for (const row of data.grid) {
    for (const label of row) {
      if (!(label in regionColors)) {
        regionColors[label] = PASTEL_PALETTE[idx % PASTEL_PALETTE.length];
        idx++;
      }
    }
  }
  const queenSet = new Set(data.queens.map(([r, c]) => `${r},${c}`));
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${n}, auto);`,
  });

  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const label = data.grid[r][c];
      const borders = [];
      if (r > 0 && data.grid[r - 1][c] !== label) borders.push("border-top:2px solid #182230");
      if (c > 0 && data.grid[r][c - 1] !== label) borders.push("border-left:2px solid #182230");
      const cell = el("div", {
        className: "board-cell",
        style: `background:${regionColors[label]};${borders.join(";")}`,
        title: `Row ${r + 1}, Column ${c + 1}`,
      });
      if (queenSet.has(`${r},${c}`)) {
        cell.appendChild(el("span", { className: "queen-crown", text: "♛" }));
      }
      board.appendChild(cell);
    }
  }

  const coords = el(
    "div",
    { className: "chip-list" },
    data.queens.map(([r, c]) => el("span", { className: "chip", text: `${r + 1}, ${c + 1}` }))
  );
  container.appendChild(board);
  container.appendChild(coords);
}

function renderZip(container, data) {
  const { rows, cols, numbers, walls, path } = data;
  const cellSize = window.innerWidth <= 520 ? 38 : 48;
  const waypointMap = {};
  for (const [num, [r, c]] of Object.entries(numbers)) {
    waypointMap[`${r},${c}`] = num;
  }
  const stepMap = {};
  path.forEach(([r, c], i) => {
    stepMap[`${r},${c}`] = i + 1;
  });

  const wallRight = new Set();
  const wallBottom = new Set();
  for (const [[r1, c1], [r2, c2]] of walls) {
    if (r1 === r2) wallRight.add(`${r1},${Math.min(c1, c2)}`);
    else wallBottom.add(`${Math.min(r1, r2)},${c1}`);
  }

  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const key = `${r},${c}`;
      const styles = [`width:${cellSize}px`, `height:${cellSize}px`];
      if (wallRight.has(key)) styles.push("border-right:4px solid #101828");
      if (wallBottom.has(key)) styles.push("border-bottom:4px solid #101828");
      const cell = el("div", { className: "board-cell", style: styles.join(";") });
      if (key in waypointMap) {
        cell.appendChild(el("span", { className: "zip-badge", text: waypointMap[key] }));
      } else {
        cell.appendChild(el("span", { className: "zip-step", text: String(stepMap[key]) }));
      }
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(cols * cellSize));
  svg.setAttribute("height", String(rows * cellSize));
  svg.setAttribute("viewBox", `0 0 ${cols * cellSize} ${rows * cellSize}`);

  const points = path
    .map(([r, c]) => `${c * cellSize + cellSize / 2},${r * cellSize + cellSize / 2}`)
    .join(" ");
  const poly = document.createElementNS(svgNS, "polyline");
  const totalLen = Math.max(100, (path.length - 1) * cellSize);
  poly.setAttribute("points", points);
  poly.setAttribute("fill", "none");
  poly.setAttribute("stroke", "rgba(0, 102, 255, 0.5)");
  poly.setAttribute("stroke-width", String(Math.max(8, cellSize * 0.28)));
  poly.setAttribute("stroke-linecap", "round");
  poly.setAttribute("stroke-linejoin", "round");
  poly.setAttribute("class", "path-draw");
  poly.style.strokeDasharray = String(totalLen);
  poly.style.setProperty("--path-len", String(totalLen));
  svg.appendChild(poly);

  wrap.appendChild(board);
  wrap.appendChild(svg);
  container.appendChild(wrap);
}

function renderMiniSudoku(container, data) {
  const board = el("div", {
    className: "board-grid",
    style: "grid-template-columns: repeat(6, auto);",
  });
  for (let r = 0; r < 6; r++) {
    for (let c = 0; c < 6; c++) {
      const isClue = data.puzzle[r][c] !== 0;
      const classes = [
        "board-cell",
        "sudoku-cell",
        isClue ? "clue" : "",
        c === 2 ? "box-right" : "",
        r === 1 || r === 3 ? "box-bottom" : "",
      ]
        .filter(Boolean)
        .join(" ");
      board.appendChild(el("div", { className: classes, text: String(data.solution[r][c]) }));
    }
  }
  container.appendChild(board);
}

function renderPatches(container, data) {
  const { rows, cols, rects } = data;
  const owner = Array.from({ length: rows }, () => Array(cols).fill(-1));
  const clueAt = {};
  const shapeCode = { square: "S", wide: "W", tall: "T", any: "A" };

  rects.forEach((rect, idx) => {
    for (let r = rect.r0; r <= rect.r1; r++) {
      for (let c = rect.c0; c <= rect.c1; c++) {
        owner[r][c] = idx;
      }
    }
    const areaText = rect.area == null ? "?" : String(rect.area);
    clueAt[`${rect.clue_row},${rect.clue_col}`] = `${areaText}${shapeCode[rect.shape] || ""}`;
  });

  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, auto);`,
  });
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const id = owner[r][c];
      const styles = [`background:${PASTEL_PALETTE[id % PASTEL_PALETTE.length]}`];
      if (r > 0 && owner[r - 1][c] !== id) styles.push("border-top:2.5px solid #182230");
      if (c > 0 && owner[r][c - 1] !== id) styles.push("border-left:2.5px solid #182230");
      const cell = el("div", { className: "board-cell", style: styles.join(";") });
      const key = `${r},${c}`;
      if (key in clueAt) {
        cell.appendChild(el("span", { className: "patch-clue", text: clueAt[key] }));
      }
      board.appendChild(cell);
    }
  }

  const legend = el(
    "div",
    { className: "chip-list" },
    rects.map((rect, idx) =>
      el("span", {
        className: "chip",
        style: `background:${PASTEL_PALETTE[idx % PASTEL_PALETTE.length]};color:#101828;border-color:rgba(16,24,40,.14)`,
        text: `${rect.area == null ? "?" : rect.area}${shapeCode[rect.shape] || ""} ${rect.height}×${
          rect.width
        } (${rect.r0 + 1}, ${rect.c0 + 1})`,
      })
    )
  );
  container.appendChild(board);
  container.appendChild(legend);
}

function renderWend(container, data) {
  const { rows, cols, grid, words } = data;
  const cellSize = window.innerWidth <= 520 ? 38 : 48;
  const owner = Array.from({ length: rows }, () => Array(cols).fill(-1));
  words.forEach((w, idx) => {
    for (const [r, c] of w.path) owner[r][c] = idx;
  });

  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const ch = grid[r][c];
      const idx = owner[r][c];
      const isWall = ch === "#" || ch === "." || ch === "_";
      const bg = isWall ? "" : PASTEL_PALETTE[idx % PASTEL_PALETTE.length];
      const cell = el("div", {
        className: `board-cell${isWall ? " wend-wall" : ""}`,
        style: `width:${cellSize}px;height:${cellSize}px;${bg ? `background:${bg};` : ""}`,
      });
      if (!isWall) {
        cell.appendChild(el("span", { className: "wend-letter", text: ch }));
      }
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(cols * cellSize));
  svg.setAttribute("height", String(rows * cellSize));
  svg.setAttribute("viewBox", `0 0 ${cols * cellSize} ${rows * cellSize}`);

  words.forEach((w, idx) => {
    const color = PATH_PALETTE[idx % PATH_PALETTE.length];
    const pts = w.path
      .map(([r, c]) => `${c * cellSize + cellSize / 2},${r * cellSize + cellSize / 2}`)
      .join(" ");
    const poly = document.createElementNS(svgNS, "polyline");
    const len = Math.max(80, (w.path.length - 1) * cellSize);
    poly.setAttribute("points", pts);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", color);
    poly.setAttribute("stroke-opacity", "0.34");
    poly.setAttribute("stroke-width", String(Math.max(10, cellSize * 0.34)));
    poly.setAttribute("stroke-linecap", "round");
    poly.setAttribute("stroke-linejoin", "round");
    poly.setAttribute("class", "path-draw");
    poly.style.strokeDasharray = String(len);
    poly.style.setProperty("--path-len", String(len));
    svg.appendChild(poly);
  });

  wrap.appendChild(board);
  wrap.appendChild(svg);

  const list = el(
    "div",
    { className: "chip-list" },
    words.map((w, idx) =>
      el("span", {
        className: "wend-word-pill",
        style: `background:${PASTEL_PALETTE[idx % PASTEL_PALETTE.length]};border-color:${
          PATH_PALETTE[idx % PATH_PALETTE.length]
        }`,
        text: `${w.word} (${w.length})`,
      })
    )
  );
  container.appendChild(wrap);
  container.appendChild(list);
}

function renderSumbreak(container, data) {
  let current = 0;
  const maxStep = data.steps.length - 1;

  const finalBanner = el("div", {
    className: "sb-final-pill",
    text: `Best result: ${data.final_value} at row ${data.final_pos[0] + 1}, col ${
      data.final_pos[1] + 1
    }`,
  });
  const boardWrap = el("div");
  const moveLabel = el("div", { className: "sb-move-readout" });
  const scrubber = el("input", {
    className: "sb-scrubber",
    type: "range",
    min: "0",
    max: String(maxStep),
    value: "0",
    "aria-label": "Step scrubber",
  });
  const prevBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-primary", type: "button", text: "Play" });
  const nextBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Next" });
  const stepCounter = el("span", { className: "timing" });

  function draw() {
    const snap = data.steps[current];
    const nextMove = current < maxStep ? data.steps[current + 1].move : null;
    const board = el("div", {
      className: "board-grid",
      style: `grid-template-columns: repeat(${data.cols}, auto);`,
    });
    for (let r = 0; r < data.rows; r++) {
      for (let c = 0; c < data.cols; c++) {
        const cellData = snap.board[r][c];
        const cls = ["board-cell"];
        if (cellData.kind === "empty") cls.push("sb-cell-empty");
        else if (cellData.kind === "op") cls.push("sb-cell-op");
        else cls.push("sb-cell-num");
        if (nextMove && nextMove.from[0] === r && nextMove.from[1] === c) cls.push("sb-cell-src");
        if (nextMove && nextMove.to[0] === r && nextMove.to[1] === c) cls.push("sb-cell-tgt");
        board.appendChild(el("div", { className: cls.join(" "), text: cellData.label }));
      }
    }
    boardWrap.innerHTML = "";
    boardWrap.appendChild(board);
    scrubber.value = String(current);

    if (nextMove) {
      moveLabel.textContent = `Move ${nextMove.src_label} (${nextMove.from[0] + 1}, ${
        nextMove.from[1] + 1
      }) onto ${nextMove.tgt_label} (${nextMove.to[0] + 1}, ${nextMove.to[1] + 1}) = ${
        nextMove.result
      }`;
    } else {
      moveLabel.textContent = `Finished with a single tile: ${data.final_value}`;
    }
    stepCounter.textContent = `${current} / ${maxStep}`;
    prevBtn.disabled = current === 0;
    nextBtn.disabled = current === maxStep;
  }

  scrubber.addEventListener("input", () => {
    stopSumbreakTimer();
    playBtn.textContent = "Play";
    current = Number(scrubber.value);
    draw();
  });
  prevBtn.addEventListener("click", () => {
    stopSumbreakTimer();
    playBtn.textContent = "Play";
    if (current > 0) {
      current--;
      draw();
    }
  });
  nextBtn.addEventListener("click", () => {
    stopSumbreakTimer();
    playBtn.textContent = "Play";
    if (current < maxStep) {
      current++;
      draw();
    }
  });
  playBtn.addEventListener("click", () => {
    if (state.sbTimer !== null) {
      stopSumbreakTimer();
      playBtn.textContent = "Play";
      return;
    }
    if (current >= maxStep) current = 0;
    playBtn.textContent = "Pause";
    draw();
    state.sbTimer = setInterval(() => {
      if (current < maxStep) {
        current++;
        draw();
      } else {
        stopSumbreakTimer();
        playBtn.textContent = "Play";
      }
    }, 800);
  });

  container.appendChild(finalBanner);
  container.appendChild(boardWrap);
  container.appendChild(moveLabel);
  container.appendChild(scrubber);
  container.appendChild(
    el("div", { className: "sb-controls" }, [prevBtn, playBtn, nextBtn, stepCounter])
  );
  draw();
}

async function fetchAllSix() {
  const btn = document.getElementById("fetch-all-btn");
  btn.disabled = true;
  btn.textContent = "Fetching...";
  try {
    state.games.forEach((g) => {
      const cached = state.solutions[g.id];
      if (!cached || cached.source !== "linkedin_live") {
        setCardStatus(g.id, "", "Fetching from LinkedIn", true);
      }
    });
    await Promise.all(
      state.games.map(async (g) => {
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
    btn.textContent = "Fetch all six";
  }
}

function closeStage() {
  stopSumbreakTimer();
  state.activeGameId = null;
  document.getElementById("stage").classList.add("hidden");
  renderGamesGrid();
}

async function init() {
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(prefersDark ? "dark" : "light");

  const { data } = await apiJson("/api/games");
  state.games = data.games || [];
  updateProgress();
  renderGamesGrid();

  document.getElementById("theme-toggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
  document.getElementById("fetch-all-btn").addEventListener("click", fetchAllSix);
  document.getElementById("ws-close-btn").addEventListener("click", closeStage);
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
    if (e.key === "Escape" && state.activeGameId) {
      closeStage();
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
