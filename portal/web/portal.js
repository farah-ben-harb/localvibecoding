"use strict";

const paths = {
  logo: "M8 5 1 12l7 7M16 5l7 7-7 7M14 2l-4 20",
  dashboard: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  models: "M12 2 2 7l10 5 10-5zM2 12l10 5 10-5M2 17l10 5 10-5",
  keys: "M14 13a5 5 0 1 0-3-3L2 19v3h4l2-2v-2h3zM17 7h.1",
  wizard: "M7 6H2v14h20V6h-5M6 11l3 3-3 3m6 0h5M12 2v7m-3-4 3-3 3 3",
  people: "M15 20v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0M16 4a3.5 3.5 0 0 1 0 7m2 3a5 5 0 0 1 4 5v1",
  audit: "M5 3h14v18H5zM9 8h6M9 12h6M9 16h4",
  logout: "M10 3H4v18h6M9 12h12m-5-5 5 5-5 5",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  plus: "M5 12h14M12 5v14",
  request: "M2 13h5l4-9 4 16 3-7h4",
  input: "M4 20 19 5M8 5h11v11",
  output: "M20 4 5 19M5 8v11h11",
  check: "M4 12l5 5L20 6",
  copy: "M9 9h12v12H9zM15 6V3H3v12h3",
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M6 6l12 12M6 18 18 6",
  refresh: "M20 10a8 8 0 1 0-1 7M20 4v6h-6",
  monitor: "M3 4h18v13H3zM12 17v4M8 21h8",
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
const esc = value => String(value).replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[c]);
const num = n => Number(n).toLocaleString("fr-FR");
const date = n => new Date(n * 1000).toLocaleString("fr-FR", {dateStyle: "medium", timeStyle: "short"});
const badge = (text, tone = "") => `<span class="badge ${tone}">${text}</span>`;
const brand = `<div class="brand">${icon("logo")}<div>LocalVibeCoding<small>ESIGELEC · Portail IA</small></div></div>`;
const app = document.querySelector("#app");
const modal = document.querySelector("#modal");
const notice = document.querySelector("#notice");
let user, csrf, data, models, page, selection, timer, requestNumber = 0;
const simulated = () => data.mode === "simulation";
const usageLabel = () => ({simulation:"Données simulées", mock:"Réponses HTTP simulées", litellm:"Données LiteLLM"})[data.source];
const isAdmin = () => user.role === "admin";
const active = () => data.keys.find(k => k.state === "active");
const pending = () => data.keys.find(k => ["uncertain", "creating", "revoking", "checking"].includes(k.state));
const operation = () => crypto.randomUUID().replaceAll("-", "");
const actions = {dashboard: "Tableau de bord", models: "Catalogue", keys: "Clés virtuelles",
  wizard: "Configurer un agent", people: "Utilisateurs", audit: "Journal d’audit"};
const button = (action, label, symbol, cls = "") =>
  `<button type="button" class="${cls}" data-action="${action}">${symbol ? icon(symbol) : ""}${label}</button>`;
