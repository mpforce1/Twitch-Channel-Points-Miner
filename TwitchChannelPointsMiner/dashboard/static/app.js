/* Twitch Miner — Material 3 Expressive Dashboard Client (EN / UK) */

const I18N = {
  en: {
    pageTitle: "Twitch Miner • Dashboard",
    uptimeTitle: "Session uptime",
    themeTitle: "Toggle theme",
    navOverview: "Overview",
    navChannels: "Channels",
    navPredictions: "Predictions & Drops",
    navLogs: "Logs",
    kpiTotalBalance: "Total balance",
    kpiToday: "Earned today",
    kpiSlots: "Active slots",
    kpiPredRoi: "Predictions (ROI)",
    sessionGain: (v) => `+${v} this session`,
    ratePerHour: (v) => `${v} pts/hr`,
    onlineSummary: (o, t) => `${o} online of ${t}`,
    predNetBets: (net, n) => `${net} net • ${n} bets`,
    nowWatching: "Now watching",
    updatedAt: (t) => `Updated: ${t}`,
    emptyWatching: "Waiting for active watch slots...",
    dailyTitle: "14-day earnings",
    dailySub: "Total points gained per day",
    last24h: "Last 24h",
    sourcesTitle: "Point sources",
    sourcesSub: "Breakdown by session or today",
    segSession: "Session",
    segToday: "Today",
    eventsTitle: "Live activity",
    eventsSub: "Real-time Hermes / WebSocket events",
    eventsCount: (n) => `${n} events`,
    emptyEvents: "No events recorded in this session yet.",
    searchChannels: "Search channel or game...",
    filterAll: "All",
    filterWatching: "Watching",
    filterOnline: "Online",
    sortLabel: "Sort:",
    sortStatus: "Status",
    sortPoints: "Balance",
    sortGained: "Gained",
    sortName: "Name",
    thChannel: "Channel",
    thStatus: "Status",
    thStream: "Game / Stream",
    thBalance: "Balance",
    thSession: "Session",
    thBadges: "Badges",
    emptyChannelsFilter: "No channels match this filter.",
    statusWatching: "Watching",
    statusOnline: "Online",
    statusOffline: "Offline",
    badgeStreak: "Streak",
    badgeStreakActive: "Streak active",
    badgeRecovery: "Recovery",
    badgeWeekly: "Weekly",
    viewers: (n) => `${n} viewers`,
    pointsWord: "pts",
    minutesShort: "min",
    untitledStream: "Untitled stream",
    predWageredWon: "Wagered / Won",
    predNet: (v) => `Net: ${v}`,
    predWinsLosses: "Wins / Losses",
    predRefunds: (n) => `Refunds: ${n}`,
    dropsActive: "Active Drops",
    dropsClaimed: (n) => `Claimed: ${n}`,
    recentPredsTitle: "Recent predictions",
    recentPredsSub: "Placed wagers and outcomes",
    emptyPreds: "No predictions recorded yet.",
    dropsSub: "Active campaign progress and claimed rewards",
    emptyDropsActive: "No active Drop progress right now.",
    claimedEarlier: "Previously claimed",
    emptyDropsClaimed: "Nothing claimed yet.",
    searchLogs: "Filter log text...",
    refreshBtn: "Refresh",
    logsLoading: "Loading logs...",
    logsEmpty: "No log lines match this filter.",
    logsError: (m) => `Failed to load logs: ${m}`,
    statusLabels: {
      running: "Running",
      starting: "Starting...",
      stopping: "Stopping...",
      idle: "Idle",
    },
    sources: {
      WATCH: "Watch",
      CLAIM: "Bonus (+50)",
      WATCH_STREAK: "Watch Streak",
      WEEKLY_REWARDS: "Weekly Rewards",
      RAID: "Raids",
      PREDICTION: "Predictions",
      OTHER: "Other",
    },
    locale: "en-US",
    units: { d: "d", h: "h", m: "m", s: "s" },
  },
  uk: {
    pageTitle: "Twitch Miner • Дашборд",
    uptimeTitle: "Час роботи сесії",
    themeTitle: "Змінити тему",
    navOverview: "Огляд",
    navChannels: "Канали",
    navPredictions: "Прогнози і Дропи",
    navLogs: "Логи",
    kpiTotalBalance: "Загальний баланс",
    kpiToday: "Сьогодні зібрано",
    kpiSlots: "Активні слоти",
    kpiPredRoi: "Прогнози (ROI)",
    sessionGain: (v) => `+${v} за сесію`,
    ratePerHour: (v) => `${v} балів/год`,
    onlineSummary: (o, t) => `${o} онлайн із ${t}`,
    predNetBets: (net, n) => `${net} нетто • ${n} ставок`,
    nowWatching: "Зараз дивиться",
    updatedAt: (t) => `Оновлено: ${t}`,
    emptyWatching: "Очікування активних слотів перегляду...",
    dailyTitle: "Здобуток за 14 днів",
    dailySub: "Загальний приріст балів по днях",
    last24h: "Останні 24 год",
    sourcesTitle: "Джерела балів",
    sourcesSub: "Розбивка за поточною сесією або сьогодні",
    segSession: "Сесія",
    segToday: "Сьогодні",
    eventsTitle: "Стрічка подій",
    eventsSub: "Події Hermes / WebSocket в реальному часі",
    eventsCount: (n) => `${n} подій`,
    emptyEvents: "Поки немає подій у цій сесії.",
    searchChannels: "Пошук каналу або гри...",
    filterAll: "Усі",
    filterWatching: "Дивиться",
    filterOnline: "Онлайн",
    sortLabel: "Сорт:",
    sortStatus: "Статус",
    sortPoints: "Баланс",
    sortGained: "Приріст",
    sortName: "Ім'я",
    thChannel: "Канал",
    thStatus: "Статус",
    thStream: "Гра / Стрім",
    thBalance: "Баланс",
    thSession: "За сесію",
    thBadges: "Бейджі",
    emptyChannelsFilter: "Немає каналів за цим фільтром.",
    statusWatching: "Дивиться",
    statusOnline: "Онлайн",
    statusOffline: "Офлайн",
    badgeStreak: "Streak",
    badgeStreakActive: "Streak активний",
    badgeRecovery: "Відновлення",
    badgeWeekly: "Weekly",
    viewers: (n) => `${n} глядачів`,
    pointsWord: "балів",
    minutesShort: "хв",
    untitledStream: "Без назви трансляції",
    predWageredWon: "Поставлено / Виграно",
    predNet: (v) => `Нетто: ${v}`,
    predWinsLosses: "Перемоги / Поразки",
    predRefunds: (n) => `Повернень: ${n}`,
    dropsActive: "Активні Drops",
    dropsClaimed: (n) => `Отримано: ${n}`,
    recentPredsTitle: "Останні прогнози",
    recentPredsSub: "Історія ставок і результатів",
    emptyPreds: "Поки немає завершених чи активних ставок.",
    dropsSub: "Прогрес активних кампаній і зібрані нагороди",
    emptyDropsActive: "Зараз немає активного прогресу Drops.",
    claimedEarlier: "Отримані раніше",
    emptyDropsClaimed: "Поки нічого не зібрано.",
    searchLogs: "Фільтр по тексту логів...",
    refreshBtn: "Оновити",
    logsLoading: "Завантаження логів...",
    logsEmpty: "За цим фільтром записів не знайдено.",
    logsError: (m) => `Помилка завантаження логів: ${m}`,
    statusLabels: {
      running: "Працює",
      starting: "Запуск...",
      stopping: "Зупинка...",
      idle: "Очікування",
    },
    sources: {
      WATCH: "Перегляд",
      CLAIM: "Бонуси (+50)",
      WATCH_STREAK: "Watch Streak",
      WEEKLY_REWARDS: "Weekly Rewards",
      RAID: "Рейди",
      PREDICTION: "Прогнози",
      OTHER: "Інше",
    },
    locale: "uk-UA",
    units: { d: "д", h: "г", m: "хв", s: "с" },
  },
};

