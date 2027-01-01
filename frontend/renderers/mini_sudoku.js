// @ts-check
import { cellAt, requiredAt, createStepController, el } from "../src/shared";

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").MiniSudokuResult} data
 * @param {import("../src/types/ui").RendererContext} ctx
 */
export function renderMiniSudoku(container, data, ctx) {
  const steps = Array.isArray(data.steps) ? data.steps : [];
  const maxStep = steps.length;
  /** @type {number | null} */
  let activeDigit = null;
  /** @type {import("../src/types/games").Position | null} */
  let activeCell = null;

  const frame = el("div", { className: "board-frame" });
  const board = el("div", {
    className: "board-grid",
    style: "grid-template-columns: repeat(6, auto);",
  });
  /** @type {{ r: number, c: number, node: HTMLElement, isClue: boolean }[]} */
  const cells = [];

  for (let r = 0; r < 6; r++) {
    for (let c = 0; c < 6; c++) {
      const isClue = cellAt(data.puzzle, r, c) !== 0;
      const classes = [
        "board-cell",
        "sudoku-cell",
        isClue ? "clue" : "",
        c === 2 ? "box-right" : "",
        r === 1 || r === 3 ? "box-bottom" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const node = el("div", { className: classes });
      node.addEventListener("click", () => {
        const shownVal =
          player.getStep() === maxStep ? cellAt(data.solution, r, c) : Number(node.textContent || 0);
        if (!shownVal) return;
        if (
          activeDigit === shownVal &&
          activeCell &&
          activeCell[0] === r &&
          activeCell[1] === c
        ) {
          activeDigit = null;
          activeCell = null;
        } else {
          activeDigit = shownVal;
          activeCell = [r, c];
        }
        syncView(player.getStep());
      });
      cells.push({ r, c, isClue, node });
      board.appendChild(node);
    }
  }

  const player = createStepController({
    maxStep,
    intervalMs: 850,
    ariaLabel: "Sudoku hint step scrubber",
    nextLabel: "Next hint",
    playLabel: "Play steps",
    replayLabel: "Replay steps",
    fullLabel: "Full grid",
    controlsClass: "sb-controls",
    registerTimer: ctx.registerTimer,
    getTimer: ctx.getTimer,
    stopTimer: ctx.stopTimer,
    onBeforeStep: () => {
      activeDigit = null;
      activeCell = null;
    },
    onStepChange: syncView,
  });

  /** @type {{ d: number, btn: HTMLButtonElement }[]} */
  const digitButtons = [];
  const digitBar = el("div", {
    className: "digit-bar",
    role: "group",
    "aria-label": "Highlight digit",
  });
  for (let d = 1; d <= 6; d++) {
    const btn = el("button", {
      className: "digit-btn",
      type: "button",
      text: String(d),
      onClick: () => {
        activeCell = null;
        activeDigit = activeDigit === d ? null : d;
        syncView(player.getStep());
      },
    });
    digitButtons.push({ d, btn });
    digitBar.appendChild(btn);
  }

  /** @param {number} currentStep */
  function syncView(currentStep) {
    const boardState = data.puzzle.map((row) => row.slice());
    for (const s of steps.slice(0, currentStep)) {
      requiredAt(boardState, s.row)[s.col] = s.value;
    }
    const lastStep =
      currentStep > 0 && currentStep <= steps.length ? steps[currentStep - 1] : null;

    for (const item of cells) {
      const val = cellAt(boardState, item.r, item.c);
      item.node.textContent = val ? String(val) : "";
      item.node.classList.remove("match", "peer", "hint-unit", "hint-target");

      if (lastStep && currentStep < maxStep + 1 && !activeDigit && !activeCell) {
        if (lastStep.row === item.r && lastStep.col === item.c) {
          item.node.classList.add("hint-target");
        } else if (lastStep.scope === "row" && lastStep.scope_index === item.r) {
          item.node.classList.add("hint-unit");
        } else if (lastStep.scope === "col" && lastStep.scope_index === item.c) {
          item.node.classList.add("hint-unit");
        } else if (lastStep.scope === "box") {
          const bIdx = Math.floor(item.r / 2) * 2 + Math.floor(item.c / 3);
          if (bIdx === lastStep.scope_index) item.node.classList.add("hint-unit");
        }
      }

      if (activeCell) {
        const [ar, ac] = activeCell;
        const sameBox =
          Math.floor(item.r / 2) === Math.floor(ar / 2) &&
          Math.floor(item.c / 3) === Math.floor(ac / 3);
        if (item.r === ar || item.c === ac || sameBox) item.node.classList.add("peer");
      }
      if (activeDigit !== null && val === activeDigit) {
        item.node.classList.add("match");
      }
    }

    for (const item of digitButtons) {
      item.btn.classList.toggle("active", activeDigit === item.d);
    }

    if (maxStep === 0) {
      player.setHint(null, "Puzzle solved.");
    } else if (currentStep === 0) {
      player.setHint(
        null,
        "Starting clues. Click Next hint or Play steps to watch the logical deduction flow."
      );
    } else if (lastStep) {
      const kindLabel =
        lastStep.kind === "hidden_single"
          ? "Hidden single"
          : lastStep.kind === "naked_single"
          ? "Naked single"
          : "Deduction";
      player.setHint(kindLabel, lastStep.reason);
    }
  }

  frame.appendChild(board);
  container.appendChild(frame);
  player.mount(container);
  container.appendChild(digitBar);
  player.syncControls();
  syncView(player.getStep());
}
