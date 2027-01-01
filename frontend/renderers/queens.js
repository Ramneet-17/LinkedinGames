// @ts-check
import {
  cellAt,
  requiredAt,
  CROWN_SVG,
  REGION_VARS,
  createStepController,
  el,
} from "../src/shared";

const KIND_LABELS = {
  region_single: "Region single",
  row_single: "Row single",
  col_single: "Column single",
  deduction: "Deduction",
};

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").QueensResult} data
 * @param {import("../src/types/ui").RendererContext} ctx
 */
export function renderQueens(container, data, ctx) {
  const n = data.size;
  /** @type {import("../src/types/games").QueensResult["steps"]} */
  const steps = Array.isArray(data.steps) && data.steps.length
    ? data.steps
    : data.queens.map(([r, c], i) => ({
        step: i + 1,
        row: r,
        col: c,
        region: cellAt(data.grid, r, c),
        kind: "deduction",
        scope: "region",
        scope_label: cellAt(data.grid, r, c),
        reason: `Place queen at Row ${r + 1}, Col ${c + 1}.`,
        eliminated: [],
      }));
  const maxStep = steps.length;

  /** @type {Record<string, string>} */
  const regionColors = Object.create(null);
  let idx = 0;
  for (const row of data.grid) {
    for (const label of row) {
      if (!(label in regionColors)) {
        regionColors[label] = requiredAt(REGION_VARS, idx % REGION_VARS.length);
        idx++;
      }
    }
  }

  /** @type {import("../src/types/games").Position | null} */
  let selectedQueen = null;
  let showX = false;

  const frame = el("div", { className: "board-frame" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${n}, auto);`,
  });
  /** @type {{ r: number, c: number, node: HTMLElement, label: string }[]} */
  const cells = [];

  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const label = cellAt(data.grid, r, c);
      const borders = [];
      if (r > 0 && cellAt(data.grid, r - 1, c) !== label) {
        borders.push("border-top:2.5px solid var(--board-region-line)");
      }
      if (c > 0 && cellAt(data.grid, r, c - 1) !== label) {
        borders.push("border-left:2.5px solid var(--board-region-line)");
      }
      const cell = el("div", {
        className: "board-cell queen-cell",
        style: `background:${regionColors[label]};${borders.join(";")}`,
        title: `Row ${r + 1}, Column ${c + 1}`,
      });
      cell.addEventListener("mouseenter", () => {
        if (cell.classList.contains("is-queen")) {
          selectedQueen = [r, c];
          syncView(player.getStep());
        }
      });
      cell.addEventListener("mouseleave", () => {
        if (selectedQueen && selectedQueen[0] === r && selectedQueen[1] === c) {
          selectedQueen = null;
          syncView(player.getStep());
        }
      });
      cells.push({ r, c, label, node: cell });
      board.appendChild(cell);
    }
  }

  const toggleBtn = el("button", {
    className: "btn btn-sm btn-quiet",
    type: "button",
    text: "Show × marks",
    onClick: () => {
      showX = !showX;
      toggleBtn.textContent = showX ? "Hide × marks" : "Show × marks";
      syncView(player.getStep());
    },
  });

  const player = createStepController({
    maxStep,
    intervalMs: 950,
    ariaLabel: "Queens placement step scrubber",
    nextLabel: "Next queen",
    playLabel: "Play steps",
    replayLabel: "Replay steps",
    fullLabel: "Full board",
    extraControls: [toggleBtn],
    registerTimer: ctx.registerTimer,
    getTimer: ctx.getTimer,
    stopTimer: ctx.stopTimer,
    onBeforeStep: () => {
      selectedQueen = null;
    },
    onStepChange: syncView,
  });

  const coordChips = steps.map((s, i) =>
    el("button", {
      className: "chip interactive",
      type: "button",
      text: `${i + 1}. R${s.row + 1} C${s.col + 1}`,
      onClick: () => player.goTo(i + 1),
      onMouseenter: () => {
        if (i < player.getStep()) {
          selectedQueen = [s.row, s.col];
          syncView(player.getStep());
        }
      },
      onMouseleave: () => {
        selectedQueen = null;
        syncView(player.getStep());
      },
    })
  );

  /** @param {number} currentStep */
  function syncView(currentStep) {
    const placed = new Set();
    const elimSet = new Set();
    for (const s of steps.slice(0, currentStep)) {
      placed.add(`${s.row},${s.col}`);
      for (const [er, ec] of s.eliminated || []) elimSet.add(`${er},${ec}`);
    }
    const lastStep = currentStep > 0 ? steps[currentStep - 1] : null;
    const isStepping = currentStep < maxStep;

    for (const item of cells) {
      const key = `${item.r},${item.c}`;
      const isQueen = placed.has(key);
      const isLast = lastStep && lastStep.row === item.r && lastStep.col === item.c;
      item.node.replaceChildren();
      item.node.classList.remove("is-queen", "attacked", "selected", "hint-target");

      if (isQueen) {
        item.node.classList.add("is-queen");
        if (isLast && isStepping) item.node.classList.add("hint-target");
        item.node.appendChild(el("span", { className: "queen-halo", "aria-hidden": "true" }));
        item.node.insertAdjacentHTML("beforeend", CROWN_SVG);
      } else if (showX || (isStepping && elimSet.has(key))) {
        item.node.appendChild(el("span", { className: "queen-x", text: "×" }));
      }

      if (selectedQueen) {
        const [qr, qc] = selectedQueen;
        if (item.r === qr && item.c === qc) {
          item.node.classList.add("selected");
        } else if (
          item.r === qr ||
          item.c === qc ||
          item.label === cellAt(data.grid, qr, qc) ||
          (Math.abs(item.r - qr) <= 1 && Math.abs(item.c - qc) <= 1)
        ) {
          item.node.classList.add("attacked");
        }
      }
    }

    coordChips.forEach((chip, i) => {
      chip.classList.toggle("active", i + 1 === currentStep);
      chip.style.opacity = i + 1 <= currentStep ? "1" : "0.45";
    });

    if (currentStep === 0) {
      player.setHint(
        null,
        "Empty board. Click Next queen or Play steps to follow the logical placement order."
      );
    } else if (lastStep) {
      player.setHint(KIND_LABELS[lastStep.kind] || "Step", lastStep.reason);
    }
  }

  frame.appendChild(board);
  container.appendChild(frame);
  player.mount(container);
  container.appendChild(el("div", { className: "chip-list" }, coordChips));
  player.syncControls();
  syncView(player.getStep());
}
