/* Stateless frontend for LinkedIn Games Solver.
 * Intentionally uses NO localStorage, NO sessionStorage, NO cookies, and NO IndexedDB.
 */

const PASTEL_PALETTE = [
  "#c7d2fe",
  "#fde68a",
  "#bbf7d0",
  "#fbcfe8",
  "#bae6fd",
  "#fed7aa",
  "#ddd6fe",
  "#fecaca",
  "#a7f3d0",
  "#e9d5ff",
  "#fef08a",
  "#cbd5e1",
];

const PATH_PALETTE = [
  "#0a66c2",
  "#057642",
  "#b24020",
  "#7c5cbf",
  "#c37d16",
  "#0e7490",
  "#be123c",
];

const GAME_ICONS = {
  queens: `<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor"><path d="M3 18h18v2H3v-2zm0-3L5 6l4.5 4L12 4l2.5 6L19 6l2 9H3z"/></svg>`,
  zip: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2"/><path d="M8 6h6a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2h0"/><circle cx="18" cy="18" r="2"/><path d="M6 8v8a2 2 0 0 0 2 2h8"/></svg>`,
  "mini-sudoku": `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/><line x1="15" y1="4" x2="15" y2="20"/><line x1="3" y1="12" x2="21" y2="12"/></svg>`,
  patches: `<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor"><rect x="3" y="3" width="9" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5" opacity=".75"/><rect x="14" y="10" width="7" height="11" rx="1.5" opacity=".9"/><rect x="3" y="14" width="9" height="7" rx="1.5" opacity=".6"/></svg>`,
  wend: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7l3 10 3-7 3 7 3-10 4 4"/></svg>`,
  sumbreak: `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/><path d="M7 5.5v3M5.5 7h3M15.5 17h3"/></svg>`,
};

