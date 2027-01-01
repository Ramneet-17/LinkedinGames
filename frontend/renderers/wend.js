// @ts-check
import { cellAt, requiredAt, REGION_VARS, WEND_PATH_VARS, el } from "../src/shared";

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").WendResult} data
 */
export function renderWend(container, data) {
  const { rows, cols, grid, words } = data;
  const maxDim = Math.max(rows, cols);
  const cellSize = window.innerWidth <= 600 ? 38 : Math.min(62, Math.floor(480 / maxDim));
  /** @type {Map<string, number>} */
  const owner = new Map();
  words.forEach((w, idx) => {
    for (const [r, c] of w.path) owner.set(`${r},${c}`, idx);
  });
  /** @type {number | null} */
  let focusIdx = null;

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  /** @type {{ idx: number, letter: HTMLElement | null }[]} */
  const cellNodes = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const ch = cellAt(grid, r, c);
      const idx = owner.get(`${r},${c}`) ?? -1;
      const isWall = !ch || ch === "#" || ch === "." || ch === "_";
      const bg = isWall || idx < 0 ? "" : requiredAt(REGION_VARS, idx % REGION_VARS.length);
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
      cellNodes.push({ idx, letter });
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(cols * cellSize));
  svg.setAttribute("height", String(rows * cellSize));
  svg.setAttribute("viewBox", `0 0 ${cols * cellSize} ${rows * cellSize}`);

  /** @type {SVGGElement[]} */
  const pathGroups = [];
  words.forEach((w, idx) => {
    const color = requiredAt(WEND_PATH_VARS, idx % WEND_PATH_VARS.length);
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

    const [sr, sc] = requiredAt(w.path, 0);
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
      style: `background:${requiredAt(REGION_VARS, idx % REGION_VARS.length)};border-color:${
        requiredAt(WEND_PATH_VARS, idx % WEND_PATH_VARS.length)
      }`,
      text: `${w.word} (${w.length})`,
      onClick: () => setFocus(focusIdx === idx ? null : idx),
      onMouseenter: () => setFocus(idx),
      onMouseleave: () => setFocus(null),
    })
  );

  /** @param {number | null} idx */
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
