"use strict";

const copy = {
  local: ["Sur cet ordinateur", "On this computer"],
  setup: ["CONFIGURATION", "SETUP"], dashboard: ["Voir le tableau de bord", "View dashboard"],
  new: ["Nouvel appareil", "New device"], point: ["Nouveau point", "New point"], reconnect: ["Reconnecter", "Reconnect"],
  pick: ["Appareil", "Device"], connection: ["Connexion", "Connection"], nameStep: ["Nom de l’appareil", "Device name"],
  pointStep: ["Point de mesure", "Measurement"], preview: ["Vérification", "Review"],
  step: ["Étape", "Step"], next: ["Continuer", "Continue"], back: ["Retour", "Back"], test: ["Tester la lecture", "Test reading"],
  save: ["Enregistrer", "Save"], wait: ["Un instant…", "Please wait…"],
  tipTitle: ["Bon à savoir", "Good to know"],
  tip: ["Un point correspond à une mesure. Un seul appareil peut fournir plusieurs points, par exemple la température et l’humidité.", "A point is one measurement. A single device can provide several points, such as temperature and humidity."],
  tipReal: ["Le kit lit les valeurs de l’appareil sans changer ses réglages. Vérifiez la première valeur sur l’appareil.", "The kit reads the device without changing its settings. Check the first value against the device."],
  chooseSource: ["Que voulez-vous suivre ?", "What would you like to monitor?"],
  pickHelp: ["Pour un premier essai sans matériel, choisissez la simulation.", "To try the kit without hardware, choose the simulator."],
  simulated: ["Simulation", "Simulator"], example: ["Essayer avec des valeurs fictives", "Try it with sample readings"],
  w1: ["Sonde DS18B20", "DS18B20 probe"], linux: ["Température via Linux et 1-Wire", "Temperature with Linux and 1-Wire"],
  shelly: ["Prise Shelly Plus", "Shelly Plus plug"], plug: ["Consommation électrique par Wi-Fi", "Power readings over Wi-Fi"],
  modbus: ["Modbus TCP", "Modbus TCP"], gateway: ["Compteur ou passerelle réseau", "Meter or network gateway"],
  pickExisting: ["Quel appareil ?", "Which device?"], device: ["Appareil", "Device"], deviceName: ["Nom de l’appareil", "Device name"],
  existingHelp: ["Choisissez l’appareil qui fournit la nouvelle mesure.", "Choose the device that reports the new reading."],
  same: ["Utilisez cette option si l’adresse ou le mot de passe du même appareil a changé. Pour un autre appareil, créez une nouvelle fiche.", "Use this only if the same device has a new address or password. For a different device, choose New device."],
  deviceHelp: ["Choisissez un nom facile à reconnaître sur le tableau de bord.", "Give the device a name you will recognise on the dashboard."],
  networkHelp: ["L’appareil doit déjà être connecté à votre réseau privé de confiance. Indiquez son adresse actuelle, sans http://.", "Use a device already connected to your trusted private network. Enter its current address without http://."],
  ip: ["Adresse IP de l’appareil", "Device IP address"], gatewayIp: ["IP du compteur ou de la passerelle", "Meter or gateway IP"],
  unitId: ["Numéro du compteur (Unit ID, de 1 à 247)", "Meter address (Unit ID, 1 to 247)"],
  password: ["Mot de passe local de la prise (si activé)", "Local plug password (if enabled)"],
  shellyHelp: ["Utilisez le compte local admin de la prise, jamais le mot de passe Wi-Fi. Le mot de passe reste en mémoire. Après un arrêt, cliquez sur Reconnecter pour le saisir à nouveau.", "Use the plug’s local admin password. Never enter your Wi-Fi password. The kit keeps it in memory. After a restart, select Reconnect and enter it again."],
  bridge: ["Reprenez le numéro du compteur indiqué par l’installateur. La passerelle le transmet au bon appareil. Le kit ne modifie aucun réglage réseau.", "Enter the meter ID supplied by your installer. The gateway uses it to reach the correct device. The kit leaves network settings unchanged."],
  sensor: ["Identifiant 1-Wire", "1-Wire ID"], detected: ["Sondes détectées", "Detected probes"],
  notFound: ["Aucune sonde détectée. Vérifiez que Linux affiche un dossier 28-… dans /sys/bus/w1/devices/.", "No probe found. Check for a 28-… directory in /sys/bus/w1/devices/ on Linux."],
  metricName: ["Nom du point", "Point name"], unit: ["Unité", "Unit"], channel: ["Mesure du premier canal", "First channel reading"],
  apower: ["Puissance", "Power"], voltage: ["Tension", "Voltage"], current: ["Courant", "Current"], energy: ["Énergie", "Energy"],
  temperature: ["Température", "Temperature"], humidity: ["Humidité", "Humidity"], workshop: ["Atelier", "Workshop"],
  choose: ["Choisir", "Choose"], function: ["Fonction de lecture", "Read function"], offset: ["Adresse (à partir de 0)", "Address (zero-based)"], factor: ["Facteur multiplicateur", "Scale factor"],
  modbusHelp: ["Consultez la table du fabricant. Pour une valeur en dixièmes, utilisez 0,1. Le format float32 lit deux registres, mot fort en premier.", "Check the manufacturer’s register map. Use 0.1 for values in tenths. Float32 reads two registers, high word first."],
  simHelp: ["Réglez les limites des valeurs fictives. Vous pourrez ajouter d’autres points au même appareil.", "Set the range of the simulated readings. You can add more points to the same device later."],
  measureHelp: ["Choisissez une mesure indiquée dans la notice de votre appareil.", "Choose a measurement listed in your device manual."],
  permission: ["Je suis autorisé à lire cet appareil.", "I have permission to read this device."],
  confirmSame: ["Je confirme qu’il s’agit du même appareil et que je suis autorisé à le lire.", "I confirm this is the same device and I have permission to read it."],
  ready: ["Lecture réussie", "Reading received"], verify: ["Vérifiez la valeur avant d’enregistrer. Le test reste valable deux minutes.", "Check the value before saving. The test is valid for two minutes."],
  cadence: ["La collecte se répète toutes les 30 secondes. Gardez le kit ouvert.", "Collection repeats every 30 seconds. Keep the kit running."],
  serverCadence: ["Le serveur enregistre les relevés toutes les 30 secondes. Vous pouvez fermer cet onglet.", "The server records readings every 30 seconds. You can close this tab."],
  invalid: ["Vérifiez les champs. Maximum 32 appareils et 16 points par appareil.", "Check the fields. You can have up to 32 devices and 16 points per device."],
  auth: ["Vérifiez le mot de passe local de la prise. Si elle est déjà enregistrée, choisissez Reconnecter.", "Check the local plug password. For an existing plug, choose Reconnect."],
  unreachable: ["Connexion impossible. Vérifiez l’IP privée, le port et le réseau de l’appareil.", "Cannot connect. Check the private IP, port and device network."],
  duplicate: ["Ce nom ou cette mesure existe déjà. Choisissez-en un autre.", "This name or measurement already exists. Choose another."],
  field: ["La prise ne fournit pas cette mesure. Essayez un autre choix.", "The plug does not report this measurement. Choose another."],
  register: ["Vérifiez l’IP, le numéro du compteur, la fonction et l’adresse dans la table du fabricant.", "Check the IP, unit ID, function and address against the manufacturer’s register map."],
  response: ["Réponse illisible. Vérifiez le modèle et le protocole.", "Unexpected reply. Check the model and protocol."],
  connectionLost: ["Serveur indisponible. Rouvrez le tableau de bord depuis le kit pour vérifier les points enregistrés.", "Server unavailable. Reopen the dashboard from the kit to check which points were saved."],
  unavailable: ["Pour créer des points, arrêtez la démo et lancez python3 -m readings_kit dans le même dossier.", "To create points, stop the demo and run python3 -m readings_kit from the same folder."],
  retry: ["Recharger", "Reload"], expired: ["Le test a expiré ou la configuration a changé. Rechargez avant de refaire le test.", "The test expired or the configuration changed. Reload and test again."],
  probe: ["Sonde illisible. Vérifiez l’identifiant et le fichier w1_slave.", "Cannot read the probe. Check its ID and w1_slave file."],
  range: ["Le maximum doit dépasser le minimum.", "Maximum must be greater than minimum."],
  storage: ["Vérifiez le fichier de données, les droits et l’espace libre.", "Check the database file, permissions and free space."],
  busy: ["Un test est en cours. Réessayez dans quelques secondes.", "A test is running. Try again in a few seconds."]
};

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const action = ["point", "reconnect"].includes(params.get("action")) ? params.get("action") : "new";
let lang = params.get("lang") === "en" ? "en" : "fr";
const t = key => (copy[key] || copy.invalid)[lang === "en" ? 1 : 0];
const steps = action === "point" ? ["pick", "point", "preview"]
  : action === "reconnect" ? ["pick", "connection", "preview"] : ["pick", "connection", "point", "preview"];