const SOURCE_COLORS = {
  WATCH: "#9c72ff",
  CLAIM: "#4de3a4",
  WATCH_STREAK: "#ff8ab8",
  WEEKLY_REWARDS: "#ffd27a",
  RAID: "#68c7ff",
  PREDICTION: "#c084fc",
  OTHER: "#94a3b8",
};

const state = {
  data: null,
  lang: "en",
  activeTab: "overview",
  sourceMode: "session",
  channelFilter: "all",
  channelSort: "status",
  channelQuery: "",
  logLevel: "ALL",
  logQuery: "",
  eventSource: null,
  logTimer: null,
};

function t() {
  return I18N[state.lang] || I18N.en;
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[ch]);
}

function fmtNum(n) {
  return Math.round(Number(n || 0)).toLocaleString(t().locale);
}

function fmtCompact(n) {
  const num = Number(n || 0);
  const abs = Math.abs(num);
  if (abs >= 1_000_000) return `${(num / 1_000_000).toFixed(2)}M`;
  if (abs >= 10_000) return `${(num / 1_000).toFixed(1)}k`;
  return fmtNum(num);
}

function fmtUptime(seconds) {
  const u = t().units;
  const s = Math.max(0, Math.floor(seconds || 0));
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  if (d > 0) return `${d}${u.d} ${h}${u.h}`;
  if (h > 0) return `${h}${u.h} ${m}${u.m}`;
  if (m > 0) return `${m}${u.m} ${sec}${u.s}`;
  return `${sec}${u.s}`;
}