function notify(message) {
  notice.textContent = message;
  notice.classList.add("show");
  clearTimeout(timer);
  timer = setTimeout(() => notice.classList.remove("show"), 5000);
}
async function api(path, body, method = "POST") {
  const options = body === undefined ? {} : {
    method, headers: {"Content-Type": "application/json", "X-CSRF-Token": csrf || ""},
    body: JSON.stringify(body)
  };
  const response = await fetch("/api/" + path, options);
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401 && path !== "login") await login();
    throw new Error(result.detail || "Service indisponible.");
  }
  return result;
}
async function login() {
  requestNumber++;
  user = csrf = data = selection = null;
  modal.close();
  modal.replaceChildren();
  const health = await fetch("/api/status", {cache:"no-store"}).then(response => response.json());
  if (!["simulation","litellm"].includes(health.mode)) throw new Error("Mode du portail indisponible.");
  const demo = health.mode === "simulation";
  if (health.oidc) {
    app.innerHTML = `<div class="login"><section><div class="stack">${brand}
      <h1>Connexion</h1><a class="primary" href="/api/oidc/start">Se connecter avec le fournisseur d’identité</a>
      </div></section></div>`;
    return;
  }
  app.innerHTML = `<div class="login"><aside>${brand}<div><h1>Vos modèles IA, en local.</h1>
    <p>Consultez votre consommation, gérez votre clé et configurez vos agents de développement.</p></div>
    <small>LocalVibeCoding AI · ESIGELEC</small></aside>
    <section><form class="stack" id="login">${brand}<div>${badge(demo ? "Démonstration locale" : "Accès LiteLLM", "warn")}</div>
    <div><h1>Connexion</h1><p>${demo ? "Utilisez votre compte de démonstration." : "Utilisez votre compte du portail."}</p></div>
    <label>Identifiant<input name="login" required autocomplete="username" maxlength="40"></label>
    <label>Mot de passe<input name="password" type="password" required autocomplete="current-password" maxlength="128"></label>
    <button class="primary">Se connecter ${icon("arrow")}</button>
    <small>${demo ? "Les données et la passerelle sont simulées. " : ""}Le SSO institutionnel est en préparation.</small>
    </form></section></div>`;
}
function layout(content) {
  const sections = isAdmin() ? ["dashboard", "people", "keys", "models", "audit"] :
    ["dashboard", "models", "keys", "wizard"];
  const initials = user.name.split(" ").slice(0, 2).map(s => s[0]).join("");
  app.innerHTML = `<aside class="sidebar">${brand}
    <button id="close-nav" class="plain" aria-label="Fermer" data-action="menu">${icon("close")}</button>
    <nav aria-label="Navigation principale">${sections.map(id => `<button data-action="${id}" ${page === id ? 'aria-current="page"' : ""}>
      ${icon(id)}${actions[id]}</button>`).join("")}</nav>
    <div class="account"><div class="row"><span class="avatar">${esc(initials)}</span><div>
      <strong>${esc(user.name)}</strong><small>${isAdmin() ? "Administration" : "Étudiant"}</small></div></div>
      ${button("logout", "Se déconnecter", "logout", "logout")}</div></aside>
    <div class="main"><header class="topbar split"><div class="row">
      <button id="menu" class="plain" aria-label="Menu" data-action="menu">${icon("menu")}</button>
      <small>${isAdmin() ? "Espace administrateur" : "Espace étudiant"}</small>
      ${badge(simulated() ? "Mode simulation" : data.source === "mock" ? "Mode HTTP simulé" : "Mode LiteLLM", "warn")}</div>
      <div class="row">${badge('<i class="dot"></i> LiteLLM ' + (data.online === null ? "· état inconnu" : data.online ? "simulé" : "indisponible"), data.online ? "" : "warn")}
      <button class="plain" aria-label="Actualiser" data-action="refresh">${icon("refresh")}</button></div></header>
      <main>${content}</main></div>`;
}
function heading(title, text, action = "") {
  return `<div class="heading split"><div><h1>${title}</h1><p>${text}</p></div>${action}</div>`;
}
function metric(label, value, symbol, tone, note) {
  return `<div class="card metric"><div class="row"><span class="tile ${tone}">${icon(symbol)}</span>${label}</div>
    <div class="value">${value}</div><small>${note}</small></div>`;
}
const sum = (rows, field) => rows.reduce((acc, r) => acc + r[field], 0);
const tokens = rows => sum(rows, "input") + sum(rows, "output");
function chart() {
  const days = Array.from({length: 7}, (_, i) => {
    const day = data.start / 86400 + i;
    const rows = data.usage.filter(r => r.day === day);
    return {day, input: sum(rows, "input"), output: sum(rows, "output")};
  });
  const max = Math.max(1000, Math.ceil(Math.max(...days.map(d => d.input + d.output)) / 1000) * 1000);
  return `<section class="card stack"><div class="split"><h2>Consommation de tokens</h2>
    <div class="legend"><span><i></i>Entrée</span><span><i></i>Sortie</span></div></div>
    <small>7 derniers jours · UTC · ${usageLabel()}</small>
    <div class="chart"><div class="axis">${[1,.75,.5,.25,0].map(v => `<span>${num(max*v)}</span>`).join("")}</div>
    <div class="bars">${days.map(d => {
      const label = new Date(d.day * 86400000).toLocaleDateString("fr-FR", {day:"2-digit",month:"2-digit",timeZone:"UTC"});
      const description = `${label} · ${num(d.input)} en entrée, ${num(d.output)} en sortie`;
      return `<div class="column" title="${description}"><svg role="img" aria-label="${description}" viewBox="0 0 40 ${max}"
        preserveAspectRatio="none"><rect x="0" y="${max-d.input-d.output}" width="40" height="${d.input}" fill="#14ad98"/>
        <rect x="0" y="${max-d.output}" width="40" height="${d.output}" fill="#8376e9"/></svg><span>${label}</span></div>`;
    }).join("")}</div></div></section>`;
}
function quota(label, used, limit) {
  return `<div class="quota"><div class="split"><strong>${label}</strong><span>${num(used)} / ${num(limit)}</span></div>
    <progress aria-label="${label}" value="${used}" max="${limit}"></progress><small>${num(Math.max(0, limit-used))} restants</small></div>`;
}
function table(headers, rows) {
  return `<div class="table-scroll"><table><thead><tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.join("")}</tbody></table></div>`;
}
function dashboard() {
  const rows = data.usage;
  const count = state => data.keys.filter(k => k.state === state).length;
  const admin = isAdmin();
  if (!rows || !rows.length) {
    return heading(admin ? "Vue d’ensemble" : "Bonjour, " + esc(user.name.split(" ")[0]),
      rows === null ? "Consommation indisponible" : "Aucune activité enregistrée sur cette période", admin ? button("people","Gérer les utilisateurs","people","primary") :
        button("wizard","Configurer un agent","arrow","primary")) +
      `<div class="grid"><section class="card stack"><h2>Clés actives</h2><strong>${count("active")}</strong></section>
        <section class="card stack"><h2>Limites</h2><p>${admin ? "Profil étudiant" : "Votre compte"} ·
        ${admin ? data.profile.rpm : user.rpm} requêtes et ${num(admin ? data.profile.tpm : user.tpm)} tokens par minute</p>
        <small>${data.window ? "Fenêtre de 60 secondes" : "Solde de la fenêtre indisponible"}</small></section></div>`;
  }
  const totals = `<div class="metrics">
    ${metric("Requêtes", num(sum(rows,"requests")), "request", "", `${sum(rows,"errors")} erreur${sum(rows,"errors") > 1 ? "s" : ""} API`)}
    ${metric("Tokens en entrée", num(sum(rows,"input")), "input", "blue", "Sur 7 jours")}
    ${metric("Tokens en sortie", num(sum(rows,"output")), "output", "purple", "Sur 7 jours")}
    ${admin ? metric("Utilisateurs", data.users.length, "people", "gold", `${count("active")} clé${count("active") > 1 ? "s actives" : " active"}`) :
      metric("Clés actives", count("active") + " <small>/ 1</small>", "keys", "gold", active() ? "Claude Code et OpenCode" : "Aucune clé active")}
    </div>`;
  const panel = admin ? `<section class="card stack"><h2>État du service</h2>
    <div class="split">Clés actives <strong>${count("active")}</strong></div>
    <div class="split">Expirées / révoquées <strong>${count("expired")} / ${count("revoked")}</strong></div>
    <div class="split">Refus de connexion <strong>${data.denied}</strong></div>
    <div class="split">Dépassements de quota <strong>${simulated() ? sum(rows,"exceeded") : "Indisponible"}</strong></div>
    <div class="divider"><small>Latence, débit et état des services réels</small><p>Indisponibles</p></div>
    ${simulated() ? `<div class="actions"><a href="http://127.0.0.1:3000" target="_blank" rel="noopener noreferrer">Grafana ↗</a>
      <a href="http://127.0.0.1:9090" target="_blank" rel="noopener noreferrer">Prometheus ↗</a></div>` : ""}</section>` :
    `<section class="card summary"><div class="split"><h2>Mes quotas</h2>${badge("60 secondes","neutral")}</div>
      ${data.window ? quota("Requêtes", data.window.requests, user.rpm) + quota("Tokens", data.window.tokens, user.tpm) :
        `<p>${user.rpm} requêtes et ${num(user.tpm)} tokens par minute</p><small>Solde de la fenêtre indisponible</small>`}
      <small>Limites communes à vos deux agents.</small></section>`;
  const aliases = [...new Set(rows.map(r => r.model))];
  const breakdown = aliases.map(alias => {
    const subset = rows.filter(r => r.model === alias);
    return `<tr><td><strong>${esc(alias.replace("local-qwen-", "qwen3:"))}</strong></td><td>${num(sum(subset,"requests"))}</td>
      <td>${num(sum(subset,"input"))}</td><td>${num(sum(subset,"output"))}</td><td>${num(sum(subset,"errors"))}</td></tr>`;
  });
  return heading(admin ? "Vue d’ensemble" : "Bonjour, " + esc(user.name.split(" ")[0]),
    admin ? (data.scope || "Activité de la plateforme") + " · 7 derniers jours" : "Votre activité sur les 7 derniers jours",
    admin ? button("people","Gérer les utilisateurs","people","primary") :
      button("wizard","Configurer un agent","arrow","primary")) + totals +
    `<div class="grid dash">${chart()}${panel}</div>
    <section class="card stack activity"><div class="split"><h2>Activité par modèle</h2>${badge(usageLabel(),"neutral")}</div>
    ${table(["Modèle","Requêtes","Entrée","Sortie","Erreurs"], breakdown)}</section>`;
}