let stage = 0, setup, source, existing, preview, busy = false;
const units = {apower: "W", voltage: "V", current: "A", energy: "Wh"};

function display(id, visible) {
  const element = $(id);
  element.hidden = !visible;
  for (const input of element.querySelectorAll("input, select")) input.disabled = !visible;
}

function error(key) {
  $("error").hidden = !key;
  $("error").textContent = key ? t(key) : "";
  $("retry").hidden = !["connectionLost", "expired", "unavailable"].includes(key);
  $("retry").href = location.href;
}

function translate() {
  document.documentElement.lang = lang;
  $("language").value = lang;
  document.querySelectorAll("[data-t]").forEach(n => n.textContent = t(n.dataset.t));
  const name = setup?.instance_name;
  if (name) $("installation").textContent = name;
  document.title = name ? name + " · Local Readings Kit" : "Local Readings Kit";
  $("title").textContent = t(action);
  $("dashboard").href = "/?lang=" + lang;
  $("dashboard").hidden = !setup?.devices.length;
}

function show(index) {
  stage = index;
  error(null);
  const step = steps[stage];
  const isNew = action === "new", reconnect = action === "reconnect";
  const network = ["shelly", "modbus"].includes(source);
  const reading = stage === steps.length - 2;
  const stepNames = {pick: "pick", connection: source === "simulated" ? "nameStep" : "connection",
    point: "pointStep", preview: "preview"};
  $("steps").replaceChildren(...steps.map((s, i) => {
    const li = document.createElement("li"), icon = document.createElement("span");
    icon.textContent = i < stage ? "✓" : i + 1;
    if (i < stage) li.className = "done";
    if (i === stage) li.setAttribute("aria-current", "step");
    li.append(icon, t(stepNames[s]));
    return li;
  }));
  $("progress").textContent = t("step") + " " + (stage + 1) + " / " + steps.length;
  $("tip").textContent = t(stage && source !== "simulated" ? "tipReal" : "tip");
  const cadence = document.querySelector('[data-t="cadence"]');
  if (cadence && setup?.instance_name) cadence.textContent = t("serverCadence");
  const titles = {pick: isNew ? "chooseSource" : "pickExisting", connection: source, point: "pointStep", preview: "ready"};
  const help = {pick: isNew ? "pickHelp" : reconnect ? "same" : "existingHelp",
    connection: network ? "networkHelp" : "deviceHelp", point: source === "simulated" ? "simHelp" : "measureHelp", preview: "verify"};
  $("heading").textContent = t(titles[step]);
  $("help").textContent = t(help[step]);
  $("wizard").hidden = false;
  for (const name of ["pick", "connection", "point", "preview"]) display(name, step === name);
  if (step === "pick") {
    $("choices").hidden = !isNew;
    display("existing-wrap", !isNew);
    if (!isNew) selectExisting();
  }
  if (step === "connection") {
    display("name-wrap", isNew);
    display("probe-fields", source === "w1");
    $("detection").textContent = setup.probes.length ? t("detected") + " · " + setup.probes.join(", ") : t("notFound");
    display("network", network);
    $("network-help").textContent = t(source === "shelly" ? "shellyHelp" : "bridge");
    $("ip").previousElementSibling.textContent = t(source === "modbus" ? "gatewayIp" : "ip");
    display("address-wrap", source === "modbus" && isNew);
    display("password-wrap", source === "shelly");
  }
  if (step === "point") {
    display("shelly-wrap", source === "shelly");
    display("limits", source === "simulated");
    display("register", source === "modbus");
    $("unit").readOnly = source === "shelly" || source === "w1";
  }
  display("consent", reading && source !== "simulated");
  $("permission").textContent = t(reconnect ? "confirmSame" : "permission");
  if (step === "preview") {
    $("summary").textContent = [t(source), preview.device, preview.metric].join(" · ");
    $("value").textContent = new Intl.NumberFormat(lang, {maximumSignificantDigits: 10}).format(preview.value) + " " + preview.unit;
  }
  $("back").hidden = stage === 0;
  $("next").hidden = !stage && isNew;
  $("next").textContent = t(step === "preview" ? "save" : reading ? "test" : "next");
  if (stage) $("heading").focus();
}

