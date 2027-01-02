import type { GameInfo } from "./api";
import type { PlayableGame, PuzzleResult } from "./games";
import type { Snapshot } from "./snapshot";

export type Game = Extract<GameInfo, { coming_soon: false }>;
export interface Solution {
  source: "sample" | "custom" | "linkedin_live";
  number?: number;
  result: PuzzleResult;
  inputText?: string;
}
export type CardStatus = {
  kind: "" | "warn" | "ok" | "error";
  text: string;
  loading: boolean;
};

export interface AppState {
  games: GameInfo[];
  activeGameId: PlayableGame | null;
  cardStatus: Partial<Record<PlayableGame, CardStatus>>;
  solutions: Partial<Record<PlayableGame, Solution>>;
  snapshotErrors: NonNullable<Snapshot["errors"]>;
  snapshotDates: string[];
  snapshotDate: string | null;
  stepTimer: number | null;
  boardKeyHandler: ((event: KeyboardEvent) => void) | null;
  inspectorOpen: boolean;
  theme: "light" | "dark";
}

export interface Profile {
  load(): Promise<void>;
  cardActions(game: Game, cached: Solution | undefined, isLoading: boolean): HTMLElement[];
  prepareBoard?(game: Game, cached: Solution | undefined, focusInput: boolean): void;
  idleText: string;
  emptyText: string;
  errorText: string;
}
