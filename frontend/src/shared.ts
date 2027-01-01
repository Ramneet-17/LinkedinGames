import type { GameInfo } from "./types/api";
import type { ElementAttributes, StepOptions } from "./types/ui";

type GameId = GameInfo["id"];

/* Shared UI primitives, SVG icons, and step-player controller for Puzzle Desk.
 * Zero persistence: NO localStorage, NO sessionStorage, NO cookies, NO IndexedDB.
 */

export const GAME_ACCENTS = {
  queens: "#6d4aff",
  zip: "#0066ff",
  "mini-sudoku": "#0b8a5b",
  patches: "#d97706",
  wend: "#dc4a2d",
  sumbreak: "#0284c7",
  tango: "#e07a16",
  pinpoint: "#4f46e5",
  crossclimb: "#0f766e",
} satisfies Record<GameId, string>;

export const REGION_VARS = Array.from({ length: 12 }, (_, i) => `var(--reg-${i})`);

export const WEND_PATH_VARS = Array.from({ length: 7 }, (_, i) => `var(--wend-p${i})`);

export const GAME_ICONS = {
  queens: `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M3 18h18v2H3v-2zm0-3L5 6l4.5 4L12 4l2.5 6L19 6l2 9H3z"/></svg>`,
  zip: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2"/><path d="M8 6h6a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2"/><circle cx="18" cy="18" r="2"/><path d="M6 8v8a2 2 0 0 0 2 2h8"/></svg>`,
  "mini-sudoku": `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/><line x1="15" y1="4" x2="15" y2="20"/><line x1="3" y1="12" x2="21" y2="12"/></svg>`,
  patches: `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><rect x="3" y="3" width="9" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5" opacity=".72"/><rect x="14" y="10" width="7" height="11" rx="1.5" opacity=".9"/><rect x="3" y="14" width="9" height="7" rx="1.5" opacity=".62"/></svg>`,
  wend: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7l3 10 3-7 3 7 3-10 4 4"/></svg>`,
  sumbreak: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/><path d="M7 5.5v3M5.5 7h3M15.5 17h3"/></svg>`,
  tango: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="3.2" fill="currentColor"/><path d="M19 14.5A4.2 4.2 0 1 1 13.8 9.8a3.2 3.2 0 0 0 5.2 4.7z" fill="currentColor"/></svg>`,
  pinpoint: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="0.8" fill="currentColor"/></svg>`,
  crossclimb: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><path d="M6 5h12M6 10h12M6 15h12M6 20h12"/><path d="M8 5v15M16 5v15" opacity="0.55"/></svg>`,
} satisfies Record<GameId, string>;

export const TANGO_SUN_SVG = `<svg class="tango-icon tango-sun" viewBox="0 0 24 24" fill="currentColor" aria-label="Sun"><circle cx="12" cy="12" r="5.2"/><g stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 2.2v2.4M12 19.4v2.4M2.2 12h2.4M19.4 12h2.4M5.1 5.1l1.7 1.7M17.2 17.2l1.7 1.7M18.9 5.1l-1.7 1.7M6.8 17.2l-1.7 1.7"/></g></svg>`;
export const TANGO_MOON_SVG = `<svg class="tango-icon tango-moon" viewBox="0 0 24 24" fill="currentColor" aria-label="Moon"><path d="M20.2 14.7A8.4 8.4 0 0 1 9.3 3.8a8.5 8.5 0 1 0 10.9 10.9z"/></svg>`;

export const CROWN_SVG = `<svg class="queen-svg" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3.5 18.5h17v2h-17v-2zm-.7-9.6l4.6 3.7L12 5.4l4.6 7.2 4.6-3.7-1.9 8.1H4.7L2.8 8.9z"/><circle cx="12" cy="4.2" r="1.4"/><circle cx="2.7" cy="7.7" r="1.3"/><circle cx="21.3" cy="7.7" r="1.3"/></svg>`;

export const PATCH_SHAPE_SVGS = {
  square: `<svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true"><rect x="1.5" y="1.5" width="9" height="9" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`,
  wide: `<svg viewBox="0 0 16 10" width="14" height="9" aria-hidden="true"><rect x="1" y="1.5" width="14" height="7" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`,
  tall: `<svg viewBox="0 0 10 16" width="9" height="14" aria-hidden="true"><rect x="1.5" y="1" width="7" height="14" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`,
  any: `<svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true"><rect x="1.5" y="1.5" width="9" height="9" rx="2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="2.2 1.8"/></svg>`,
};

export const SUN_SVG = `<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>`;
export const MOON_SVG = `<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>`;

/**
 * Read a required entry without treating a nullable tile as a missing one.
 */
export function requiredAt<T>(items: readonly T[], index: number): T {
  const item = items[index];
  if (item === undefined) throw new RangeError(`Missing entry at index ${index}`);
  return item;
}

export function cellAt<T>(grid: T[][], row: number, col: number): T {
  return requiredAt(requiredAt(grid, row), col);
}

export function accentFor(gameId: GameId) {
  return GAME_ACCENTS[gameId] || "#0a66c2";
}

