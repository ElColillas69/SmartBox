// drybox dashboard: polls the API every 5 s and redraws. Requests carry the session cookie.
const $ = (id) => document.getElementById(id);
const state = { deviceId: null, hours: 6, device: null, chartEnv: null, chartPress: null };
const STALE_SECONDS = 90;  // no reading for this long = "not live"

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...opts });
  if (res.status === 401) { window.location.assign("/login"); throw new Error("logged out"); }
  if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
  return res.json();
}

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const hhmm = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

function ago(iso) {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso)) / 1000));
  if (s < 60) return s + "s";
  if (s < 3600) return Math.floor(s / 60) + "m";
  return Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m";
}

function setText(id, text, cls) {
  const el = $(id);
  el.textContent = text;
  if (cls !== undefined) el.className = el.className.split(" ")[0] + (cls ? " " + cls : "");
}

// ---------- charts ----------
function makeCharts() {
  const grid = css("--line"), muted = css("--muted");
  const base = {
    animation: false, responsive: true, maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    elements: { point: { radius: 0 }, line: { borderWidth: 2, tension: 0.3 } },
    plugins: { legend: { labels: { color: muted, boxWidth: 12, usePointStyle: true } } },
  };
  const x = { ticks: { color: muted, maxTicksLimit: 8 }, grid: { color: grid } };
  state.chartEnv = new Chart($("chart-env"), {
    type: "line",
    data: { labels: [], datasets: [
      { label: "Temperature °C", data: [], borderColor: css("--temp"), yAxisID: "y" },
      { label: "Humidity %", data: [], borderColor: css("--hum"), yAxisID: "y1" },
    ] },
    options: { ...base, scales: {
      x,
      y: { position: "left", ticks: { color: muted }, grid: { color: grid }, title: { display: true, text: "°C", color: muted } },
      y1: { position: "right", min: 0, max: 100, ticks: { color: muted }, grid: { drawOnChartArea: false },
            title: { display: true, text: "%", color: muted } },
    } },
  });
  state.chartPress = new Chart($("chart-press"), {
    type: "line",
    data: { labels: [], datasets: [
      { label: "Fill level %", data: [], borderColor: css("--press"), fill: true,
        backgroundColor: css("--press") + "26", stepped: true },
    ] },
    options: { ...base, plugins: { legend: { display: false } }, scales: {
      x, y: { min: 0, max: 100, ticks: { color: muted, maxTicksLimit: 3 }, grid: { color: grid } },
    } },
  });
}

// ---------- rendering ----------
function renderHero(dev) {
  const l = dev.latest;
  const stale = !l || !dev.online || (Date.now() - new Date(l.received_at)) / 1000 > STALE_SECONDS;
  const live = $("live");
  live.className = "live" + (stale ? "" : " on");
  live.querySelector(".live-text").textContent = stale ? "Not live" : "Live";

  const staleEl = $("stale");
  staleEl.hidden = !(l && stale);
  if (l && stale) staleEl.textContent = "Not live · no data for " + ago(l.received_at);

  const alerts = [];
  let headline, lede;
  if (!l) {
    headline = "Waiting for the first reading";
    lede = "Start the Pi and readings will appear here.";
  } else {
    const when = `Last reading <strong>${hhmm(l.received_at)}</strong>, ${ago(l.received_at)} ago.`;
    if (!l.cookies_present) headline = "The box is empty";
    else if (l.too_humid) headline = "Cookies are going soft";
    else if (l.too_hot) headline = "The box is too warm";
    else headline = "Cookies are crisp and dry";
    const fill = l.cookies_present ? `The box is ${l.level}.` : "Nothing on the pressure pad.";
    lede = `${fill} ${when}`;
    if (l.too_humid) alerts.push(["warn", "HUMID", `Humidity is ${l.humidity}%. Close the lid or add a silica gel pack.`]);
    if (l.too_hot) alerts.push(["warn", "WARM", `Temperature is ${l.temperature} °C. Move the box somewhere cooler.`]);
    if (stale) alerts.push(["bad", "OFFLINE", "No data from the box. Check the Pi is powered and online."]);
  }
  $("headline").textContent = headline;
  $("lede").innerHTML = lede;  // only our own text and a formatted time, never user input
  $("alerts").replaceChildren(...alerts.map(([cls, tag, text]) => {
    const row = document.createElement("div");
    row.className = "alert-row " + cls;
    const t = document.createElement("span"); t.className = "alert-tag"; t.textContent = tag;
    const p = document.createElement("span"); p.textContent = text;
    row.append(t, p);
    return row;
  }));
}

