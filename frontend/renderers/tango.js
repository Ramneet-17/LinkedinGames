// @ts-check
import {
  cellAt,
  requiredAt,
  TANGO_MOON_SVG,
  TANGO_SUN_SVG,
  createStepController,
  el,
} from "../src/shared";

const KIND_LABELS = {
  edge: "Edge rule",
  no_three: "No 3 in a row",
  quota: "Row / Col balance",
  deduction: "Deduction",
};

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").TangoResult} data
 * @param {import("../src/types/ui").RendererContext} ctx
 */
export function renderTango(container, data, ctx) {
  const n = data.size;
  const cellSize = window.innerWidth <= 600 ? 44 : Math.min(62, Math.floor(460 / n));
  const steps = Array.isArray(data.steps) ? data.steps : [];
  const maxStep = steps.length;

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${n}, ${cellSize}px);`,
  });
  /** @type {{ r: number, c: number, node: HTMLElement }[]} */
  const cells = [];

  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const isClue = cellAt(data.puzzle, r, c) !== ".";
      const node = el("div", {
        className: `board-cell tango-cell${isClue ? " clue" : ""}`,
        style: `width:${cellSize}px;height:${cellSize}px;`,
      });
      cells.push({ r, c, node });
      board.appendChild(node);
    }
  }

  // Render '=' and '×' edge constraint badges cleanly on cell boundaries
  const svgNS = "http://www.w3.org/2000/svg";
  const wPx = n * cellSize;
  const hPx = n * cellSize;
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.style.zIndex = "5";
  svg.setAttribute("width", String(wPx));
  svg.setAttribute("height", String(hPx));
  svg.setAttribute("viewBox", `0 0 ${wPx} ${hPx}`);

  for (const edge of data.edges || []) {
    const [r1, c1] = edge.a;
    const [r2, c2] = edge.b;
    const mx = ((c1 + c2 + 1) * cellSize) / 2;
    const my = ((r1 + r2 + 1) * cellSize) / 2;
    const rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("x", String(mx - 10));
    rect.setAttribute("y", String(my - 10));
    rect.setAttribute("width", "20");
    rect.setAttribute("height", "20");
    rect.setAttribute("rx", "5");
    rect.setAttribute("class", "tango-edge-badge");
    svg.appendChild(rect);

    const txt = document.createElementNS(svgNS, "text");
    txt.setAttribute("x", String(mx));
    txt.setAttribute("y", String(my + 0.5));
    txt.setAttribute("class", "tango-edge-text");
    txt.textContent = edge.kind === "=" ? "=" : "×";
    svg.appendChild(txt);
  }

  const player = createStepController({
    maxStep,
    intervalMs: 820,
    ariaLabel: "Tango hint step scrubber",
    nextLabel: "Next hint",
    playLabel: "Play steps",
    replayLabel: "Replay steps",
    fullLabel: "Full grid",
    registerTimer: ctx.registerTimer,
    getTimer: ctx.getTimer,
    stopTimer: ctx.stopTimer,
    onStepChange: syncView,
  });

  /** @param {number} currentStep */
  function syncView(currentStep) {
    const boardState = data.puzzle.map((row) => row.slice());
    for (const s of steps.slice(0, currentStep)) {
      requiredAt(boardState, s.row)[s.col] = s.value;
    }
    const lastStep = currentStep > 0 && currentStep <= steps.length ? steps[currentStep - 1] : null;
    const isStepping = currentStep < maxStep;

    for (const item of cells) {
      const val = cellAt(boardState, item.r, item.c);
      item.node.innerHTML =
        val === "S" ? TANGO_SUN_SVG : val === "M" ? TANGO_MOON_SVG : "";
      item.node.classList.remove("hint-target", "hint-unit");
      if (lastStep && isStepping) {
        if (lastStep.row === item.r && lastStep.col === item.c) {
          item.node.classList.add("hint-target");
        } else if (lastStep.scope === "row" && lastStep.scope_index === item.r) {
          item.node.classList.add("hint-unit");
        } else if (lastStep.scope === "col" && lastStep.scope_index === item.c) {
          item.node.classList.add("hint-unit");
        }
      }
    }

    if (currentStep === 0) {
      player.setHint(
        null,
        "Starting clues. Click Next hint or Play steps to follow the logical order."
      );
    } else if (lastStep) {
      player.setHint(KIND_LABELS[lastStep.kind] || "Step", lastStep.reason);
    }
  }

  wrap.appendChild(board);
  wrap.appendChild(svg);
  frame.appendChild(wrap);
  container.appendChild(frame);
  player.mount(container);
  player.syncControls();
  syncView(player.getStep());
}