export function el<Tag extends keyof HTMLElementTagNameMap>(
  tag: Tag,
  attrs: ElementAttributes = {},
  children: (Node | null | undefined)[] = [],
): HTMLElementTagNameMap[Tag] {
  const node = document.createElement(tag);
  const { className, text, html, onClick, onKeydown, onMouseenter, onMouseleave, ...rest } = attrs;
  if (className !== undefined) node.className = className;
  if (text !== undefined) node.textContent = text;
  if (html !== undefined) node.innerHTML = html;
  const target: HTMLElement = node;
  if (onClick) target.addEventListener("click", onClick);
  if (onKeydown) target.addEventListener("keydown", onKeydown);
  if (onMouseenter) target.addEventListener("mouseenter", onMouseenter);
  if (onMouseleave) target.addEventListener("mouseleave", onMouseleave);
  for (const [key, val] of Object.entries(rest)) {
    if (val === undefined || /^on/i.test(key)) continue;
    if (typeof val === "boolean" && !key.startsWith("aria-")) {
      node.toggleAttribute(key, val);
    } else {
      node.setAttribute(key, String(val));
    }
  }
  for (const child of children) {
    if (child != null) node.appendChild(child);
  }
  return node;
}

/**
 * Shared step-player controls (scrubber, prev/play/next/full, hint card)
 * reused by Tango, Queens, Mini Sudoku, and Sumbreak.
 */
export function createStepController({
  maxStep,
  initialStep = maxStep,
  intervalMs = 820,
  ariaLabel = "Step scrubber",
  nextLabel = "Next hint",
  playLabel = "Play steps",
  replayLabel = "Replay steps",
  fullLabel = null,
  controlsClass = "board-toolbar",
  extraControls = [],
  includeHintCard = true,
  onStepChange,
  onBeforeStep = null,
  onAdvancePlay = null,
  registerTimer,
  getTimer,
  stopTimer,
}: StepOptions) {
  let step = initialStep;

  const hintCard = includeHintCard ? el("div", { className: "sudoku-hint-card" }) : null;
  const scrubber = el("input", {
    className: "sb-scrubber",
    type: "range",
    min: "0",
    max: String(maxStep),
    value: String(step),
    "aria-label": ariaLabel,
  });
  const prevBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-primary", type: "button", text: playLabel });
  const nextBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: nextLabel });
  const allBtn = fullLabel
    ? el("button", { className: "btn btn-sm btn-quiet", type: "button", text: fullLabel })
    : null;
  const counter = el("span", { className: "timing" });

  function syncControls() {
    scrubber.value = String(step);
    counter.textContent = `${step} / ${maxStep}`;
    prevBtn.disabled = step === 0;
    nextBtn.disabled = step === maxStep;
  }

  function stopPlay() {
    stopTimer();
    playBtn.textContent = step >= maxStep && replayLabel !== playLabel ? replayLabel : playLabel;
  }

  function goTo(next: number, { stop = true } = {}) {
    if (onBeforeStep) onBeforeStep();
    step = Math.max(0, Math.min(maxStep, next));
    if (stop) stopPlay();
    syncControls();
    onStepChange(step);
  }

  function setHint(tag: string | null, text: string) {
    if (!hintCard) return;
    hintCard.replaceChildren();
    if (tag) {
      hintCard.appendChild(el("span", { className: "sudoku-hint-tag", text: tag }));
    }
    hintCard.appendChild(document.createTextNode(text));
  }

  function togglePlay() {
    if (getTimer() !== null) {
      stopPlay();
      return;
    }
    if (onBeforeStep) onBeforeStep();
    if (step >= maxStep) {
      step = 0;
      syncControls();
      onStepChange(step);
    }
    playBtn.textContent = "Pause";
    if (onAdvancePlay) onAdvancePlay();
    const id = window.setInterval(() => {
      if (step < maxStep) {
        if (onAdvancePlay) {
          onAdvancePlay();
        } else {
          step++;
          syncControls();
          onStepChange(step);
        }
      } else {
        stopPlay();
      }
    }, intervalMs);
    registerTimer(id);
  }

  scrubber.addEventListener("input", () => goTo(Number(scrubber.value)));
  prevBtn.addEventListener("click", () => {
    if (step > 0) goTo(step - 1);
    else stopPlay();
  });
  nextBtn.addEventListener("click", () => {
    if (onAdvancePlay) {
      stopPlay();
      onAdvancePlay();
    } else if (step < maxStep) {
      goTo(step + 1);
    }
  });
  if (allBtn) {
    allBtn.addEventListener("click", () => goTo(maxStep));
  }
  playBtn.addEventListener("click", togglePlay);

  const controls = el("div", { className: controlsClass }, [
    prevBtn,
    playBtn,
    nextBtn,
    allBtn,
    ...extraControls,
    counter,
  ]);

  return {
    hintCard,
    scrubber,
    controls,
    counter,
    prevBtn,
    playBtn,
    nextBtn,
    getStep: () => step,
    setStepInternal: (next: number) => {
      step = Math.max(0, Math.min(maxStep, next));
      syncControls();
    },
    goTo,
    stopPlay,
    togglePlay,
    setHint,
    syncControls,
    mount(container: HTMLElement) {
      if (maxStep > 0) {
        if (hintCard) container.appendChild(hintCard);
        container.appendChild(scrubber);
        container.appendChild(controls);
      }
    },
  };
}

export function requireElement<T extends Element>(selector: string, type: new () => T): T {
  const node = document.querySelector(selector);
  if (!(node instanceof type)) throw new Error(`Missing or invalid element: ${selector}`);
  return node;
}

export function byId(id: string) {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Missing element: #${id}`);
  return node;
}

/** Size board cells to fit comfortably on narrow mobile screens while preserving desktop sizing. */
export function fitCellSize(
  cols: number,
  desktopSize: number,
  { maxMobile = 50, gap = 0, chrome = 56 }: { maxMobile?: number; gap?: number; chrome?: number } = {},
) {
  if (window.innerWidth > 600) return desktopSize;
  const count = Math.max(1, cols);
  const available = window.innerWidth - chrome - gap * Math.max(0, count - 1);
  return Math.max(26, Math.min(maxMobile, Math.floor(available / count)));
}
