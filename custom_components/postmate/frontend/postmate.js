// PostMates side, gangskærm og kort. Al data kommer fra Home Assistant; her bliver det kun vist.
import { CARRIER_NAMES, trackLink, wasteIcon } from "./read.js";
import { TEXT, say } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const SCREEN = "postmate-hall"; // husker gangskærmen på netop denne skærm
const ICONS = { at_pickup_point: "📦", out_for_delivery: "🚚", problem: "⚠️", returning: "↩️", in_transit: "🛣️", registered: "🛒", unknown: "❔", delivered: "✅" };
const SKY = { sunny: "☀️", "clear-night": "🌙", partlycloudy: "⛅", cloudy: "☁️", rainy: "🌧️", pouring: "🌧️", snowy: "🌨️", "snowy-rainy": "🌨️", fog: "🌫️", lightning: "⛈️", "lightning-rainy": "⛈️", hail: "🌨️", windy: "💨", "windy-variant": "💨", exceptional: "⚠️" };
const COLORS = ["#4a7fb5", "#c2603f", "#4f8f5b", "#8a5fb0", "#b58a2c", "#c04a7a"];
const CSS = `
:host { display: block; color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); --po: #b5452f; --po-text: color-mix(in srgb, var(--po) 60%, var(--primary-text-color, #222)); --po-soft: color-mix(in srgb, var(--po) 14%, transparent); --line: var(--divider-color, #ddd); --card: var(--ha-card-background, var(--card-background-color, #fff)); }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input, select, textarea { font: inherit; color: inherit; }
button { cursor: pointer; }
:focus-visible { outline: 2px solid var(--po); outline-offset: 2px; }
.page { min-height: 100vh; background: var(--primary-background-color, #f4f4f4); padding-bottom: 40px; }
header { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 8px; padding: 10px 12px; padding-top: max(10px, env(safe-area-inset-top)); background: var(--po); color: #fff; }
header h1 { margin: 0; font-size: 1.2rem; flex: 1; }
header button { width: 44px; height: 44px; border: 0; border-radius: 12px; background: transparent; font-size: 1.3rem; }
main { max-width: 1400px; margin: 0 auto; padding: 0 12px; }
h2 { font-size: 1rem; margin: 22px 2px 8px; }
h3 { font-size: .95rem; margin: 18px 0 6px; }
small, .sub { color: var(--secondary-text-color); font-size: .85rem; }
.link { min-height: 44px; border: 0; background: none; padding: 0; text-align: left; }
.ico { font-size: 1.6rem; }
.btn { min-height: 44px; padding: 8px 14px; border-radius: 12px; border: 1px solid var(--line); background: var(--card); }
.btn.go { background: var(--po); border-color: var(--po); color: #fff; font-weight: 600; }
.btn.bad { color: #b3261e; }
.btn:disabled { opacity: .5; }
.acts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.pick { max-height: 40vh; overflow-y: auto; margin-top: 8px; padding: 0 10px; border: 1px solid var(--line); border-radius: 12px; }
.pick label.check { border-bottom: 1px solid var(--line); padding: 4px 0; }
.pick label.check:last-child { border: 0; }
.pick span { min-width: 0; overflow-wrap: anywhere; }
.pick small { display: block; }
.file { position: relative; display: inline-flex; align-items: center; margin-top: 10px; color: inherit; font-size: 1rem; }
.file input { position: absolute; inset: 0; width: 100%; height: 100%; min-height: 0; margin: 0; padding: 0; opacity: 0; cursor: pointer; }
.empty { padding: 24px 16px; text-align: center; }
dialog { width: min(560px, 100vw); max-width: 100vw; max-height: 92vh; border: 0; border-radius: 20px; padding: 0; background: var(--card); color: inherit; }
dialog::backdrop { background: #0008; }
.box { padding: 18px 16px; }
.head { display: flex; align-items: center; gap: 10px; }
.head h2 { flex: 1; margin: 0; font-size: 1.15rem; overflow-wrap: anywhere; }
.x { width: 44px; height: 44px; border: 0; background: none; font-size: 1.3rem; }
label { display: block; margin-top: 10px; font-size: .85rem; color: var(--secondary-text-color); }
label > input, label > select, label > textarea { display: block; width: 100%; min-height: 44px; margin-top: 4px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--primary-background-color, #fff); color: var(--primary-text-color); font-size: 16px; }
label.check { display: flex; gap: 10px; align-items: center; min-height: 44px; margin: 0; color: inherit; font-size: 1rem; }
label.check input { width: 22px; min-height: 22px; margin: 0; flex: none; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.facts { margin: 10px 0; line-height: 1.6; overflow-wrap: anywhere; }
.err { min-height: 1.4em; margin: 8px 0 0; color: #b3261e; }
.best { margin-top: 10px; padding: 10px 12px; border-radius: 12px; background: var(--po-soft); line-height: 1.6; }
.card { padding: 14px; margin-bottom: 10px; border-radius: 16px; border: 1px solid var(--line); background: var(--card); }
.card .top { display: flex; align-items: center; gap: 10px; }
.card .top .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.card .top b { display: block; }
ha-card { padding: 14px; }
.board { columns: 290px; column-gap: 12px; }
.board .card { break-inside: avoid; margin: 0 0 12px; }
.card h2 { display: flex; align-items: center; gap: 8px; margin: 0 0 8px; font-size: 1.05rem; }
.card h2 span { flex: 1; }
.card h2 small { font-weight: 400; }
.card h2 button { width: 44px; height: 44px; margin: -10px -8px -10px 0; border: 0; background: none; font-size: 1.2rem; color: var(--po-text); }
.sky { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 16px; padding: 12px 2px; }
.sky b { font-size: 1.25rem; flex: 1; }
.sky b::first-letter { text-transform: uppercase; }
.tonight { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 12px 14px; margin-bottom: 12px; border-radius: 16px; background: var(--po); color: #fff; }
.tonight.calm { background: var(--card); color: inherit; border: 1px solid var(--line); }
.tonight .t { flex: 1 1 200px; min-width: 0; overflow-wrap: anywhere; }
.tonight .t b { display: block; font-size: 1.1rem; }
.tonight .btn { color: var(--primary-text-color); }
.ev { display: flex; gap: 10px; padding: 8px 0; border-top: 1px solid var(--line); }
.card h2 + .ev, h3 + .ev { border-top: 0; }
.ev i { flex: none; width: 5px; border-radius: 3px; }
.ev .tm { flex: none; min-width: 3.2em; font-variant-numeric: tabular-nums; }
.ev .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.ev .t small { display: block; }
.ev.past { opacity: .5; }
.bin { display: inline-flex; gap: 6px; margin: 0 12px 6px 0; }
.parcel { display: flex; align-items: center; gap: 10px; width: 100%; padding: 10px 0; border: 0; border-top: 1px solid var(--line); background: none; text-align: left; }
h2 + .parcel, h2 + .hold .parcel { border-top: 0; }
.parcel .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.parcel .t b, .parcel .t small { display: block; }
.parcel .now { color: var(--po-text); font-weight: 600; }
.parcel .tm { flex: none; font-variant-numeric: tabular-nums; }
.parcel.now b { color: var(--po-text); }
.parcel.running, .parcel.info { color: var(--secondary-text-color); }
.unpack { padding: 0 0 12px 2.4rem; }
.unpack .acts { margin-top: 6px; }
.hold .unpack .btn { margin: 0; }
ha-card section.card { padding: 0; margin: 12px 0 0; border: 0; }
.who { display: inline-block; padding: 1px 8px; border-radius: 10px; background: var(--po-soft); font-size: .8rem; font-weight: 400; }
.hold .btn { margin: 0 0 10px 2.4rem; }
.pin { font-size: 1.3rem; letter-spacing: .08em; font-weight: 700; }
.post { display: flex; align-items: center; gap: 8px; padding: 8px 0; border-top: 1px solid var(--line); overflow-wrap: anywhere; }
h2 + .post { border-top: 0; }
.post span { flex: 1; min-width: 0; white-space: pre-line; }
.when { display: flex; gap: 10px; padding: 6px 0; overflow-wrap: anywhere; }
.when > small { flex: none; width: 6.5em; padding-top: 2px; }
.plan, .mail { margin-top: 10px; padding: 4px 12px 12px; border: 1px solid var(--line); border-radius: 12px; }
.plan .btn { margin-top: 8px; }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; }
summary::before { content: "▸"; margin-right: 8px; }
details[open] > summary::before { content: "▾"; }
.cal { display: flex; align-items: center; }
.cal label.check { flex: 1; min-width: 0; }
.cal input[type=color] { flex: none; width: 44px; height: 36px; border: 0; background: none; }
#hall { width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; border-radius: 0; background: var(--primary-background-color, #f4f4f4); overflow-y: auto; }
.hall { min-height: 100%; padding: 20px max(20px, env(safe-area-inset-right)) 20px max(20px, env(safe-area-inset-left)); font-size: 1.15rem; }
.hall .top { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 24px; margin-bottom: 14px; }
.hall .top .clock { font-size: clamp(3rem, 9vw, 6rem); line-height: 1; font-weight: 300; font-variant-numeric: tabular-nums; }
.hall .sky { flex: 1; padding: 0; font-size: 1.2rem; }
.hall small, .hall .sub { font-size: 1rem; }
.hall .top .x { opacity: .5; }
#hall.night { --primary-background-color: #000; --card: #0c0c0c; --line: #222; --primary-text-color: #9a8f86; --secondary-text-color: #6f6862; --po: #5e2a1e; color: #9a8f86; color-scheme: dark; }
#hall.night .tonight { color: #c9b5ab; }
#toast { position: fixed; inset: auto; left: 50%; bottom: 24px; transform: translateX(-50%); margin: 0; padding: 12px 18px; border: 0; border-radius: 12px; background: #222; color: #fff; z-index: 9; width: max-content; max-width: 90vw; }
#toast:empty { display: none; }
`;

