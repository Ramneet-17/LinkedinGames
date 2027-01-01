// @ts-check
import { requiredAt, PATCH_SHAPE_SVGS, REGION_VARS, el } from "../src/shared";

const SHAPE_LABELS = { square: "Square", wide: "Wide", tall: "Tall", any: "Any" };

/**
 * @param {HTMLElement} container
 * @param {import("../src/types/games").PatchesResult} data
 */
export function renderPatches(container, data) {
  const { rows, cols, rects } = data;
  const maxDim = Math.max(rows, cols);
  const cellSize = window.innerWidth <= 600 ? 38 : Math.min(62, Math.floor(480 / maxDim));
  const gap = 3;
  /** @type {number | null} */
  let activeIdx = null;

  const canvas = el("div", { className: "patches-canvas" });
  const inner = el("div", {
    className: "patches-inner",
    style: `width:${cols * cellSize + gap}px;height:${rows * cellSize + gap}px;`,
  });

  /** @type {HTMLElement[]} */
  const islands = [];
  /** @type {HTMLElement[]} */
  const chips = [];

  rects.forEach((rect, idx) => {
    const color = requiredAt(REGION_VARS, idx % REGION_VARS.length);
    const left = rect.c0 * cellSize + gap;
    const top = rect.r0 * cellSize + gap;
    const width = rect.width * cellSize - gap;
    const height = rect.height * cellSize - gap;

    // Position the clue badge inside its exact original source cell.
    const relRow = rect.clue_row - rect.r0;
    const relCol = rect.clue_col - rect.c0;
    const badgeLeft = relCol * cellSize + cellSize / 2 - gap / 2;
    const badgeTop = relRow * cellSize + cellSize / 2 - gap / 2;

    const badge = el("span", {
      className: "patch-badge pinned",
      style: `left:${badgeLeft}px;top:${badgeTop}px;`,
      title: `Clue at Row ${rect.clue_row + 1}, Col ${rect.clue_col + 1}`,
      html: PATCH_SHAPE_SVGS[rect.shape] || "",
    });
    if (rect.area != null) badge.appendChild(el("span", { text: String(rect.area) }));

    const subgrid =
      rect.height > 1 || rect.width > 1
        ? el("div", {
            className: "patch-subgrid",
            style: `background-size:${cellSize}px ${cellSize}px;`,
            "aria-hidden": "true",
          })
        : null;

    const island = el(
      "div",
      {
        className: "patch-island",
        style: `left:${left}px;top:${top}px;width:${width}px;height:${height}px;background:${color};`,
        title: `${rect.height}×${rect.width} patch (${rect.shape}${
          rect.area == null ? "" : `, ${rect.area}`
        })`,
        onMouseenter: () => setFocus(idx),
        onMouseleave: () => setFocus(null),
      },
      [subgrid, badge]
    );
    islands.push(island);
    inner.appendChild(island);

    const shapeLabel = SHAPE_LABELS[rect.shape] || rect.shape;
    const chip = el("span", {
      className: "chip interactive",
      style: `background:${color};color:var(--board-ink);border-color:var(--patch-island-border)`,
      text: `${rect.area == null ? "?" : rect.area} ${shapeLabel} (${rect.height}×${rect.width})`,
      onMouseenter: () => setFocus(idx),
      onMouseleave: () => setFocus(null),
    });
    chips.push(chip);
  });

  /** @param {number | null} idx */
  function setFocus(idx) {
    activeIdx = idx;
    islands.forEach((node, i) => {
      node.classList.toggle("active", activeIdx === i);
      node.classList.toggle("dimmed", activeIdx !== null && activeIdx !== i);
    });
    chips.forEach((node, i) => {
      node.classList.toggle("active", activeIdx === i);
    });
  }

  canvas.appendChild(inner);
  container.appendChild(canvas);
  container.appendChild(el("div", { className: "chip-list" }, chips));
}
