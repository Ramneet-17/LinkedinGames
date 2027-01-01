import type { Entries, GameInfo } from "./api";
import type { PlayableGame } from "./games";

export interface SnapshotIndex {
  mode: "static_snapshot";
  latest: string | null;
  dates: string[];
  games: GameInfo[];
}

export interface Snapshot {
  date: string;
  generated_at: string;
  kind: "live" | "sample";
  entries: Entries<"linkedin_live" | "sample">;
  errors?: Partial<Record<PlayableGame, { status: string; message: string }>>;
}
