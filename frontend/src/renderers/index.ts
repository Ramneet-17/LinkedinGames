import type { Renderers } from "../types/ui";
import { renderMiniSudoku } from "./mini_sudoku";
import { renderPatches } from "./patches";
import { renderQueens } from "./queens";
import { renderSumbreak } from "./sumbreak";
import { renderTango } from "./tango";
import { renderWend } from "./wend";
import { renderZip } from "./zip";

export const RENDERERS = {
  queens: renderQueens,
  zip: renderZip,
  "mini-sudoku": renderMiniSudoku,
  patches: renderPatches,
  wend: renderWend,
  sumbreak: renderSumbreak,
  tango: renderTango,
} satisfies Renderers;
