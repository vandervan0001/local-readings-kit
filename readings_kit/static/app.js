"use strict";

const el = id => document.getElementById(id);
const svgNS = "http://www.w3.org/2000/svg";
const words = {
  fr: {
    newDevice: "+ Nouvel appareil", newPoint: "+ Nouveau point", reconnect: "Reconnecter",
    startSetup: "Créer mon tableau de bord", startHelp: "Arrêtez cette session avec Ctrl+C dans le terminal. Lancez cette commande et rouvrez la page pour créer vos appareils dans une base séparée.",
    shelly: "Prise Shelly", modbus: "Modbus TCP", auth: "Mot de passe requis. Cliquez sur Reconnecter.",
    unreachable: "Vérifiez l’adresse IP, le port et la connexion.", response: "Réponse de l’appareil illisible.",
    register: "Vérifiez le registre et le numéro de l’appareil.", field: "Mesure indisponible sur cette prise.",
    local: "Sur cet ordinateur", dashboard: "TABLEAU DE BORD", readings: "Relevés locaux",
    intro: "Dernières mesures et historique des appareils configurés.", latest: "Dernières valeurs",
    history: "HISTORIQUE", chart: "Courbe des mesures", export: "Exporter en CSV",
    device: "Appareil", metric: "Mesure", period: "Période", hour: "1 heure", hours6: "6 heures",
    hours24: "24 heures", days7: "7 jours", custom: "Personnalisée", start: "Début",
    end: "Fin exclue", show: "Afficher", points: "Voir les points affichés", time: "Heure locale",
    value: "Valeur", count: "Relevés", footer: "Les heures affichées sont celles du navigateur. Le CSV utilise UTC.",
    missing: "Absent", stale: "Périmé", fresh: "À jour", checked: "Vérifié à",
    simulated: "Données simulées", probe: "Sonde 1-Wire", offline: "Hors ligne",
    demo: "Démonstration avec des données fictives.", mixed: "Certaines mesures sont simulées. Vérifiez la source sur chaque carte.",
    problems: "Mesures absentes ou périmées", historyError: "Historique indisponible. Nouvelle tentative automatique.",
    restarted: "Le serveur a redémarré. Actualisation en cours…",
    error: "Collecte en erreur", active: "Collecte locale active.", empty: "Aucun relevé sur cette période.",
    choose: "Choisir le début et la fin de la période.", invalid: "Choisir une période valide de 31 jours maximum.",
    chartAlt: "Courbe historique, détails disponibles dans le tableau des points",
    buckets: "Moyennes par tranches de", csv: "Le CSV contient les relevés bruts.", displayed: "points affichés.", single: "1 point affiché.",
    connection: "Connexion interrompue. Impossible de vérifier les dernières valeurs. Nouvelle tentative automatique.", loadingNow: "Chargement des relevés…"
  },
  en: {
    newDevice: "+ New device", newPoint: "+ New point", reconnect: "Reconnect",
    startSetup: "Create my dashboard", startHelp: "Stop this session with Ctrl+C in the terminal. Run this command and reopen the page to set up your devices in a separate database.",
    shelly: "Shelly plug", modbus: "Modbus TCP", auth: "Password required. Select Reconnect.",
    unreachable: "Check the IP address, port and connection.", response: "Invalid device response.",
    register: "Check the register and unit ID.", field: "This plug does not report that measurement.",
    local: "On this computer", dashboard: "DASHBOARD", readings: "Local readings",
    intro: "Latest measurements and history for configured devices.", latest: "Latest values",
    history: "HISTORY", chart: "Measurement chart", export: "Export CSV",
    device: "Device", metric: "Measurement", period: "Period", hour: "1 hour", hours6: "6 hours",
    hours24: "24 hours", days7: "7 days", custom: "Custom", start: "Start",
    end: "End (exclusive)", show: "Show", points: "View displayed points", time: "Local time",
    value: "Value", count: "Readings", footer: "Times use the browser’s time zone. CSV uses UTC.",
    missing: "Missing", stale: "Stale", fresh: "Current", checked: "Checked at",
    simulated: "Simulated data", probe: "1-Wire probe", offline: "Offline",
    demo: "This demo uses simulated data.", mixed: "Some readings are simulated. Check the source on each card.",
    problems: "Missing or stale readings", historyError: "History unavailable. Retrying automatically.",
    restarted: "The server restarted. Refreshing…",
    error: "Collection error", active: "Local collection is active.", empty: "No readings in this period.",
    choose: "Choose a start and end time.", invalid: "Choose a valid period of up to 31 days.",
    chartAlt: "Historical chart, with values available in the points table",
    buckets: "Averages in intervals of", csv: "CSV contains raw readings.", displayed: "points displayed.", single: "1 point displayed.",
    connection: "Connection lost. Latest values cannot be verified. Retrying automatically.", loadingNow: "Loading readings…"
  }
};
let language = new URLSearchParams(location.search).get("lang") === "en" ? "en" : "fr";
const tr = key => words[language][key];
const label = item => language === "en" && item.label_en ? item.label_en : item.label;
const locale = () => language === "en" ? "en-GB" : "fr-CH";
const formatNumber = n => new Intl.NumberFormat(locale(), {maximumFractionDigits: 2}).format(n);
const formatTime = ts => new Date(ts * 1000).toLocaleString(locale());
const sourceLabel = device => tr(device.source === "w1" ? "probe" : device.source);
function menu() {
  el("guide").hidden = config.guided;
  el("manage").hidden = !config.guided;
  el("add-device").href = "/setup?lang=" + language;
  el("add-point").href = "/setup?action=point&lang=" + language;
  el("reconnect").href = "/setup?action=reconnect&lang=" + language;
  el("reconnect").hidden = !config.devices.some(d => ["shelly", "modbus"].includes(d.source));
  el("add-point").hidden = !config.devices.some(d => d.source !== "w1" && d.metrics.length < (d.source === "shelly" ? 4 : 16));
}
let config, latest, lastHistory, customRange;
let rangeInvalid = false, online = false, requestNumber = 0, latestRequest = 0;

