// Wire format shared by the local solver API and the Pages archive.
export type Position = [row: number, col: number];
type Grid<T> = T[][];
type Dimensions = { rows: number; cols: number };
type Placement = { step: number; row: number; col: number; reason: string };

interface Result<Game extends string> {
  game: Game;
  elapsed_ms: number;
  summary: string;
  verified: boolean;
  unique: Game extends "sumbreak" ? null : boolean;
}

export interface QueensResult extends Result<"queens"> {
  size: number;
  grid: Grid<string>;
  queens: Position[];
  steps: Array<Placement & {
    region: string;
    kind: "region_single" | "row_single" | "col_single" | "deduction";
    scope: "region" | "row" | "col";
    scope_label: string;
    eliminated: Position[];
  }>;
}

export interface ZipResult extends Result<"zip">, Dimensions {
  numbers: Record<string, Position>;
  walls: [Position, Position][];
  path: Position[];
}

export interface MiniSudokuResult extends Result<"mini-sudoku"> {
  puzzle: Grid<number>;
  solution: Grid<number>;
  steps: Array<Placement & {
    value: number;
    kind: "hidden_single" | "naked_single" | "deduction";
    scope: "cell" | "row" | "col" | "box";
    scope_index: number;
  }>;
}

type Patch = {
  shape: "square" | "wide" | "tall" | "any";
  area: number | null;
};

export interface PatchesResult extends Result<"patches">, Dimensions {
  clues: Array<Patch & { index: number; row: number; col: number }>;
  rects: Array<Patch & {
    clue_index: number;
    clue_row: number;
    clue_col: number;
    r0: number;
    c0: number;
    r1: number;
    c1: number;
    height: number;
    width: number;
  }>;
}

export interface WendResult extends Result<"wend">, Dimensions {
  grid: Grid<string | null>;
  lengths: number[];
  dict_size: number;
  words: Array<{ word: string; length: number; path: Position[] }>;
}

export type SumbreakCell =
  | { kind: "empty"; label: "" }
  | { kind: "num"; label: string; value: number }
  | { kind: "op"; label: string; op: "+" | "-" | "*"; operand: number };

export interface SumbreakResult extends Result<"sumbreak">, Dimensions {
  final_value: number;
  final_pos: Position;
  move_count: number;
  steps: Array<{
    step: number;
    board: Grid<SumbreakCell>;
    move: null | {
      from: Position;
      to: Position;
      src_label: string;
      tgt_label: string;
      result: number;
    };
  }>;
}

type SymbolTile = "S" | "M";
export interface TangoResult extends Result<"tango"> {
  size: number;
  puzzle: Grid<SymbolTile | ".">;
  solution: Grid<SymbolTile>;
  edges: Array<{ a: Position; b: Position; kind: "=" | "x" }>;
  steps: Array<Placement & {
    value: SymbolTile;
    kind: "no_three" | "quota" | "edge" | "deduction";
    scope: "cell" | "row" | "col";
    scope_index: number;
  }>;
}

export type PuzzleResult =
  | QueensResult
  | ZipResult
  | MiniSudokuResult
  | PatchesResult
  | WendResult
  | SumbreakResult
  | TangoResult;

export type PlayableGame = PuzzleResult["game"];
export type ResultFor<G extends PlayableGame> = Extract<PuzzleResult, { game: G }>;
