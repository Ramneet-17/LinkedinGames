import { REGION_VARS, WEND_PATH_VARS, el } from "../shared.js";

export function renderWend(container, data) {
  const { rows, cols, grid, words } = data;
  const maxDim = Math.max(rows, cols);
  const cellSize = window.innerWidth <= 600 ? 38 : Math.min(62, Math.floor(480 / maxDim));
  const owner = Array.from({ length: rows }, () => Array(cols).fill(-1));
  words.forEach((w, idx) => {
    for (const [r, c] of w.path) owner[r][c] = idx;
  });
  let focusIdx = null;

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  const cellNodes = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const ch = grid[r][c];
      const idx = owner[r][c];
      const isWall = !ch || ch === "#" || ch === "." || ch === "_";
      const bg = isWall ? "" : REGION_VARS[idx % REGION_VARS.length];
      const cell = el("div", {
        className: `board-cell wend-cell${isWall ? " wend-wall" : ""}`,
        style: `width:${cellSize}px;height:${cellSize}px;${bg ? `background:${bg};` : ""}`,
      });
      let letter = null;
      if (!isWall) {
        letter = el("span", { className: "wend-letter", text: ch });
        cell.appendChild(letter);
        cell.addEventListener("mouseenter", () => setFocus(idx));
        cell.addEventListener("mouseleave", () => setFocus(null));
      }
      cellNodes.push({ idx, isWall, letter });
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(cols * cellSize));
  svg.setAttribute("height", String(rows * cellSize));
  svg.setAttribute("viewBox", `0 0 ${cols * cellSize} ${rows * cellSize}`);

  const pathGroups = [];
  words.forEach((w, idx) => {
    const color = WEND_PATH_VARS[idx % WEND_PATH_VARS.length];
    const g = document.createElementNS(svgNS, "g");
    const pts = w.path
      .map(([r, c]) => `${c * cellSize + cellSize / 2},${r * cellSize + cellSize / 2}`)
      .join(" ");
    const poly = document.createElementNS(svgNS, "polyline");
    const len = Math.max(80, (w.path.length - 1) * cellSize);
    poly.setAttribute("points", pts);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", color);
    poly.setAttribute("stroke-opacity", "0.42");
    poly.setAttribute("stroke-width", String(Math.max(12, cellSize * 0.36)));
    poly.setAttribute("stroke-linecap", "round");
    poly.setAttribute("stroke-linejoin", "round");
    poly.setAttribute("class", "path-draw");
    poly.style.strokeDasharray = String(len);
    poly.style.setProperty("--path-len", String(len));
    g.appendChild(poly);

    const [sr, sc] = w.path[0];
    const startDot = document.createElementNS(svgNS, "circle");
    startDot.setAttribute("cx", String(sc * cellSize + cellSize / 2));
    startDot.setAttribute("cy", String(sr * cellSize + cellSize / 2));
    startDot.setAttribute("r", String(Math.max(12, cellSize * 0.3)));
    startDot.setAttribute("fill", "none");
    startDot.setAttribute("stroke", color);
    startDot.setAttribute("stroke-width", "2.6");
    g.appendChild(startDot);

    svg.appendChild(g);
    pathGroups.push(g);
  });

  const pills = words.map((w, idx) =>
    el("button", {
      className: "wend-word-pill",
      type: "button",
      style: `background:${REGION_VARS[idx % REGION_VARS.length]};border-color:${
        WEND_PATH_VARS[idx % WEND_PATH_VARS.length]
      }`,
      text: `${w.word} (${w.length})`,
      onClick: () => setFocus(focusIdx === idx ? null : idx),
      onMouseenter: () => setFocus(idx),
      onMouseleave: () => setFocus(null),
    })
  );

  function setFocus(idx) {
    focusIdx = idx;
    cellNodes.forEach(({ idx: ownerIdx, letter }) => {
      if (letter) {
        letter.classList.toggle("wend-dim", focusIdx !== null && ownerIdx !== focusIdx);
      }
    });
    pathGroups.forEach((g, i) => {
      g.style.opacity = focusIdx === null || focusIdx === i ? "1" : "0.14";
    });
    pills.forEach((p, i) => {
      p.classList.toggle("active", focusIdx === i);
      p.classList.toggle("dimmed", focusIdx !== null && focusIdx !== i);
    });
  }

  wrap.appendChild(board);
  wrap.appendChild(svg);
  frame.appendChild(wrap);
  container.appendChild(frame);
  container.appendChild(el("div", { className: "chip-list" }, pills));
}
