import { el } from "./shared.js";
import { createHistoryCalendar } from "./calendar.js";
import {
  init, state, openStage, showNotice, hydrateEntries, playableGames,
  updateProgress, renderGamesGrid, renderStageTabs,
} from "./app.js";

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

let historyCalendar = null;

async function loadSnapshotForDate(dateStr, { openFirst = false } = {}) {
  const prevGameId = state.activeGameId;
  const snapRes = await fetch(`./data/history/${encodeURIComponent(dateStr)}.json`, {
    cache: "no-store",
  });
  if (!snapRes.ok) throw new Error(`HTTP ${snapRes.status}`);
  const snap = await snapRes.json();
  state.solutions = {};
  state.cardStatus = {};

  state.snapshotDate = snap.date || dateStr;
  state.snapshotErrors = snap.errors || {};
  hydrateEntries(snap.entries || {}, { cachedSuffix: "" });
  for (const [gid, err] of Object.entries(state.snapshotErrors)) {
    if (!state.solutions[gid]) {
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
        loadSnapshotForDate(iso).catch(() => {
          showNotice("error", `Could not load snapshot for ${iso}.`);
        });
      },
    });
  }

  const idxRes = await fetch("./data/index.json", { cache: "no-store" });
  if (!idxRes.ok) throw new Error(`HTTP ${idxRes.status}`);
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