function applyLanguage(lang) {
  state.lang = lang === "uk" ? "uk" : "en";
  localStorage.setItem("tm-lang", state.lang);
  document.documentElement.lang = state.lang;
  document.title = t().pageTitle;
  document.getElementById("lang-toggle").textContent = state.lang.toUpperCase();

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (typeof t()[key] === "string") el.textContent = t()[key];
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    const key = el.dataset.i18nPlaceholder;
    if (typeof t()[key] === "string") el.placeholder = t()[key];
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    const key = el.dataset.i18nTitle;
    if (typeof t()[key] === "string") el.title = t()[key];
  });

  if (state.data) renderAll(state.data);
}

function initLanguage() {
  const saved = localStorage.getItem("tm-lang");
  const initial = saved || (navigator.language?.toLowerCase().startsWith("uk") ? "uk" : "en");
  applyLanguage(initial);
  document.getElementById("lang-toggle").addEventListener("click", () => {
    applyLanguage(state.lang === "en" ? "uk" : "en");
  });
}

function initTheme() {
  const saved = localStorage.getItem("tm-theme") || "dark";
  applyTheme(saved);
  document.getElementById("theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    localStorage.setItem("tm-theme", next);
  });
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  document.getElementById("theme-icon-sun").hidden = theme !== "dark";
  document.getElementById("theme-icon-moon").hidden = theme === "dark";
}

function initTabs() {
  document.querySelectorAll(".nav-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.tab;
      state.activeTab = tab;
      document.querySelectorAll(".nav-pill").forEach((b) => {
        const active = b.dataset.tab === tab;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", active ? "true" : "false");
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.classList.toggle("active", panel.id === `tab-${tab}`);
      });
      if (tab === "logs") fetchLogs();
    });
  });
}

function initControls() {
  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.sourceMode = btn.dataset.sourceMode;
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      renderSources();
    });
  });

  document.getElementById("channel-search").addEventListener("input", (e) => {
    state.channelQuery = e.target.value.trim().toLowerCase();
    renderChannels();
  });

  document.getElementById("channel-sort").addEventListener("change", (e) => {
    state.channelSort = e.target.value;
    renderChannels();
  });

  document.querySelectorAll("#channel-filters .filter-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.channelFilter = btn.dataset.filter;
      document.querySelectorAll("#channel-filters .filter-chip").forEach((b) => b.classList.toggle("active", b === btn));
      renderChannels();
    });
  });

  document.getElementById("log-search").addEventListener("input", (e) => {
    state.logQuery = e.target.value.trim();
    fetchLogs();
  });

  document.querySelectorAll("#log-levels .filter-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.logLevel = btn.dataset.level;
      document.querySelectorAll("#log-levels .filter-chip").forEach((b) => b.classList.toggle("active", b === btn));
      fetchLogs();
    });
  });

  document.getElementById("log-refresh-btn").addEventListener("click", fetchLogs);
}

