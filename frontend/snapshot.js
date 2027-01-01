import { el } from "./shared.js";
import { createHistoryCalendar } from "./calendar.js";
import {
  init, state, openStage, showNotice, hydrateEntries, playableGames,
  updateProgress, renderGamesGrid, renderStageTabs,
} from "./app.js";

/** @type {import("./src/types/app").Profile["cardActions"]} */
function cardActions(game, cached) {
  const play = el("a", {
    className: cached ? "link-btn" : "btn btn-sm btn-quiet",
    href: game.url,
    target: "_blank",
    rel: "noopener noreferrer",
    text: cached ? "Play" : "Open on LinkedIn",
    onClick: (e) => e.stopPropagation(),
  });
  if (!cached) return [play];
  return [
    el("button", {
      className: "btn btn-sm btn-quiet",
      type: "button",
      text: "View solution",
      onClick: (e) => {
        e.stopPropagation();
        openStage(game.id);
      },
    }),
    el("div", { className: "card-quiet-links" }, [play]),
  ];
}

function applyStaticModeChrome() {
  const ramLabel = document.getElementById("ram-usage-label");
  if (ramLabel) {
    ramLabel.textContent = state.snapshotDate
      ? `Snapshot (${state.snapshotDate})`
      : "Static snapshot";
  }
  const welcomeCopy = document.querySelector("#stage-welcome p");
  if (welcomeCopy) {
    welcomeCopy.textContent = state.snapshotDate
      ? `Select any puzzle on the left to inspect verified solutions (${state.snapshotDate}) with step-by-step logical flows.`
      : "Select any puzzle on the left to inspect verified solutions with step-by-step logical flows.";
  }
  if (historyCalendar) {
    historyCalendar.update(state.snapshotDates, state.snapshotDate);
  }
}

/** @type {ReturnType<typeof createHistoryCalendar>|null} */
let historyCalendar = null;
let latestRequest = 0;

/** @param {string} dateStr */
async function loadSnapshotForDate(dateStr, { openFirst = false } = {}) {
  const request = ++latestRequest;
  const snapRes = await fetch(`./data/history/${encodeURIComponent(dateStr)}.json`, {
    cache: "no-store",
  });
  if (!snapRes.ok) throw new Error(`HTTP ${snapRes.status}`);
  /** @type {import("./src/types/snapshot").Snapshot} */
  const snap = await snapRes.json();
  if (request !== latestRequest) return;
  if (snap.date !== dateStr) throw new Error("Snapshot date does not match archive index");
  const prevGameId = state.activeGameId;
  state.solutions = {};
  state.cardStatus = {};

  state.snapshotDate = snap.date;
  state.snapshotErrors = snap.errors || {};
  hydrateEntries(snap.entries || {}, { cachedSuffix: "" });
  for (const { id: gid } of playableGames()) {
    const err = state.snapshotErrors[gid];
    if (err && !state.solutions[gid]) {
      state.cardStatus[gid] = {
        kind: "warn",
        text: err.status === "blocked" ? "Blocked on CI" : "Unavailable today",
        loading: false,
      };
    }
  }
  applyStaticModeChrome();
  updateProgress();
  renderGamesGrid();
  renderStageTabs();

  if (prevGameId && !openFirst) {
    openStage(prevGameId, { showCached: true });
  } else if (openFirst) {
    const firstSolved = playableGames().find((g) => Boolean(state.solutions[g.id]));
    if (firstSolved) openStage(firstSolved.id, { showCached: true });
  }
}

async function load() {
  const pickerMount = document.getElementById("history-picker");
  if (pickerMount) {
    historyCalendar = createHistoryCalendar(pickerMount, {
      onSelect: (iso) => {
        const pending = loadSnapshotForDate(iso);
        const request = latestRequest;
        pending.catch(() => {
          if (request !== latestRequest) return;
          showNotice("error", `Could not load snapshot for ${iso}.`);
        });
      },
    });
  }

  const idxRes = await fetch("./data/index.json", { cache: "no-store" });
  if (!idxRes.ok) throw new Error(`HTTP ${idxRes.status}`);
  /** @type {import("./src/types/snapshot").SnapshotIndex} */
  const index = await idxRes.json();
  state.games = index.games || [];
  state.snapshotDates = Array.isArray(index.dates) ? index.dates : [];
  const targetDate = index.latest || state.snapshotDates[0];
  if (targetDate) {
    await loadSnapshotForDate(targetDate, { openFirst: true });
  } else {
    applyStaticModeChrome();
  }
}

init({ load, cardActions, idleText: "Unavailable",
  emptyText: "No solution is available for this date.",
  errorText: "Could not load the daily snapshots. Please try again later." });
