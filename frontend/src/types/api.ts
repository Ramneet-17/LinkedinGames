import type { PlayableGame, PuzzleResult, ResultFor } from "./games";

export interface GameInfo {
  id: PlayableGame | "pinpoint" | "crossclimb";
  name: string;
  tagline: string;
  url: string;
  input_hint: string;
  accent: string;
  coming_soon: boolean;
}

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
