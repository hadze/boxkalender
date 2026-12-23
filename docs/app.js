"use strict";
const $ = id => document.getElementById(id);
const TYPES = {kampf:"Amateurkampf", profi:"Profi", sparring:"Sparring", lehrgang:"Lehrgang", seminar:"Seminar", trainer:"Trainer", verband:"Verband", sonstiges:"Sonstiges"};
const FILTERS = [
  ["kampf", "Amateurkämpfe", ["kampf"]], ["profi", "Profi", ["profi"]], ["sparring", "Sparring", ["sparring"]],
  ["lehrgang", "Lehrgänge und Seminare", ["lehrgang", "seminar"]], ["trainer", "Trainer", ["trainer"]],
  ["verband", "Verband", ["verband", "sonstiges"]]];
const GYMS = [
  ["Boxsportverein Olympia Nürnberg", "Fürther Str. 212, Nürnberg", "https://www.boxen-nürnberg.de/", "Website"],
  ["Boxzentrum Nürnberg", "Nimrodstr. 10, Nürnberg", "https://www.instagram.com/mixfight.gym/", "Instagram"],
  ["WestEnd Boxing", "Nürnberg", "https://www.instagram.com/westend_boxing/", "Instagram"],
  ["Boxclub Almaz", "Rothenburger Str. 245, Nürnberg", "https://www.instagram.com/almazboxclub/", "Instagram"]];

const store = {
  get(key, fallback) { try { return JSON.parse(localStorage.getItem("box_" + key)) ?? fallback; } catch { return fallback; } },
  set(key, value) { try { localStorage.setItem("box_" + key, JSON.stringify(value)); } catch {} }};
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const day = iso => new Date(iso + "T12:00:00");
const show = (iso, options) => day(iso).toLocaleDateString("de-DE", options);
const localIso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const place = e => [...new Set([e.venue, e.city].filter(Boolean))].join(", ");

let data = {events: [], home: {name: "Nürnberg", lat: 49.454, lon: 11.0775}};
let radius = store.get("radius", 50);
let active = new Set(store.get("filters", ["kampf", "profi", "sparring", "lehrgang", "trainer"]));
let origin = store.get("origin", null);

function distance(e) {
  if (e.lat == null) return null;
  const from = origin || data.home, rad = x => x * Math.PI / 180;
  const h = Math.sin(rad(e.lat - from.lat) / 2) ** 2 + Math.cos(rad(from.lat)) * Math.cos(rad(e.lat)) * Math.sin(rad(e.lon - from.lon) / 2) ** 2;
  return Math.round(2 * 6371 * Math.asin(Math.sqrt(h)));
}
function when(e) {
  const full = {weekday: "short", day: "numeric", month: "long", year: "numeric"};
  return (e.end ? `${show(e.start, {day: "numeric", month: "long"})} bis ${show(e.end, full)}` : show(e.start, full)) + (e.time ? `, ${e.time} Uhr` : "");
}
function tags(e) {
  const km = distance(e);
  return `<span class="tags"><span class="tag ${esc(e.type)}">${TYPES[e.type] || "Termin"}</span>${km == null ? (e.city ? "Ort unklar" : "online") : km + " km"}${e.source === "BABV" ? "" : " · " + esc(e.source)}</span>`;
}
function card(e) {
  return `<button type="button" class="event" data-id="${esc(e.id)}">
    <span class="date">${show(e.start, {weekday: "short"})}<b>${day(e.start).getDate()}</b>${show(e.start, {month: "short", year: "2-digit"})}</span>
    <span>${tags(e)}<strong>${esc(e.title)}</strong><small>${esc([e.kind, place(e)].filter(Boolean).join(" · "))}</small><small>${when(e)}</small></span></button>`;
}
function render() {
  $("km").textContent = radius + " km";
  $("origin").textContent = origin ? "deinem Standort" : data.home.name;
  $("loc").textContent = origin ? "Zurück zu " + data.home.name : "Meinen Standort nehmen";
  const types = new Set(FILTERS.filter(f => active.has(f[0])).flatMap(f => f[2])), today = localIso(new Date());
  const list = data.events.filter(e => types.has(e.type) && (e.end || e.start) >= today);
  const near = e => distance(e) != null && distance(e) <= radius;
  for (const [id, events, empty] of [["in", list.filter(near), `Nichts im Umkreis von ${radius} km. Zieh den Regler weiter auf.`],
                                     ["out", list.filter(e => !near(e)), "Keine weiteren Termine für diese Auswahl."]]) {
    $(id).innerHTML = events.map(card).join("") || `<p class="empty">${empty}</p>`;
    $("count-" + id).textContent = events.length;
  }
}