function catalogue() {
  const stat = (title, value, unit = "") => `<div><small>${title}</small>
    <strong>${value == null ? "—" : num(value) + unit}</strong></div>`;
  return heading("Catalogue des modèles", "Modèles locaux via LiteLLM · Accès selon votre profil") +
    `<div class="grid">${models.map((m,i) => {
      const b = m.benchmark;
      return `<article class="card stack model-card">
        <div class="row"><span class="tile ${i ? "purple":""}">${icon("models")}</span>
          <div><h2>${m.name.replace("qwen3:", "Qwen3 ")} </h2><code>${m.alias}</code></div>
          ${badge(m.available === null ? "État inconnu" : m.available ? "Disponible" : "Indisponible", m.available ? "" : "warn")}</div>
        <p class="description">${m.description}</p>
        <div class="detail">${stat("Contexte", m.context, " tokens")}<div><small>Moteur</small><strong>${m.engine}</strong></div>
        <div><small>Accès</small><strong>${isAdmin() ? "Selon profil" : "Autorisé"}</strong></div></div>
        <div class="divider"><h3>Appels d’outils</h3><p>${m.tools}</p></div>
        <div class="divider stack"><div class="split"><h3>Benchmark</h3>${badge(b ? "Mesures réelles" : "Indisponible","info")}</div>
        ${b ? `<div class="detail">${stat("Génération",b.tokens," tok/s")}${stat("TTFT",b.ttft," s")}${stat("Latence",b.latency," s")}
          ${stat("Validation",b.quality," %")}${stat("Succès API",b.success," %")}</div>
          <small>Médianes · ${b.samples} essais · ${b.date} · Ollama, contexte 2 048</small>` : ""}</div>
        ${isAdmin() ? "" : button("model:"+m.alias, "Configurer un agent", "arrow","primary")}</article>`;
    }).join("")}</div>${models.length ? "" : '<p>Aucun modèle attribué. Contactez votre administrateur.</p>'}`;
}
const statuses = {active:"Active", expired:"Expirée", revoked:"Révoquée", creating:"Création en cours",
  revoking:"Révocation en cours", failed:"Échec de création", uncertain:"À vérifier", checking:"Vérification en cours"};
