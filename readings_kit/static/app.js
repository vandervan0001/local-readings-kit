"use strict";

const el = id => document.getElementById(id);
const svgNS = "http://www.w3.org/2000/svg";
const formatNumber = n => new Intl.NumberFormat("fr-CH", {maximumFractionDigits: 2}).format(n);
const formatTime = ts => new Date(ts * 1000).toLocaleString("fr-CH");
let config, lastHistory, customRange, requestNumber = 0;

function node(tag, text, className) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (className) n.className = className;
  return n;
}

async function get(url) {
  const response = await fetch(url);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "Lecture impossible");
  return body;
}

function options(select, items) {
  select.replaceChildren(...items.map(item => {
    const option = node("option", item.label);
    option.value = item.id;
    return option;
  }));
}

function setMetrics() {
  const device = config.devices.find(d => d.id === el("device").value);
  options(el("metric"), device.metrics);
}

function notice(text, warning = false) {
  el("notice").textContent = text;
  el("notice").classList.toggle("warn", warning);
}

function renderLatest(data) {
  const readings = new Map(data.readings.map(r => [r.device + "/" + r.metric, r]));
  const cards = [];
  let problems = 0;
  for (const device of config.devices) {
    for (const metric of device.metrics) {
      const reading = readings.get(device.id + "/" + metric.id);
      const missing = !reading;
      const stale = reading && (data.now - reading.ts > 3 * config.interval_seconds || reading.ts > data.now);
      if (missing || stale) problems++;
      const card = node("article", undefined, "card");
      card.append(node("h3", device.label + " · " + metric.label));
      const value = node("p", missing ? "—" : formatNumber(reading.value), "value");
      if (!missing) value.append(node("span", " " + metric.unit, "unit"));
      card.append(value);
      card.append(node("span", missing ? "Absent" : stale ? "Périmé" : "À jour",
        "badge" + (missing || stale ? " warn" : "")));
      if (reading) card.append(node("p", formatTime(reading.ts), "muted"));
      cards.push(card);
    }
  }
  el("cards").replaceChildren(...cards);
  el("updated").textContent = "Vérifié à " + new Date(data.now * 1000).toLocaleTimeString("fr-CH");
  const simulated = config.devices.some(d => d.source === "simulated");
  const messages = [];
  if (simulated) messages.push("Des mesures simulées sont présentes.");
  if (problems) messages.push(problems + " mesure(s) absente(s) ou périmée(s).");
  if (data.health.errors.length) messages.push("Collecte en erreur : " + data.health.errors.join(" · "));
  if (!messages.length) messages.push("Collecte locale active.");
  notice(messages.join(" "), Boolean(problems || data.health.errors.length));
}

function svgNode(tag, attrs, text) {
  const n = document.createElementNS(svgNS, tag);
  for (const [key, value] of Object.entries(attrs)) n.setAttribute(key, value);
  if (text !== undefined) n.textContent = text;
  return n;
}