function selectExisting() {
  existing = setup.devices.find(d => d.id === $("existing").value);
  source = existing.source;
  $("details").textContent = [t(source), existing.ip, ...existing.metrics.map(m => m.label)].filter(Boolean).join(" · ");
}

function shellyPoint() {
  const field = $("field").value;
  $("metric").value = t(field);
  $("unit").value = units[field];
}

function unusedName(base, items) {
  let name = base, i = 1;
  while (items.some(item => item.label.toLowerCase() === name.toLowerCase())) name = base + " " + ++i;
  return name;
}

function prepare() {
  $("authorized").checked = false;
  $("password").value = "";
  $("ip").value = existing?.ip || "";
  $("port").value = existing?.port || (source === "shelly" ? 80 : 502);
  $("unit-id").value = "";
  $("sensor").value = setup.probes.length === 1 ? setup.probes[0] : "";
  $("name").value = source === "simulated" ? unusedName(t("workshop"), setup.devices) : "";
  const humidity = source === "simulated" && existing;
  $("metric").value = source === "modbus" ? "" : unusedName(t(humidity ? "humidity" : "temperature"), existing?.metrics || []);
  $("unit").value = source === "modbus" ? "" : humidity ? "%" : "°C";
  $("low").value = humidity ? 40 : 18;
  $("high").value = humidity ? 60 : 24;
  $("function").value = $("offset").value = "";
  $("kind").value = "uint16";
  $("factor").value = 1;
  if (source === "shelly") {
    for (const o of $("field").options) o.disabled = !!existing?.metrics.some(m => m.field === o.value);
    $("field").value = [...$("field").options].find(o => !o.disabled)?.value || "apower";
    shellyPoint();
  }
  show(1);
}