function renderAll(data) {
  state.data = data;
  renderHeader(data.meta);
  renderKPIs(data.meta, data.predictions);
  renderWatching(data.watching);
  renderDailyChart(data.daily_chart);
  renderSparkline(data.hourly_chart);
  renderSources();
  renderEvents(data.events);
  renderChannels();
  renderPredictionsAndDrops(data.predictions, data.drops);
}

function renderHeader(meta) {
  document.getElementById("meta-username").textContent = meta.username || "—";
  document.getElementById("meta-fork").textContent = `${meta.fork} v${meta.version}`;
  document.getElementById("meta-transport").textContent = meta.use_hermes ? "Hermes WS" : "PubSub WS";
  document.getElementById("meta-uptime").textContent = fmtUptime(meta.uptime_seconds);
  document.getElementById("live-sync-label").textContent = t().updatedAt(meta.updated_at || "—");
  document.getElementById("nav-channels-badge").textContent = String(meta.total_streamers || 0);

  const pill = document.getElementById("status-pill");
  pill.className = `status-pill status-${meta.status || "starting"}`;
  document.getElementById("status-label").textContent = t().statusLabels[meta.status] || meta.status;
}

function renderKPIs(meta, preds) {
  document.getElementById("kpi-total-balance").textContent = fmtCompact(meta.total_balance);
  document.getElementById("kpi-session-gain").textContent = t().sessionGain(fmtNum(meta.session_gained));
  document.getElementById("kpi-today-gained").textContent = fmtNum(meta.today_gained);
  document.getElementById("kpi-rate").textContent = t().ratePerHour(fmtNum(meta.points_per_hour));
  document.getElementById("kpi-watching-count").textContent = String(meta.watching_count || 0);
  document.getElementById("kpi-online-summary").textContent = t().onlineSummary(meta.online_count || 0, meta.total_streamers || 0);
  document.getElementById("kpi-win-rate").textContent = `${preds.win_rate || 0}%`;
  const sign = preds.net > 0 ? "+" : "";
  document.getElementById("kpi-pred-net").textContent = t().predNetBets(`${sign}${fmtNum(preds.net)}`, preds.total || 0);
}

function renderWatching(watching) {
  const grid = document.getElementById("watching-grid");
  if (!watching || watching.length === 0) {
    grid.innerHTML = `<div class="empty-card">${esc(t().emptyWatching)}</div>`;
    return;
  }

  grid.innerHTML = watching.map((s) => {
    const chips = [];
    if (s.game) chips.push(`<span class="tonal-pill accent">${esc(s.game)}</span>`);
    if (s.viewers) chips.push(`<span class="tonal-pill">${esc(t().viewers(fmtNum(s.viewers)))}</span>`);
    chips.push(`<span class="tonal-pill mint">${fmtCompact(s.channel_points)} ${esc(t().pointsWord)}</span>`);
    if (s.session_gained > 0) chips.push(`<span class="tonal-pill mint">+${fmtNum(s.session_gained)}</span>`);
    if (s.watch_streak_missing) chips.push(`<span class="tonal-pill rose">${esc(t().badgeStreakActive)}</span>`);
    if (s.multiplier > 1) chips.push(`<span class="tonal-pill amber">x${s.multiplier}</span>`);

    return `
      <article class="watch-card">
        <div class="watch-top">
          <a class="watch-name" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.username)}</a>
          <span class="live-tag"><span class="pulse-dot"></span>LIVE • ${s.minute_watched} ${esc(t().minutesShort)}</span>
        </div>
        <p class="watch-title">${esc(s.title || t().untitledStream)}</p>
        <div class="watch-chips">${chips.join("")}</div>
      </article>
    `;
  }).join("");
}

