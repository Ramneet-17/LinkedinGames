/* Themed calendar popover date picker for browsing static puzzle history.
 * Zero persistence, zero external dependencies, matches light & dark CSS tokens.
 */

import { el } from "./shared.js";

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const WEEKDAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];

const CAL_ICON_SVG = `<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>`;
const CHEVRON_LEFT_SVG = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>`;
const CHEVRON_RIGHT_SVG = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18l6-6-6-6"/></svg>`;
const CARET_DOWN_SVG = `<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>`;

/** @param {number} n */
function pad2(n) {
  return String(n).padStart(2, "0");
}

/**
 * @param {number} year
 * @param {number} monthIndex
 * @param {number} day
 */
function toIsoDate(year, monthIndex, day) {
  return `${year}-${pad2(monthIndex + 1)}-${pad2(day)}`;
}

/** @param {string|null|undefined} iso */
function parseIsoDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  if (!m) return null;
  return { year: Number(m[1]), month: Number(m[2]) - 1, day: Number(m[3]) };
}

/** @param {string} iso */
function formatShortDate(iso) {
  const p = parseIsoDate(iso);
  if (!p) return iso || "Select date";
  return `${MONTHS[p.month]?.slice(0, 3)} ${p.day}, ${p.year}`;
}

/**
 * @param {HTMLElement} mountEl
 * @param {{onSelect:(iso:string)=>void}} options
 */
