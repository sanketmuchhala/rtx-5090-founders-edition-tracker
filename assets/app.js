(() => {
  "use strict";

  // Fallback data in case fetch is unavailable (e.g., file:// preview)
  const FALLBACK_CHECK = {
    last_checked: "2026-12-07T11:50:00-07:00",
    best_buy: "sold_out",
    nvidia: "sold_out",
    price_best_buy_usd: 1999.99,
    price_nvidia_usd: 1999.0,
    source: "github-action",
  };

  // Live Railway backend (public domain — NOT the .railway.internal
  // address, which is only reachable inside Railway's private network
  // and cannot be reached by GitHub Pages visitors).
  const API_BASE = "https://rtx-5090-founders-edition-tracker-production.up.railway.app";
  const API_ENABLED = true;

  // Fetch JSON with a timeout so a dead/slow API falls back quickly.
  async function fetchJSON(url, timeoutMs = 8000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const resp = await fetch(url, { cache: "no-store", signal: controller.signal });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      return await resp.json();
    } finally {
      clearTimeout(timer);
    }
  }

  // Normalise an API list response to the shape parseCSV produces:
  // an array of objects whose values are all strings. The API coerces
  // numbers (event_flag 1, bestbuy_in_stock 0) and nulls, but the
  // renderers below do strict string comparisons (r.event_flag === "1"),
  // so without this the heatmap/restock rendering would silently break.
  function apiRows(payload) {
    const rows = Array.isArray(payload) ? payload : payload?.rows || payload?.items || [];
    if (!Array.isArray(rows)) return [];
    return rows.map((row) => {
      const obj = {};
      for (const [k, v] of Object.entries(row)) obj[k] = v == null ? "" : String(v);
      return obj;
    });
  }

  // Show where the live status came from. Only touches #api-source;
  // #check-source is set by renderCheckStatus to data.source.
  function setApiSource(viaApi) {
    state.apiUsed = viaApi;
    const el = document.getElementById("api-source");
    if (el) el.textContent = viaApi ? "Live via Railway API" : "Local data (API unreachable)";
  }

  const FALLBACK_RESTOCKS = [
    {
      event_id: "E05-BB",
      date: "2026-09-16",
      end_date: "",
      weekday: "Wednesday",
      retailer: "Best Buy",
      price_usd: "1999.99",
      availability_duration: "brief (Sold Out -> Add to Cart, then sold out again)",
      source_url: "https://monity.ai/guides/rtx-5090-restock-alerts/",
      confidence: "reported",
      event_type: "restock",
      notes: "Monity page monitor caught Best Buy RTX 5090 page change from Sold Out to Add to Cart on Sep 16, 2026.",
    },
    {
      event_id: "E04-NV",
      date: "2026-08-06",
      end_date: "2026-08-09",
      weekday: "Thursday",
      retailer: "NVIDIA (QuakeCon 2026, in-person)",
      price_usd: "1999.0",
      availability_duration: "Aug 6-9, while supplies last",
      source_url: "https://www.pcguide.com/news/nvidia-is-selling-rtx-50-series-gpus-for-msrp-during-quakecon-2026-or-you-could-win-one-for-free/",
      confidence: "confirmed",
      event_type: "event_sale",
      notes: "Verified Priority Access IRL at QuakeCon 2026, Gaylord Texan, Grapevine TX. In-person over-the-counter MSRP sale.",
    },
    {
      event_id: "E03-BB",
      date: "2025-04-17",
      end_date: "",
      weekday: "Thursday",
      retailer: "Best Buy",
      price_usd: "1999.99",
      availability_duration: "minutes (sold out in queue)",
      source_url: "https://hardforum.com/threads/h-stock-alerts-tips-tears-2025.2005068/page-213",
      confidence: "confirmed",
      event_type: "restock",
      notes: "Best Buy morning FE drop corroborated by HardForum + Best Buy Q&A; no HotStock alert fired.",
    },
    {
      event_id: "E02-NV",
      date: "2025-02-20",
      end_date: "",
      weekday: "Thursday",
      retailer: "NVIDIA Marketplace",
      price_usd: "1999.0",
      availability_duration: "enrollment window",
      source_url: "http://blog.rottenwifi.com/nvidias-rtx-50-series-verified-priority-access-is-real-but-u-s-availability-needs-a-date-check/",
      confidence: "confirmed",
      event_type: "vpa_enrollment",
      notes: "Verified Priority Access US enrollment opened (invite-only, not a public restock).",
    },
    {
      event_id: "E01-NV",
      date: "2025-01-30",
      end_date: "",
      weekday: "Thursday",
      retailer: "NVIDIA Marketplace",
      price_usd: "1999.0",
      availability_duration: "minutes (<1 hour)",
      source_url: "https://www.polygon.com/news/518422/nvidia-rtx-geforce-5080-5090-graphics-cards-sold-out",
      confidence: "confirmed",
      event_type: "launch",
      notes: "Launch day, 6am PT / 9am ET. Sold out within minutes.",
    },
    {
      event_id: "E01-BB",
      date: "2025-01-30",
      end_date: "",
      weekday: "Thursday",
      retailer: "Best Buy",
      price_usd: "1999.99",
      availability_duration: "minutes (<1 hour)",
      source_url: "https://www.polygon.com/news/518422/nvidia-rtx-geforce-5080-5090-graphics-cards-sold-out",
      confidence: "confirmed",
      event_type: "launch",
      notes: "Launch day. Sold out within minutes across major US retailers.",
    },
  ];

  // Forecast-v2 smoothed weekday rates (Beta(0.1) smoothing; see docs/forecast.md).
  // Fallback chart only — the live forecast CSV is authoritative.
  const WEEKDAY_RATES = [
    { short: "Mon", name: "Monday", hits: 0, total: 97, prob: 0.001 },
    { short: "Tue", name: "Tuesday", hits: 0, total: 96, prob: 0.001 },
    { short: "Wed", name: "Wednesday", hits: 1, total: 96, prob: 0.0114 },
    { short: "Thu", name: "Thursday", hits: 3, total: 97, prob: 0.0319, peak: true },
    { short: "Fri", name: "Friday", hits: 1, total: 97, prob: 0.0113 },
    { short: "Sat", name: "Saturday", hits: 1, total: 97, prob: 0.0113 },
    { short: "Sun", name: "Sunday", hits: 1, total: 97, prob: 0.0113 },
  ];

  const state = {
    lastCheck: null,
    restocks: FALLBACK_RESTOCKS,
    forecast: [],
    daily: [],
    activeFilter: "all",
    soundEnabled: false,
    notifyEnabled: false,
    lastAlertedKey: "",
    apiUsed: false,
    pollIntervalSec: 60,
    pollRemainingSec: 60,
  };

  // RFC-4180 CSV parser
  function parseCSV(text) {
    const rows = [];
    let row = [];
    let field = "";
    let inQuotes = false;

    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      const next = text[i + 1];
      if (inQuotes) {
        if (ch === '"' && next === '"') {
          field += '"';
          i++;
        } else if (ch === '"') {
          inQuotes = false;
        } else {
          field += ch;
        }
      } else {
        if (ch === '"') {
          inQuotes = true;
        } else if (ch === ",") {
          row.push(field);
          field = "";
        } else if (ch === "\n") {
          row.push(field.replace(/\r$/, ""));
          if (row.some((cell) => cell.length > 0)) rows.push(row);
          row = [];
          field = "";
        } else {
          field += ch;
        }
      }
    }
    if (field.length > 0 || row.length > 0) {
      row.push(field.replace(/\r$/, ""));
      if (row.some((cell) => cell.length > 0)) rows.push(row);
    }
    if (rows.length < 2) return [];
    const headers = rows[0].map((h) => h.trim());
    return rows.slice(1).map((r) => {
      const obj = {};
      headers.forEach((h, idx) => {
        obj[h] = (r[idx] || "").trim();
      });
      return obj;
    });
  }

  function escapeHTML(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatUSD(val, fallback) {
    const num = Number(val);
    if (!Number.isFinite(num)) return fallback;
    return num.toLocaleString("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  function formatTimestamp(iso) {
    if (!iso) return { exact: "Unknown", relative: "—" };
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return { exact: iso, relative: "—" };

    const exact = date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZoneName: "short",
    });

    const diffMs = Date.now() - date.getTime();
    let relative;
    if (diffMs < 0) {
      relative = "just now";
    } else if (diffMs < 60_000) {
      relative = `${Math.max(1, Math.floor(diffMs / 1000))}s ago`;
    } else if (diffMs < 3_600_000) {
      relative = `${Math.floor(diffMs / 60_000)}m ago`;
    } else if (diffMs < 86_400_000) {
      const h = Math.floor(diffMs / 3_600_000);
      const m = Math.floor((diffMs % 3_600_000) / 60_000);
      relative = `${h}h ${m}m ago`;
    } else {
      relative = `${Math.floor(diffMs / 86_400_000)}d ago`;
    }
    return { exact, relative };
  }

  function daysBetween(dateStr, refDate = new Date()) {
    const parsed = new Date(`${dateStr}T12:00:00Z`);
    if (Number.isNaN(parsed.getTime())) return null;
    const diff = Math.floor((refDate.getTime() - parsed.getTime()) / 86_400_000);
    return Math.max(0, diff);
  }

  function showToast(msg) {
    const toast = document.getElementById("toast");
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add("show");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => toast.classList.remove("show"), 2600);
  }

  function playAlertTone(isStockAlert = false) {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const notes = isStockAlert ? [880, 1174.66, 1567.98] : [660, 880];
      notes.forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = isStockAlert ? "triangle" : "sine";
        osc.frequency.value = freq;
        const t = ctx.currentTime + i * 0.11;
        gain.gain.setValueAtTime(0.001, t);
        gain.gain.exponentialRampToValueAtTime(0.14, t + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + 0.24);
      });
    } catch {
      // Ignore Web Audio errors when autoplay is blocked
    }
  }

  function maybeFireStockAlert(data) {
    const inStockRetailers = [];
    if (data.best_buy === "in_stock") inStockRetailers.push("Best Buy ($1,999.99)");
    if (data.nvidia === "in_stock") inStockRetailers.push("NVIDIA Marketplace ($1,999.00)");
    if (!inStockRetailers.length) return;

    const alertKey = `${data.last_checked}:${inStockRetailers.join(",")}`;
    if (state.lastAlertedKey === alertKey) return;
    state.lastAlertedKey = alertKey;

    if (state.soundEnabled) playAlertTone(true);
    if (state.notifyEnabled && "Notification" in window && Notification.permission === "granted") {
      new Notification("RTX 5090 FE IN STOCK AT MSRP!", {
        body: `Detected at: ${inStockRetailers.join(" & ")}`,
      });
    }
  }

  function applyRetailerStatus(prefix, status, priceVal, fallbackPrice) {
    const card = document.getElementById(`${prefix}-card`);
    const badge = document.getElementById(`${prefix}-status`);
    const priceEl = document.getElementById(`${prefix}-price`);
    const cta = document.getElementById(`${prefix}-cta`);

    if (priceEl) priceEl.textContent = formatUSD(priceVal, fallbackPrice);
    if (!card || !badge) return;

    card.classList.remove("is-instock", "is-unknown");
    badge.classList.remove("status-soldout", "status-instock", "status-unknown");

    if (status === "in_stock") {
      card.classList.add("is-instock");
      badge.classList.add("status-instock");
      badge.innerHTML = `<span class="dot"></span>IN STOCK`;
      if (cta) {
        cta.classList.add("btn-buy-now");
        cta.textContent = "BUY NOW AT MSRP ↗";
      }
    } else if (status === "unknown") {
      card.classList.add("is-unknown");
      badge.classList.add("status-unknown");
      badge.innerHTML = `<span class="dot"></span>UNKNOWN`;
      if (cta) {
        cta.classList.remove("btn-buy-now");
        cta.textContent = cta.dataset.defaultLabel || "Check Retailer Page ↗";
      }
    } else {
      badge.classList.add("status-soldout");
      badge.innerHTML = `<span class="dot"></span>SOLD OUT`;
      if (cta) {
        cta.classList.remove("btn-buy-now");
        cta.textContent = cta.dataset.defaultLabel || "Open Retailer Page ↗";
      }
    }
  }

  function renderCheckStatus(data) {
    state.lastCheck = data;
    applyRetailerStatus("bb", data.best_buy, data.price_best_buy_usd, "$1,999.99");
    applyRetailerStatus("nv", data.nvidia, data.price_nvidia_usd, "$1,999.00");

    const banner = document.getElementById("global-banner");
    const bannerTitle = document.getElementById("banner-title");
    const bannerSub = document.getElementById("banner-sub");
    const bannerIcon = document.getElementById("banner-icon");
    const ts = formatTimestamp(data.last_checked);

    const checkedEl = document.getElementById("last-checked");
    const checkedRelEl = document.getElementById("last-checked-rel");
    const sourceEl = document.getElementById("check-source");
    if (checkedEl) checkedEl.textContent = ts.exact;
    if (checkedRelEl) checkedRelEl.textContent = ts.relative;
    if (sourceEl) sourceEl.textContent = data.source || "github-action";

    const anyInStock = data.best_buy === "in_stock" || data.nvidia === "in_stock";
    const anyUnknown = data.best_buy === "unknown" || data.nvidia === "unknown";

    if (banner) {
      banner.classList.remove("state-instock", "state-unknown");
      if (anyInStock) {
        banner.classList.add("state-instock");
        const where = [
          data.best_buy === "in_stock" ? "Best Buy ($1,999.99)" : null,
          data.nvidia === "in_stock" ? "NVIDIA Marketplace ($1,999.00)" : null,
        ].filter(Boolean).join(" & ");
        bannerTitle.textContent = `IN STOCK DETECTED — ${where}`;
        bannerSub.textContent = "Add to Cart at MSRP detected by automated monitor. Verify on retailer page immediately.";
        if (bannerIcon) bannerIcon.textContent = "⚡";
        document.title = "🟢 IN STOCK — RTX 5090 FE Tracker";
      } else if (anyUnknown) {
        banner.classList.add("state-unknown");
        bannerTitle.textContent = "No MSRP Stock Confirmed — Partial Check Warning";
        bannerSub.textContent = "At least one retailer returned an ambiguous or bot-blocked response; no false restock recorded.";
        if (bannerIcon) bannerIcon.textContent = "!";
        document.title = "RTX 5090 Founders Edition Tracker — $1,999 MSRP";
      } else {
        bannerTitle.textContent = "All Official MSRP Retailers Currently Sold Out";
        bannerSub.textContent = "Monitoring Best Buy (SKU 6614151) & NVIDIA Marketplace every 15 minutes via GitHub Actions.";
        if (bannerIcon) bannerIcon.textContent = "●";
        document.title = "RTX 5090 Founders Edition Tracker — $1,999 MSRP";
      }
    }

    maybeFireStockAlert(data);
  }

  function updateCountdowns() {
    // Next 15-minute cron tick (:00, :15, :30, :45)
    const now = new Date();
    const mins = now.getMinutes();
    const secs = now.getSeconds();
    const nextQuarterMin = (Math.floor(mins / 15) + 1) * 15;
    let remainingSec = (nextQuarterMin - mins) * 60 - secs;
    if (remainingSec < 0) remainingSec = 0;
    const mm = String(Math.floor(remainingSec / 60)).padStart(2, "0");
    const ss = String(remainingSec % 60).padStart(2, "0");
    const nextCronEl = document.getElementById("next-cron");
    if (nextCronEl) nextCronEl.textContent = `${mm}:${ss}`;

    // Relative time refresh
    if (state.lastCheck?.last_checked) {
      const ts = formatTimestamp(state.lastCheck.last_checked);
      const rel = document.getElementById("last-checked-rel");
      if (rel) rel.textContent = ts.relative;
    }

    // Auto-poll UI refresh countdown
    state.pollRemainingSec -= 1;
    if (state.pollRemainingSec <= 0) {
      state.pollRemainingSec = state.pollIntervalSec;
      loadLastCheck(false);
    }
    const pollEl = document.getElementById("poll-countdown");
    if (pollEl) pollEl.textContent = `${state.pollRemainingSec}s`;
  }

  function renderWeekdayBars() {
    const container = document.getElementById("weekday-bars");
    if (!container) return;
    const maxProb = Math.max(...WEEKDAY_RATES.map((d) => d.prob), 0.031);
    container.innerHTML = WEEKDAY_RATES.map((d) => {
      const width = maxProb > 0 ? Math.round((d.prob / maxProb) * 100) : 0;
      return `
        <div class="weekday-row ${d.peak ? "is-peak" : ""}">
          <span class="weekday-name">${d.short}</span>
          <div class="weekday-track">
            <div class="weekday-bar" style="width:${width}%"></div>
          </div>
          <span class="weekday-pct">${(d.prob * 100).toFixed(1)}%</span>
        </div>
      `;
    }).join("");
  }

  function renderForecastChart(rows) {
    const barsEl = document.getElementById("forecast-bars");
    const readoutEl = document.getElementById("forecast-readout");
    const startLabel = document.getElementById("axis-start");
    const midLabel = document.getElementById("axis-mid");
    const endLabel = document.getElementById("axis-end");
    if (!barsEl || !rows.length) return;

    const maxP = Math.max(...rows.map((r) => Number(r.baseline_daily_prob) || 0), 0.031);

    if (startLabel) startLabel.textContent = rows[0].date;
    if (midLabel) midLabel.textContent = rows[Math.floor(rows.length / 2)].date;
    if (endLabel) endLabel.textContent = rows[rows.length - 1].date;

    const selectDay = (idx) => {
      const r = rows[idx];
      if (!r || !readoutEl) return;
      const basePct = (Number(r.baseline_daily_prob) * 100).toFixed(2);
      const tfmPct = (Number(r.timesfm_daily_prob) * 100).toFixed(2);
      const isPeak = Number(r.baseline_daily_prob) >= 0.03;
      readoutEl.innerHTML = `
        <span><strong>${escapeHTML(r.weekday)}, ${escapeHTML(r.date)}</strong>${isPeak ? " · Peak Thursday window" : ""}</span>
        <span>Baseline: <strong style="color:${isPeak ? "var(--nv-green-bright)" : "var(--text)"}">${basePct}%</strong> &nbsp;|&nbsp; TimesFM 2.5: <strong>${tfmPct}%</strong></span>
      `;
      barsEl.querySelectorAll(".bar-col").forEach((el, i) => {
        el.classList.toggle("is-active", i === idx);
      });
    };

    barsEl.innerHTML = rows
      .map((r, i) => {
        const p = Number(r.baseline_daily_prob) || 0;
        const pctHeight = p > 0 ? Math.max(12, Math.round((p / maxP) * 92)) : 2;
        const cls = p >= 0.03 ? "is-peak" : p > 0 ? "is-mid" : "is-zero";
        return `
          <div class="bar-col ${cls}" data-idx="${i}" tabindex="0" role="button"
               aria-label="${escapeHTML(r.date)} ${escapeHTML(r.weekday)}: ${(p * 100).toFixed(2)}% baseline probability">
            <div class="bar-fill" style="height:${pctHeight}%"></div>
          </div>
        `;
      })
      .join("");

    barsEl.querySelectorAll(".bar-col").forEach((col) => {
      const idx = Number(col.dataset.idx);
      col.addEventListener("mouseenter", () => selectDay(idx));
      col.addEventListener("focus", () => selectDay(idx));
      col.addEventListener("click", () => selectDay(idx));
    });

    // Default highlight: first Thursday peak
    const firstPeak = rows.findIndex((r) => Number(r.baseline_daily_prob) >= 0.03);
    selectDay(firstPeak >= 0 ? firstPeak : 0);
  }

  function renderHeatmap(rows) {
    const grid = document.getElementById("heatmap-grid");
    const hoverEl = document.getElementById("heatmap-hover");
    const countEl = document.getElementById("heatmap-count");
    if (!grid || !rows.length) return;

    const eventDays = rows.filter((r) => r.event_flag === "1").length;
    if (countEl) {
      countEl.textContent = `${rows.length} days tracked (${rows[0].date} → ${rows[rows.length - 1].date}) · ${eventDays} event days`;
    }

    const frag = document.createDocumentFragment();
    rows.forEach((r) => {
      const cell = document.createElement("div");
      const isDrop = r.event_flag === "1";
      const isSoldOut = !isDrop && (r.bestbuy_in_stock === "0" || r.nvidia_in_stock === "0");
      cell.className = `hm-cell ${isDrop ? "hm-drop" : isSoldOut ? "hm-soldout" : ""}`;
      cell.title = `${r.date} (${r.weekday})`;
      cell.addEventListener("mouseenter", () => {
        if (!hoverEl) return;
        const statusText = isDrop
          ? "VERIFIED DROP / EVENT"
          : isSoldOut
          ? "Confirmed Sold Out"
          : "Unobserved (unknown)";
        hoverEl.innerHTML = `<strong>${escapeHTML(r.date)}</strong> (${escapeHTML(r.weekday)}) — <span style="color:${isDrop ? "var(--nv-green-bright)" : isSoldOut ? "#fb7185" : "var(--text-muted)"}">${statusText}</span>`;
      });
      frag.appendChild(cell);
    });
    grid.innerHTML = "";
    grid.appendChild(frag);
  }

  function tagForType(type) {
    switch (type) {
      case "restock":
        return `<span class="tag tag-restock">Restock</span>`;
      case "launch":
        return `<span class="tag tag-launch">Launch</span>`;
      case "event_sale":
        return `<span class="tag tag-event">In-Person Event</span>`;
      case "vpa_enrollment":
        return `<span class="tag tag-vpa">VPA Enroll</span>`;
      default:
        return `<span class="tag tag-vpa">${escapeHTML(type || "Event")}</span>`;
    }
  }

  function renderRestocks() {
    const tbody = document.getElementById("restocks-tbody");
    if (!tbody) return;

    const sorted = [...state.restocks].sort((a, b) => (b.date || "").localeCompare(a.date || ""));

    // Update KPI & retailer last-drop telemetry
    const realDrops = sorted.filter((r) => r.event_type !== "vpa_enrollment");
    const lastDrop = realDrops[0];
    const lastBB = sorted.find((r) => /best buy/i.test(r.retailer) && r.event_type !== "vpa_enrollment");
    const lastNV = sorted.find((r) => /nvidia/i.test(r.retailer) && r.event_type !== "vpa_enrollment");

    const refDate = state.lastCheck?.last_checked ? new Date(state.lastCheck.last_checked) : new Date();

    if (lastDrop) {
      const days = daysBetween(lastDrop.date, refDate);
      const kpiDays = document.getElementById("kpi-days-since");
      const kpiDaysSub = document.getElementById("kpi-days-sub");
      if (kpiDays && days !== null) kpiDays.textContent = `${days}d`;
      if (kpiDaysSub) kpiDaysSub.textContent = `Last: ${lastDrop.date} (${lastDrop.retailer})`;
    }

    const uniqueDates = new Set(realDrops.map((r) => r.date)).size;
    const kpiCount = document.getElementById("kpi-drop-count");
    if (kpiCount) kpiCount.textContent = `${uniqueDates} dates`;

    if (lastBB) {
      const bbLastEl = document.getElementById("bb-last-drop");
      if (bbLastEl) bbLastEl.textContent = lastBB.date;
    }
    if (lastNV) {
      const nvLastEl = document.getElementById("nv-last-drop");
      if (nvLastEl) nvLastEl.textContent = lastNV.end_date ? `${lastNV.date}–${lastNV.end_date.slice(8)}` : lastNV.date;
    }

    // Apply active filter
    const filtered = sorted.filter((r) => {
      if (state.activeFilter === "bestbuy") return /best buy/i.test(r.retailer);
      if (state.activeFilter === "nvidia") return /nvidia/i.test(r.retailer);
      if (state.activeFilter === "online") return r.event_type === "restock" || r.event_type === "launch";
      return true;
    });

    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="5" style="color:var(--text-dim);text-align:center;padding:24px;">No events match this filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((r) => {
        const dateLabel = r.end_date ? `${r.date} → ${r.end_date}` : r.date;
        const dayShort = r.weekday ? r.weekday.slice(0, 3) : "";
        const priceStr = formatUSD(r.price_usd, "$1,999.00");
        const confClass = r.confidence === "confirmed" ? "tag-confirmed" : "tag-reported";
        const sourceLink = r.source_url
          ? `<a class="event-source" href="${escapeHTML(r.source_url)}" target="_blank" rel="noopener noreferrer">Source evidence ↗</a>`
          : "";
        return `
          <tr>
            <td class="mono" style="white-space:nowrap;">
              <div><strong>${escapeHTML(dateLabel)}</strong></div>
              <div style="font-size:11px;color:var(--text-dim);">${escapeHTML(dayShort)}${r.time_pt ? ` · ${escapeHTML(r.time_pt)} PT` : ""}</div>
            </td>
            <td>
              <div style="font-weight:600;">${escapeHTML(r.retailer)}</div>
              <div style="margin-top:4px;">${tagForType(r.event_type)}</div>
            </td>
            <td class="mono" style="white-space:nowrap;">
              <div>${escapeHTML(priceStr)}</div>
              <div style="font-size:11px;color:var(--text-dim);">${escapeHTML(r.availability_duration || "—")}</div>
            </td>
            <td class="mono" style="white-space:nowrap;">
              <span class="${confClass}">${escapeHTML((r.confidence || "reported").toUpperCase())}</span>
            </td>
            <td>
              <div class="event-notes">${escapeHTML(r.notes)}</div>
              ${sourceLink}
            </td>
          </tr>
        `;
      })
      .join("");
  }

  async function loadLastCheck(manual = false) {
    // Try the live Railway API first; fall back to the repo JSON file.
    if (API_ENABLED) {
      try {
        const data = await fetchJSON(`${API_BASE}/api/status`);
        if (data && data.best_buy && data.nvidia) {
          renderCheckStatus(data);
          renderRestocks();
          setApiSource(true);
          if (manual) showToast("Synced latest status from Railway API");
          return;
        }
        throw new Error("API status missing retailer fields");
      } catch {
        // Fall through to the local file below.
      }
    }
    try {
      const resp = await fetch(`data/last-check.json?t=${Date.now()}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      renderCheckStatus(data);
      renderRestocks();
      if (!state.apiUsed) setApiSource(false);
      if (manual) showToast("Synced latest status from data/last-check.json");
    } catch {
      if (!state.lastCheck) renderCheckStatus(FALLBACK_CHECK);
      if (!state.apiUsed) setApiSource(false);
      if (manual) showToast("Using cached status (could not fetch JSON)");
    }
  }

  async function loadDatasets() {
    // Try the live Railway API first; fall back to the repo CSVs.
    // API rows are normalised to strings (see apiRows) so the existing
    // renderers, which expect CSV-parsed string values, work unchanged.
    if (API_ENABLED) {
      try {
        const [restocksRes, forecastRes, dailyRes] = await Promise.allSettled([
          fetchJSON(`${API_BASE}/api/restocks`),
          fetchJSON(`${API_BASE}/api/forecast`),
          fetchJSON(`${API_BASE}/api/daily?limit=677`),
        ]);
        let usedApi = false;
        if (restocksRes.status === "fulfilled") {
          const rows = apiRows(restocksRes.value);
          if (rows.length) {
            state.restocks = rows;
            usedApi = true;
          }
        }
        renderRestocks();
        if (forecastRes.status === "fulfilled") {
          const rows = apiRows(forecastRes.value);
          if (rows.length) {
            state.forecast = rows;
            renderForecastChart(rows);
            usedApi = true;
          }
        }
        if (dailyRes.status === "fulfilled") {
          const rows = apiRows(dailyRes.value);
          if (rows.length) {
            state.daily = rows;
            renderHeatmap(rows);
            usedApi = true;
          }
        }
        if (usedApi) {
          setApiSource(true);
          return;
        }
      } catch {
        // Fall through to the local CSVs below.
      }
    }
    try {
      const [restocksRes, forecastRes, dailyRes] = await Promise.allSettled([
        fetch(`data/rtx-5090-fe-restocks.csv?t=${Date.now()}`, { cache: "no-store" }),
        fetch(`data/timesfm-forecast.csv?t=${Date.now()}`, { cache: "no-store" }),
        fetch(`data/rtx-5090-fe-daily-availability.csv?t=${Date.now()}`, { cache: "no-store" }),
      ]);

      if (restocksRes.status === "fulfilled" && restocksRes.value.ok) {
        const parsed = parseCSV(await restocksRes.value.text());
        if (parsed.length) state.restocks = parsed;
      }
      renderRestocks();

      if (forecastRes.status === "fulfilled" && forecastRes.value.ok) {
        const parsed = parseCSV(await forecastRes.value.text());
        if (parsed.length) {
          state.forecast = parsed;
          renderForecastChart(parsed);
        }
      }

      if (dailyRes.status === "fulfilled" && dailyRes.value.ok) {
        const parsed = parseCSV(await dailyRes.value.text());
        if (parsed.length) {
          state.daily = parsed;
          renderHeatmap(parsed);
        }
      }
    } catch {
      renderRestocks();
    }
  }

  function wireControls() {
    const refreshBtn = document.getElementById("btn-refresh");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => {
        state.pollRemainingSec = state.pollIntervalSec;
        loadLastCheck(true);
      });
    }

    const soundBtn = document.getElementById("btn-sound");
    if (soundBtn) {
      soundBtn.addEventListener("click", () => {
        state.soundEnabled = !state.soundEnabled;
        soundBtn.setAttribute("aria-pressed", String(state.soundEnabled));
        soundBtn.textContent = state.soundEnabled ? "🔔 Sound On" : "🔕 Sound Off";
        if (state.soundEnabled) {
          playAlertTone(false);
          showToast("Sound alerts armed — will chime on IN STOCK");
        } else {
          showToast("Sound alerts muted");
        }
      });
    }

    const notifyBtn = document.getElementById("btn-notify");
    if (notifyBtn) {
      notifyBtn.addEventListener("click", async () => {
        if (!("Notification" in window)) {
          showToast("Browser notifications not supported here");
          return;
        }
        if (state.notifyEnabled) {
          state.notifyEnabled = false;
          notifyBtn.setAttribute("aria-pressed", "false");
          notifyBtn.textContent = "Alerts Off";
          showToast("Browser notifications disabled");
          return;
        }
        const perm = await Notification.requestPermission();
        if (perm === "granted") {
          state.notifyEnabled = true;
          notifyBtn.setAttribute("aria-pressed", "true");
          notifyBtn.textContent = "Alerts On";
          showToast("Desktop alerts enabled for IN STOCK drops");
        } else {
          showToast("Notification permission denied by browser");
        }
      });
    }

    document.querySelectorAll(".filter-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.activeFilter = chip.dataset.filter || "all";
        document.querySelectorAll(".filter-chip").forEach((c) => c.classList.toggle("active", c === chip));
        renderRestocks();
      });
    });
  }

  function buildFallbackForecast() {
    const weekdayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const probByDay = { 0: 0.0113, 1: 0.001, 2: 0.001, 3: 0.0114, 4: 0.0319, 5: 0.0113, 6: 0.0113 }; // forecast-v2 smoothed
    const start = new Date("2026-12-08T12:00:00Z");
    return Array.from({ length: 30 }, (_, i) => {
      const d = new Date(start.getTime() + i * 86_400_000);
      const dow = d.getUTCDay();
      return {
        date: d.toISOString().slice(0, 10),
        weekday: weekdayNames[dow],
        timesfm_daily_prob: "0.0000",
        baseline_daily_prob: probByDay[dow].toFixed(4),
      };
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    wireControls();
    renderWeekdayBars();
    renderForecastChart(buildFallbackForecast());
    renderCheckStatus(FALLBACK_CHECK);
    renderRestocks();
    loadLastCheck(false);
    loadDatasets();
    updateCountdowns();
    setInterval(updateCountdowns, 1000);
  });
})();