function drawChart(history) {
  const holder = el("chart");
  holder.replaceChildren();
  if (!history || !history.points.length) {
    holder.append(node("p", "Aucun relevé sur cette période.", "muted"));
    return;
  }
  const points = history.points;
  const width = Math.max(300, holder.clientWidth);
  const height = 245, left = 56, right = 14, top = 15, bottom = 42;
  const low = Math.min(...points.map(p => p.value));
  const high = Math.max(...points.map(p => p.value));
  const padding = (high - low) * .1 || Math.max(1, Math.abs(low) * .05);
  const min = low - padding, max = high + padding;
  const first = history.start, last = history.end;
  const x = ts => left + (ts - first) / (last - first || 1) * (width - left - right);
  const y = value => top + (max - value) / (max - min) * (height - top - bottom);
  const svg = svgNode("svg", {viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": "Courbe historique, détails disponibles dans le tableau des points"});
  for (let i = 0; i <= 4; i++) {
    const v = min + (max - min) * i / 4, py = y(v);
    svg.append(svgNode("line", {x1: left, x2: width - right, y1: py, y2: py, stroke: "#d8e2e5"}));
    svg.append(svgNode("text", {x: left - 8, y: py + 4, "text-anchor": "end"}, formatNumber(v)));
  }
  const ticks = width < 550 ? 3 : 5;
  for (let i = 0; i < ticks; i++) {
    const ts = first + (last - first) * i / (ticks - 1);
    const text = new Date(ts * 1000).toLocaleString("fr-CH", {
      ...(last - first > 86400 ? {day: "2-digit", month: "2-digit"} : {}),
      hour: "2-digit", minute: "2-digit"
    });
    svg.append(svgNode("text", {x: x(ts), y: height - 12,
      "text-anchor": i === 0 ? "start" : i === ticks - 1 ? "end" : "middle"}, text));
  }
  let segment = [];
  function flush() {
    if (segment.length === 1) {
      const p = segment[0];
      svg.append(svgNode("circle", {cx: x(p.ts), cy: y(p.value), r: 3, fill: "#087b75"}));
    } else if (segment.length > 1) {
      svg.append(svgNode("polyline", {points: segment.map(p => x(p.ts) + "," + y(p.value)).join(" "),
        fill: "none", stroke: "#087b75", "stroke-width": 2.5, "stroke-linejoin": "round"}));
    }
    segment = [];
  }
  const gap = Math.max(config.interval_seconds * 3, history.bucket_seconds * 2);
  for (const point of points) {
    if (segment.length && point.ts - segment[segment.length - 1].ts > gap) flush();
    segment.push(point);
  }
  flush();
  holder.append(svg);
}

function localInput(date) {
  const pad = n => String(n).padStart(2, "0");
  return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) +
    "T" + pad(date.getHours()) + ":" + pad(date.getMinutes());
}

async function history() {
  const serial = ++requestNumber;
  const period = el("period").value;
  if (period === "custom" && !customRange) {
    lastHistory = null;
    el("chart-note").textContent = "Choisir le début et la fin de la période.";
    el("export").removeAttribute("href");
    el("chart").replaceChildren();
    el("points").replaceChildren();
    return;
  }
  const end = Math.floor(Date.now() / 1000) + 1;
  const range = period === "custom" ? customRange : {start: end - Number(period), end};
  const query = new URLSearchParams({device: el("device").value, metric: el("metric").value, ...range});
  try {
    const data = await get("/api/history?" + query);
    if (serial !== requestNumber) return;
    lastHistory = data;
    el("export").href = "/api/export?" + query;
    el("chart-note").textContent = data.bucket_seconds > 1
      ? "Moyennes par tranches de " + data.bucket_seconds + " s. Le CSV contient les relevés bruts."
      : data.points.length + " point(s) affiché(s).";
    drawChart(data);
    el("points").replaceChildren(...data.points.map(p => {
      const row = node("tr");
      row.append(node("td", formatTime(p.ts)), node("td", formatNumber(p.value)), node("td", p.count));
      return row;
    }));
  } catch (error) {
    if (serial !== requestNumber) return;
    lastHistory = null;
    el("chart-note").textContent = error.message;
    el("chart").replaceChildren();
    el("points").replaceChildren();
    el("export").removeAttribute("href");
  }
}

async function refresh() {
  try {
    renderLatest(await get("/api/latest"));
    await history();
  } catch (error) {
    notice("Connexion au serveur impossible : " + error.message, true);
  }
}

async function init() {
  config = await get("/api/config");
  options(el("device"), config.devices);
  setMetrics();
  el("device").addEventListener("change", () => { setMetrics(); history(); });
  el("metric").addEventListener("change", history);
  el("period").addEventListener("change", () => {
    el("custom").hidden = el("period").value !== "custom";
    if (!el("custom").hidden && !el("start").value) {
      el("start").value = localInput(new Date(Date.now() - 3600000));
      el("end").value = localInput(new Date());
    }
    history();
  });
  el("custom").addEventListener("submit", event => {
    event.preventDefault();
    const start = Math.floor(new Date(el("start").value).getTime() / 1000);
    const end = Math.floor(new Date(el("end").value).getTime() / 1000);
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end <= start || end - start > 31 * 86400) {
      el("chart-note").textContent = "Choisir une période valide de 31 jours maximum.";
      el("export").removeAttribute("href");
      return;
    }
    customRange = {start, end};
    history();
  });
  for (const field of ["start", "end"]) {
    el(field).addEventListener("input", () => {
      customRange = null;
      lastHistory = null;
      history();
    });
  }
  new ResizeObserver(() => drawChart(lastHistory)).observe(el("chart"));
  await refresh();
  setInterval(refresh, 10000);
}

init().catch(error => notice("Chargement impossible : " + error.message, true));
