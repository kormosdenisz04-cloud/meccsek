"use strict";
const TZ = "Europe/Budapest";
const OLD_AFTER = 48 * 3600;          // ennyi ideje nem futott le a frissítés
const CHANNEL_OLD_AFTER = 96 * 3600;  // ennyi ideje nem érhető el egy csatorna műsora
const DAYS = 7;
const CHANNEL = { "M4 Sport": "M4", "Sport 1": "S1", "Sport 2": "S2" };
const list = document.getElementById("list");
const dayKey = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" });
const weekday = new Intl.DateTimeFormat("hu-HU", { timeZone: "UTC", weekday: "long" });
let data = null;
let drawn = "";

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
}

// A napokat dátumként, délben számoljuk, így az óraátállítás nem zavar be.
function dayAt(today, n) {
  const d = new Date(today + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d;
}

function card(m, now) {
  const box = el("article", "match " + CHANNEL[m.channel]);
  const bar = el("div", "bar");
  bar.append(el("span", "", m.channel.toUpperCase()), el("span", "", m.sport));
  const body = el("div", "body");
  if (m.start <= now) body.append(el("p", "now", "MOST MEGY"));
  else body.append(el("p", "time", m.time));
  const teams = el("p", "teams");
  if (m.home) teams.append(el("span", "", m.home + "\u00a0–"), el("span", "", m.away));
  else teams.append(el("span", "", m.label));
  body.append(teams);
  box.append(bar, body);
  return box;
}

function draw() {
  const now = Math.floor(Date.now() / 1000);
  const out = document.createDocumentFragment();
  if (!data) {
    out.append(el("p", "note", "Most nem látszik a műsor. Szólj Denisznek!"));
  } else {
    const old = now - data.updated > OLD_AFTER
      || Object.values(data.channels || {}).some((at) => now - at > CHANNEL_OLD_AFTER);
    if (old) out.append(el("p", "old", "A műsor nem friss. Szólj Denisznek!"));
    const today = dayKey.format(new Date());
    const left = data.matches.filter((m) => m.end > now);
    for (let n = 0; n < DAYS; n++) {
      const d = dayAt(today, n);
      const key = d.toISOString().slice(0, 10);
      // Az éjfél előtt kezdődött, még tartó meccs a mai nap elejére kerül.
      const matches = left.filter((m) => m.day === key || (n === 0 && m.day < key));
      if (!matches.length && n > 0) continue;
      const name = weekday.format(d).toUpperCase();
      const section = el("section");
      section.append(el("h2", "", n === 0 ? "MA, " + name : n === 1 ? "HOLNAP, " + name : name));
      if (matches.length) matches.forEach((m) => section.append(card(m, now)));
      else section.append(el("p", "note", "Ma már nincs meccs."));
      out.append(section);
    }
  }
  const box = el("div");
  box.append(out);
  if (box.innerHTML === drawn) return;
  drawn = box.innerHTML;
  list.replaceChildren(...box.childNodes);
}

async function load() {
  try {
    const r = await fetch("matches.json", { cache: "no-cache" });
    if (r.ok) data = await r.json();
  } catch (e) { /* nincs net: marad az utolsó lista */ }
  draw();
}

let hiddenAt = 0;
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { hiddenAt = Date.now(); return; }
  // Ha újra előveszi, mindig a legközelebbi meccs legyen felül.
  if (Date.now() - hiddenAt > 60000) window.scrollTo(0, 0);
  load();
});
document.addEventListener("contextmenu", (e) => e.preventDefault());
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
setInterval(draw, 30000);
setInterval(load, 3600000);
load();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