/** Fælles for siden og kortet: forbindelsen, teksterne og knapperne. */
class Base extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div id="main"></div><dialog id="hall"><div class="hall"></div></dialog><dialog id="box"></dialog><div id="toast" role="status" popover="manual"></div>`;
    this.main = this.shadowRoot.getElementById("main");
    this.dialog = this.shadowRoot.getElementById("box");
    this.shadowRoot.addEventListener("click", (e) => {
      const el = e.target.closest("[data-act]");
      if (el) this.act(el.dataset.act, el.dataset, el);
    });
    this.shadowRoot.addEventListener("submit", (e) => {
      e.preventDefault();
      if (this.onSave) this.onSave(new FormData(e.target), e.target);
    });
    this.dialog.addEventListener("close", () => {
      this.onSave = null;
    });
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this.connect();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this.connect();
  }

  disconnectedCallback() {
    clearTimeout(this.retry);
    if (this.stop) this.stop.then((stop) => stop()).catch(() => {});
    this.stop = null;
  }

  connect() {
    if (!this._hass || !this.isConnected || this.stop) return;
    this.draw();
    this.stop = this._hass.connection.subscribeMessage((data) => {
      this.data = data;
      this.draw();
    }, { type: "postmate/subscribe" });
    this.stop.catch(() => {
      // Home Assistant er måske ved at starte
      this.stop = null;
      this.failed = true;
      this.draw();
      this.retry = setTimeout(() => this.connect(), 5000);
    });
  }

  get lang() {
    return (this._hass.language || "en").startsWith("da") ? 0 : 1;
  }

  t(key, values) {
    return esc(say(this.lang, key, values));
  }

  /** "I dag", "I morgen" eller "ons. 30. dec." for en dag som "2026-12-30" */
  dayName(day, weekday = "short") {
    const away = Math.round((Date.parse(day) - Date.parse(this.data.today)) / 864e5);
    if (away === 0 || away === 1) return say(this.lang, away ? "tomorrow" : "today");
    return this.date(day, { weekday });
  }

  date(day, more = {}) {
    return new Date(`${day}T12:00:00Z`).toLocaleDateString(this._hass.language || "en", { day: "numeric", month: "short", timeZone: "UTC", ...more });
  }

  /** Hjemmets tidszone, også når telefonen er på rejse. */
  zone() {
    const zone = this._hass.config && this._hass.config.time_zone;
    return zone ? { timeZone: zone } : {};
  }

  /** Som man selv har valgt i Home Assistant: 14.05 eller 2:05 PM */
  clock(at, zone = this.zone()) {
    const pick = (this._hass.locale || {}).time_format;
    const hours = pick === "12" ? { hourCycle: "h12" } : pick === "24" ? { hourCycle: "h23" } : {};
    return new Date(at).toLocaleTimeString(this._hass.language || "en", { hour: "numeric", minute: "2-digit", ...hours, ...zone });
  }

  /** "17:00" fra serveren, skrevet som resten af urene */
  at(time) {
    return time ? this.clock(`2000-01-01T${time === "24:00" ? "00:00" : time}:00Z`, { timeZone: "UTC" }) : "";
  }

  toast(text) {
    const el = this.shadowRoot.getElementById("toast");
    el.textContent = text;
    if (el.showPopover) {
      // Øverst, også over gangskærmen
      if (el.matches(":popover-open")) el.hidePopover();
      el.showPopover();
    }
    clearTimeout(this.toasting);
    this.toasting = setTimeout(() => {
      if (el.hidePopover && el.matches(":popover-open")) el.hidePopover();
      el.textContent = "";
    }, 3500);
  }

  problem(err) {
    const code = `e_${(err && err.code) || "failed"}`;
    return say(this.lang, TEXT[code] ? code : "e_failed");
  }

  async do(action, data = {}) {
    try {
      return (await this._hass.connection.sendMessagePromise({ type: "postmate/do", action, data })) || {};
    } catch (err) {
      const text = this.problem(err);
      const place = this.dialog.open && this.dialog.querySelector(".err");
      if (place) place.textContent = text;
      else this.toast(text);
      return null;
    }
  }

  open(html) {
    this.dialog.innerHTML = `<div class="box">${html}</div>`;
    this.onSave = null;
    if (!this.dialog.open) this.dialog.showModal();
  }

  head(title) {
    return `<div class="head"><h2>${title}</h2><button class="x" type="button" data-act="close" aria-label="${this.t("close")}">✕</button></div>`;
  }

  /** Slet kræver to tryk på den samme knap. */
  armed(el) {
    if (el.dataset.armed) return true;
    el.dataset.armed = "1";
    const text = el.textContent;
    el.textContent = say(this.lang, "sure");
    setTimeout(() => {
      delete el.dataset.armed;
      el.textContent = text;
    }, 4000);
    return false;
  }

  // --- det, både siden, gangskærmen og kortet viser ---

  get admin() {
    return !!(this._hass.user && this._hass.user.is_admin);
  }

  /** Klokken i huset som "14:05", så den kan sammenlignes med aftalerne. */
  hour() {
    return new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", ...this.zone() });
  }

  bins(what) {
    return what.map((w) => `<span class="bin">${wasteIcon(w)} ${esc(w)}</span>`).join("");
  }

  plus(day, n) {
    return new Date(Date.parse(day) + n * 864e5).toISOString().slice(0, 10);
  }

  /** Spandene, der skal ud i aften, og dem, der bliver tømt i dag. */
  tonight() {
    const { waste, today } = this.data;
    const at = (day) => waste.find((w) => w.day === day);
    const now = at(today);
    const next = at(this.plus(today, 1));
    return `${now ? `<div class="tonight calm"><div class="t"><b>${this.t("collected")}</b>${this.bins(now.what)}</div></div>` : ""}
      ${next ? `<div class="tonight ${next.out ? "calm" : ""}"><div class="t"><b>${next.out ? "✓ " : ""}${this.t(next.out ? "isOut" : "putOut")}</b>${this.bins(next.what)}</div><button class="btn" data-act="out" data-id="${esc(next.day)}" data-out="${next.out ? "" : "1"}">${this.t(next.out ? "undo" : "outNow")}</button></div>` : ""}`;
  }

  event(e) {
    const past = e.day === this.data.today && (e.to || e.from) && !e.all_day && (e.to || e.from) < this.hour();
    const more = [e.from && e.to ? say(this.lang, "until", { time: this.at(e.to) }) : "", e.place].filter(Boolean).join(" · ");
    return `<div class="ev ${past ? "past" : ""}"><i style="background:${esc(e.color)}"></i><span class="tm">${e.all_day ? "" : esc(e.from ? this.at(e.from) : `→ ${this.at(e.to)}`)}</span><div class="t"><b>${esc(e.title)}</b><small>${e.all_day ? this.t("allDay") : esc(more)}${e.all_day && e.place ? ` · ${esc(e.place)}` : ""}</small></div></div>`;
  }

  dayCard(day) {
    const rows = this.data.events.filter((e) => e.day === day);
    return `<section class="card"><h2><span>${esc(this.dayName(day))}</span><small>${esc(this.date(day, { weekday: "long" }))}</small></h2>${rows.map((e) => this.event(e)).join("") || `<p class="sub">${this.t("free")}</p>`}</section>`;
  }

  /** De næste dage samlet: aftaler og tømmedage under hinanden. */
  later() {
    const { events, waste, today, settings } = this.data;
    const days = Array.from({ length: Math.max(0, settings.days - 2) }, (_, i) => this.plus(today, i + 2));
    const rows = days.map((day) => {
      const list = events.filter((e) => e.day === day);
      const bin = waste.find((w) => w.day === day);
      if (!list.length && !bin) return "";
      return `<div class="when"><small>${esc(this.dayName(day))}</small><div>${bin ? this.bins(bin.what) : ""}${list.map((e) => `<div><span style="color:${esc(e.color)}">●</span> ${e.from ? `${esc(this.at(e.from))} ` : ""}${esc(e.title)}</div>`).join("")}</div></div>`;
    }).join("");
    return `<section class="card"><h2><span>${this.t("later")}</span></h2>${rows || `<p class="sub">${this.t("quiet")}</p>`}</section>`;
  }

  hasWaste(s) {
    return s.waste.length || s.address || s.plans.length;
  }

  wasteCard() {
    const { waste, settings } = this.data;
    if (!this.hasWaste(settings)) return "";
    return `<section class="card"><h2><span>${this.t("waste")}</span></h2>${waste.slice(0, 5).map((w) => `<div class="when"><small>${esc(this.dayName(w.day))}</small><div>${this.bins(w.what)}</div></div>`).join("") || `<p class="sub">${this.t("noWaste")}</p>`}</section>`;
  }

  /** "I morgen 10:00–12:30", eller den dag, den senest skal hentes. */
  expected(p) {
    if (p.status === "at_pickup_point") {
      const day = p.until ? this.dayName(p.until) : "";
      return day && say(this.lang, "collectBy", { day: /\d/.test(day) ? day : day.toLowerCase() });
    }
    if (p.status === "delivered" || !p.day || p.day < this.data.today) return "";
    return `${this.dayName(p.day)} ${this.at(p.from)}${p.to && p.to !== p.from ? `–${this.at(p.to)}` : ""}`.trim();
  }

  /** Navnet på den, pakken er til. */
  who(id) {
    return id ? ((this._hass.states[id] || {}).attributes || {}).friendly_name || "" : "";
  }

  title(p) {
    return p.name || p.carrier || say(this.lang, "aParcel");
  }

  parcel(p) {
    const more = [p.name ? p.carrier : "", p.status === "at_pickup_point" ? p.place : "", this.expected(p)].filter(Boolean).join(" · ");
    const shown = !this.data.settings.hide || (this.shown && this.shown === p.id);
    return `<div class="hold"><button class="parcel" data-act="parcel" data-id="${esc(p.id)}"><span class="ico" aria-hidden="true">${ICONS[p.status]}</span><span class="t"><b>${esc(this.title(p))}${this.who(p.who) ? ` <span class="who">${esc(this.who(p.who))}</span>` : ""}</b><small class="${["at_pickup_point", "out_for_delivery"].includes(p.status) ? "now" : ""}">${this.t(`s_${p.status}`)}</small>${more ? `<small>${esc(more)}</small>` : ""}</span></button>
      ${p.code && p.status === "at_pickup_point" ? `<button class="btn" data-act="code" data-id="${esc(p.id)}">${shown ? `<span class="pin">${esc(p.code)}</span>` : `🔑 ${this.t("showCode")}`}</button>` : ""}${this.unpack(p)}</div>`;
  }

  /** "Hvad var der i?" Kun når en af apps'ene, der kan bruge svaret, er her. */
  unpack(p) {
    if (!(p.unpack || []).length) return "";
    const names = { filament: this.t("isFilament"), bottle: this.t("isBottle"), new: this.t("isNew") };
    return `<div class="unpack"><small>${this.t("unpack")}</small><div class="acts">${p.unpack.map((x) => `<button class="btn" data-act="unpack" data-id="${esc(p.id)}" data-url="${esc(x.url)}">${names[x.kind]}</button>`).join("")}<button class="btn" data-act="unpack" data-id="${esc(p.id)}">${this.t("isOther")}</button></div></div>`;
  }

  go(url) {
    history.pushState(null, "", url);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  parcelCard(add = true) {
    return `<section class="card"><h2><span>${this.t("parcels")}</span>${add ? `<button data-act="new-parcel" aria-label="${this.t("addParcel")}">＋</button>` : ""}</h2>${this.data.parcels.map((p) => this.parcel(p)).join("") || `<p class="sub">${this.t("noParcels")}</p>`}</section>`;
  }

  /** Det, de andre Mate-apps har til i dag. Uden dem er der intet kort. */
  homeCard() {
    const { overview, can_guests: guests } = this.data;
    if (!overview.length && !guests) return "";
    const rows = overview.map((r) => {
      const body = `<span class="ico" aria-hidden="true">${esc(r.icon)}</span><span class="t"><b>${esc(r.text)}</b>${r.note ? `<small>${esc(r.note)}</small>` : ""}</span>${r.when ? `<span class="tm">${esc(this.soon(r.when))}</span>` : ""}`;
      return r.url || r.entity ? `<button class="parcel ${r.level}" data-act="go" data-url="${esc(r.url)}" data-entity="${esc(r.entity)}">${body}</button>` : `<div class="parcel ${r.level}">${body}</div>`;
    });
    return `<section class="card"><h2><span>${this.t("home")}</span></h2>${rows.join("") || `<p class="sub">${this.t("homeQuiet")}</p>`}${guests ? `<div class="acts"><button class="btn" data-act="guests">🎉 ${this.t("guests")}</button></div>` : ""}</section>`;
  }

  /** Klokkeslæt i dag, ellers også dagen. */
  soon(iso) {
    const at = new Date(iso);
    const day = at.toLocaleDateString("sv", this.zone());
    return `${day === this.data.today ? "" : `${this.dayName(day)} `}${this.clock(at)}`;
  }

  noteCard() {
    return `<section class="card"><h2><span>${this.t("notes")}</span><button data-act="new-note" aria-label="${this.t("addNote")}">＋</button></h2>${this.data.notes.map((n) => `<div class="post"><span>${esc(n.text)}</span><button class="x" data-act="remove_note" data-id="${esc(n.id)}" aria-label="${this.t("done")}">✓</button></div>`).join("") || `<p class="sub">${this.t("noNotes")}</p>`}</section>`;
  }

  sky() {
    const w = this.data.weather;
    const rain = w && w.rain ? (Date.parse(w.rain) - Date.now() < 9e5 ? this.t("raining") : this.t("rain", { time: this.clock(w.rain) })) : "";
    const warm = w && typeof w.temperature === "number" ? `${Math.round(w.temperature)}${w.unit || "°"}` : "";
    return `<div class="sky"><b>${esc(this.date(this.data.today, { weekday: "long", month: "long" }))}</b>${w ? `<span>${SKY[w.state] || ""} ${esc(warm)}</span>` : ""}${rain ? `<span>☔ ${rain}</span>` : ""}</div>`;
  }

  board() {
    const { today, settings, late } = this.data;
    const set = settings.calendars.length;
    const start = !set && !this.hasWaste(settings);
    return `${this.tonight()}${late.length ? `<p class="sub">⚠️ ${this.t("late", { names: late.map((id) => id === "bins" ? say(this.lang, "waste") : ((this._hass.states[id] || {}).attributes || {}).friendly_name || id).join(", ") })}</p>` : ""}
      <div class="board">${start ? `<section class="card"><h2><span>📅 ${this.t("today")}</span></h2><p>${this.t(this.admin ? "start" : "askAdmin")}</p>${this.admin ? `<button class="btn go" data-act="settings">${this.t("choose")}</button>` : ""}</section>` : ""}
        ${set ? this.dayCard(today) + (settings.days > 1 ? this.dayCard(this.plus(today, 1)) : "") : ""}${this.homeCard()}${this.parcelCard()}${this.noteCard()}${set && settings.days > 2 ? this.later() : ""}${this.wasteCard()}</div>`;
  }

  // --- tryk, som alle tre har ---

  act(act, data, el) {
    const { id } = data;
    if (act === "close") this.dialog.close();
    else if (act === "out") this.do("out", { day: id, out: !!data.out });
    else if (act === "go" && data.url) this.go(data.url);
    else if (act === "go") this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: data.entity } }));
    else if (act === "unpack") this.do("place", { id }).then((ok) => ok && data.url && this.go(data.url));
    else if (act === "guests" && this.armed(el)) this.do("guests").then((ok) => ok && this.toast(say(this.lang, "guestsOn")));
    else if (act === "code") {
      clearTimeout(this.hiding);
      this.shown = this.shown === id ? null : id;
      // Koden bliver ikke stående, når man er gået
      this.hiding = setTimeout(() => {
        this.shown = null;
        this.draw();
      }, 30000);
      this.draw();
    } else return false;
    return true;
  }
}

class PostMatePanel extends Base {
  constructor() {
    super();
    this.hall = this.shadowRoot.getElementById("hall");
    // Esc og tilbage-knappen lukker også gangskærmen
    this.hall.addEventListener("close", () => {
      this.keep(false);
      this.awake(false);
    });
    this.waking = () => {
      if (document.visibilityState === "visible" && this.hall.open) this.awake(true);
    };
  }

  set narrow(value) {
    this._narrow = value;
    if (this._hass) this.draw();
  }

  connectedCallback() {
    super.connectedCallback();
    clearInterval(this.ticking);
    this.ticking = setInterval(() => this.tick(), 5000);
    document.addEventListener("visibilitychange", this.waking);
    try {
      if (localStorage.getItem(SCREEN) === "1" && !this.hall.open) this.enter();
    } catch {
      // uden lagring åbner man den selv
    }
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this.ticking);
    clearTimeout(this.hiding);
    document.removeEventListener("visibilitychange", this.waking);
    this.hall.removeAttribute("open"); // uden at skærmen glemmer den
    this.awake(false);
  }

  tick() {
    const now = this._hass ? this.hour() : "";
    if (now === this.minute) return;
    this.minute = now;
    this.draw(); // uret, og aftaler, der er forbi
  }

  // --- gangskærmen ---

  enter() {
    this.hall.showModal();
    this.awake(true);
    this.draw();
  }

  keep(on) {
    try {
      if (on) localStorage.setItem(SCREEN, "1");
      else localStorage.removeItem(SCREEN);
    } catch {
      // så husker skærmen det bare ikke
    }
  }

  /** Hold skærmen tændt, hvor browseren kan. */
  async awake(on) {
    const old = this.lock;
    this.lock = null;
    if (old) old.release().catch(() => {});
    if (!on || !navigator.wakeLock) return;
    try {
      const lock = await navigator.wakeLock.request("screen");
      if (this.hall.open && !this.lock) this.lock = lock;
      else lock.release().catch(() => {});
    } catch {
      // fx ved lavt batteri
    }
  }

  draw() {
    if (!this._hass) return;
    const wait = `<div class="empty">${this.t(this.failed ? "off" : "loading")}</div>`;
    this.main.innerHTML = `<div class="page"><header>
        <button data-act="menu" aria-label="${this.t("menu")}">☰</button><h1>📬 PostMate</h1>
        ${this.data ? `<button data-act="hall" aria-label="${this.t("hall")}" title="${this.t("hall")}">🖥️</button>` : ""}${this.data && this.admin ? `<button data-act="settings" aria-label="${this.t("settings")}">⚙️</button>` : ""}</header>
      <main>${this.data ? `${this.sky()}${this.board()}` : wait}</main></div>`;
    if (!this.hall.open) return;
    const hour = Number(this.hour().slice(0, 2));
    this.hall.classList.toggle("night", hour >= 22 || hour < 6);
    this.hall.querySelector(".hall").innerHTML = `<div class="top"><div class="clock">${esc(this.clock(new Date()))}</div>${this.data ? this.sky() : ""}<button class="x" data-act="leave" aria-label="${this.t("leave")}" title="${this.t("leave")}">✕</button></div>${this.data ? this.board() : wait}`;
  }

  // --- pakker ---

  showParcel(p) {
    if (!p) return;
    const url = trackLink(p);
    this.open(`${this.head(`${ICONS[p.status]} ${esc(this.title(p))}`)}<div class="facts"><b>${this.t(`s_${p.status}`)}</b><br>${[this.who(p.who), p.carrier, p.number, this.expected(p), p.place].filter(Boolean).map(esc).join("<br>")}${p.code ? `<br><span class="pin">🔑 ${this.t("codeIs", { code: p.code })}</span>` : ""}</div>
      <p class="err" role="alert"></p><div class="acts">${p.status === "delivered" ? "" : `<button class="btn go" data-act="got" data-id="${esc(p.id)}">${this.t("got")}</button>`}${url ? `<a class="btn" style="color:inherit;text-decoration:none;display:inline-flex;align-items:center" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${this.t("track")} ↗</a>` : ""}<button class="btn" data-act="edit-parcel" data-id="${esc(p.id)}">${this.t("edit")}</button>${p.own ? `<button class="btn bad" data-act="remove_parcel" data-id="${esc(p.own)}">${this.t("remove")}</button>` : ""}</div>`);
  }

  async parcelForm(p) {
    if (!p) return;
    const isNew = !p.id;
    const states = ["registered", "in_transit", "out_for_delivery", "at_pickup_point", "problem", "returning", "delivered"];
    this.open(`${this.head(this.t(isNew ? "addParcel" : "editParcel"))}<form>
      ${isNew ? `<label>📋 ${this.t("paste")}<textarea name="paste" rows="3" maxlength="2000"></textarea></label><small>${this.t("pasteHint")}</small>` : ""}
      ${this.field("name", p.name, 'maxlength="80"')}
      <div class="two">${this.field("carrier", p.carrier, 'maxlength="40" list="carriers"')}${this.field("number", p.number, 'maxlength="60" autocapitalize="characters" autocomplete="off"')}</div><datalist id="carriers">${CARRIER_NAMES.map((n) => `<option value="${esc(n)}"></option>`).join("")}</datalist>
      ${p.auto ? "" : `<label>${this.t("status")}<select name="status">${this.options(states.map((s) => [s, say(this.lang, `s_${s}`)]), p.status || "registered")}</select></label>`}
      <div class="two">${this.field("place", p.place, 'maxlength="120"')}${this.field("code", p.code, 'maxlength="40" autocomplete="off"')}</div>
      <div class="two">${this.field("day", p.day, 'type="date"')}${this.field("lastDay", p.until, 'type="date"')}</div>
      ${this.personSelect("who", p.who ?? this.me())}
      <input type="hidden" name="url" value="${esc(p.url)}"><div id="follow"></div>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    const f = form.elements;
    if (f.paste) {
      f.paste.addEventListener("input", () => {
        clearTimeout(this.reading);
        this.reading = setTimeout(async () => {
          const text = f.paste.value;
          const found = text.trim() && (await this.do("read", { text }));
          if (!found || !form.isConnected || f.paste.value !== text) return;
          for (const [key, value] of Object.entries(found)) if (value) f[key].value = value;
        }, 300);
      });
    }
    this.onSave = async (data) => {
      const get = (k) => data.get(k) || "";
      const parcel = { id: p.own || "", name: get("name"), carrier: get("carrier"), number: get("number"), status: get("status") || p.status, place: get("place"), code: get("code"), day: get("day"), until: get("lastDay"), url: get("url"), who: get("who") };
      const answer = await this.do("parcel", { parcel, follow: get("follow") });
      if (!answer) return;
      this.dialog.close();
      if (answer.refused) this.toast(say(this.lang, "e_follow"));
    };
    if (!isNew) return;
    const answer = await this.do("trackers");
    const place = form.querySelector("#follow");
    const rows = (answer && answer.trackers) || [];
    if (form.isConnected && rows.length) place.innerHTML = `<label>${this.t("follow")}<select name="follow">${this.options([["", say(this.lang, "none")], ...rows.map((r) => [r, r.replaceAll("_", " ")])], "")}</select></label>`;
  }

  people() {
    return Object.values(this._hass.states).filter((s) => s.entity_id.startsWith("person.")).map((s) => [s.entity_id, s.attributes.friendly_name || s.entity_id]).sort((a, b) => a[1].localeCompare(b[1]));
  }

  /** Den person i huset, der er logget ind her. */
  me() {
    const mine = Object.values(this._hass.states).find((s) => s.entity_id.startsWith("person.") && s.attributes.user_id && s.attributes.user_id === (this._hass.user || {}).id);
    return mine ? mine.entity_id : "";
  }

  personSelect(name, chosen) {
    const rows = this.people();
    if (chosen && !rows.some(([id]) => id === chosen)) rows.push([chosen, chosen]);
    return rows.length ? `<label>👤 ${this.t("who")}<select name="${name}">${this.options([["", say(this.lang, "everyone")], ...rows], chosen || "")}</select></label>` : "";
  }

  /** Også en, fragtfirmaet selv har fundet, kan man have i hånden, før firmaet siger det. */
  got(p) {
    if (!p) return Promise.resolve(null);
    if (p.own) return this.do("got_parcel", { id: p.own });
    return this.do("parcel", { parcel: { name: p.name, carrier: p.carrier, number: p.number, who: p.who, status: "delivered" } });
  }

  noteForm() {
    this.open(`${this.head(this.t("addNote"))}<form><label>${this.t("note")}<textarea name="text" rows="3" maxlength="300" required></textarea></label>${this.field("noteUntil", "", `type="date" min="${esc(this.data.today)}"`)}<small>${this.t("noteHint")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("note", { text: data.get("text"), until: data.get("noteUntil") })) this.dialog.close();
    };
  }

  // --- tryk ---

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    const parcel = () => this.data.parcels.find((p) => p.id === id);
    if (act === "menu") this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    else if (act === "hall") {
      this.keep(true);
      this.enter();
    } else if (act === "leave") this.hall.close();
    else if (act === "settings") this.settings();
    else if (act === "parcel") this.showParcel(parcel());
    else if (act === "new-parcel") this.parcelForm({});
    else if (act === "edit-parcel") this.parcelForm(parcel());
    else if (act === "got") this.got(parcel()).then((ok) => ok && this.dialog.close());
    else if (act === "new-note") this.noteForm();
    else if (act === "remove_note" && this.armed(el)) this.do(act, { id });
    else if (act === "remove_parcel" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.dialog.close());
    else if (act === "find-address") this.findAddress(el);
    else if (act === "drop-address") {
      this.place = null;
      this.dialog.querySelector("#place").innerHTML = this.addressForm();
    } else if (act === "new-plan") this.dialog.querySelector("#plans").insertAdjacentHTML("beforeend", this.planRow({ name: "", start: this.data.today, weeks: 2 }));
    else if (act === "drop-plan") el.closest(".plan").remove();
    else if (act === "test") this.test(el);
    else if (act === "backup") this.backup();
    else if (act === "export") this.download("/api/postmate/backup");
    else if (act === "import" && (id === "add" || this.armed(el))) this.useBackup(id, el);
    return true;
  }

  // --- backup og filer ---

  note(key) {
    const place = this.dialog.querySelector(".err");
    if (place) place.textContent = key ? say(this.lang, key) : "";
  }

  /** Et link med underskrift, der kun virker kort, så filen kan hentes uden at logge ind igen. */
  async download(path) {
    try {
      const signed = await this._hass.callWS({ type: "auth/sign_path", path, expires: 60 });
      const link = document.createElement("a");
      link.href = this._hass.hassUrl ? this._hass.hassUrl(signed.path) : signed.path;
      link.download = "";
      link.rel = "noopener";
      document.body.append(link);
      link.click();
      link.remove();
    } catch (err) {
      this.toast(this.problem(err));
    }
  }

  backup() {
    this.open(`${this.head(`💾 ${this.t("backup")}`)}<p>${this.t("backupHint")}</p>
      <div class="acts"><button class="btn go" data-act="export">⬇️ ${this.t("export")}</button><label class="btn file" style="margin:0">⬆️ ${this.t("import")}<input type="file" accept=".json,application/json"></label></div>
      <p class="err" role="status"></p>`);
    this.dialog.querySelector("input[type=file]").addEventListener("change", async (e) => {
      const input = e.target;
      const box = input.closest(".box");
      input.disabled = true;
      this.note("loading");
      let answer = null;
      let found = {};
      try {
        answer = await this._hass.fetchWithAuth("/api/postmate/backup", { method: "POST", body: input.files[0] });
        found = await answer.json().catch(() => ({}));
      } catch {
        // siges herunder
      }
      if (!box.isConnected) return;
      input.disabled = false;
      input.value = "";
      if (!answer || !answer.ok) return this.note(TEXT[`e_${found.message}`] ? `e_${found.message}` : "e_failed");
      return this.chooseBackup(found);
    });
  }

  chooseBackup(found) {
    const day = new Date(found.made).toLocaleString(this._hass.language || "en", { dateStyle: "medium", timeStyle: "short", ...this.zone() });
    this.open(`${this.head(`💾 ${this.t("backup")}`)}<div class="best"><b>${this.t("backupFrom", { day })}</b><br>${this.t("backupHas", { parcels: found.parcels, notes: found.notes })}</div>
      <div class="acts"><button class="btn go" data-act="import" data-id="add">${this.t("importAdd")}</button><button class="btn bad" data-act="import" data-id="replace">${this.t("importReplace")}</button></div>
      <small>${this.t("importHint")}</small><p class="err" role="status"></p>`);
  }

  async useBackup(how, el) {
    el.disabled = true;
    if (await this.do("import", { how })) {
      this.dialog.close();
      this.toast(say(this.lang, "imported"));
    } else el.disabled = false;
  }

  options(rows, chosen) {
    return rows.map(([v, name]) => `<option value="${esc(v)}" ${v === chosen ? "selected" : ""}>${esc(name)}</option>`).join("");
  }

  field(name, value, extra = "") {
    return `<label>${this.t(name)}<input name="${name}" value="${esc(value)}" ${extra}></label>`;
  }

  // --- indstillinger ---

  async settings() {
    this.open(`${this.head(this.t("settings"))}<p>${this.t("loading")}</p><p class="err"></p>`);
    const box = this.dialog.querySelector(".box");
    const found = await this.do("suggest");
    if (!found || !box.isConnected || !this.dialog.open) return;
    const s = this.data.settings;
    const fresh = !this.hasWaste(s) && !s.calendars.length;
    this.place = s.address;
    this.towns = found.towns;
    const mine = new Map(s.calendars.map((c) => [c.id, c.color]));
    const lost = (ids, rows) => ids.filter((id) => !rows.some((r) => r.id === id)).map((id) => ({ id, name: id }));
    // Det, der ligner affald, står øverst og er valgt fra start
    const cals = [...found.calendars, ...lost(s.calendars.map((c) => c.id), found.calendars)];
    const bins = [...found.calendars, ...found.waste];
    bins.push(...lost(s.waste, bins));
    bins.sort((a, b) => (s.waste.includes(b.id) - s.waste.includes(a.id)) || (!!b.waste - !!a.waste));
    const check = (name, r, on) => `<label class="check"><input type="checkbox" name="${name}" value="${esc(r.id)}" ${on ? "checked" : ""}><span>${esc(r.name)}</span></label>`;
    const phones = Object.keys((this._hass.services || {}).notify || {}).filter((n) => n.startsWith("mobile_app_"));
    for (const p of s.phones) if (!phones.includes(p)) phones.push(p);
    for (const p of s.people) if (!phones.includes(p.phone)) phones.push(p.phone);
    const nice = (p) => p.replace("mobile_app_", "").replaceAll("_", " ");
    const mails = [...found.mails, ...lost(s.mails.map((m) => m.id), found.mails)];
    const hours = [["", say(this.lang, "never")], ...Array.from({ length: 24 }, (_, h) => [String(h), `${String(h).padStart(2, "0")}:00`])];
    const sky = Object.values(this._hass.states).filter((x) => x.entity_id.startsWith("weather.")).map((x) => [x.entity_id, x.attributes.friendly_name || x.entity_id]);
    if (s.weather && !sky.some(([id]) => id === s.weather)) sky.push([s.weather, s.weather]);
    this.open(`${this.head(this.t("settings"))}<form>
      <h3>🗑️ ${this.t("wasteFrom")}</h3>
      <details ${s.address ? "open" : ""}><summary>${this.t("fromTown")}</summary><div id="place">${this.addressForm()}</div></details>
      <details ${s.plans.length ? "open" : ""}><summary>${this.t("ownPlan")}</summary><small>${this.t("ownPlanHint")}</small><datalist id="bins">${this.t("kinds").split(", ").map((x) => `<option value="${x}"></option>`).join("")}</datalist><div id="plans">${s.plans.map((p) => this.planRow(p)).join("")}</div><button class="btn" type="button" data-act="new-plan" style="margin-top:8px">＋ ${this.t("addPlan")}</button></details>
      <details ${s.waste.length || (fresh && bins.some((b) => b.waste)) ? "open" : ""}><summary>${this.t("fromCalendar")}</summary>${bins.length ? `<div class="pick">${bins.map((r) => check("waste", r, fresh ? r.waste : s.waste.includes(r.id))).join("")}</div>` : ""}<small>${this.t("wasteHint")}</small></details>
      <h3>📅 ${this.t("calendars")}</h3>${cals.length ? `<div class="pick">${cals.map((r, i) => `<div class="cal">${check("calendar", r, mine.has(r.id))}<input type="color" data-color="${esc(r.id)}" value="${esc(mine.get(r.id) || COLORS[i % COLORS.length])}" aria-label="${esc(r.name)}"></div>`).join("")}</div>` : `<p class="sub">${this.t("noCalendars")}</p>`}
      <div class="two"><label>${this.t("days")}<input name="days" type="number" min="1" max="31" value="${s.days}" required></label><label>${this.t("weather")}<select name="weather">${this.options([["", say(this.lang, "none")], ...sky], s.weather || (fresh && sky.length ? sky[0][0] : ""))}</select></label></div>
      <label class="check"><input type="checkbox" name="hide" ${s.hide ? "checked" : ""}>${this.t("hide")}</label><small>${this.t("hideHint")}</small>
      <h3>📦 ${this.t("parcels")}</h3><label class="check"><input type="checkbox" name="track" ${s.track ? "checked" : ""}>${this.t("trackSelf")}</label><small>${this.t("trackHint")}</small>
      <details ${s.mails.length ? "open" : ""}><summary>${this.t("mails")}</summary><small>${this.t("mailsHint")}</small>${mails.map((m) => `<div class="mail">${check("mail", m, s.mails.some((x) => x.id === m.id))}${this.personSelect(`who-${m.id}`, (s.mails.find((x) => x.id === m.id) || {}).who)}</div>`).join("") || `<p class="sub">${this.t("noMails")}</p>`}</details>
      <h3>🔔 ${this.t("phones")}</h3>${phones.map((p) => `<label class="check"><input type="checkbox" name="phone" value="${esc(p)}" ${s.phones.includes(p) ? "checked" : ""}>${esc(nice(p))}</label>`).join("") || `<p class="sub">${this.t("noPhones")}</p>`}
      <div class="two"><label>${this.t("wasteHour")}<select name="waste_hour">${this.options(hours, String(s.waste_hour ?? ""))}</select></label><label>${this.t("morning")}<select name="morning">${this.options(hours, String(s.morning ?? ""))}</select></label></div>
      <label class="check"><input type="checkbox" name="parcels" ${s.parcels ? "checked" : ""}>${this.t("tellParcels")}</label>
      ${Object.keys(this.data.mates).length ? `<input type="hidden" name="has_mates" value="1"><label class="check"><input type="checkbox" name="overview" ${s.overview ? "checked" : ""}>${this.t("overview")}</label><small>${this.t("overviewHint")}</small>` : ""}
      ${phones.length && this.people().length ? `<details ${s.people.length ? "open" : ""}><summary>${this.t("ownPhones")}</summary><small>${this.t("ownPhonesHint")}</small>${this.people().map(([id, name]) => `<label>👤 ${esc(name)}<select data-person="${esc(id)}">${this.options([["", say(this.lang, "none")], ...phones.map((p) => [p, nice(p)])], (s.people.find((x) => x.id === id) || {}).phone || "")}</select></label>`).join("")}</details>` : ""}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="test">${this.t("test")}</button></div></form>
      <h3>${this.t("backup")}</h3><button class="btn" data-act="backup">💾 ${this.t("backupOpen")}</button>`);
    this.onSave = async (data, form) => {
      if (await this.saveSettings(data, form)) this.dialog.close();
    };
  }

  addressForm() {
    if (this.place) return `<div class="post"><span>✓ ${esc(this.place.name)}<br><small>${esc(this.place.town)}</small></span><button class="btn" type="button" data-act="drop-address">${this.t("change")}</button></div>`;
    return `<small>${this.t("townHint")}</small><label>${this.t("town")}<select data-where="town">${this.options([["", say(this.lang, "none")], ...this.towns.map((x) => [x, x])], "")}</select></label>
      <div class="two"><label>${this.t("street")}<input data-where="street" maxlength="80"></label><label>${this.t("houseNumber")}<input data-where="number" maxlength="10"></label></div>
      <div class="two"><label>${this.t("post")}<input data-where="post" inputmode="numeric" maxlength="4"></label><button class="btn" type="button" data-act="find-address" style="align-self:end">🔍 ${this.t("find")}</button></div><div id="found" role="status"></div>`;
  }

  async findAddress(el) {
    const box = this.dialog.querySelector("#place");
    const where = Object.fromEntries([...box.querySelectorAll("[data-where]")].map((x) => [x.dataset.where, x.value.trim()]));
    const out = box.querySelector("#found");
    if (!where.town || !where.street || !where.post) {
      out.textContent = say(this.lang, "fillAll");
      return;
    }
    el.disabled = true;
    out.textContent = say(this.lang, "loading");
    this.note("");
    const answer = await this.do("address", where);
    if (!out.isConnected) return;
    el.disabled = false;
    out.textContent = answer && !answer.found.length ? say(this.lang, "noAddress") : "";
    if (!answer || !answer.found.length) return;
    out.innerHTML = `<label>${this.t("pickAddress")}<select><option value=""></option>${answer.found.map((r, i) => `<option value="${i}">${esc(r.name)}</option>`).join("")}</select></label>`;
    out.querySelector("select").addEventListener("change", (e) => {
      if (e.target.value === "") return;
      this.place = { town: where.town, ...answer.found[Number(e.target.value)] };
      box.innerHTML = this.addressForm();
    });
  }

  planRow(p) {
    const often = [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 13, 26, 52];
    if (!often.includes(p.weeks)) often.push(p.weeks);
    const names = often.map((n) => [String(n), n > 1 ? say(this.lang, "everyWeeks", { n }) : say(this.lang, n ? "everyWeek" : "once")]);
    return `<div class="plan"><label>${this.t("name")}<input data-plan="name" list="bins" maxlength="80" value="${esc(p.name)}"></label><div class="two"><label>${this.t("firstTime")}<input type="date" data-plan="start" value="${esc(p.start)}"></label><label>${this.t("often")}<select data-plan="weeks">${this.options(names, String(p.weeks))}</select></label></div><button class="btn bad" type="button" data-act="drop-plan">${this.t("remove")}</button></div>`;
  }

  saveSettings(data, form) {
    const color = (id) => [...form.querySelectorAll("[data-color]")].find((x) => x.dataset.color === id).value;
    return this.do("settings", {
      settings: {
        waste: data.getAll("waste"), calendars: data.getAll("calendar").map((id) => ({ id, color: color(id) })), weather: data.get("weather"), days: data.get("days"),
        waste_hour: data.get("waste_hour"), morning: data.get("morning"), phones: data.getAll("phone"), parcels: data.has("parcels"), hide: data.has("hide"), track: data.has("track"), ...(data.has("has_mates") && { overview: data.has("overview") }),
        address: this.place, mails: data.getAll("mail").map((id) => ({ id, who: data.get(`who-${id}`) || "" })),
        plans: [...form.querySelectorAll(".plan")].map((row) => Object.fromEntries(["name", "start", "weeks"].map((k) => [k, row.querySelector(`[data-plan=${k}]`).value]))),
        people: [...form.querySelectorAll("[data-person]")].map((x) => ({ id: x.dataset.person, phone: x.value })).filter((x) => x.phone),
      },
    });
  }

  /** Testen gemmer først, så den går til de telefoner, der er sat hak ved. */
  async test(el) {
    const form = el.closest("form");
    if (!(await this.saveSettings(new FormData(form), form))) return;
    const answer = await this.do("test");
    const place = this.dialog.querySelector(".err");
    if (answer && place) place.textContent = say(this.lang, "sent", { n: answer.sent });
  }
}

class PostMateCard extends Base {
  setConfig(config) {
    this.config = config || {};
    if (this._hass) this.draw();
  }

  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const lang = ((document.querySelector("home-assistant") || {}).hass || {}).language || "en";
    return { schema: [{ name: "title", selector: { text: {} } }], computeLabel: () => TEXT.cardTitle[lang.startsWith("da") ? 0 : 1] };
  }

  getCardSize() {
    return 5;
  }

  draw() {
    if (!this._hass) return;
    let body = this.t(this.failed ? "off" : "loading");
    if (this.data) {
      const { today, events, parcels } = this.data;
      const rows = events.filter((e) => e.day === today);
      body = `${this.tonight()}${rows.map((e) => this.event(e)).join("") || `<p class="sub">${this.t("free")}</p>`}${parcels.slice(0, 4).map((p) => this.parcel(p)).join("")}${this.homeCard()}`;
    }
    this.main.innerHTML = `<ha-card><h2 style="margin:0 0 6px"><button class="link" data-act="page">📬 ${esc((this.config || {}).title || "PostMate")}</button></h2>${body}</ha-card>`;
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    if (act === "page" || act === "parcel") this.go("/postmate");
    return true;
  }
}

const register = () => {
  if (customElements.get("postmate-panel")) return;
  customElements.define("postmate-panel", PostMatePanel);
  customElements.define("postmate-card", PostMateCard);
};
// Home Assistant skifter sin liste over elementer ud, mens siden starter. Et kort, der melder sig
// før det, er væk igen ("Konfigurationsfejl"), så vi venter, til siden er klar.
const ready = (left) => {
  if (!customElements.get("home-assistant") && left > 0) setTimeout(ready, 40, left - 1);
  else register();
};
ready(250);
window.customCards = window.customCards || [];
window.customCards.push({ type: "postmate-card", name: "PostMate", description: "Pakker, affald og dagens aftaler / Parcels, waste and today's events", preview: true });
