// Compile-only checks for consumers of the browser-native shared module.
import { createStepController, el } from "../shared.js";
import type { RendererContext } from "../src/types/ui";

declare const context: RendererContext;
const button = el("button", {
  onKeydown(event) {
    if (event.key === "Enter") event.preventDefault();
  },
});
button.disabled = true;

const player = createStepController({
  ...context,
  maxStep: 6,
  extraControls: [button],
  onStepChange(step) {
    button.textContent = step.toFixed();
  },
});
player.scrubber.valueAsNumber = 3;
player.goTo(2, { stop: false });
player.setHint(null, "Done");

// @ts-expect-error A numeric step is required even when the source is a range input.
player.goTo(player.scrubber.value);
// @ts-expect-error An input is not a valid child until it is an actual DOM node.
el("div", {}, ["input"]);
// @ts-expect-error Event handlers must be callbacks.
el("button", { onClick: "next()" });
