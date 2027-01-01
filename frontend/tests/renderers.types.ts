import { RENDERERS } from "../src/renderers/index";
import type { Renderers } from "../src/types/ui";
import type { ResultFor } from "../src/types/games";

declare const container: HTMLElement;
declare const puzzle: ResultFor<"patches">;
RENDERERS.patches(container, puzzle);

// @ts-expect-error A Tango board cannot be passed to the Queens renderer.
export const wrongGame: Renderers["tango"] = RENDERERS.queens;
// @ts-expect-error A Patches result cannot supply the paths needed by Wend.
RENDERERS.wend(container, puzzle);