/* Kalenderdatei für einen Termin */
function ics(e) {
  const text = s => String(s || "").replace(/[\\,;]/g, "\\$&").replace(/\n/g, "\\n");
  const compact = iso => iso.replaceAll("-", "");
  let from, to;
  if (e.time && !e.end) {
    const minutes = Math.min(+e.time.slice(0, 2) * 60 + +e.time.slice(3) + 180, 1439);
    from = `;TZID=Europe/Berlin:${compact(e.start)}T${e.time.replace(":", "")}00`;
    to = `;TZID=Europe/Berlin:${compact(e.start)}T${String(Math.floor(minutes / 60)).padStart(2, "0")}${String(minutes % 60).padStart(2, "0")}00`;
  } else {
    const after = day(e.end || e.start); after.setDate(after.getDate() + 1);
    from = `;VALUE=DATE:${compact(e.start)}`; to = `;VALUE=DATE:${compact(localIso(after))}`;
  }
  return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Boxkalender//DE", "BEGIN:VEVENT", `UID:${text(e.id)}@boxkalender`,
    `DTSTAMP:${new Date().toISOString().replace(/[-:]|\.\d+/g, "")}`, `DTSTART${from}`, `DTEND${to}`, `SUMMARY:${text(e.title)}`,
    `LOCATION:${text(place(e))}`, `DESCRIPTION:${text([e.kind, e.url].filter(Boolean).join("\n"))}`, "END:VEVENT", "END:VCALENDAR", ""].join("\r\n");
}
/* Nachricht für WhatsApp, mit Hinweis auf die App */
function shareText(e) {
  return [`🥊 *${e.title}*`, e.kind, `📅 ${when(e)}`, `📍 ${place(e) || "online"}`, e.url && `Infos: ${e.url}`, "",
    `Gefunden im Boxkalender Franken: ${location.origin + location.pathname}`].filter(x => x || x === "").join("\n");
}
function openSheet(e) {
  const facts = [["Art", e.kind], ["Wann", when(e)], ["Wo", place(e) || "online"], ["Kurs-Nr.", e.code]].filter(f => f[1]);
  $("sheet").innerHTML = `${tags(e)}<h3 id="sheet-title">${esc(e.title)}</h3>
    <dl>${facts.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>
    <div class="actions">
      ${e.url ? `<a class="primary" href="${esc(e.url)}" target="_blank" rel="noopener">${e.source === "BABV" ? "Beim Verband ansehen" : "Zur Quelle"}</a>` : ""}
      <a class="button" href="https://wa.me/?text=${encodeURIComponent(shareText(e))}" target="_blank" rel="noopener">Per WhatsApp schicken</a>
      <a class="button" href="data:text/calendar;charset=utf-8,${encodeURIComponent(ics(e))}" download="boxtermin.ics">In meinen Kalender</a>
      ${e.city ? `<a class="button" href="https://maps.apple.com/?q=${encodeURIComponent(place(e))}" target="_blank" rel="noopener">Route in Karten</a>` : ""}
      <button class="button" type="button" data-close>Schließen</button></div>`;
  $("sheet").showModal();
}

/* Darstellung: Automatisch folgt dem iPhone, sonst fest hell oder dunkel */
let theme = ["light", "dark"].includes(store.get("theme", "auto")) ? store.get("theme", "auto") : "auto";
const themeColors = [...document.querySelectorAll('meta[name="theme-color"]')].map(m => [m, m.content]);
function applyTheme() {
  if (theme === "auto") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = theme;
  themeColors.forEach(([m, own]) => { m.content = theme === "auto" ? own : themeColors[theme === "dark" ? 1 : 0][1]; });
  document.querySelectorAll("#theme button").forEach(b => b.setAttribute("aria-pressed", b.dataset.themeOption === theme));
}
$("theme").onclick = ev => {
  const b = ev.target.closest("button"); if (!b) return;
  theme = b.dataset.themeOption; store.set("theme", theme); applyTheme();
};
applyTheme();