function keys() {
  const canCreate = !isAdmin() && !active() && !pending() && models.length;
  const create = canCreate ? button("issue","Créer une clé","plus","primary") : "";
  const owners = new Map((data.users || []).map(u => [u.id, u.name]));
  const cards = data.keys.map(k => `<article class="card key stack"><div class="split"><div class="row">
    <span class="tile">${icon("keys")}</span><div><h2>${isAdmin() ? esc(owners.get(k.owner)) : "Clé étudiante"}</h2>
    <code>${k.alias}</code></div></div>
    ${badge(statuses[k.state], k.state === "active" ? "" : k.state === "uncertain" ? "warn" : "neutral")}</div>
    <div class="detail"><div><small>Modèles</small><strong>${k.models.join(" · ")}</strong></div>
      <div><small>Expiration</small><strong>${date(k.expires)}</strong></div></div>
    ${k.state === "active" ? `<div class="split divider"><code>•••• •••• •••• ••••</code><div class="actions">
      ${isAdmin() ? "" : button("rotate:"+k.alias,"Renouveler","refresh")}
      ${button("revoke:"+k.alias,"Révoquer",null,"danger")}</div></div>` : ""}
    ${k.state === "uncertain" ? `<p class="alert">Vérifiez cet alias avant de créer une autre clé. Toute clé retrouvée sera révoquée.</p>
      ${button("reconcile:"+k.alias,"Vérifier et révoquer","refresh")}` : ""}</article>`).join("");
  return heading("Clés virtuelles", isAdmin() ? "Identités et révocations" :
    "Une seule clé pour Claude Code et OpenCode. Les quotas restent liés à votre compte.", create) +
    (cards || `<section class="card empty"><span class="tile">${icon("keys")}</span>
      <h2>Aucune clé virtuelle</h2><p>${isAdmin() ? "Aucune émission enregistrée." :
      models.length ? "Créez une clé pour vos modèles autorisés. Le secret sera affiché une seule fois." :
      "Un modèle doit vous être attribué avant la création."}</p>${create}</section>`);
}
const option = (value, label, selected) => `<option value="${esc(value)}" ${selected === value ? "selected" : ""}>${esc(label)}</option>`;
async function wizard() {
  const key = active();
  const allowed = models.filter(m => !key || key.models.includes(m.alias));
  if (!allowed.length) return heading("Configurer un agent", "Aucun modèle autorisé.");
  selection = {agent:"claude", shell:"powershell", ...selection, alias:key?.alias || ""};
  if (!allowed.some(m => m.alias === selection.model)) selection.model = allowed[0].alias;
  let output = `<div class="empty"><span class="tile">${icon("keys")}</span><h2>Créez votre clé étudiante</h2>
    <p>Cette clé donnera accès à vos modèles autorisés depuis les deux agents.</p>
    ${pending() ? button("keys","Vérifier la clé","keys") : button("issue","Créer une clé","plus","primary")}</div>`;
  if (key) {
    const config = await api("wizard/configure", selection);
    output = `<div class="split"><h2>Configuration locale</h2>${button("copy","Copier","copy")}</div>
      <div class="tip"><strong>${simulated() ? "Instructions pour la future connexion réelle" : "Configuration des agents"}</strong><br>
      ${simulated() ? "La clé de démonstration fonctionne uniquement dans le simulateur." : "Utilisez uniquement la clé associée à votre compte."} Utilisez un terminal dédié et un dossier vide.</div>
      <div><small>Adresse API</small><br><code>${config.endpoint}</code></div>
      <pre id="commands">${esc(config.commands)}</pre>
      <small>${selection.agent === "claude" ? "Utilisez les paramètres avec --settings ./claude-settings.json et --strict-mcp-config." :
        "Utilisez le profil lab avec --standalone et --agent lab."} La saisie de la clé est masquée. Après utilisation, effacez la variable avec <code>${esc(config.cleanup)}</code>.</small>
      <div class="actions">${button("check",simulated() ? "Tester la connexion simulée" : "Vérifier la clé côté serveur","monitor","primary")}</div><p id="result" role="status"></p>`;
  }
  return heading("Configurer un agent","Préparez vos paramètres pour le gateway local.") +
    `<div class="grid wizard"><section class="card stack"><h2>Votre environnement</h2>
    <label>Agent</label><div class="choice">${["claude","opencode"].map(a =>
      `<button data-action="agent:${a}" aria-pressed="${selection.agent === a}">${a === "claude" ? "Claude Code" : "OpenCode"}</button>`).join("")}</div>
    <label>Modèle<select name="model">${allowed.map(m => option(m.alias,m.name,selection.model)).join("")}</select></label>
    <label>Clé virtuelle<select name="alias" ${key ? "" : "disabled"}>
      ${key ? option(key.alias,"•••• " + key.alias.slice(-8) + " · " + date(key.expires),key.alias) : option("","Aucune clé active","")}</select></label>
    <label>Système<select name="shell">${["powershell","linux","macos"].map((s,i) =>
      option(s,["Windows PowerShell","Linux · Bash","macOS · Zsh"][i],selection.shell)).join("")}</select></label>
    <p class="tip">La même clé est utilisable avec les deux agents. Votre quota est partagé.</p>
    </section><section class="card stack">${output}</section></div>`;
}
function people() {
  return heading("Utilisateurs", "Gérez les accès aux modèles et les limites par minute.",
    button("new-user","Ajouter un étudiant","plus","primary")) +
    `<section class="card stack"><div class="split"><div><h2>Profil étudiant</h2>
    <p>${data.profile.rpm} requêtes · ${num(data.profile.tpm)} tokens par minute</p></div>
    ${button("profile","Modifier les quotas")}</div></section>
    <section class="card stack">${table(["Compte","Statut","Modèles","Quotas / min",""], data.users.map(u =>
      `<tr><td><strong>${esc(u.name)}</strong><br><small>${esc(u.login)}</small></td>
      <td>${badge(u.enabled ? "Actif" : "Suspendu", u.enabled ? "" : "neutral")}</td>
      <td>${u.models.join("<br>") || "—"}</td><td>${u.role === "admin" ? "Administration" :
        u.rpm + " req. · " + num(u.tpm) + " tok."}</td>
      <td>${u.role === "student" ? button("edit:"+u.id,"Modifier") : ""} ${!simulated() && u.role === "student" && u.enabled ? button("sync:"+u.id,"Synchroniser") : ""}</td></tr>`))}</section>`;
}
async function audit() {
  const entries = await api("admin/audit");
  return heading("Journal d’audit", "100 derniers événements") +
    `<section class="card">${table(["Date","Compte","Action","Cible"],entries.map(r =>
      `<tr><td>${date(r.at)}</td><td>${esc(r.actor || "—")}</td><td>${esc(r.action)}</td>
      <td>${esc(r.target || "—")}</td></tr>`))}</section>`;
}
async function navigate(next) {
  const n = ++requestNumber;
  const [session, dashboardData, catalogueData] = await Promise.all([api("session"),api("dashboard"),api("models")]);
  if (n !== requestNumber) return;
  user = session.user;
  csrf = session.csrf;
  data = dashboardData;
  models = catalogueData;
  page = next;
  const content = await ({dashboard, models:catalogue, keys, wizard, people, audit})[page]();
  if (n === requestNumber) {
    layout(content);
    window.scrollTo(0,0);
  }
}
function dialog(title, content) {
  modal.innerHTML = `<div class="stack"><div class="split"><h2 id="modal-heading">${title}</h2>
    <button class="plain" data-action="close" aria-label="Fermer">${icon("close")}</button></div>${content}</div>`;
  if (!modal.open) modal.showModal();
}
function keyAction(action, alias) {
  const title = {issue:"Créer une clé", rotate:"Renouveler la clé", revoke:"Révoquer la clé", reconcile:"Vérifier l’alias"}[action];
  const issue = action === "issue" || action === "rotate";
  const text = {issue:"La clé couvre tous vos modèles autorisés. Conservez le secret dès sa création.",
    rotate:"La clé actuelle sera révoquée avant la création. Vos compteurs seront conservés.",
    revoke:"Les deux agents perdront immédiatement l’accès avec cette clé.",
    reconcile:"Le portail vérifie le propriétaire de l’alias et révoque toute clé retrouvée."}[action];
  dialog(title,`<form class="stack" id="key-form" data-action="${action}" data-alias="${alias || ""}">
    <p>${text}</p>${issue && !simulated() ? "<p>Durée maximale de recette · 15 minutes</p>" : issue ? `<label>Durée<select name="days"><option value="1">1 jour</option>
      <option selected value="7">7 jours</option><option value="30">30 jours</option></select></label>` : ""}
      <button class="primary">Confirmer</button></form>`);
}
function showSecret(result) {
  dialog(simulated() ? "Votre clé de démonstration" : "Votre clé étudiante",`<p>Copiez-la maintenant. Après fermeture, le secret sera définitivement masqué.</p>
    <code class="secret" id="secret"></code><small>Expiration · ${date(result.expires)}</small>
    <div class="actions">${button("copy-secret","Copier la clé","copy","primary")}${button("close","Terminer")}</div>`);
  modal.querySelector("#secret").textContent = result.secret;
}
function quotaFields(q) {
  return `<div class="detail"><label>Requêtes / min<input type="number" min="1" max="60" required name="rpm" value="${q.rpm}"></label>
    <label>Tokens / min<input type="number" min="1" max="32768" required name="tpm" value="${q.tpm}"></label></div>`;
}
function manage(action, id) {
  const u = data.users.find(v => v.id === id);
  const title = {profile:"Profil étudiant","new-user":"Ajouter un étudiant",edit:"Modifier le compte"}[action];
  const create = `<label>Nom<input required name="name" maxlength="60"></label>
    <label>Identifiant<input required name="login" maxlength="40"></label>
    <label>Mot de passe temporaire<input required name="password" type="password" autocomplete="new-password" minlength="16" maxlength="128"></label>
    <small>Accès initial à Qwen3 1.7B et quotas du profil étudiant.</small>`;
  const edit = u && `<strong>${esc(u.name)}</strong>
    <label class="check"><input type="checkbox" name="enabled" ${u.enabled ? "checked" : ""}>Compte actif</label>
    ${models.map(m => `<label class="check"><input type="checkbox" name="models" value="${m.alias}" ${u.models.includes(m.alias) ? "checked" : ""}>${m.name}</label>`).join("")}
    <label class="check"><input type="checkbox" name="custom" ${u.override_rpm ? "checked" : ""}>Quotas personnalisés</label>
    ${quotaFields(u)}<small>Pour modifier les accès, révoquez d’abord la clé active.</small>`;
  dialog(title,`<form class="stack" id="manage" data-action="${action}" data-id="${id || ""}">
    ${u ? edit : action === "profile" ? quotaFields(data.profile) : create}
    <button class="primary">Enregistrer</button></form>`);
}