function requestData() {
  const data = {action, source, authorized: $("authorized").checked};
  if (existing) data.device = existing.id;
  else data.name = $("name").value;
  if (source === "w1") data.sensor_id = $("sensor").value.trim();
  if (action !== "point" && ["shelly", "modbus"].includes(source)) {
    data.ip = $("ip").value.trim();
    data.port = $("port").valueAsNumber;
    if (source === "shelly") data.password = $("password").value;
    else if (action === "new") data.unit_id = $("unit-id").valueAsNumber;
  }
  if (action !== "reconnect") {
    data.metric = $("metric").value;
    data.unit = $("unit").value;
    if (source === "simulated") Object.assign(data, {low: $("low").valueAsNumber, high: $("high").valueAsNumber});
    if (source === "modbus") Object.assign(data, {function: Number($("function").value), address: $("offset").valueAsNumber,
      kind: $("kind").value, factor: $("factor").valueAsNumber});
    if (source === "shelly") data.field = $("field").value;
  }
  return data;
}

async function post(path, data) {
  const response = await fetch("/api/setup/" + path, {
    method: "POST", headers: {"Content-Type": "application/json", "X-Setup-Version": setup.instance},
    body: JSON.stringify(data), signal: AbortSignal.timeout(16000)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

$("wizard").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  if (stage === 0) {
    if (action !== "new") prepare();
    return;
  }
  if (stage < steps.length - 2) return show(stage + 1);
  const saving = steps[stage] === "preview";
  const payload = saving ? {ticket: preview.ticket} : requestData();
  busy = true;
  $("back").disabled = $("next").disabled = $("language").disabled = true;
  $(steps[stage]).inert = true;
  $("next").textContent = t("wait");
  error(null);
  try {
    if (saving) {
      const result = await post("save", payload);
      $("password").value = "";
      location.replace("/?" + new URLSearchParams({lang, device: result.device, metric: result.metric}));
      return;
    }
    preview = await post("test", payload);
    show(stage + 1);
  } catch (err) {
    error(Object.hasOwn(copy, err.message) ? err.message : "connectionLost");
  } finally {
    busy = false;
    $("back").disabled = $("next").disabled = $("language").disabled = false;
    document.querySelectorAll("[inert]").forEach(n => n.inert = false);
    $("next").textContent = t(steps[stage] === "preview" ? "save" : "test");
  }
});

$("back").onclick = () => {
  if (steps[stage] === "connection") $("password").value = "";
  show(stage - 1);
};
$("field").onchange = shellyPoint;
$("existing").onchange = selectExisting;
for (const id of ["ip", "port", "unit-id", "sensor", "offset", "function"]) {
  $(id).addEventListener("input", () => {
    $("authorized").checked = false;
    if (id === "ip" || id === "port") $("password").value = "";
  });
}
$("language").onchange = () => {
  lang = $("language").value;
  params.set("lang", lang);
  history.replaceState(null, "", location.pathname + "?" + params);
  translate();
  if (setup) show(stage);
};
for (const button of $("choices").children) button.onclick = () => {
  source = button.value;
  prepare();
};

async function start() {
  translate();
  try {
    const response = await fetch("/api/setup", {signal: AbortSignal.timeout(8000)});
    if (!response.ok) return error(response.status === 404 ? "unavailable" : "connectionLost");
    setup = await response.json();
    translate();
    for (const id of setup.probes) $("detected").append(new Option(id, id));
    if (action !== "new") {
      const devices = setup.devices.filter(d => action === "reconnect" ? !!d.ip :
        d.source !== "w1" && d.metrics.length < (d.source === "shelly" ? 4 : 16));
      if (!devices.length) return location.replace("/setup?lang=" + lang);
      for (const d of devices) $("existing").append(new Option(d.label, d.id));
    }
    show(0);
  } catch {
    error("connectionLost");
  }
}

window.addEventListener("pagehide", () => { $("password").value = ""; });
start();
