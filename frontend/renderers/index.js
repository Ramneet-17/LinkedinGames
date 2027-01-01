// @ts-check
import { renderMiniSudoku } from "./mini_sudoku.js";
import { renderPatches } from "./patches.js";
import { renderQueens } from "./queens.js";
import { renderSumbreak } from "./sumbreak.js";
import { renderTango } from "./tango.js";
import { renderWend } from "./wend.js";
import { renderZip } from "./zip.js";

/** @satisfies {import("../src/types/ui").Renderers} */
export const RENDERERS = {
  queens: renderQueens,
  zip: renderZip,
  "mini-sudoku": renderMiniSudoku,
  patches: renderPatches,
  wend: renderWend,
  sumbreak: renderSumbreak,
  tango: renderTango,
};
