(() => {
  "use strict";

  const API_BASE = "https://rtx-5090-founders-edition-tracker-production.up.railway.app";
  const API_ENABLED = true;

  const FALLBACK_CHECK = {
    last_checked: "2026-12-07T11:50:00-07:00",
    best_buy: "sold_out",
    nvidia: "sold_out",
    price_best_buy_usd: 1999.99,
    price_nvidia_usd: 1999.0,
    source: "github-action",
  };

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
      availability_duration: "minutes (sold out while buyers were in queue)",
      source_url: "https://hardforum.com/threads/h-stock-alerts-tips-tears-2025.2005068/page-213",
      confidence: "confirmed",
      event_type: "restock",
      notes: "Best Buy morning FE drop corroborated by HardForum and Best Buy Q&A; no HotStock alert fired.",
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
      notes: "Verified Priority Access US enrollment opened (invite-only; not a public restock).",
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
      notes: "Launch day, 6:00 AM PT / 9:00 AM ET. Sold out within minutes.",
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
      notes: "Launch day. Sold out within minutes at Best Buy and all major US retailers.",
    },
  ];

  const state = {
    lastCheck: null,
    restocks: FALLBACK_RESTOCKS,
    forecast: [],
    daily: [],
    activeFilter: "all",
    apiUsed: false,
  };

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

  function apiRows(payload) {
    const rows = Array.isArray(payload) ? payload : payload?.rows || payload?.items || [];
    if (!Array.isArray(rows)) return [];
    return rows.map((row) => {
      const obj = {};
      for (const [k, v] of Object.entries(row)) obj[k] = v == null ? "" : String(v);
      return obj;
    });
  }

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
          if (row.some((c) => c.length > 0)) rows.push(row);
          row = [];
          field = "";
        } else {
          field += ch;
        }
      }
    }
    if (field.length > 0 || row.length > 0) {
      row.push(field.replace(/\r$/, ""));
      if (row.some((c) => c.length > 0)) rows.push(row);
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

  function formatLongDate(dateStr, endDateStr) {
    const d = new Date(`${dateStr}T12:00:00Z`);
    if (Number.isNaN(d.getTime())) return dateStr;
    const base = d.toLocaleDateString("en-US", {
      month: "long",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    });
    if (!endDateStr) return base;
    const e = new Date(`${endDateStr}T12:00:00Z`);
    if (Number.isNaN(e.getTime())) return `${base} – ${endDateStr}`;
    const endFmt = e.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    });
    return `${base} – ${endFmt}`;
  }

  function formatTimestamp(iso) {
    if (!iso) return { exact: "Unknown", relative: "—" };
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return { exact: iso, relative: "—" };

    const exact = date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZoneName: "short",
    });

    const diffMs = Date.now() - date.getTime();
    let relative;
    if (diffMs < 0) relative = "just now";
    else if (diffMs < 60_000) relative = `${Math.max(1, Math.floor(diffMs / 1000))}s ago`;
    else if (diffMs < 3_600_000) relative = `${Math.floor(diffMs / 60_000)}m ago`;
    else if (diffMs < 86_400_000) {
      const h = Math.floor(diffMs / 3_600_000);
      const m = Math.floor((diffMs % 3_600_000) / 60_000);
      relative = `${h}h ${m}m ago`;
    } else {
      relative = `${Math.floor(diffMs / 86_400_000)}d ago`;
    }
    return { exact, relative };
  }

  function showToast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.remove("show"), 2500);
  }

  function setApiSource(viaApi) {
    state.apiUsed = viaApi;
    const el = document.getElementById("api-source");
    if (el) el.textContent = viaApi ? "Live via Railway API" : "Local data (API unreachable)";
    const statusEl = document.getElementById("monitor-status");
    if (statusEl) {
      statusEl.textContent = viaApi ? "Operational" : "Static Fallback";
      statusEl.className = `component-status ${viaApi ? "status-operational" : "status-muted"}`;
    }
  }

  function applyRetailerStatus(prefix, status, priceVal, fallbackPrice) {
    const statusEl = document.getElementById(`${prefix}-status`);
    const priceEl = document.getElementById(`${prefix}-price`);
    if (priceEl) priceEl.textContent = formatUSD(priceVal, fallbackPrice);
    if (!statusEl) return;

    if (status === "in_stock") {
      statusEl.textContent = "In Stock";
      statusEl.className = "component-status status-instock";
    } else if (status === "unknown") {
      statusEl.textContent = "Unknown";
      statusEl.className = "component-status status-unknown";
    } else {
      statusEl.textContent = "Sold Out";
      statusEl.className = "component-status status-soldout";
    }
  }

  function renderCheckStatus(data) {
    state.lastCheck = data;
    applyRetailerStatus("bb", data.best_buy, data.price_best_buy_usd, "$1,999.99");
    applyRetailerStatus("nv", data.nvidia, data.price_nvidia_usd, "$1,999.00");

    const ts = formatTimestamp(data.last_checked);
    const checkedEl = document.getElementById("last-checked");
    const relEl = document.getElementById("last-checked-rel");
    if (checkedEl) checkedEl.textContent = ts.exact;
    if (relEl) relEl.textContent = ts.relative;

    const banner = document.getElementById("global-banner");
    const titleEl = document.getElementById("banner-title");
    const subEl = document.getElementById("banner-sub");
    const anyInStock = data.best_buy === "in_stock" || data.nvidia === "in_stock";
    const anyUnknown = data.best_buy === "unknown" || data.nvidia === "unknown";

    if (banner) {
      banner.classList.remove("state-instock", "state-soldout", "state-unknown");
      if (anyInStock) {
        banner.classList.add("state-instock");
        const where = [
          data.best_buy === "in_stock" ? "Best Buy ($1,999.99)" : null,
          data.nvidia === "in_stock" ? "NVIDIA Marketplace ($1,999.00)" : null,
        ].filter(Boolean).join(" & ");
        titleEl.textContent = `In Stock at MSRP — ${where}`;
        subEl.textContent = "Add to Cart detected at MSRP. Verify availability directly on the retailer page.";
        document.title = "In Stock — RTX 5090 FE Status";
      } else if (anyUnknown) {
        banner.classList.add("state-unknown");
        titleEl.textContent = "Status Partially Unconfirmed";
        subEl.textContent = "One or more retailer pages returned an ambiguous or blocked response. No restock recorded.";
        document.title = "RTX 5090 Founders Edition Status";
      } else {
        banner.classList.add("state-soldout");
        titleEl.textContent = "All Official Retailers Sold Out";
        subEl.textContent = "Monitoring Best Buy (SKU 6614151) and NVIDIA Marketplace at $1,999 MSRP every 15 minutes.";
        document.title = "RTX 5090 Founders Edition Status";
      }
    }
  }

  function renderUptimeStrip(containerId, readoutId, summaryId, rows, colKey, retailerLabel) {
    const strip = document.getElementById(containerId);
    const readout = document.getElementById(readoutId);
    const summary = document.getElementById(summaryId);
    if (!strip || !rows.length) return;

    const windowRows = rows.slice(-90);
    const dropDays = windowRows.filter((r) => r[colKey] === "1").length;
    const pct = ((dropDays / windowRows.length) * 100).toFixed(2);
    if (summary) {
      summary.textContent = dropDays === 0
        ? `0 restock days in last ${windowRows.length}d`
        : `${dropDays} restock day${dropDays === 1 ? "" : "s"} (${pct}%) in last ${windowRows.length}d`;
    }

    const frag = document.createDocumentFragment();
    windowRows.forEach((r) => {
      const val = r[colKey];
      const bar = document.createElement("div");
      const cls = val === "1" ? "bar-drop" : val === "0" ? "bar-soldout" : "";
      bar.className = `uptime-bar ${cls}`;
      bar.tabIndex = 0;
      const statusLabel = val === "1" ? "Verified In Stock" : val === "0" ? "Confirmed Sold Out" : "Unobserved";
      bar.setAttribute("aria-label", `${r.date} (${r.weekday}): ${statusLabel}`);
      const show = () => {
        if (!readout) return;
        readout.innerHTML = `<span><strong>${escapeHTML(r.date)}</strong> (${escapeHTML(r.weekday)})</span><span>${escapeHTML(retailerLabel)}: <strong>${statusLabel}</strong></span>`;
      };
      bar.addEventListener("mouseenter", show);
      bar.addEventListener("focus", show);
      bar.addEventListener("click", show);
      frag.appendChild(bar);
    });

    strip.innerHTML = "";
    strip.appendChild(frag);
  }

  function renderDailyStrips(rows) {
    if (!rows.length) return;
    renderUptimeStrip("bb-strip", "bb-readout", "bb-summary", rows, "bestbuy_in_stock", "Best Buy");
    renderUptimeStrip("nv-strip", "nv-readout", "nv-summary", rows, "nvidia_in_stock", "NVIDIA Marketplace");
  }

  function buildFallbackDaily() {
    const weekdayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const end = new Date("2026-12-07T12:00:00Z");
    return Array.from({ length: 90 }, (_, idx) => {
      const d = new Date(end.getTime() - (89 - idx) * 86_400_000);
      const iso = d.toISOString().slice(0, 10);
      return {
        date: iso,
        weekday: weekdayNames[d.getUTCDay()],
        bestbuy_in_stock: iso === "2026-09-16" ? "1" : iso === "2026-12-07" ? "0" : "unknown",
        nvidia_in_stock: iso === "2026-12-07" ? "0" : "unknown",
        event_flag: iso === "2026-09-16" ? "1" : "0",
      };
    });
  }

  function buildFallbackForecast() {
    const weekdayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const probByDay = { 0: 0.0113, 1: 0.001, 2: 0.001, 3: 0.0114, 4: 0.0319, 5: 0.0113, 6: 0.0113 };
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

  function renderForecastChart(rows) {
    const barsEl = document.getElementById("forecast-bars");
    const readoutEl = document.getElementById("forecast-readout");
    const startEl = document.getElementById("axis-start");
    const midEl = document.getElementById("axis-mid");
    const endEl = document.getElementById("axis-end");
    if (!barsEl || !rows.length) return;

    const maxP = Math.max(...rows.map((r) => Number(r.baseline_daily_prob) || 0), 0.031);
    if (startEl) startEl.textContent = rows[0].date;
    if (midEl) midEl.textContent = rows[Math.floor(rows.length / 2)].date;
    if (endEl) endEl.textContent = rows[rows.length - 1].date;

    const selectDay = (idx) => {
      const r = rows[idx];
      if (!r || !readoutEl) return;
      const basePct = (Number(r.baseline_daily_prob) * 100).toFixed(2);
      const tfmPct = (Number(r.timesfm_daily_prob) * 100).toFixed(2);
      readoutEl.innerHTML = `
        <span><strong>${escapeHTML(r.weekday)}, ${escapeHTML(r.date)}</strong></span>
        <span>Baseline: <strong>${basePct}%</strong> &middot; TimesFM 2.5: <strong>${tfmPct}%</strong></span>
      `;
      barsEl.querySelectorAll(".fbar-col").forEach((el, i) => {
        el.classList.toggle("is-active", i === idx);
      });
    };

    barsEl.innerHTML = rows
      .map((r, i) => {
        const p = Number(r.baseline_daily_prob) || 0;
        const height = p > 0 ? Math.max(14, Math.round((p / maxP) * 90)) : 2;
        const cls = p >= 0.03 ? "is-peak" : p === 0 ? "is-zero" : "";
        return `
          <div class="fbar-col ${cls}" data-idx="${i}" tabindex="0" role="button"
               aria-label="${escapeHTML(r.date)} ${escapeHTML(r.weekday)}: ${(p * 100).toFixed(2)}% baseline probability">
            <div class="fbar-fill" style="height:${height}%"></div>
          </div>
        `;
      })
      .join("");

    barsEl.querySelectorAll(".fbar-col").forEach((col) => {
      const idx = Number(col.dataset.idx);
      col.addEventListener("mouseenter", () => selectDay(idx));
      col.addEventListener("focus", () => selectDay(idx));
      col.addEventListener("click", () => selectDay(idx));
    });

    const firstPeak = rows.findIndex((r) => Number(r.baseline_daily_prob) >= 0.03);
    selectDay(firstPeak >= 0 ? firstPeak : 0);
  }

  function labelForType(type) {
    switch (type) {
      case "restock":
        return "Online restock";
      case "launch":
        return "Launch";
      case "event_sale":
        return "In-person event";
      case "vpa_enrollment":
        return "VPA enrollment";
      default:
        return type || "Event";
    }
  }

  function renderRestocks() {
    const container = document.getElementById("incident-list");
    if (!container) return;

    const sorted = [...state.restocks].sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    const filtered = sorted.filter((r) => {
      if (state.activeFilter === "bestbuy") return /best buy/i.test(r.retailer);
      if (state.activeFilter === "nvidia") return /nvidia/i.test(r.retailer);
      if (state.activeFilter === "online") return r.event_type === "restock" || r.event_type === "launch";
      return true;
    });

    if (!filtered.length) {
      container.innerHTML = `<p style="color:var(--text-muted);margin:12px 0;">No events match this filter.</p>`;
      return;
    }

    // Group by date key (just like a status page incident timeline)
    const groups = [];
    const byKey = new Map();
    filtered.forEach((r) => {
      const key = r.end_date ? `${r.date}|${r.end_date}` : r.date;
      if (!byKey.has(key)) {
        const g = { date: r.date, endDate: r.end_date, items: [] };
        byKey.set(key, g);
        groups.push(g);
      }
      byKey.get(key).items.push(r);
    });

    container.innerHTML = groups
      .map((g) => {
        const heading = formatLongDate(g.date, g.endDate);
        const itemsHtml = g.items
          .map((r) => {
            const price = formatUSD(r.price_usd, "$1,999.00");
            const conf = (r.confidence || "reported").toLowerCase();
            const confClass = conf === "confirmed" ? "pill-confirmed" : "pill-reported";
            const metaParts = [
              price,
              r.availability_duration || null,
              r.time_pt ? `${r.time_pt} PT` : null,
            ].filter(Boolean);
            const src = r.source_url
              ? `<a href="${escapeHTML(r.source_url)}" target="_blank" rel="noopener noreferrer">Source ↗</a>`
              : "";
            return `
              <div class="incident-item type-${escapeHTML(r.event_type || "other")}">
                <div class="incident-head">
                  <span class="incident-title">${escapeHTML(r.retailer)} &mdash; ${escapeHTML(labelForType(r.event_type))}</span>
                  <span class="incident-badges">
                    <span class="pill ${confClass}">${escapeHTML(conf)}</span>
                  </span>
                </div>
                <p class="incident-notes">${escapeHTML(r.notes)}</p>
                <div class="incident-meta">
                  <span class="tabular">${escapeHTML(metaParts.join(" · "))}</span>
                  ${src}
                </div>
              </div>
            `;
          })
          .join("");

        return `
          <div class="incident-day">
            <h3 class="incident-date">${escapeHTML(heading)}</h3>
            ${itemsHtml}
          </div>
        `;
      })
      .join("");
  }

  function normalizeStatusPayload(raw) {
    if (!raw || typeof raw !== "object") return null;
    const bbStatus = typeof raw.best_buy === "string" ? raw.best_buy : raw.best_buy?.status;
    const nvStatus = typeof raw.nvidia === "string" ? raw.nvidia : raw.nvidia?.status;
    if (!bbStatus || !nvStatus) return null;
    return {
      last_checked: raw.last_checked || raw.checked_at || new Date().toISOString(),
      best_buy: bbStatus,
      nvidia: nvStatus,
      price_best_buy_usd: raw.price_best_buy_usd ?? raw.best_buy?.price_usd ?? 1999.99,
      price_nvidia_usd: raw.price_nvidia_usd ?? raw.nvidia?.price_usd ?? 1999.0,
      source: raw.source || (raw.cached ? "railway-live-check (cached)" : "railway-live-check"),
    };
  }

  async function loadLastCheck(manual = false) {
    if (API_ENABLED) {
      try {
        const endpoint = manual ? `${API_BASE}/api/check` : `${API_BASE}/api/status`;
        const raw = await fetchJSON(endpoint, manual ? 15000 : 8000);
        const data = normalizeStatusPayload(raw);
        if (data) {
          renderCheckStatus(data);
          setApiSource(true);
          if (manual) {
            showToast(raw.cached ? "Live check returned (60s cache)" : "Live check completed via Railway API");
          }
          return;
        }
        throw new Error("API response missing retailer fields");
      } catch {
        // If manual /api/check failed, try /api/status before local file
        if (manual) {
          try {
            const rawStatus = await fetchJSON(`${API_BASE}/api/status`, 8000);
            const statusData = normalizeStatusPayload(rawStatus);
            if (statusData) {
              renderCheckStatus(statusData);
              setApiSource(true);
              showToast("Synced cached status from Railway API");
              return;
            }
          } catch {
            // Fall through to local file
          }
        }
      }
    }

    try {
      const resp = await fetch(`data/last-check.json?t=${Date.now()}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      renderCheckStatus(data);
      if (!state.apiUsed) setApiSource(false);
      if (manual) showToast("Synced from data/last-check.json");
    } catch {
      if (!state.lastCheck) renderCheckStatus(FALLBACK_CHECK);
      if (!state.apiUsed) setApiSource(false);
      if (manual) showToast("Using cached status");
    }
  }

  async function loadDatasets() {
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
            renderDailyStrips(rows);
            usedApi = true;
          }
        }
        if (usedApi) {
          setApiSource(true);
          return;
        }
      } catch {
        // Fall through to local CSVs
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
          renderDailyStrips(parsed);
        }
      }
    } catch {
      renderRestocks();
    }
  }

  function wireControls() {
    const checkBtn = document.getElementById("btn-check");
    if (checkBtn) {
      checkBtn.addEventListener("click", async () => {
        checkBtn.disabled = true;
        const orig = checkBtn.textContent;
        checkBtn.textContent = "Checking…";
        try {
          await loadLastCheck(true);
        } finally {
          checkBtn.disabled = false;
          checkBtn.textContent = orig;
        }
      });
    }

    document.querySelectorAll(".filter-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        state.activeFilter = tab.dataset.filter || "all";
        document.querySelectorAll(".filter-tab").forEach((t) => t.classList.toggle("active", t === tab));
        renderRestocks();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    wireControls();
    renderCheckStatus(FALLBACK_CHECK);
    renderDailyStrips(buildFallbackDaily());
    renderForecastChart(buildFallbackForecast());
    renderRestocks();
    loadLastCheck(false);
    loadDatasets();
    setInterval(() => {
      loadLastCheck(false);
    }, 60_000);
    setInterval(() => {
      if (state.lastCheck?.last_checked) {
        const ts = formatTimestamp(state.lastCheck.last_checked);
        const relEl = document.getElementById("last-checked-rel");
        if (relEl) relEl.textContent = ts.relative;
      }
    }, 15_000);
  });
})();