function renderMetrics(dev, rows) {
  const l = dev.latest;
  if (!l) return;
  setText("m-temp", l.temperature.toFixed(1));
  setText("m-hum", l.humidity.toFixed(0));
  setText("m-press", l.pressure.toFixed(0));
  setText("s-temp", l.too_hot ? "Too warm" : "Comfortable", l.too_hot ? "warn" : "ok");
  setText("s-hum", l.too_humid ? "Too humid" : "Dry", l.too_humid ? "warn" : "ok");
  const level = l.level.charAt(0).toUpperCase() + l.level.slice(1);
  setText("s-press", level, l.level === "full" ? "ok" : "warn");
  const range = (key, unit) => {
    if (!rows.length) return "";
    const v = rows.map((r) => r[key]);
    return `${state.hours}h range ${Math.min(...v).toFixed(1)}–${Math.max(...v).toFixed(1)} ${unit}`;
  };
  setText("h-temp", range("temperature", "°C"));
  setText("h-hum", range("humidity", "%"));
}

function renderCharts(rows) {
  const labels = rows.map((r) => hhmm(r.received_at));
  state.chartEnv.data.labels = labels;
  state.chartEnv.data.datasets[0].data = rows.map((r) => r.temperature);
  state.chartEnv.data.datasets[1].data = rows.map((r) => r.humidity);
  state.chartEnv.update();
  state.chartPress.data.labels = labels;
  state.chartPress.data.datasets[0].data = rows.map((r) => r.pressure);
  state.chartPress.update();
}

const EVENT_DOT = { cookies_in: "good", humid_ok: "good", online: "good", humid: "warn", hot: "warn",
                    offline: "warn", cookies_out: "info", command: "info" };

function renderEvents(events) {
  const ul = $("events");
  if (!events.length) { ul.innerHTML = '<li class="muted">No activity yet.</li>'; return; }
  ul.replaceChildren(...events.map((e) => {
    const li = document.createElement("li");
    const t = document.createElement("span"); t.className = "ev-time"; t.textContent = hhmm(e.created_at);
    const d = document.createElement("span"); d.className = "ev-dot " + (EVENT_DOT[e.kind] || "");
    const m = document.createElement("span"); m.textContent = e.message;  // textContent: no HTML injection
    li.append(t, d, m);
    return li;
  }));
}

// ---------- data ----------
async function refresh() {
  const devices = await api("/api/devices");
  const select = $("device");
  if (!devices.length) { $("headline").textContent = "No dry box registered yet"; return; }
  if (select.options.length !== devices.length) {
    select.replaceChildren(...devices.map((d) => new Option(d.name, d.id)));
  }
  if (!state.deviceId) state.deviceId = devices[0].id;
  select.value = state.deviceId;
  const dev = devices.find((d) => d.id === state.deviceId) || devices[0];
  state.device = dev;
  const [rows, events] = await Promise.all([
    api(`/api/devices/${dev.id}/readings?hours=${state.hours}`),
    api(`/api/devices/${dev.id}/events`),
  ]);
  renderHero(dev);
  renderMetrics(dev, rows);
  renderCharts(rows);
  renderEvents(events);
}

async function sendCommand(body, label) {
  const out = $("cmd-result");
  try {
    await api(`/api/devices/${state.deviceId}/command`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    out.textContent = label + " sent to the box.";
  } catch (e) { out.textContent = "Could not send: " + e.message; }
}

function tickClock() {
  $("clock").textContent = new Date().toLocaleString([], {
    weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit",
  });
}

// ---------- wiring ----------
$("device").addEventListener("change", (e) => { state.deviceId = e.target.value; refresh(); });
$("range").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  state.hours = Number(b.dataset.hours);
  $("range").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
  refresh();
});
$("interval").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  $("interval").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
  sendCommand({ action: "interval", value: Number(b.dataset.value) }, `Interval ${b.dataset.value}s`);
});
$("buzz").addEventListener("click", () => sendCommand({ action: "buzz" }, "Beep"));

makeCharts();
tickClock();
setInterval(tickClock, 15000);
refresh().catch(console.error);
setInterval(() => refresh().catch(console.error), 5000);