const state = {
  games: [],
  activeGameId: null,
  cardStatus: {},
  solutions: {}, // In-memory only (cleared on reload/close; never written to disk or storage)
  sbTimer: null,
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

function setCardStatus(gameId, kind, text) {
  state.cardStatus[gameId] = { kind, text };
  renderGamesGrid();
}

function renderGamesGrid() {
  const grid = document.getElementById("games-grid");
  grid.innerHTML = "";
  for (const game of state.games) {
    const isActive = state.activeGameId === game.id;
    const cached = state.solutions[game.id];
    const status = state.cardStatus[game.id];

    const statusNode = status
      ? el("div", {
          className: `card-status ${status.kind || ""}`,
          text: status.text,
        })
      : null;

    const card = el(
      "article",
      {
        className: `game-card clickable${isActive ? " active" : ""}${
          cached ? " solved" : ""
        }`,
        role: "button",
        tabindex: "0",
        "aria-label": cached
          ? `Open saved in-memory solution for ${game.name}`
          : `Open ${game.name}`,
        onClick: () => openWorkspace(game.id, { showCached: true }),
        onKeydown: (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openWorkspace(game.id, { showCached: true });
          }
        },
      },
      [
        el("div", { className: "card-head" }, [
          el("div", {
            className: "game-icon",
            style: `background:${game.accent}`,
            html: GAME_ICONS[game.id] || "",
          }),
          el("div", { className: "card-title-wrap" }, [
            el("h3", { text: game.name }),
            el("p", { text: game.tagline }),
          ]),
          cached
            ? el("span", {
                className: "pill pill-ok card-solved-pill",
                text: "View ✓",
              })
            : null,
        ]),
        statusNode,
        el("div", { className: "card-actions" }, [
          el("button", {
            className: "btn btn-sm btn-primary",
            type: "button",
            text:
              cached && cached.source === "linkedin_live"
                ? "View Solution"
                : "Fetch & Solve",
            onClick: (e) => {
              e.stopPropagation();
              openAndFetch(game.id);
            },
          }),
          el("button", {
            className: "btn btn-sm btn-secondary",
            type: "button",
            text: "Solve Sample",
            onClick: (e) => {
              e.stopPropagation();
              openAndSolveSample(game.id);
            },
          }),
          el("button", {
            className: "btn btn-sm btn-ghost",
            type: "button",
            text: "Paste Board",
            onClick: (e) => {
              e.stopPropagation();
              openWorkspace(game.id, { focusInput: true, showCached: true });
            },
          }),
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
      sample: "Sample puzzle",
      custom: "Custom input (in memory)",
      screenshot: "Screenshot OCR (in memory)",
      linkedin_live: "Live from LinkedIn",
    };
    srcEl.textContent = labelMap[source] || source;
    srcEl.className = "pill";
  } else {
    srcEl.className = "pill hidden";
  }

  if (verified === true) {
    verEl.textContent = "Verified ✓";
    verEl.className = "pill pill-ok";
  } else if (verified === false) {
    verEl.textContent = "Verification failed";
    verEl.className = "pill pill-warn";
  } else {
    verEl.className = "pill hidden";
  }

  if (unique === true) {
    uniqEl.textContent = "Unique solution";
    uniqEl.className = "pill pill-ok";
  } else if (unique === false) {
    uniqEl.textContent = "Multiple solutions";
    uniqEl.className = "pill pill-warn";
  } else {
    uniqEl.className = "pill hidden";
  }
}

function openWorkspace(gameId, { focusInput = false, showCached = true } = {}) {
  stopSumbreakTimer();
  const game = getGame(gameId);
  if (!game) return;
  const changed = state.activeGameId !== gameId;
  state.activeGameId = gameId;

  document.getElementById("workspace").classList.remove("hidden");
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
      '<p class="empty-hint">Click Fetch Live, Load Sample, or paste today\'s puzzle to solve it.</p>';
  }

  renderGamesGrid();
  document.getElementById("workspace").scrollIntoView({ behavior: "smooth", block: "nearest" });
  if (focusInput) {
    document.getElementById("ws-input").focus();
  }
}

async function openAndFetch(gameId, { force = false } = {}) {
  const cached = state.solutions[gameId];
  if (!force && cached && cached.source === "linkedin_live") {
    openWorkspace(gameId, { showCached: true });
    return;
  }

  openWorkspace(gameId, { showCached: false });
  setCardStatus(gameId, "", "Fetching live board in incognito Chrome…");
  showNotice("ok", "Fetching live public board in incognito Chrome (no credentials, no cookies)…");

  const { data } = await apiJson(`/api/fetch-and-solve/${gameId}`, {
    method: "POST",
    body: JSON.stringify({}),
  });

  if (data.ok && data.result) {
    const source = data.source || "linkedin_live";
    const puzzleText = data.puzzle_text || "";
    state.solutions[gameId] = { source, result: data.result, inputText: puzzleText };
    if (puzzleText) {
      document.getElementById("ws-input").value = puzzleText;
    }
    setCardStatus(
      gameId,
      "ok",
      `Live solved in ${data.result.elapsed_ms} ms · Click card to view`
    );
    showNotice(null, "");
    if (state.activeGameId === gameId) {
      renderSolution(source, data.result);
    }
    return;
  }

  const msg = data.message || "LinkedIn did not provide a parseable public board.";
  setCardStatus(gameId, "warn", "Use Screenshot (⌘V), Paste, or Sample.");
  showNotice("warn", msg);
  setBadges({});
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
    showNotice("error", "Please drop or paste an image file (PNG, JPG, WEBP).");
    return;
  }

  const dropzone = document.getElementById("shot-dropzone");
  dropzone.classList.add("busy");
  showNotice("ok", "Running local macOS Vision OCR in memory (screenshot is not saved)…");
  try {
    const dataUrl = await readFileAsDataUrl(file);
    const { status, data } = await apiJson(`/api/ocr/${gameId}`, {
      method: "POST",
      body: JSON.stringify({ image: dataUrl }),
    });
    if (status >= 400 || !data.ok) {
      showNotice("error", data.error || "Screenshot OCR failed.");
      return;
    }
    document.getElementById("ws-input").value = data.extracted_text || "";
    if (data.auto_solved && data.result) {
      state.solutions[gameId] = {
        source: "screenshot",
        result: data.result,
        inputText: data.extracted_text || "",
      };
      setCardStatus(
        gameId,
        "ok",
        `Screenshot solved in ${data.result.elapsed_ms} ms · Click card to view`
      );
      showNotice("ok", data.hint || "Screenshot parsed and solved in memory.");
      renderSolution("screenshot", data.result);
    } else {
      const detail = data.solve_error ? ` (${data.solve_error})` : "";
      showNotice(
        "warn",
        `${data.hint || "Review extracted text and click Solve in Memory."}${detail}`
      );
      setCardStatus(gameId, "", "OCR text ready — review & click Solve.");
    }
  } catch (err) {
    showNotice("error", err.message || "Could not process screenshot.");
  } finally {
    dropzone.classList.remove("busy");
  }
}

async function openAndSolveSample(gameId) {
  openWorkspace(gameId, { showCached: false });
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
    showNotice("error", data.error || "Could not solve sample.");
    return;
  }
  state.solutions[gameId] = {
    source: data.source,
    result: data.result,
    inputText: sampleText,
  };
  showNotice(null, "");
  setCardStatus(
    gameId,
    "ok",
    `Sample solved in ${data.result.elapsed_ms} ms · Click card to view`
  );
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
    setCardStatus(
      gameId,
      "ok",
      `Solved in ${data.result.elapsed_ms} ms · Click card to view`
    );
    renderSolution(data.source, data.result);
  } finally {
    btn.disabled = false;
  }
}