async function submit(form) {
  const values = new FormData(form);
  const {action, id, alias} = form.dataset;
  if (form.id === "login") {
    const result = await api("login", Object.fromEntries(values));
    csrf = result.csrf;
    return navigate("dashboard");
  }
  if (form.id === "key-form") {
    const path = alias ? `keys/${alias}/${action}` : "keys";
    const body = {id: operation()};
    if (values.has("days")) body.days = Number(values.get("days"));
    const result = await api(path, body);
    if (result.secret) showSecret(result);
    else modal.close();
    return navigate(page);
  }
  const quota = {rpm: Number(values.get("rpm")), tpm: Number(values.get("tpm"))};
  if (action === "new-user") await api("admin/users", Object.fromEntries(values));
  else if (action === "profile") await api("admin/profile", quota, "PUT");
  else await api("admin/users/" + id, {enabled: values.has("enabled"), models: values.getAll("models"),
    quota: values.has("custom") ? quota : null}, "PUT");
  modal.close();
  notify("Modifications enregistrées.");
  return navigate("people");
}
async function click(action) {
  const [name, value] = action.split(":");
  if (name in actions) return navigate(name);
  if (name === "menu") return document.querySelector(".sidebar").classList.toggle("open");
  if (name === "refresh") return navigate(page);
  if (name === "logout") {
    await api("logout", {});
    return login();
  }
  if (name === "close") return modal.close();
  if (name === "agent" || name === "model") {
    selection = {...selection, [name]:value};
    return navigate("wizard");
  }
  if (["issue","rotate","revoke","reconcile"].includes(name)) return keyAction(name,value);
  if (["profile","edit","new-user"].includes(name)) return manage(name,value);
  if (name === "copy" || name === "copy-secret") {
    const target = document.querySelector(name === "copy" ? "#commands" : "#secret");
    await navigator.clipboard.writeText(target.textContent);
    return notify("Copié dans le presse-papiers.");
  }
  if (name === "sync") {
    await api("admin/users/" + value + "/sync", {});
    return notify("Droits confirmés par LiteLLM.");
  }
  if (name === "check") {
    const result = await api("wizard/check", selection);
    const status = document.querySelector("#result");
    if (status) status.textContent = (simulated() ? "Connexion simulée réussie · " : "Alias et droits vérifiés · ") + result.route + " · " + result.model;
  }
}
function report(error) {
  notify(error.message || "Erreur de connexion.");
}
document.addEventListener("click", event => {
  const target = event.target.closest("button[data-action]");
  if (!target || target.disabled) return;
  target.disabled = true;
  click(target.dataset.action).catch(report).finally(() => { target.disabled = false; });
});
document.addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.target;
  const submitter = form.querySelector("button");
  if (submitter.disabled) return;
  submitter.disabled = true;
  try {
    await submit(form);
  } catch (error) {
    if (form.id === "key-form") {
      modal.close();
      if (user) await navigate(page).catch(report);
    }
    report(error);
  } finally {
    submitter.disabled = false;
  }
});
document.addEventListener("change", event => {
  if (page === "wizard" && ["model","shell"].includes(event.target.name)) {
    selection[event.target.name] = event.target.value;
    navigate("wizard").catch(report);
  }
});
modal.addEventListener("close", () => { if (!modal.open) modal.replaceChildren(); });
window.addEventListener("pagehide", () => {
  modal.close();
  modal.replaceChildren();
  app.replaceChildren();
});
window.addEventListener("pageshow", event => {
  if (event.persisted) navigate("dashboard").catch(report);
});
navigate("dashboard").catch(error => {
  if (!app.firstChild) {
    report(error);
  }
});
