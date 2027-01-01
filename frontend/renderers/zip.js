// @ts-check
import { el } from "../src/shared";

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").ZipResult} data
 * @param {import("../src/types/ui").RendererContext} ctx
 */
export function renderZip(container, data, ctx) {
  const { rows, cols, numbers, walls, path } = data;
  const maxBoard = ctx.isInspectorOpen() ? 50 : 62;
  const cellSize =
    window.innerWidth <= 600
      ? 38
      : Math.min(maxBoard, Math.floor(500 / Math.max(rows, cols)));
  /** @type {Record<string, number>} */
  const waypointMap = {};
  const maxWaypoint = Math.max(...Object.keys(numbers).map(Number));
  for (const [num, [r, c]] of Object.entries(numbers)) {
    waypointMap[`${r},${c}`] = Number(num);
  }
  /** @type {Record<string, number>} */
  const stepMap = {};
  path.forEach(([r, c], i) => {
    stepMap[`${r},${c}`] = i + 1;
  });

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const key = `${r},${c}`;
      const cell = el("div", {
        className: "board-cell",
        style: `width:${cellSize}px;height:${cellSize}px;`,
        title: `Step ${stepMap[key]} — Row ${r + 1}, Column ${c + 1}`,
      });
      if (key in waypointMap) {
        const wp = waypointMap[key];
        const cls =
          wp === 1 ? "zip-badge start" : wp === maxWaypoint ? "zip-badge end" : "zip-badge";
        cell.appendChild(el("span", { className: cls, text: String(wp) }));
      } else {
        cell.appendChild(el("span", { className: "zip-step", text: String(stepMap[key]) }));
      }
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const wPx = cols * cellSize;
  const hPx = rows * cellSize;
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(wPx));
  svg.setAttribute("height", String(hPx));
  svg.setAttribute("viewBox", `0 0 ${wPx} ${hPx}`);

  const defs = document.createElementNS(svgNS, "defs");
  const grad = document.createElementNS(svgNS, "linearGradient");
  grad.setAttribute("id", "zip-ribbon-grad");
  grad.setAttribute("x1", "0%");
  grad.setAttribute("y1", "0%");
  grad.setAttribute("x2", "100%");
  grad.setAttribute("y2", "100%");
  const s1 = document.createElementNS(svgNS, "stop");
  s1.setAttribute("offset", "0%");
  s1.setAttribute("stop-color", "#0066ff");
  const s2 = document.createElementNS(svgNS, "stop");
  s2.setAttribute("offset", "100%");
  s2.setAttribute("stop-color", "#0ea5e9");
  grad.append(s1, s2);
  defs.appendChild(grad);
  svg.appendChild(defs);

  const points = path
    .map(([r, c]) => `${c * cellSize + cellSize / 2},${r * cellSize + cellSize / 2}`)
    .join(" ");
  const totalLen = Math.max(100, (path.length - 1) * cellSize);

  const ribbon = document.createElementNS(svgNS, "polyline");
  ribbon.setAttribute("points", points);
  ribbon.setAttribute("fill", "none");
  ribbon.setAttribute("stroke", "url(#zip-ribbon-grad)");
  ribbon.setAttribute("stroke-opacity", "0.52");
  ribbon.setAttribute("stroke-width", String(Math.max(10, cellSize * 0.34)));
  ribbon.setAttribute("stroke-linecap", "round");
  ribbon.setAttribute("stroke-linejoin", "round");
  ribbon.setAttribute("class", "zip-path-draw");
  ribbon.style.strokeDasharray = String(totalLen);
  ribbon.style.setProperty("--path-len", String(totalLen));
  svg.appendChild(ribbon);

  // Render crisp rounded walls on blocked edges
  for (const [[r1, c1], [r2, c2]] of walls) {
    const line = document.createElementNS(svgNS, "line");
    if (r1 === r2) {
      const x = Math.max(c1, c2) * cellSize;
      line.setAttribute("x1", String(x));
      line.setAttribute("x2", String(x));
      line.setAttribute("y1", String(r1 * cellSize + 3));
      line.setAttribute("y2", String((r1 + 1) * cellSize - 3));
    } else {
      const y = Math.max(r1, r2) * cellSize;
      line.setAttribute("x1", String(c1 * cellSize + 3));
      line.setAttribute("x2", String((c1 + 1) * cellSize - 3));
      line.setAttribute("y1", String(y));
      line.setAttribute("y2", String(y));
    }
    line.setAttribute("stroke", "var(--board-zip-wall)");
    line.setAttribute("stroke-width", "6");
    line.setAttribute("stroke-linecap", "round");
    svg.appendChild(line);
  }

  wrap.appendChild(board);
  wrap.appendChild(svg);
  frame.appendChild(wrap);

  const replayBtn = el("button", {
    className: "btn btn-sm btn-quiet",
    type: "button",
    text: "Replay path",
    onClick: () => {
      ribbon.classList.remove("zip-path-draw");
      void ribbon.getBoundingClientRect();
      ribbon.classList.add("zip-path-draw");
    },
  });

  container.appendChild(frame);
  container.appendChild(el("div", { className: "board-toolbar" }, [replayBtn]));
}