function renderSolution(source, result) {
  stopSumbreakTimer();
  document.getElementById("ws-summary").textContent = result.summary || "";
  document.getElementById("ws-timing").textContent = `Solved in ${result.elapsed_ms} ms`;
  setBadges({
    source,
    verified: result.verified,
    unique: result.unique,
  });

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
      const cell = el("div", {
        className: "board-cell",
        style: `background:${regionColors[label]};${
          r > 0 && data.grid[r - 1][c] !== label ? "border-top:2px solid #262b31;" : ""
        }${c > 0 && data.grid[r][c - 1] !== label ? "border-left:2px solid #262b31;" : ""}`,
        title: `Row ${r + 1}, Col ${c + 1} (${label})`,
      });
      if (queenSet.has(`${r},${c}`)) {
        cell.appendChild(el("span", { className: "queen-crown", text: "♛" }));
      }
      board.appendChild(cell);
    }
  }

  const coords = el(
    "div",
    { className: "coord-chip-list" },
    data.queens.map(([r, c]) =>
      el("span", { className: "coord-chip", text: `(${r + 1}, ${c + 1})` })
    )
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
    if (r1 === r2) {
      wallRight.add(`${r1},${Math.min(c1, c2)}`);
    } else {
      wallBottom.add(`${Math.min(r1, r2)},${c1}`);
    }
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
      if (wallRight.has(key)) styles.push("border-right:4px solid #111827");
      if (wallBottom.has(key)) styles.push("border-bottom:4px solid #111827");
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
  poly.setAttribute("points", points);
  poly.setAttribute("fill", "none");
  poly.setAttribute("stroke", "rgba(10, 102, 194, 0.55)");
  poly.setAttribute("stroke-width", String(Math.max(8, cellSize * 0.28)));
  poly.setAttribute("stroke-linecap", "round");
  poly.setAttribute("stroke-linejoin", "round");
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
        isClue ? "clue" : "solved",
        c === 2 ? "box-right" : "",
        r === 1 || r === 3 ? "box-bottom" : "",
      ]
        .filter(Boolean)
        .join(" ");
      board.appendChild(
        el("div", { className: classes, text: String(data.solution[r][c]) })
      );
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
      if (r > 0 && owner[r - 1][c] !== id) styles.push("border-top:2.5px solid #262b31");
      if (c > 0 && owner[r][c - 1] !== id) styles.push("border-left:2.5px solid #262b31");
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
    { className: "patch-legend" },
    rects.map((rect, idx) =>
      el("span", {
        className: "coord-chip",
        style: `background:${PASTEL_PALETTE[idx % PASTEL_PALETTE.length]};border-color:rgba(0,0,0,.2)`,
        text: `${rect.area == null ? "?" : rect.area}${shapeCode[rect.shape] || ""} · ${
          rect.height
        }×${rect.width} @ (${rect.r0 + 1},${rect.c0 + 1})`,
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
    poly.setAttribute("points", pts);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", color);
    poly.setAttribute("stroke-opacity", "0.35");
    poly.setAttribute("stroke-width", String(Math.max(10, cellSize * 0.34)));
    poly.setAttribute("stroke-linecap", "round");
    poly.setAttribute("stroke-linejoin", "round");
    svg.appendChild(poly);
  });

  wrap.appendChild(board);
  wrap.appendChild(svg);

  const list = el(
    "div",
    { className: "wend-word-list" },
    words.map((w, idx) =>
      el("span", {
        className: "wend-word-pill",
        style: `background:${PASTEL_PALETTE[idx % PASTEL_PALETTE.length]};border-color:${
          PATH_PALETTE[idx % PATH_PALETTE.length]
        }`,
        text: `${idx + 1}. ${w.word} (${w.length})`,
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
    className: "sb-final-banner",
    text: `Best final value: ${data.final_value} at (${data.final_pos[0] + 1}, ${
      data.final_pos[1] + 1
    })`,
  });
  const boardWrap = el("div");
  const moveLabel = el("div", { className: "sb-move-label" });
  const prevBtn = el("button", { className: "btn btn-sm btn-ghost", type: "button", text: "← Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-secondary", type: "button", text: "Play" });
  const nextBtn = el("button", { className: "btn btn-sm btn-ghost", type: "button", text: "Next →" });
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

    if (nextMove) {
      moveLabel.textContent = `Next: drag ${nextMove.src_label} (${nextMove.from[0] + 1},${
        nextMove.from[1] + 1
      }) → ${nextMove.tgt_label} (${nextMove.to[0] + 1},${nextMove.to[1] + 1}) = ${
        nextMove.result
      }`;
    } else {
      moveLabel.textContent = `Done! Single tile remaining: ${data.final_value}`;
    }
    stepCounter.textContent = `Step ${current} / ${maxStep}`;
    prevBtn.disabled = current === 0;
    nextBtn.disabled = current === maxStep;
  }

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
    }, 850);
  });

  container.appendChild(finalBanner);
  container.appendChild(boardWrap);
  container.appendChild(moveLabel);
  container.appendChild(
    el("div", { className: "sb-controls" }, [prevBtn, playBtn, nextBtn, stepCounter])
  );
  draw();
}

