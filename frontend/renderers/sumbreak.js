// @ts-check
import { cellAt, requiredAt, createStepController, el } from "../src/shared";

/** @param {Exclude<import("../src/types/games").SumbreakCell, {kind: "empty"}>} cellData */
function bubbleStyleFor(cellData) {
  if (cellData.kind === "op") return "background:var(--sb-op-bg);color:var(--sb-op-ink);";
  const v = Math.abs(cellData.value || 0);
  if (v <= 1) return "background:var(--sb-1-bg);color:var(--sb-1-ink);";
  if (v === 2) return "background:var(--sb-2-bg);color:var(--sb-2-ink);";
  if (v === 4) return "background:var(--sb-4-bg);color:var(--sb-4-ink);";
  if (v === 8) return "background:var(--sb-8-bg);color:var(--sb-8-ink);";
  if (v === 16) return "background:var(--sb-16-bg);color:var(--sb-16-ink);";
  if (v === 32) return "background:var(--sb-32-bg);color:var(--sb-32-ink);";
  return "background:var(--sb-hi-bg);color:var(--sb-hi-ink);";
}

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").SumbreakResult} data
 * @param {import("../src/types/ui").RendererContext} ctx
 */
export function renderSumbreak(container, data, ctx) {
  /** @type {number | null} */
  let mergeTimer = null;
  /** @type {import("../src/types/games").Position | null} */
  let popCoord = null;
  const maxStep = data.steps.length - 1;
  const slotSize = window.innerWidth <= 600 ? 46 : 64;
  const gap = 12;

  const finalBanner = el("div", {
    className: "sb-final-pill",
    text: `Best result: ${data.final_value} at row ${data.final_pos[0] + 1}, col ${
      data.final_pos[1] + 1
    }`,
  });
  const boardHost = el("div");
  const moveLabel = el("div", { className: "sb-move-readout" });
  const history = el("div", { className: "sb-history" });
  /** @type {Record<string, HTMLElement>} */
  let activeBubbleMap = {};

  const player = createStepController({
    maxStep,
    initialStep: 0,
    intervalMs: 880,
    ariaLabel: "Step scrubber",
    nextLabel: "Next",
    playLabel: "Play",
    replayLabel: "Play",
    controlsClass: "sb-controls",
    includeHintCard: false,
    registerTimer: ctx.registerTimer,
    getTimer: ctx.getTimer,
    stopTimer: ctx.stopTimer,
    onBeforeStep: () => {
      if (mergeTimer !== null) window.clearTimeout(mergeTimer);
      mergeTimer = null;
      popCoord = null;
    },
    onAdvancePlay: advanceWithMergeAnimation,
    onStepChange: draw,
  });

  /** @param {number} index */
  function moveAt(index) {
    const move = requiredAt(data.steps, index).move;
    if (!move) throw new Error(`Missing Sumbreak move at step ${index}`);
    return move;
  }

  /** @type {HTMLElement[]} */
  const stepChips = [];
  for (let i = 1; i <= maxStep; i++) {
    const mv = moveAt(i);
    const chip = el("button", {
      className: "sb-step-chip",
      type: "button",
      text: `${i}: ${mv.src_label}→${mv.result}`,
      onClick: () => player.goTo(i),
    });
    stepChips.push(chip);
    history.appendChild(chip);
  }

  function advanceWithMergeAnimation() {
    const current = player.getStep();
    if (mergeTimer !== null || current >= maxStep) return;
    const mv = moveAt(current + 1);
    const srcBubble = activeBubbleMap[`${mv.from[0]},${mv.from[1]}`];
    if (!srcBubble) {
      player.setStepInternal(current + 1);
      draw(current + 1);
      return;
    }
    const dx = (mv.to[1] - mv.from[1]) * (slotSize + gap);
    const dy = (mv.to[0] - mv.from[0]) * (slotSize + gap);
    srcBubble.classList.add("merging");
    srcBubble.style.transform = `translate(${dx}px, ${dy}px) scale(0.72)`;
    mergeTimer = window.setTimeout(() => {
      const next = current + 1;
      popCoord = [mv.to[0], mv.to[1]];
      mergeTimer = null;
      player.setStepInternal(next);
      draw(next);
      popCoord = null;
    }, 260);
  }

  /** @param {number} current */
  function draw(current) {
    const snap = requiredAt(data.steps, current);
    const nextMove = current < maxStep ? moveAt(current + 1) : null;
    activeBubbleMap = {};

    const boardWrap = el("div", { className: "sb-board-wrap" });
    const inner = el("div", { className: "svg-board-wrap" });
    const grid = el("div", {
      className: "sb-grid",
      style: `grid-template-columns: repeat(${data.cols}, ${slotSize}px);gap:${gap}px;`,
    });

    for (let r = 0; r < data.rows; r++) {
      for (let c = 0; c < data.cols; c++) {
        const cellData = cellAt(snap.board, r, c);
        const slot = el("div", {
          className: "sb-slot",
          style: `width:${slotSize}px;height:${slotSize}px;`,
        });
        if (cellData.kind !== "empty") {
          const isSrc = nextMove && nextMove.from[0] === r && nextMove.from[1] === c;
          const isTgt = nextMove && nextMove.to[0] === r && nextMove.to[1] === c;
          const isPop = popCoord && popCoord[0] === r && popCoord[1] === c;
          const bubble = el("div", {
            className: `sb-bubble${isSrc ? " src" : ""}${isTgt ? " tgt" : ""}${
              isPop ? " pop" : ""
            }`,
            style: bubbleStyleFor(cellData),
            text: cellData.label,
          });
          activeBubbleMap[`${r},${c}`] = bubble;
          slot.appendChild(bubble);
        }
        grid.appendChild(slot);
      }
    }

    inner.appendChild(grid);

    if (nextMove) {
      const svgNS = "http://www.w3.org/2000/svg";
      const wPx = data.cols * slotSize + (data.cols - 1) * gap;
      const hPx = data.rows * slotSize + (data.rows - 1) * gap;
      const svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("class", "svg-overlay sb-arrow-overlay");
      svg.setAttribute("width", String(wPx));
      svg.setAttribute("height", String(hPx));
      svg.setAttribute("viewBox", `0 0 ${wPx} ${hPx}`);

      const x1 = nextMove.from[1] * (slotSize + gap) + slotSize / 2;
      const y1 = nextMove.from[0] * (slotSize + gap) + slotSize / 2;
      const x2 = nextMove.to[1] * (slotSize + gap) + slotSize / 2;
      const y2 = nextMove.to[0] * (slotSize + gap) + slotSize / 2;
      const mx = (x1 + x2) / 2;
      const my = (y1 + y2) / 2;
      const angle = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI;

      const g = document.createElementNS(svgNS, "g");
      g.setAttribute("class", "sb-chevron-badge");
      g.setAttribute("transform", `translate(${mx}, ${my}) rotate(${angle})`);

      const pill = document.createElementNS(svgNS, "circle");
      pill.setAttribute("cx", "0");
      pill.setAttribute("cy", "0");
      pill.setAttribute("r", "12");
      pill.setAttribute("class", "sb-chevron-bg");
      g.appendChild(pill);

      const chevron = document.createElementNS(svgNS, "path");
      chevron.setAttribute("d", "M-3.5,-4.5 L2,0 L-3.5,4.5");
      chevron.setAttribute("fill", "none");
      chevron.setAttribute("stroke-width", "2.4");
      chevron.setAttribute("stroke-linecap", "round");
      chevron.setAttribute("stroke-linejoin", "round");
      chevron.setAttribute("class", "sb-chevron-stroke");
      g.appendChild(chevron);

      svg.appendChild(g);
      inner.appendChild(svg);
      moveLabel.textContent = `Drag ${nextMove.src_label} (${nextMove.from[0] + 1}, ${
        nextMove.from[1] + 1
      }) onto ${nextMove.tgt_label} (${nextMove.to[0] + 1}, ${nextMove.to[1] + 1}) = ${
        nextMove.result
      }`;
    } else {
      moveLabel.textContent = `Done! Single tile remaining: ${data.final_value}`;
    }

    boardWrap.appendChild(inner);
    boardHost.replaceChildren(boardWrap);
    stepChips.forEach((chip, i) => {
      const stepNum = i + 1;
      chip.classList.toggle("active", stepNum === current);
      chip.classList.toggle("done", stepNum < current);
    });
  }

  ctx.setKeyHandler((e) => {
    const tag = e.target instanceof Element ? e.target.tagName : "";
    if (tag === "TEXTAREA" || tag === "INPUT") return;
    if (e.key === "ArrowLeft" && player.getStep() > 0) {
      player.goTo(player.getStep() - 1);
    } else if (e.key === "ArrowRight" && player.getStep() < maxStep) {
      player.stopPlay();
      advanceWithMergeAnimation();
    } else if (e.key === " ") {
      e.preventDefault();
      player.togglePlay();
    }
  });

  container.appendChild(finalBanner);
  container.appendChild(boardHost);
  container.appendChild(moveLabel);
  player.mount(container);
  container.appendChild(history);
  player.syncControls();
  draw(player.getStep());
}