function renderDailyChart(daily) {
  const container = document.getElementById("daily-chart");
  if (!daily || daily.length === 0) {
    container.innerHTML = "";
    return;
  }
  const maxVal = Math.max(...daily.map((d) => d.total), 100);
  const tooltip = document.getElementById("chart-tooltip");

  container.innerHTML = daily.map((d, idx) => {
    const pct = d.total > 0 ? Math.max(6, Math.round((d.total / maxVal) * 100)) : 3;
    const isToday = idx === daily.length - 1;
    return `
      <div class="bar-col ${isToday ? "is-today" : ""}" data-date="${esc(d.date)}" data-label="${esc(d.label)}" data-total="${d.total}">
        <div class="bar-track">
          <div class="bar-fill" style="height:${pct}%"></div>
        </div>
        <span class="bar-label">${esc(d.label)}</span>
      </div>
    `;
  }).join("");

  container.querySelectorAll(".bar-col").forEach((col) => {
    col.addEventListener("mouseenter", (e) => {
      tooltip.hidden = false;
      tooltip.textContent = `${col.dataset.label}: +${fmtNum(col.dataset.total)} ${t().pointsWord}`;
      positionTooltip(e);
    });
    col.addEventListener("mousemove", positionTooltip);
    col.addEventListener("mouseleave", () => { tooltip.hidden = true; });
  });
}

function positionTooltip(e) {
  const tooltip = document.getElementById("chart-tooltip");
  tooltip.style.left = `${Math.min(e.clientX + 14, window.innerWidth - 180)}px`;
  tooltip.style.top = `${Math.max(12, e.clientY - 38)}px`;
}

function renderSparkline(hourly) {
  const svg = document.getElementById("hourly-sparkline");
  if (!hourly || hourly.length === 0) {
    svg.innerHTML = "";
    return;
  }
  const w = 120;
  const h = 34;
  const maxVal = Math.max(...hourly.map((x) => x.points), 10);
  const step = w / Math.max(hourly.length - 1, 1);
  const pts = hourly.map((x, i) => {
    const px = i * step;
    const py = h - 4 - (x.points / maxVal) * (h - 8);
    return `${px.toFixed(1)},${py.toFixed(1)}`;
  });
  const area = `0,${h} ${pts.join(" ")} ${w},${h}`;
  svg.innerHTML = `
    <polygon points="${area}" fill="rgba(124,234,184,0.18)"/>
    <polyline points="${pts.join(" ")}" fill="none" stroke="#7ceab8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
  `;
}

function renderSources() {
  if (!state.data) return;
  const bucket = state.data.sources?.[state.sourceMode] || {};
  const labels = t().sources;
  const entries = Object.entries(SOURCE_COLORS).map(([key, color]) => ({
    key,
    color,
    label: labels[key] || key,
    value: Number(bucket[key] || 0),
  }));
  const total = entries.reduce((acc, e) => acc + e.value, 0);

  const bar = document.getElementById("source-bar");
  const legend = document.getElementById("source-legend");

  if (total <= 0) {
    bar.innerHTML = `<div class="source-seg" style="width:100%;background:rgba(148,163,184,0.2)"></div>`;
  } else {
    bar.innerHTML = entries
      .filter((e) => e.value > 0)
      .map((e) => `<div class="source-seg" style="width:${(e.value / total) * 100}%;background:${e.color}" title="${esc(e.label)}: ${fmtNum(e.value)}"></div>`)
      .join("");
  }

  legend.innerHTML = entries
    .filter((e) => e.value > 0 || ["WATCH", "CLAIM", "WATCH_STREAK", "WEEKLY_REWARDS"].includes(e.key))
    .map((e) => `
      <div class="legend-item">
        <span class="legend-left"><span class="legend-swatch" style="background:${e.color}"></span>${esc(e.label)}</span>
        <span class="mono">${fmtNum(e.value)}</span>
      </div>
    `).join("");
}

function renderEvents(events) {
  const feed = document.getElementById("events-feed");
  document.getElementById("events-count-pill").textContent = t().eventsCount(events?.length || 0);
  if (!events || events.length === 0) {
    feed.innerHTML = `<div class="empty-inline">${esc(t().emptyEvents)}</div>`;
    return;
  }
  feed.innerHTML = events.slice(0, 40).map((ev) => `
    <div class="event-row">
      <div class="event-left">
        <span class="event-dot tone-${esc(ev.tone || "neutral")}"></span>
        <div style="min-width:0">
          <div class="event-title">${esc(ev.title)}</div>
          ${ev.detail ? `<div class="event-detail">${esc(ev.detail)}</div>` : ""}
        </div>
      </div>
      <div class="event-meta">
        ${ev.streamer ? `<span class="tonal-pill">${esc(ev.streamer)}</span>` : ""}
        <span class="mono">${esc(ev.time)}</span>
      </div>
    </div>
  `).join("");
}

