import type { PlayableGame, PuzzleResult, ResultFor } from "./games";

export type GameInfo = {
  name: string;
  tagline: string;
  url: string;
  input_hint: string;
  accent: string;
} & (
  | { id: PlayableGame; coming_soon: false }
  | { id: "pinpoint" | "crossclimb"; coming_soon: true }
);

export interface SolveRequest {
  input?: string;
  sample?: boolean;
  words?: string[] | null;
}

export type SolveResponse =
  | { ok: true; result: PuzzleResult; source: "sample" | "custom"; cache_bytes: number }
  | { ok: false; error: string };

// A game key must match the nested result, even for partial snapshot days.
export type Entries<Source extends string> = {
  [G in PlayableGame]?: {
    source: Source;
    number?: number;
    result: ResultFor<G>;
    inputText?: string;
  };
};

export interface CacheResponse {
  ok: true;
  storage: "ram_only";
  cache_bytes: number;
  entries: Entries<"custom" | "sample" | "linkedin_live">;
}

export type FetchResponse =
  | {
      ok: true;
      game: PlayableGame;
      source: "linkedin_live";
      result: PuzzleResult;
      puzzle_text: string;
      cache_bytes: number;
      url: string;
      cached?: boolean;
    }
  | { ok: false; message?: string; status?: string; error?: string };

export interface ApiResponses {
  games: { ok: true; games: GameInfo[]; storage: "ram_only" };
  cache: CacheResponse;
  clear: { ok: true; cleared: number; cache_bytes: number };
  sample: { ok: true; game: PlayableGame; input: string } | { ok: false; error: string };
  solve: SolveResponse;
  fetch: FetchResponse;
}

export interface ApiArguments {
  games: [];
  cache: [];
  clear: [];
  sample: [game: PlayableGame];
  solve: [game: PlayableGame, payload: SolveRequest];
  fetch: [game: PlayableGame, force?: boolean];
}