/* Bedienung */
$("radius").value = radius;
$("radius").oninput = ev => { radius = +ev.target.value; store.set("radius", radius); render(); };
$("chips").innerHTML = FILTERS.map(([key, label]) => `<button type="button" data-key="${key}" aria-pressed="${active.has(key)}">${label}</button>`).join("");
$("chips").onclick = ev => {
  const b = ev.target.closest("button"); if (!b) return;
  active.has(b.dataset.key) ? active.delete(b.dataset.key) : active.add(b.dataset.key);
  b.setAttribute("aria-pressed", active.has(b.dataset.key)); store.set("filters", [...active]); render();
};
$("loc").onclick = () => {
  if (origin) { origin = null; store.set("origin", null); render(); return; }
  $("loc").textContent = "Suche Standort …";
  const fail = () => { $("loc").textContent = "Standort nicht verfügbar, nochmal versuchen"; };
  if (!navigator.geolocation) return fail();
  navigator.geolocation.getCurrentPosition(p => { origin = {lat: p.coords.latitude, lon: p.coords.longitude}; store.set("origin", origin); render(); }, fail, {timeout: 10000});
};
for (const id of ["in", "out"]) $(id).onclick = ev => {
  const b = ev.target.closest(".event"); if (b) openSheet(data.events.find(e => e.id === b.dataset.id));
};
$("sheet").onclick = ev => { if (ev.target === $("sheet") || ev.target.closest("[data-close]")) $("sheet").close(); };
document.querySelector("nav").onclick = ev => {
  const b = ev.target.closest("button"); if (!b) return;
  document.querySelectorAll("nav button").forEach(x => {
    x.setAttribute("aria-pressed", x === b); $("view-" + x.dataset.view).hidden = x !== b; });
};
$("gyms").innerHTML = GYMS.map(([name, info, url, label]) => `<div class="club"><b>${esc(name)}</b><span>${esc(info)}</span><a class="link" href="${url}" target="_blank" rel="noopener">${label}</a></div>`).join("");

/* Vereinsliste, nach Bezirk gruppiert und durchsuchbar */
let clubs = [];
function renderClubs() {
  const query = $("clubsearch").value.trim().toLowerCase();
  const hits = clubs.filter(c => `${c.name} ${c.bezirk}`.toLowerCase().includes(query));
  $("count-clubs").textContent = hits.length;
  $("clubs").innerHTML = [...new Set(hits.map(c => c.bezirk))].map(region => {
    const list = hits.filter(c => c.bezirk === region);
    return `<details class="panel"${query || region === "Mittelfranken" ? " open" : ""}><summary>${esc(region)} <small>${list.length}</small></summary>
      ${list.map(c => `<a class="row-link" href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.name)}</a>`).join("")}</details>`;
  }).join("") || '<p class="empty">Kein Verein gefunden.</p>';
}
$("clubsearch").oninput = renderClubs;
fetch("vereine.json", {cache: "no-cache"}).then(r => r.json()).then(d => { clubs = d.vereine; renderClubs(); })
  .catch(() => { $("clubs").innerHTML = '<p class="empty">Vereinsliste konnte nicht geladen werden.</p>'; });

/* Wunsch: Die Adresse name.github.io/repo/ verrät, zu welchem Repo die App gehört */
const repo = location.hostname.endsWith(".github.io") ? `${location.hostname.split(".")[0]}/${location.pathname.split("/")[1]}` : "hadze/boxkalender";
$("wishlist").href = `https://github.com/${repo}/issues?q=is%3Aissue+Wunsch`;
$("wish").onsubmit = ev => {
  ev.preventDefault();
  const text = $("wishtext").value.trim(); if (!text) return;
  const title = "Wunsch: " + (text.length > 60 ? text.slice(0, 60) + "…" : text).replace(/\s+/g, " ");
  window.open(`https://github.com/${repo}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(text)}`, "_blank", "noopener");
};

/* Termine laden, auch wenn die App aus dem Hintergrund zurückkommt */
async function load() {
  try {
    const r = await fetch("events.json", {cache: "no-cache"});
    if (!r.ok) throw new Error(r.status);
    data = await r.json();
    const updated = new Date(data.updated), old = Date.now() - updated > 48 * 36e5;
    $("stand").textContent = `Stand ${updated.toLocaleString("de-DE", {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"})}`
      + (old ? ", seit über 2 Tagen nicht aktualisiert" : data.status?.babv?.ok === false ? ", Verbandsseite war nicht erreichbar" : "");
    $("stand").classList.toggle("old", old);
  } catch {
    if (!data.events.length) $("stand").textContent = "Termine konnten nicht geladen werden. Bist du online?";
  }
  render();
}
load();
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