function renderChannels() {
  if (!state.data) return;
  let items = [...(state.data.streamers || [])];

  if (state.channelQuery) {
    const q = state.channelQuery;
    items = items.filter((s) =>
      s.username.toLowerCase().includes(q) ||
      (s.game || "").toLowerCase().includes(q) ||
      (s.title || "").toLowerCase().includes(q)
    );
  }

  if (state.channelFilter === "watching") items = items.filter((s) => s.status === "watching");
  else if (state.channelFilter === "online") items = items.filter((s) => s.status !== "offline");
  else if (state.channelFilter === "streak") items = items.filter((s) => s.watch_streak_missing || s.needs_streak_recovery);
  else if (state.channelFilter === "weekly") items = items.filter((s) => s.weekly_rewards_missing);

  const statusRank = { watching: 0, online: 1, offline: 2 };
  items.sort((a, b) => {
    if (state.channelSort === "points") return b.channel_points - a.channel_points;
    if (state.channelSort === "gained") return b.session_gained - a.session_gained;
    if (state.channelSort === "name") return a.username.localeCompare(b.username);
    return (statusRank[a.status] - statusRank[b.status]) || (b.channel_points - a.channel_points);
  });

  const tbody = document.getElementById("channels-tbody");
  if (items.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6"><div class="empty-inline">${esc(t().emptyChannelsFilter)}</div></td></tr>`;
    return;
  }

  tbody.innerHTML = items.map((s) => {
    const statusPill = s.status === "watching"
      ? `<span class="tonal-pill mint">${esc(t().statusWatching)}</span>`
      : s.status === "online"
        ? `<span class="tonal-pill accent">${esc(t().statusOnline)}</span>`
        : `<span class="tonal-pill">${esc(t().statusOffline)}</span>`;

    const badges = [];
    if (s.watch_streak_missing) badges.push(`<span class="tonal-pill rose">${esc(t().badgeStreak)}</span>`);
    if (s.needs_streak_recovery) badges.push(`<span class="tonal-pill amber">${esc(t().badgeRecovery)}</span>`);
    if (s.weekly_rewards_missing) badges.push(`<span class="tonal-pill accent">${esc(t().badgeWeekly)}</span>`);
    if (s.multiplier > 1) badges.push(`<span class="tonal-pill amber">x${s.multiplier}</span>`);

    const gainClass = s.session_gained > 0 ? "color:var(--mint)" : "color:var(--text-dim)";
    const gainText = s.session_gained > 0 ? `+${fmtNum(s.session_gained)}` : "0";

    return `
      <tr>
        <td><a class="channel-link" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.username)}</a></td>
        <td>${statusPill}</td>
        <td>
          ${s.game ? `<div class="stream-cell-game">${esc(s.game)}${s.viewers ? ` • ${fmtNum(s.viewers)}` : ""}</div>` : `<span style="color:var(--text-dim)">—</span>`}
          ${s.title ? `<div class="stream-cell-title" title="${esc(s.title)}">${esc(s.title)}</div>` : ""}
        </td>
        <td class="num mono">${fmtNum(s.channel_points)}</td>
        <td class="num mono" style="${gainClass}">${gainText}</td>
        <td><div class="badges-cell">${badges.join("")}</div></td>
      </tr>
    `;
  }).join("");
}

