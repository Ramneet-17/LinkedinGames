import type { PlayableGame, ResultFor } from "./games";

export interface PlaybackTimers {
  registerTimer: (id: number) => void;
  getTimer: () => number | null;
  stopTimer: () => void;
}

export interface RendererContext extends PlaybackTimers {
  isInspectorOpen: () => boolean;
  setKeyHandler: (handler: (event: KeyboardEvent) => void) => void;
}

export interface StepOptions extends PlaybackTimers {
  maxStep: number;
  initialStep?: number;
  intervalMs?: number;
  ariaLabel?: string;
  nextLabel?: string;
  playLabel?: string;
  replayLabel?: string;
  fullLabel?: string | null;
  controlsClass?: string;
  extraControls?: HTMLElement[];
  includeHintCard?: boolean;
  onStepChange: (step: number) => void;
  onBeforeStep?: (() => void) | null;
  onAdvancePlay?: (() => void) | null;
}

export interface ElementAttributes {
  className?: string;
  text?: string;
  html?: string;
  onClick?: (event: MouseEvent) => void;
  onKeydown?: (event: KeyboardEvent) => void;
  onMouseenter?: (event: MouseEvent) => void;
  onMouseleave?: (event: MouseEvent) => void;
  [key: `aria-${string}`]: string | boolean | undefined;
  [key: `data-${string}`]: string | number;
  id?: string;
  role?: string;
  title?: string;
  style?: string;
  type?: string;
  tabindex?: string;
  disabled?: boolean;
  href?: string;
  target?: string;
  rel?: string;
  min?: string;
  max?: string;
  value?: string;
}

export type Renderers = {
  [G in PlayableGame]: (root: HTMLElement, result: ResultFor<G>, ctx: RendererContext) => void;
};
