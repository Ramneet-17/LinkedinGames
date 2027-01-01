import type { ApiArguments, ApiResponses } from "../src/types/api";
import type { Profile } from "../src/types/app";

declare const profile: Profile;
declare const games: ApiResponses["games"];
for (const game of games.games) {
  if (game.coming_soon) {
    // @ts-expect-error A future game has no playable card actions.
    profile.cardActions(game, undefined, false);
  } else {
    profile.cardActions(game, undefined, false);
  }
}

export const custom: ApiArguments["solve"] = ["queens", { input: "A" }];
// @ts-expect-error Fetch accepts an optional force flag, not a board.
export const invalidFetch: ApiArguments["fetch"] = ["zip", { input: "A" }];
// @ts-expect-error Sample requests require a playable game.
export const invalidSample: ApiArguments["sample"] = ["pinpoint"];