function renderPredictionsAndDrops(preds, drops) {
  document.getElementById("pred-wagered").textContent = fmtCompact(preds.wagered);
  document.getElementById("pred-won").textContent = fmtCompact(preds.won);
  const netSign = preds.net > 0 ? "+" : "";
  document.getElementById("pred-net-badge").textContent = t().predNet(`${netSign}${fmtNum(preds.net)}`);
  document.getElementById("pred-wins").textContent = String(preds.wins || 0);
  document.getElementById("pred-losses").textContent = String(preds.losses || 0);
  document.getElementById("pred-refunds").textContent = t().predRefunds(preds.refunds || 0);

  const activeDrops = drops?.active || [];
  const claimedDrops = drops?.claimed || [];
  document.getElementById("drops-active-count").textContent = String(activeDrops.length);
  document.getElementById("drops-claimed-count").textContent = t().dropsClaimed(claimedDrops.length);

  const predsList = document.getElementById("predictions-list");
  if (!preds.recent || preds.recent.length === 0) {
    predsList.innerHTML = `<div class="empty-inline">${esc(t().emptyPreds)}</div>`;
  } else {
    predsList.innerHTML = preds.recent.slice(0, 25).map((b) => {
      const pillClass = b.outcome === "WIN" ? "mint" : b.outcome === "LOSE" ? "rose" : b.outcome === "PENDING" ? "accent" : "";
      const deltaStr = b.outcome === "PENDING" ? `${fmtNum(b.amount)}` : `${b.delta > 0 ? "+" : ""}${fmtNum(b.delta)}`;
      return `
        <div class="stack-item">
          <div class="stack-top">
            <span>${esc(b.streamer)} • ${esc(b.time)}</span>
            <span class="tonal-pill ${pillClass}">${esc(b.outcome)} ${deltaStr}</span>
          </div>
          <div class="stack-sub">${esc(b.title)}</div>
        </div>
      `;
    }).join("");
  }

  const activeEl = document.getElementById("drops-active-list");
  if (activeDrops.length === 0) {
    activeEl.innerHTML = `<div class="empty-inline">${esc(t().emptyDropsActive)}</div>`;
  } else {
    activeEl.innerHTML = activeDrops.map((d) => `
      <div class="stack-item">
        <div class="stack-top">
          <span>${esc(d.name)}</span>
          <span class="tonal-pill mint mono">${d.current_minutes}/${d.required_minutes} ${esc(t().minutesShort)} (${d.percentage}%)</span>
        </div>
        <div class="stack-sub">${esc(d.benefit || "")}${d.streamer ? ` • ${esc(d.streamer)}` : ""}</div>
        <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, d.percentage)}%"></div></div>
      </div>
    `).join("");
  }

  const claimedEl = document.getElementById("drops-claimed-list");
  if (claimedDrops.length === 0) {
    claimedEl.innerHTML = `<div class="empty-inline">${esc(t().emptyDropsClaimed)}</div>`;
  } else {
    claimedEl.innerHTML = claimedDrops.slice(0, 20).map((d) => `
      <div class="stack-item">
        <div class="stack-top">
          <span>${esc(d.name)}</span>
          <span class="tonal-pill">${esc(d.claimed_at)}</span>
        </div>
        <div class="stack-sub">${esc(d.benefit || "")}</div>
      </div>
    `).join("");
  }
}

async function fetchLogs() {
  const viewer = document.getElementById("logs-viewer");
  const params = new URLSearchParams({
    tail: "220",
    level: state.logLevel,
    q: state.logQuery,
  });
  try {
    const res = await fetch(`/api/logs?${params}`);
    const data = await res.json();
    const kb = ((data.total_bytes || 0) / 1024).toFixed(1);
    document.getElementById("log-size-pill").textContent = `${kb} KB`;
    viewer.textContent = (data.lines || []).length > 0
      ? data.lines.join("\n")
      : t().logsEmpty;
    viewer.scrollTop = viewer.scrollHeight;
  } catch (err) {
    viewer.textContent = t().logsError(err.message);
  }
}

async function fetchStateFallback() {
  try {
    const res = await fetch("/api/state");
    if (res.ok) renderAll(await res.json());
  } catch (_) {}
}

function connectStream() {
  if (state.eventSource) state.eventSource.close();
  const es = new EventSource("/api/stream");
  state.eventSource = es;
  es.onmessage = (event) => {
    try {
      renderAll(JSON.parse(event.data));
    } catch (_) {}
  };
  es.onerror = () => {
    es.close();
    setTimeout(connectStream, 4000);
  };
}

initTheme();
initLanguage();
initTabs();
initControls();
fetchStateFallback();
connectStream();
state.logTimer = setInterval(() => {
  if (state.activeTab === "logs") fetchLogs();
}, 4000);
