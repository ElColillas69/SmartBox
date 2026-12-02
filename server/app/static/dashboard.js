// Polls the API every 5 s and redraws. All requests carry the session cookie.
const charts = {};

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...opts });
  if (res.status === 401) { window.location.assign("/login"); throw new Error("logged out"); }
  if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
  return res.json();
}

function fmtTime(iso) { return new Date(iso).toLocaleTimeString(); }

function lineChart(canvas, datasets, scales) {
  return new Chart(canvas, {
    type: "line",
    data: { labels: [], datasets },
    options: {
      animation: false, responsive: true, elements: { point: { radius: 0 } },
      scales: { x: { ticks: { maxTicksLimit: 8 } }, ...scales },
    },
  });
}

function buildCard(dev) {
  const node = document.getElementById("device-tpl").content.firstElementChild.cloneNode(true);
  node.id = "dev-" + dev.id;
  node.querySelector(".name").textContent = dev.name + " (" + dev.id + ")";
  charts[dev.id] = {
    env: lineChart(node.querySelector(".chart-env"), [
      { label: "Temperature °C", data: [], borderColor: "#e53935", yAxisID: "y" },
      { label: "Humidity %", data: [], borderColor: "#1e88e5", yAxisID: "y1" },
    ], {
      y: { type: "linear", position: "left", title: { display: true, text: "°C" } },
      y1: { type: "linear", position: "right", min: 0, max: 100, grid: { drawOnChartArea: false },
            title: { display: true, text: "%" } },
    }),
    pressure: lineChart(node.querySelector(".chart-pressure"), [
      { label: "Pressure %", data: [], borderColor: "#8d6e63", fill: true, backgroundColor: "rgba(141,110,99,.15)" },
    ], { y: { type: "linear", min: 0, max: 100 } }),
  };
  const result = node.querySelector(".cmd-result");
  const send = async (body) => {
    try {
      await api(`/api/devices/${dev.id}/command`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      result.textContent = "Sent " + body.action;
    } catch (e) { result.textContent = "Failed: " + e.message; }
  };
  node.querySelector(".buzz").onclick = () => send({ action: "buzz" });
  node.querySelector(".set-interval").onclick = () =>
    send({ action: "interval", value: parseInt(node.querySelector(".interval").value, 10) });
  return node;
}

async function refresh() {
  const container = document.getElementById("devices");
  const devices = await api("/api/devices");
  if (!devices.length) { container.textContent = "No devices registered yet."; return; }
  container.querySelector("[aria-busy]")?.remove();
  for (const dev of devices) {
    let card = document.getElementById("dev-" + dev.id);
    if (!card) { card = buildCard(dev); container.appendChild(card); }
    const badge = card.querySelector(".badge");
    badge.textContent = dev.online ? "online" : "offline";
    badge.className = "badge " + (dev.online ? "on" : "off");
    card.querySelector(".seen").textContent = dev.last_seen ? "last seen " + fmtTime(dev.last_seen) : "";
    const l = dev.latest;
    if (l) {
      card.querySelector(".temp").textContent = l.temperature.toFixed(1) + " °C";
      card.querySelector(".hum").textContent = l.humidity.toFixed(1) + " %";
      card.querySelector(".pressure").textContent = l.pressure.toFixed(0) + " %";
      card.querySelector(".cookies").textContent = l.level.charAt(0).toUpperCase() + l.level.slice(1);
      const alerts = [];
      if (l.too_humid) alerts.push("Humidity is too high, cookies will go soft.");
      if (l.too_hot) alerts.push("Temperature is too high.");
      const box = card.querySelector(".alert");
      box.hidden = !alerts.length;
      box.textContent = alerts.join(" ");
    }
    const [rows, events] = await Promise.all([
      api(`/api/devices/${dev.id}/readings?hours=6`),
      api(`/api/devices/${dev.id}/events`),
    ]);
    const labels = rows.map((r) => fmtTime(r.received_at));
    const c = charts[dev.id];
    c.env.data.labels = labels;
    c.env.data.datasets[0].data = rows.map((r) => r.temperature);
    c.env.data.datasets[1].data = rows.map((r) => r.humidity);
    c.env.update();
    c.pressure.data.labels = labels;
    c.pressure.data.datasets[0].data = rows.map((r) => r.pressure);
    c.pressure.update();
    const ul = card.querySelector(".events");
    ul.replaceChildren(...events.map((e) => {
      const li = document.createElement("li");
      li.textContent = fmtTime(e.created_at) + " · " + e.message; // textContent: no HTML injection
      return li;
    }));
  }
}

refresh();
setInterval(() => refresh().catch(console.error), 5000);