function translate() {
  document.documentElement.lang = language;
  el("language").value = language;
  document.querySelectorAll("[data-i18n]").forEach(n => { n.textContent = tr(n.dataset.i18n); });
  const name = config?.instance_name;
  if (name) el("installation").textContent = name;
  document.title = name ? name + " · Local Readings Kit" : "Local Readings Kit";
  if (!config) el("notice").textContent = tr("loadingNow");
}

function node(tag, text, className) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (className) n.className = className;
  return n;
}

async function get(url) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(url, {signal: controller.signal});
    if (!response.ok) throw new Error(String(response.status));
    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}

function options(select, items) {
  select.replaceChildren(...items.map(item => {
    const option = node("option", label(item));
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
      card.append(node("p", sourceLabel(device), "source"), node("h3", label(device) + " · " + label(metric)));
      const value = node("p", missing ? "—" : formatNumber(reading.value), "value");
      if (!missing) value.append(node("span", " " + metric.unit, "unit"));
      card.append(value);
      const status = !online ? "offline" : missing ? "missing" : stale ? "stale" : "fresh";
      card.append(node("span", tr(status), status === "fresh" ? "badge" : "badge warn"));
      if (reading) card.append(node("p", formatTime(reading.ts), "muted"));
      cards.push(card);
    }
  }
  el("cards").replaceChildren(...cards);
  el("updated").textContent = tr("checked") + " " + new Date(data.now * 1000).toLocaleTimeString(locale());
  const simulated = config.devices.filter(d => d.source === "simulated").length;
  const messages = [];
  if (simulated) messages.push(tr(simulated === config.devices.length ? (config.guided ? "simulated" : "demo") : "mixed"));
  if (problems) messages.push(tr("problems") + " · " + problems);
  if (data.health.errors.length) messages.push(tr("error") + " · " + data.health.errors.map(message => {
    const [id, code] = message.split(": ");
    const device = config.devices.find(d => d.id === id);
    return device && Object.hasOwn(words[language], code) ? label(device) + " · " + tr(code) : message;
  }).join(" · "));
  if (!messages.length) messages.push(tr("active"));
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
  if (!history) return;
  if (!history.points.length) {
    holder.append(node("p", tr("empty"), "muted"));
    return;
  }
  const points = history.points;
  const width = Math.max(250, holder.clientWidth);
  const height = 245, left = 56, right = 14, top = 15, bottom = 42;
  const low = Math.min(...points.map(p => p.value));
  const high = Math.max(...points.map(p => p.value));
  const padding = (high - low) * .1 || Math.max(1, Math.abs(low) * .05);
  const min = low - padding, max = high + padding;
  const first = history.start, last = history.end;
  const x = ts => left + (ts - first) / (last - first || 1) * (width - left - right);
  const y = value => top + (max - value) / (max - min) * (height - top - bottom);
  const svg = svgNode("svg", {viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": tr("chartAlt")});
  for (let i = 0; i <= 4; i++) {
    const v = min + (max - min) * i / 4, py = y(v);
    svg.append(svgNode("line", {x1: left, x2: width - right, y1: py, y2: py, stroke: "#d8e2e5"}));
    svg.append(svgNode("text", {x: left - 8, y: py + 4, "text-anchor": "end"}, formatNumber(v)));
  }
  const longPeriod = last - first >= 86400;
  const ticks = width < 480 ? (longPeriod ? 2 : 3) : 5;
  for (let i = 0; i < ticks; i++) {
    const ts = first + (last - first) * i / (ticks - 1);
    const text = new Date(ts * 1000).toLocaleString(locale(), {
      ...(longPeriod ? {day: "2-digit", month: "2-digit"} : {}),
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

function clearHistory(message) {
  requestNumber++;
  lastHistory = null;
  el("export").removeAttribute("href");
  el("export").setAttribute("aria-disabled", "true");
  el("point-table").hidden = true;
  el("series").textContent = "";
  el("chart-note").textContent = tr(message);
  el("chart").replaceChildren();
  el("points").replaceChildren();
}

async function refreshHistory(reset = true) {
  if (!online) return;
  if (reset) clearHistory("loadingNow");
  const serial = ++requestNumber;
  const period = el("period").value;
  if (period === "custom" && !customRange) {
    clearHistory(rangeInvalid ? "invalid" : "choose");
    return;
  }
  const end = latest.now + 1;
  const range = period === "custom" ? customRange : {start: end - Number(period), end};
  const device = config.devices.find(d => d.id === el("device").value);
  const metric = device.metrics.find(m => m.id === el("metric").value);
  const query = new URLSearchParams({device: device.id, metric: metric.id, ...range, instance: config.instance});
  try {
    const data = await get("/api/history?" + query);
    if (serial !== requestNumber) return;
    lastHistory = data;
    el("export").href = "/api/export?" + query;
    el("export").removeAttribute("aria-disabled");
    el("series").textContent = [label(device), label(metric) + " (" + metric.unit + ")", sourceLabel(device)].join(" · ");
    el("chart-note").textContent = data.points.some(p => p.count > 1)
      ? tr("buckets") + " " + data.bucket_seconds + " s. " + tr("csv")
      : data.points.length === 1 ? tr("single") : data.points.length + " " + tr("displayed");
    drawChart(data);
    el("point-table").hidden = data.points.length === 0;
    el("points").replaceChildren(...data.points.map(p => {
      const row = node("tr");
      row.append(node("td", formatTime(p.ts)), node("td", formatNumber(p.value)), node("td", p.count));
      return row;
    }));
  } catch (error) {
    if (serial !== requestNumber) return;
    if (error.message === "409") {
      disconnect("restarted");
    } else {
      clearHistory("historyError");
    }
  }
}

function disconnect(message) {
  online = false;
  clearHistory(message);
  if (latest) renderLatest(latest);
  notice(tr(message), true);
}

async function refresh() {
  const serial = ++latestRequest;
  try {
    const data = await get("/api/latest");
    if (serial !== latestRequest) return;
    if (!config || config.instance !== data.instance) {
      if (config) disconnect("restarted");
      const current = await get("/api/config");
      if (serial !== latestRequest) return;
      if (current.instance !== data.instance) {
        disconnect("restarted");
        return;
      }
      if (current.guided && !current.devices.length) {
        location.replace("/setup?lang=" + language);
        return;
      }
      config = current;
      translate();
      menu();
      options(el("device"), config.devices);
      const params = new URLSearchParams(location.search);
      if (config.devices.some(d => d.id === params.get("device"))) el("device").value = params.get("device");
      setMetrics();
      if ([...el("metric").options].some(o => o.value === params.get("metric"))) el("metric").value = params.get("metric");
    }
    latest = data;
    online = true;
    renderLatest(data);
    await refreshHistory(false);
  } catch {
    if (serial === latestRequest) disconnect("connection");
  }
}

function init() {
  translate();
  el("language").addEventListener("change", () => {
    const device = el("device").value, metric = el("metric").value;
    language = el("language").value;
    const url = new URL(location.href);
    url.searchParams.set("lang", language);
    window.history.replaceState(null, "", url);
    translate();
    if (config) {
      menu();
      options(el("device"), config.devices);
      el("device").value = device;
      setMetrics();
      el("metric").value = metric;
    }
    if (online) {
      renderLatest(latest);
      refreshHistory();
    } else {
      refresh();
    }
  });
  el("device").addEventListener("change", () => { setMetrics(); refreshHistory(); });
  el("metric").addEventListener("change", () => refreshHistory());
  el("period").addEventListener("change", () => {
    el("custom").hidden = el("period").value !== "custom";
    if (!el("custom").hidden && !el("start").value) {
      el("start").value = localInput(new Date(Date.now() - 3600000));
      el("end").value = localInput(new Date());
    }
    refreshHistory();
  });
  el("custom").addEventListener("submit", event => {
    event.preventDefault();
    const start = Math.floor(new Date(el("start").value).getTime() / 1000);
    const end = Math.floor(new Date(el("end").value).getTime() / 1000);
    rangeInvalid = !Number.isFinite(start) || !Number.isFinite(end) || start < 0 ||
      end <= start || end - start > 31 * 86400;
    customRange = rangeInvalid ? null : {start, end};
    refreshHistory();
  });
  for (const field of ["start", "end"]) {
    el(field).addEventListener("input", () => {
      customRange = null;
      rangeInvalid = false;
      refreshHistory();
    });
  }
  new ResizeObserver(() => { if (lastHistory) drawChart(lastHistory); }).observe(el("chart"));
  refresh();
  setInterval(refresh, 10000);
}

init();