async function checkAllSixLive() {
  const btn = document.getElementById("fetch-all-btn");
  btn.disabled = true;
  try {
    state.games.forEach((g) => {
      const cached = state.solutions[g.id];
      if (!cached || cached.source !== "linkedin_live") {
        setCardStatus(g.id, "", "Checking LinkedIn…");
      }
    });
    await Promise.all(
      state.games.map(async (g) => {
        const cached = state.solutions[g.id];
        if (cached && cached.source === "linkedin_live") {
          setCardStatus(
            g.id,
            "ok",
            `Live solved (in memory, ${cached.result.elapsed_ms} ms) · Click card to view`
          );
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
          setCardStatus(
            g.id,
            "ok",
            `Live solved in ${data.result.elapsed_ms} ms · Click card to view`
          );
          if (state.activeGameId === g.id) {
            if (puzzleText) document.getElementById("ws-input").value = puzzleText;
            showNotice(null, "");
            renderSolution(source, data.result);
          }
        } else {
          setCardStatus(g.id, "warn", "Live fetch requires manual paste or sample.");
        }
      })
    );
  } finally {
    btn.disabled = false;
  }
}

async function init() {
  const { data } = await apiJson("/api/games");
  state.games = data.games || [];
  renderGamesGrid();

  document.getElementById("fetch-all-btn").addEventListener("click", checkAllSixLive);
  document.getElementById("ws-close-btn").addEventListener("click", () => {
    stopSumbreakTimer();
    state.activeGameId = null;
    document.getElementById("workspace").classList.add("hidden");
    renderGamesGrid();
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