export function createHistoryCalendar(mountEl, { onSelect }) {
  /** @type {string[]} */
  let availableDates = [];
  let availableSet = new Set();
  /** @type {string|null} */
  let selectedDate = null;
  let viewYear = 2027;
  let viewMonth = 0;
  let isOpen = false;

  const triggerLabel = el("span", { text: "Select date" });
  const triggerBtn = el(
    "button",
    {
      className: "cal-trigger",
      type: "button",
      "aria-haspopup": "dialog",
      "aria-expanded": "false",
      title: "Browse archived daily snapshots (up to 1 year)",
      onClick: (e) => {
        e.stopPropagation();
        if (isOpen) close();
        else open();
      },
    },
    [
      el("span", { className: "cal-icon", html: CAL_ICON_SVG }),
      triggerLabel,
      el("span", { className: "cal-caret", html: CARET_DOWN_SVG }),
    ]
  );

  const monthTitle = el("span", { className: "cal-month-title" });
  const prevMonthBtn = el("button", {
    className: "cal-nav-btn",
    type: "button",
    "aria-label": "Previous month",
    html: CHEVRON_LEFT_SVG,
    onClick: () => shiftMonth(-1),
  });
  const nextMonthBtn = el("button", {
    className: "cal-nav-btn",
    type: "button",
    "aria-label": "Next month",
    html: CHEVRON_RIGHT_SVG,
    onClick: () => shiftMonth(1),
  });

  const weekdaysRow = el(
    "div",
    { className: "cal-weekdays", "aria-hidden": "true" },
    WEEKDAYS.map((w) => el("span", { text: w }))
  );
  const daysGrid = el("div", { className: "cal-grid", role: "grid" });
  const countLabel = el("span", { className: "cal-count" });
  const latestBtn = el("button", {
    className: "link-btn",
    type: "button",
    text: "Jump to latest",
    onClick: () => {
      if (availableDates[0]) select(availableDates[0]);
    },
  });

  const popover = el(
    "div",
    {
      className: "cal-popover hidden",
      role: "dialog",
      "aria-label": "Snapshot calendar",
      onClick: (e) => e.stopPropagation(),
    },
    [
      el("div", { className: "cal-head" }, [prevMonthBtn, monthTitle, nextMonthBtn]),
      weekdaysRow,
      daysGrid,
      el("div", { className: "cal-foot" }, [countLabel, latestBtn]),
    ]
  );

  mountEl.innerHTML = "";
  mountEl.appendChild(triggerBtn);
  mountEl.appendChild(popover);

  function minMaxBounds() {
    if (!availableDates.length) return { minYm: null, maxYm: null };
    const oldest = parseIsoDate(availableDates[availableDates.length - 1]);
    const newest = parseIsoDate(availableDates[0]);
    return {
      minYm: oldest ? oldest.year * 12 + oldest.month : null,
      maxYm: newest ? newest.year * 12 + newest.month : null,
    };
  }

  /** @param {number} delta */
  function shiftMonth(delta) {
    let total = viewYear * 12 + viewMonth + delta;
    const { minYm, maxYm } = minMaxBounds();
    if (minYm !== null && total < minYm) total = minYm;
    if (maxYm !== null && total > maxYm) total = maxYm;
    viewYear = Math.floor(total / 12);
    viewMonth = total % 12;
    renderCalendar();
  }

  function renderCalendar() {
    monthTitle.textContent = `${MONTHS[viewMonth]} ${viewYear}`;
    const { minYm, maxYm } = minMaxBounds();
    const curYm = viewYear * 12 + viewMonth;
    prevMonthBtn.disabled = minYm === null || curYm <= minYm;
    nextMonthBtn.disabled = maxYm === null || curYm >= maxYm;

    daysGrid.innerHTML = "";
    const firstWeekday = new Date(Date.UTC(viewYear, viewMonth, 1)).getUTCDay();
    const daysInMonth = new Date(Date.UTC(viewYear, viewMonth + 1, 0)).getUTCDate();

    for (let i = 0; i < firstWeekday; i++) {
      daysGrid.appendChild(el("span", { className: "cal-pad", "aria-hidden": "true" }));
    }

    for (let d = 1; d <= daysInMonth; d++) {
      const iso = toIsoDate(viewYear, viewMonth, d);
      const isAvail = availableSet.has(iso);
      const isSel = iso === selectedDate;
      const isLatest = availableDates.length > 0 && iso === availableDates[0];

      const btn = el(
        "button",
        {
          className: `cal-day${isAvail ? " avail" : ""}${isSel ? " selected" : ""}${
            isLatest ? " latest" : ""
          }`,
          type: "button",
          disabled: !isAvail,
          "aria-pressed": isSel ? "true" : "false",
          "aria-label": isAvail ? `${MONTHS[viewMonth]} ${d}, ${viewYear}${isLatest ? " (latest)" : ""}` : undefined,
          title: isAvail ? iso : "No snapshot archived",
          onClick: () => select(iso),
        },
        [
          el("span", { text: String(d) }),
          isAvail && !isSel ? el("span", { className: "cal-dot", "aria-hidden": "true" }) : null,
        ]
      );
      daysGrid.appendChild(btn);
    }

    const n = availableDates.length;
    countLabel.textContent = n === 1 ? "1 day archived" : `${n} days archived`;
    latestBtn.disabled = !n || selectedDate === availableDates[0];
  }

  /** @param {string} iso */
  function select(iso) {
    if (!availableSet.has(iso)) return;
    // The profile confirms the selected date via update() after loading the board.
    close();
    onSelect(iso);
  }

  function open() {
    if (!availableDates.length) return;
    const p = parseIsoDate(selectedDate || availableDates[0]);
    if (p) {
      viewYear = p.year;
      viewMonth = p.month;
    }
    isOpen = true;
    popover.classList.remove("hidden");
    triggerBtn.setAttribute("aria-expanded", "true");
    renderCalendar();
  }

  function close() {
    isOpen = false;
    popover.classList.add("hidden");
    triggerBtn.setAttribute("aria-expanded", "false");
  }

  document.addEventListener("click", (e) => {
    if (isOpen && e.target instanceof Node && !mountEl.contains(e.target)) close();
  });
  document.addEventListener("keydown", (e) => {
    if (isOpen && e.key === "Escape") {
      e.stopImmediatePropagation();
      close();
      triggerBtn.focus();
    }
  });

  return {
    /**
     * @param {string[]} dates
     * @param {string|null} current
     */
    update(dates, current) {
      availableDates = Array.isArray(dates) ? dates.slice() : [];
      availableSet = new Set(availableDates);
      selectedDate = current || availableDates[0] || null;
      triggerLabel.textContent = selectedDate ? formatShortDate(selectedDate) : "No history";
      if (availableDates.length > 0) {
        mountEl.classList.remove("hidden");
      } else {
        mountEl.classList.add("hidden");
      }
      if (isOpen) renderCalendar();
    },
    close,
  };
}
