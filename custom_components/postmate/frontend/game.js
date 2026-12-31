// XP, niveauer, trofæer og pointbutikken. Lægges oven på det, siden og kortene er fælles om.
import { badge, medal } from "./medal.js";
import { say } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const SHELVES = ["food", "free", "fun", "trips", "things", "home", "sport", "family", "kids", "couple", "adult", "power"];
const PRIVATE = ["couple", "adult"];
const HUES = [12, 205, 140, 280, 40, 330, 175, 60];
// "Lav {n} opgaver", når tallet er 1
const ONE = [["vigtige", "vigtig"], ["opgaver", "opgave"], ["dine", "din"], ["gange", "gang"], ["bonusser", "bonus"], ["tasks", "task"], ["weren't", "wasn't"], ["times", "time"], ["bonuses", "bonus"], ["things", "thing"]];
const ICONS = ["🎁", "❤️", "💋", "🌹", "🍬", "🍦", "🍕", "🥤", "🎮", "📱", "🎬", "🎡", "🏊", "📚", "🧸", "👕", "💆", "😴", "🚗", "⚽", "🎨", "💰", "🌟"];

export const GAME_CSS = `
.players { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 260px), 1fr)); gap: 12px; margin-bottom: 12px; }
.player { display: block; width: 100%; padding: 14px; border: 1px solid var(--line); border-radius: 16px; background: var(--card); text-align: left; }
.player .top { display: flex; align-items: center; gap: 12px; }
.player .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.player b, .player small { display: block; }
.face { flex: none; display: grid; place-items: center; width: 48px; height: 48px; border-radius: 50%; background: hsl(var(--hue) 45% 38%); color: #fff; font-weight: 700; font-size: 1.2rem; }
.pts { flex: none; font-size: 1.25rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.bar { height: 10px; margin: 8px 0 4px; border-radius: 5px; background: var(--po-soft); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: 5px; background: var(--po); transition: width .6s; }
.nums { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; font-size: .85rem; color: var(--secondary-text-color); }
.goods { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 150px), 1fr)); gap: 10px; }
.good { display: flex; flex-direction: column; gap: 4px; padding: 12px; border: 1px solid var(--line); border-radius: 14px; text-align: center; overflow-wrap: anywhere; }
.good .big, .cup .big { font-size: 2rem; line-height: 1.2; }
.good b { flex: 1; font-weight: 600; }
.good .acts { justify-content: center; margin-top: 4px; }
.good.off { opacity: .6; border-style: dashed; }
.cups { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 120px), 1fr)); gap: 8px; margin-top: 8px; }
.cup { padding: 10px 6px; border-radius: 12px; border: 1px solid var(--line); text-align: center; overflow-wrap: anywhere; }
.cup b, .cup small { display: block; font-size: .8rem; }
.cup.won { background: var(--po-soft); }
button.cup { background: none; color: inherit; font: inherit; }
.medal { display: block; width: 100%; max-width: 104px; margin: 0 auto 4px; overflow: visible; }
.cup:not(.won) .medal { filter: grayscale(1) contrast(.85); opacity: .4; }
.cup.won .medal { filter: drop-shadow(0 3px 4px #0004); }
.top > .medal { flex: none; width: 58px; margin: 0; }
.parcel > .medal { flex: none; width: 44px; margin: 0; }
.player b.name { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.player .name .face { width: 28px; height: 28px; font-size: .85rem; }
.dare { display: flex; align-items: center; gap: 10px; padding: 8px 0; } .dare > span:nth-child(2) { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.pot { padding: 10px 0; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; } .pot:last-child { border: 0; }
.slip span > small { display: block; }
.packrow { display: flex; gap: 6px; margin: 6px 0; } .packrow input { margin: 0; min-width: 0; padding: 8px; } .packrow input:first-child { flex: 1 1 60%; } .packrow input[type=number] { flex: 0 1 72px; }
.row { display: flex; gap: 6px; margin-top: 10px; }
.row .medal { width: 44px; margin: 0; }
#cheer { position: fixed; inset: 0; margin: auto; width: min(340px, 90vw); height: max-content; padding: 24px; border: 0; border-radius: 24px; background: var(--po); color: var(--on, #fff); text-align: center; overflow: visible; }
#cheer .medal { max-width: 170px; filter: drop-shadow(0 6px 10px #0006); animation: pop .6s cubic-bezier(.2, 1.8, .5, 1); }
#cheer .row { justify-content: center; }
#cheer .row .medal { width: 64px; }
#cheer b { display: block; margin: 8px 0; font-size: 1.3rem; }
#cheer button { min-height: 44px; margin-top: 12px; padding: 8px 20px; border: 0; border-radius: 12px; background: var(--solid, #fff); color: var(--primary-text-color, #222); }
@keyframes pop { from { transform: scale(0) rotate(-40deg); } }
@media (prefers-reduced-motion: reduce) { #cheer .medal { animation: none; } .bar i { transition: none; } }
`;

export const withGame = (Base) => class extends Base {
  players() {
    return this.data.settings.players;
  }

  kids() {
    return this.data.settings.kids;
  }

  /** Børn må se det hele, men ikke godkende, udbetale eller rette priser. */
  get grown() {
    return !this.kids().includes(this.me());
  }

  /** Teksten uden at gøre den sikker til HTML. Det gør den, der bruger den. */
  t0(key, values) {
    return say(this.lang, key, values);
  }

  num(n) {
    return Number(n).toLocaleString(this._hass.language || "en");
  }

  pts(n) {
    return this.t(Math.abs(n) === 1 ? "pointOne" : "pointCount", { n: this.num(n) });
  }

  worth(points) {
    const { star_value: value } = this.data.settings;
    if (!value) return "";
    try {
      return new Intl.NumberFormat(this._hass.language || "en", { style: "currency", currency: this.data.currency }).format(points * value);
    } catch {
      return `${(points * value).toFixed(2)} ${this.data.currency}`;
    }
  }

  face(id) {
    const name = this.who(id) || id.replace("person.", "");
    const hue = HUES[Math.max(0, this.players().indexOf(id)) % HUES.length];
    return `<span class="face" style="--hue:${hue}" aria-hidden="true">${esc([...name][0].toUpperCase())}</span>`;
  }

  meter(now, from, to) {
    const part = Math.max(0, Math.min(100, ((now - from) / (to - from)) * 100 || 0));
    return `<div class="bar" aria-hidden="true"><i style="width:${part.toFixed(1)}%"></i></div>`;
  }

  /** Ugens rækkefølge. Kun dem, der har lavet noget, får en medalje. */
  ranked() {
    const { game } = this.data;
    return Object.entries(game).sort((a, b) => b[1].week - a[1].week || b[1].xp - a[1].xp);
  }

  player(id, row, place) {
    const place3 = row.week && this.players().length > 1 ? ["🥇", "🥈", "🥉"][place] || "" : "";
    return `<button class="player" data-act="player" data-id="${esc(id)}"><span class="top">${badge(row.level)}<span class="t"><b class="name">${this.face(id)}${esc(this.who(id) || id)} ${place3}</b><small>${this.t("levelAt", { n: row.level, title: row.title[this.lang] })}</small></span><span class="pts">⭐ ${this.num(row.points)}</span></span>
      ${this.meter(row.xp, row.from, row.to)}<small>${this.t("xpTo", { xp: this.num(row.xp), to: this.num(row.to) })}</small>
      <span class="nums"><span>📈 ${this.t("weekXp", { n: this.num(row.week) })}</span>${row.have.streak > 1 ? `<span>🔥 ${this.t("daysRow", { n: row.have.streak })}</span>` : ""}${row.boost ? `<span>⚡ ${this.t("doubleNow")}</span>` : ""}<span>🏆 ${Object.keys(row.won).length}</span></span></button>`;
  }

  /** Det, en voksen skal tage stilling til: opgaver, der venter på et ja, og køb, der skal gives. */
  gameTodo() {
    const { waiting, bought } = this.data;
    const wait = waiting.map((r) => `<div class="post"><span>${esc(this.t0("pointsWait", { who: this.who(r.who), text: r.text, n: r.stars, xp: r.xp }))}</span>${r.photo || r.who === this.me() ? `<button class="btn" data-act="proof" data-id="${esc(r.id)}" aria-label="${this.t(r.photo ? "seePhoto" : "addPhoto")}">📷</button>` : ""}${this.mayApprove(r) ? `<button class="btn go" data-act="star" data-id="${esc(r.id)}" data-ok="1" aria-label="${this.t("approve")}">✓</button><button class="btn" data-act="star" data-id="${esc(r.id)}" aria-label="${this.t("starNo")}">✕</button>` : `<small>${this.waitsFor({ id: r.task })}</small>`}</div>`);
    const me = this.me();
    const open = bought.map((r) => `<div class="post"><span>${esc(this.t0("boughtBy", { who: this.who(r.who), text: this.secret(r) }))}${r.shelf === "adult" && this.data.adult ? ` <button class="btn" data-act="peek" data-id="${esc(r.id)}" aria-pressed="${this.peek === r.id}">👁 ${this.t("show")}</button>` : ""}${r.to.length ? `<br><small>🎁 ${this.t("givesIt", { who: this.names(r.to) })}</small>` : ""}${this.giveWhen(r)}</span>${this.grown || r.to.includes(me) ? `<button class="btn go" data-act="serve" data-id="${esc(r.id)}" data-ok="1">${this.t("given")}</button>` : `<small>${this.t("onItsWay")}</small>`}${this.grown || r.to.includes(me) || r.who === me ? `<button class="btn" data-act="givers" data-id="${esc(r.id)}" aria-label="${this.t("changeGive")}">✏️</button>` : ""}${this.pays ? `<button class="btn" data-act="serve" data-id="${esc(r.id)}" aria-label="${this.t("refund")}">↩︎</button>` : ""}${this.regret && this.regret.id === r.id ? `<button class="btn" data-act="regret">${this.t("undo")}</button>` : ""}</div>`);
    return [...wait, ...open].join("");
  }

  /** Det korte kort på overblikket og under opgaverne. */
  gameCard() {
    if (!this.data.settings.tasks) return "";
    if (!this.players().length) return "";
    const rows = this.ranked().map(([id, r]) => `<button class="parcel" data-act="player" data-id="${esc(id)}">${badge(r.level)}<span class="t"><b>${esc(this.who(id) || id)}</b><small>${this.t("levelAt", { n: r.level, title: r.title[this.lang] })} · ${this.t("weekXp", { n: this.num(r.week) })}</small></span><span class="pts">⭐ ${this.num(r.points)}</span></button>`);
    return `<section class="card"><h2><span>🏆 ${this.t("game")}</span></h2>${rows.join("")}${this.gameTodo()}<div class="acts"><button class="btn" data-act="game">🛍️ ${this.t("toShop")}</button></div></section>`;
  }

  /** Den, der køber. Et barn køber kun til sig selv. */
  buyer() {
    const me = this.me();
    const all = this.players();
    if (!this.grown) return me;
    if (all.includes(this.buying)) return this.buying;
    return all.includes(me) ? me : all[0];
  }

  goalCard() {
    const { goal_xp: want, goal_text: words } = this.data.settings;
    if (!want) return "";
    const have = Object.values(this.data.game).reduce((n, r) => n + r.week, 0);
    return `<section class="card"><h2><span>🎯 ${this.t("weekGoal")}</span></h2>${words ? `<b>${esc(words)}</b>` : ""}${this.meter(have, 0, want)}<small>${have >= want ? this.t("goalMet") : this.t("goalLeft", { have: this.num(have), want: this.num(want) })}</small></section>`;
  }

  /** Ugens udfordring. Den er den samme for alle, og hver har sin egen linje. */
  dareCard() {
    const { dare } = this.data;
    if (!dare) return "";
    const rows = Object.entries(dare.who).map(([id, r]) => `<div class="dare">${this.face(id)}<span><b>${esc(this.who(id) || id)}</b>${this.meter(r.won ? 1 : r.have, 0, r.won ? 1 : dare.n)}</span><small>${r.won ? `✓ ${this.t("dareWon")}` : `${r.have}/${dare.n}`}</small></div>`).join("");
    return `<section class="card"><h2><span>🎯 ${this.t("dare")}</span></h2><b>${esc(dare.text[this.lang])}</b><br><small>${this.t("dareGives", { n: this.num(dare.points) })}</small>${rows}${this.pays ? `<div class="acts"><button class="btn" data-act="next_dare">🔄 ${this.t("dareNext")}</button></div>` : ""}</section>`;
  }

  /** Familiens udfordring: et fælles mål, som alle skal hjælpe med. */
  teamCard() {
    const { team } = this.data;
    if (!team) return "";
    const rows = Object.entries(team.who);
    const have = rows.reduce((n, [, x]) => n + x, 0);
    const wait = rows.filter(([, x]) => !x).map(([id]) => this.who(id) || id);
    const state = team.won ? `✓ ${this.t("teamWon")}` : have >= team.n ? this.t("teamWaits", { who: wait.join(", ") }) : `${this.num(have)}/${this.num(team.n)}`;
    return `<section class="card"><h2><span>🤝 ${this.t("team")}</span></h2><b>${this.t("teamHow", { how: team.text[this.lang] })}</b><br><small>${this.t("teamGives", { n: this.num(team.points) })}</small>${this.meter(team.won ? team.n : Math.min(have, team.n), 0, team.n)}<small>${state}</small>${rows.map(([id, x]) => `<div class="dare">${this.face(id)}<span><b>${esc(this.who(id) || id)}</b></span><small>${x ? `✓ ${this.num(x)}` : "0"}</small></div>`).join("")}</section>`;
  }

  shopCard() {
    const who = this.buyer();
    const { points } = this.data.game[who] || { points: 0 };
    const mine = this.data.shop.filter((x) => (x.on || this.grown) && (!PRIVATE.includes(x.shelf) || (this.grown && !this.kids().includes(who))));
    const shelves = SHELVES.filter((s) => mine.some((x) => x.shelf === s));
    const shelf = this.shelf === "" || shelves.includes(this.shelf) ? this.shelf : shelves[0] || "";
    const goods = mine.filter((x) => (shelf ? x.shelf === shelf : x.shelf !== "adult")).sort((a, b) => b.on - a.on || a.price - b.price || a.name.localeCompare(b.name));
    const pick = this.grown && this.players().length > 1 ? `<div class="tabs" role="group" aria-label="${this.t("buyFor")}">${this.players().map((id) => `<button data-act="buyer" data-id="${esc(id)}" aria-pressed="${id === who}">${esc(this.who(id) || id)}</button>`).join("")}</div>` : "";
    return `<section class="card"><h2><span>🛍️ ${this.t("shop")} <small>${this.t("youHave", { who: this.who(who) || who })} ${this.pts(points)}</small></span>${this.pays ? `<button data-act="item" aria-label="${this.t("addItem")}">＋</button>` : ""}</h2>${pick}<div class="tabs" role="group" aria-label="${this.t("shelf")}">${[...shelves, ""].map((s) => `<button data-act="shop-shelf" data-id="${s}" aria-pressed="${s === shelf}">${this.t(`g_${s || "all"}`)}</button>`).join("")}</div>
      <div class="goods">${goods.map((x) => `<div class="good ${x.on ? "" : "off"}"><span class="big" aria-hidden="true">${esc(x.icon)}</span><b>${esc(x.name)}</b><span>⭐ ${this.num(x.price)}</span>${points < x.price && x.on ? `${this.meter(points, 0, x.price)}<small>${this.t("missing", { n: this.num(x.price - points) })}</small>` : ""}
        <div class="acts">${x.on ? `<button class="btn go" data-act="buy" data-id="${esc(x.id)}" ${points < x.price ? "disabled" : ""}>${this.t("buy")}</button>` : `<small>${this.t("hidden")}</small>`}${this.pays ? `<button class="btn" data-act="item" data-id="${esc(x.id)}" aria-label="${this.t("editItem", { name: x.name })}">✏️</button>` : ""}</div></div>`).join("") || `<p class="sub">${this.t("shopEmpty")}</p>`}</div>${this.pays ? `<div class="acts"><button class="btn" data-act="item">＋ ${this.t("ownItem")}</button><button class="btn" data-act="goods">🗂️ ${this.t("goods")}</button></div>` : ""}</section>`;
  }

  /** Hele fanen. */
  gameBoard() {
    if (!this.players().length) {
      return `<section class="card empty"><p style="font-size:3rem;margin:0" aria-hidden="true">🏆</p><h2 style="justify-content:center">${this.t("gameStart")}</h2><p>${this.t("gameWhat")}</p>${this.admin ? `<button class="btn go" data-act="game-start">${this.t("letsGo")}</button>` : `<p class="sub">${this.t("askAdminGame")}</p>`}</section>`;
    }
    const todo = this.gameTodo();
    return `<div class="players">${this.ranked().map(([id, r], i) => this.player(id, r, i)).join("")}</div>
      ${this.dareCard()}${this.teamCard()}${this.goalCard()}${this.potCard()}${todo ? `<section class="card"><h2><span>⏳ ${this.t("needsYou")}</span></h2>${todo}</section>` : ""}${this.shopCard()}${this.wishCard()}`;
  }

  roles(settings) {
    const now = (id) => (settings.kids.includes(id) ? "kid" : settings.players.includes(id) ? "adult" : "");
    return this.people().map(([id, name]) => `<label>👤 ${esc(name)}<select data-play="${esc(id)}">${this.options([["", this.t0("notIn")], ["adult", this.t0("adult")], ["kid", this.t0("kid")]], now(id))}</select></label>`).join("");
  }

  readRoles(form) {
    const rows = [...form.querySelectorAll("[data-play]")];
    const pick = (...kinds) => rows.filter((x) => kinds.includes(x.value)).map((x) => x.dataset.play);
    return { players: pick("adult", "kid"), kids: pick("kid") };
  }

  startGame() {
    this.open(`${this.head(`🏆 ${this.t("gameStart")}`)}<form><p>${this.t("whoPlays")}</p>${this.roles(this.data.settings) || `<p class="sub">${this.t("noPeople")}</p>`}<small>${this.t("kidHint")}</small><p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("letsGo")}</button></div></form>`);
    this.onSave = async (data, form) => {
      if (await this.do("settings", { settings: this.readRoles(form) })) this.dialog.close();
    };
  }

  // --- en person ---

  /** Alle trofæerne. De ændrer sig ikke, så de hentes én gang. */
  async cabinet() {
    if (this.trophies) return true;
    const found = await this.do("trophies");
    if (!found) return false;
    this.groups = found.groups;
    this.trophies = found.trophies;
    return true;
  }

  how(x) {
    if (x.how) return x.how[this.lang];
    const words = this.groups[x.group].how[this.lang];
    return (x.n === 1 ? ONE.reduce((s, [many, one]) => s.replace(many, one), words) : words).replace("{n}", () => this.num(x.n));
  }

  cup(row, x) {
    const day = row.won[x.id];
    return `<div class="cup ${day ? "won" : ""}">${medal(x, this.num(x.n))}<b>${esc(x.name[this.lang])}</b><small>${esc(this.how(x))}</small>${day ? `<small>✓ ${esc(this.date(day, { year: "numeric" }))}</small>` : `${this.meter(row.have[x.metric], 0, x.n)}<small>${this.num(row.have[x.metric])}/${this.num(x.n)}</small>`}</div>`;
  }

  /** Trofæskabet: en hylde for hver slags. Hver viser det bedste, man har, eller det første, der mangler. */
  showCabinet(id) {
    const row = this.data.game[id];
    if (!row || !this.trophies) return;
    const shelf = ([key, group]) => {
      const all = this.trophies.filter((x) => x.group === key);
      const mine = all.filter((x) => row.won[x.id]);
      const best = mine[mine.length - 1] || all[0];
      return `<button class="cup ${mine.length ? "won" : ""}" data-act="shelf" data-id="${esc(id)}" data-group="${esc(key)}">${medal(best, this.num(best.n))}<b>${esc(group.name[this.lang])}</b>${this.meter(mine.length, 0, all.length)}<small>${mine.length}/${all.length}</small></button>`;
    };
    const part = (key, name) => `<h3>${name}</h3><div class="cups">${Object.entries(this.groups).filter(([, g]) => g.part === key).map(shelf).join("")}</div>`;
    this.open(`${this.head(`🏆 ${esc(this.who(id) || id)}: ${this.num(Object.keys(row.won).length)}/${this.num(this.trophies.length)}`)}${part("main", this.t("partMain"))}${part("chores", this.t("partChores"))}<small>${this.t("choreHint")}</small>${part("calendar", this.t("partCalendar"))}<div class="acts"><button class="btn" data-act="player" data-id="${esc(id)}">← ${this.t("back")}</button></div>`);
  }

  showShelf(id, key) {
    const row = this.data.game[id];
    if (!row || !this.trophies) return;
    this.open(`${this.head(esc(this.groups[key].name[this.lang]))}<div class="cups">${this.trophies.filter((x) => x.group === key).map((x) => this.cup(row, x)).join("")}</div><div class="acts"><button class="btn" data-act="cabinet" data-id="${esc(id)}">← ${this.t("back")}</button></div>`);
    this.dialog.scrollTop = 0;
  }

  async showPlayer(id) {
    const row = this.data.game[id];
    if (!row) return;
    this.open(`${this.head(esc(this.who(id) || id))}<p>${this.t("loading")}</p>`);
    const box = this.dialog.querySelector(".box");
    if (!(await this.cabinet())) return;
    if (!box.isConnected || !this.dialog.open) return; // lukket imens
    this.profile(id);
  }

  profile(id) {
    const row = this.data.game[id];
    if (!row) return; // ikke med mere
    const { lang } = this;
    const left = (x) => row.have[x.metric] / x.n;
    const won = this.trophies.filter((x) => row.won[x.id]).sort((a, b) => row.won[b.id].localeCompare(row.won[a.id]) || b.n - a.n);
    const more = this.trophies.filter((x) => !row.won[x.id]).sort((a, b) => left(b) - left(a) || a.n - b.n);
    const cup = (x) => this.cup(row, x);
    const facts = [["done", "didTasks"], ["streak", "inRow"], ["earned", "earnedAll"], ["bought", "boughtAll"]].map(([k, text]) => `${this.t(text)}: <b>${this.num(row.have[k])}</b>`);
    const rows = this.data.star_rows.filter((r) => r.who === id).reverse().slice(0, 20);
    this.open(`${this.head(esc(this.who(id) || id))}<div class="player" style="border:0;padding:0"><span class="top">${badge(row.level)}<span class="t"><b>${this.t("levelAt", { n: row.level, title: row.title[lang] })}</b><small>${this.t("xpTo", { xp: this.num(row.xp), to: this.num(row.to) })}</small></span><span class="pts">⭐ ${this.num(row.points)}</span></span>${this.meter(row.xp, row.from, row.to)}</div>
      <div class="facts">${facts.join("<br>")}${this.worth(row.points) ? `<br>${this.t("worthNow")}: <b>${esc(this.worth(row.points))}</b>` : ""}</div>
      ${this.pays ? `<div class="acts">${id === this.me() ? "" : `<button class="btn" data-act="bonus" data-id="${esc(id)}">🎁 ${this.t("giveBonus")}</button>`}${row.points > 0 ? `<button class="btn" data-act="pay-out" data-id="${esc(id)}">💸 ${this.t("payOut")}</button>` : ""}</div>` : ""}
      <h3>🏆 ${this.t("trophies")} (${won.length}/${this.trophies.length})</h3>${won.length ? `<div class="cups">${won.slice(0, 8).map(cup).join("")}</div>` : `<p class="sub">${this.t("noTrophies")}</p>`}<div class="acts"><button class="btn go" data-act="cabinet" data-id="${esc(id)}">🏆 ${this.t("allTrophies")}</button></div>
      <h3>🎯 ${this.t("nextUp")}</h3><div class="cups">${more.slice(0, 6).map(cup).join("")}</div>
      <h3>🧾 ${this.t("account")}</h3><div class="words">${rows.map((r) => `<p><small>${esc(this.dayName(r.day))}${r.wait ? ` · ${this.t("pointsWaits")}` : r.open ? ` · ${this.t("onItsWay")}` : ""}</small>${r.stars > 0 ? "+" : ""}${this.num(r.stars)} ⭐${r.xp ? ` +${r.xp} XP` : ""} ${esc(r.text || this.t0(r.stars > 0 ? "earlier" : "paidOut"))}</p>`).join("") || `<p class="sub">${this.t("noPoints")}</p>`}</div>`);
  }

  bonusForm(id) {
    this.open(`${this.head(`🎁 ${esc(this.who(id) || id)}`)}<form><label>${this.t("what")}<input name="text" maxlength="80" placeholder="${this.t("bonusFor")}"></label><div class="two">${this.amount("stars", "points", this.data.settings.std_points || 10, 1000)}${this.amount("xp", "xp", 0, 500)}</div><p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("give")}</button><button class="btn" type="button" data-act="player" data-id="${esc(id)}">${this.t("cancel")}</button></div></form>`);
    this.onSave = async (data) => {
      const ok = await this.do("give", { who: id, stars: data.get("stars"), xp: data.get("xp"), text: data.get("text") });
      if (!ok) return;
      this.showPlayer(id);
      this.toast(this.t0("gave"), ok.undo);
    };
  }

  payForm(id) {
    const { points } = this.data.game[id];
    this.open(`${this.head(`💸 ${esc(this.who(id) || id)}`)}<form><div class="two"><label>${this.t("points")}<input name="stars" type="number" inputmode="numeric" min="1" max="${points}" value="${points}" required></label><label>${this.t("payFor")}<input name="for" maxlength="80"></label></div>${this.worth(1) ? `<small>${this.t("onePoint")} ${esc(this.worth(1))}</small>` : ""}<p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("payNow")}</button><button class="btn" type="button" data-act="player" data-id="${esc(id)}">${this.t("cancel")}</button></div></form>`);
    this.onSave = async (data) => {
      const ok = await this.do("pay", { who: id, stars: data.get("stars"), text: data.get("for") });
      if (!ok) return;
      this.showPlayer(id);
      this.toast(this.t0("paid"), ok.undo);
    };
  }

  amount(name, label, value, max) {
    return `<label>${this.t(label)}<input name="${name}" type="number" inputmode="numeric" min="0" max="${max}" value="${value}"></label>`;
  }

  /** Point og XP på en opgave. Børn sætter ikke selv lønnen, så de ser dem ikke. */
  taskPay(task) {
    if (!this.players().length || !this.pays) return "";
    const { std_points: points, std_xp: xp } = this.data.settings;
    return `<h3>⭐ ${this.t("pointsFor")}</h3><div class="two">${this.amount("stars", "points", task.stars ?? points, 1000)}${this.amount("xp", "xp", task.xp ?? xp, 500)}</div><small>${this.t("pointsHint")}</small>${this.ownPoints(task.own)}`;
  }

  taskPrice(task) {
    const own = this.players().filter((id) => (task.own || {})[id] !== undefined);
    // Mine egne point, eller dem, der står på opgaven. Er der forskel, står de andres i vinduet
    const turn = task.who ? this.turn(task) : []; // i en opgavepakke er der ingen endnu
    const who = turn.length === 1 ? turn[0] : this.me();
    const points = own.includes(who) ? task.own[who] : task.stars;
    return this.players().length ? [points ? `⭐ ${this.num(points)}` : "", task.xp ? `${task.xp} XP` : ""].filter(Boolean).join(" · ") : "";
  }

  // --- butikken ---

  /** En ny ting, en gammel eller et ønske, der skal have en pris. */
  itemForm(id, wish) {
    const x = this.data.shop.find((r) => r.id === id) || { icon: "🎁", name: "", price: "", on: true, to: [], shelf: this.shelf || "things", ...(wish && { icon: wish.icon, name: wish.name }) };
    this.open(`${this.head(this.t(x.id ? "editItem" : "addItem", { name: x.name }))}<form><div class="two"><label>${this.t("icon")}<input name="icon" maxlength="8" value="${esc(x.icon)}"></label><label>${this.t("price")}<input name="price" type="number" inputmode="numeric" min="1" max="100000" value="${x.price}" required></label></div>
      <div class="chips">${ICONS.map((i) => `<button class="chip" type="button" data-act="item-icon" data-icon="${i}" aria-label="${i}">${i}</button>`).join("")}</div>
      <label>${this.t("itemName")}<input name="name" maxlength="80" value="${esc(x.name)}" required></label><label>${this.t("shelf")}<select name="shelf">${this.options(SHELVES.filter((s) => s !== "adult" || this.data.adult).map((s) => [s, this.t0(`g_${s}`)]), x.shelf)}</select></label><small>${this.t("coupleHint")}</small>${x.effect ? "" : `<h3>🎁 ${this.t("whoGives")}</h3>${this.givers(x.to)}<small>${this.t("usualGivers")}</small>`}<label class="check"><input type="checkbox" name="on" ${x.on ? "checked" : ""}>${this.t("itemOn")}</label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${x.id ? `<button class="btn bad" type="button" data-act="remove_item" data-id="${esc(x.id)}">${this.t("remove")}</button>` : ""}</div></form>`);
    this.onSave = async (data) => {
      const item = { id: x.id || "", icon: data.get("icon"), name: data.get("name"), price: data.get("price"), shelf: data.get("shelf"), on: data.has("on"), to: data.getAll("to"), ...(wish && { wish: wish.id }) };
      if (await this.do("item", { item })) this.dialog.close();
    };
  }

  /** Det købte fra 18+ står ikke fremme, før man beder om det. */
  secret(r) {
    return r.shelf !== "adult" || this.peek === r.id ? r.text : this.t0("secret");
  }

  /** De standardvarer, der er slettet, og en vej tilbage for hver af dem eller dem alle. */
  async showGoods() {
    const found = await this.do("goods");
    if (!found) return;
    const { gone } = found;
    const shelf = (s) => {
      const rows = gone.filter((x) => x.shelf === s);
      return rows.length ? `<details ${gone.length < 30 ? "open" : ""}><summary>${this.t(`g_${s}`)} (${rows.length})</summary>${rows.map((x) => `<div class="post"><span>${esc(x.icon)} ${esc(x.name)}<br><small>⭐ ${this.num(x.price)}</small></span><button class="btn" type="button" data-act="restore-goods" data-id="${esc(x.id)}" aria-label="${this.t("restoreOne", { name: x.name })}">${this.t("restore")}</button></div>`).join("")}</details>` : "";
    };
    this.open(`${this.head(`🗂️ ${this.t("goods")}`)}<p class="sub">${this.t("goodsHint")}</p>${gone.length ? `<h3>${this.t("goodsGone", { n: this.num(gone.length) })}</h3><div class="acts"><button class="btn go" type="button" data-act="restore-goods">${this.t("restoreAll")}</button></div>${SHELVES.map(shelf).join("")}` : `<p>✓ ${this.t("goodsHere")}</p>`}
      <p class="err" role="alert"></p><div class="acts"><button class="btn bad" type="button" data-act="clear-goods">${this.t("clearGoods")}</button><button class="btn" type="button" data-act="close">${this.t("finished")}</button></div>`);
  }

  buyForm(id) {
    const x = this.data.shop.find((r) => r.id === id);
    const who = this.buyer();
    if (!x || !this.data.game[who]) return;
    const { points } = this.data.game[who];
    this.open(`${this.head(`${esc(x.icon)} ${esc(x.name)}`)}<form><p>${this.t("buySure", { who: this.who(who) || who, n: this.num(x.price), left: this.num(points - x.price) })}</p><p class="sub">${this.t(x.effect ? "buyFinal" : "buyRegret")}</p>${x.effect ? "" : `${this.people().some(([one]) => one !== who) ? `<h3>🎁 ${this.t("whoGives")}</h3>${this.givers(x.to, who, PRIVATE.includes(x.shelf))}<small>${this.t("giversHint")}</small>` : ""}<h3>🕐 ${this.t("whenGiven")}</h3>${this.moment("", "")}`}<p class="err" role="alert"></p><div class="acts"><button class="btn go" type="button" data-act="buy-now" data-id="${esc(id)}" data-who="${esc(who)}">${this.t("buy")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    this.followMoment();
  }

  /** Felterne til dag og klokkeslæt følger med det, man vælger. */
  followMoment() {
    const form = this.dialog.querySelector("form");
    if (!form.querySelector("#clock")) return;
    form.addEventListener("input", () => this.fitMoment(form));
    this.fitMoment(form);
  }

  /** Som serveren skriver det: "now", "2027-01-02", "2027-01-02T17:30" eller tomt. */
  readAt(form) {
    if (!form.querySelector("#clock")) return "";
    const { day, time } = this.readMoment(new FormData(form));
    return time === "now" ? time : [day, time].filter(Boolean).join("T");
  }

  giveWhen({ at }) {
    if (!at) return "";
    const [day, time = ""] = at.split("T");
    const now = at === "now";
    const late = !now && this.isLate({ day, time });
    return `<br><small class="${late || now ? "late" : ""}">${now ? `⚡ ${this.t("now")}` : `🕐 ${esc(this.when(day, time))}`}</small>`;
  }

  names(ids) {
    return ids.map((id) => this.who(id) || id).join(", ");
  }

  /** Dem, der kan få opgaven med at give det købte. Aldrig køberen selv. */
  givers(chosen, but = "", couple = false) {
    const rows = this.people().filter(([id]) => id !== but && !(couple && this.kids().includes(id)));
    return `<div class="pails">${rows.map(([id, name]) => `<label><input type="checkbox" name="to" value="${esc(id)}" ${chosen.includes(id) ? "checked" : ""}>${esc(name)}</label>`).join("")}</div>`;
  }

  giversForm(id) {
    const r = this.data.bought.find((x) => x.id === id);
    if (!r) return;
    const [day, time = ""] = r.at === "now" ? ["", "now"] : r.at.split("T");
    this.open(`${this.head(`🎁 ${this.t("changeGive")}`)}<form><p>${esc(this.t0("boughtBy", { who: this.who(r.who), text: r.text }))}</p><h3>${this.t("whoGives")}</h3>${this.givers(r.to, r.who, !!r.shelf)}<small>${this.t("giversHint")}</small><h3>🕐 ${this.t("whenGiven")}</h3>${this.moment(day, time)}<p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    this.followMoment();
    this.onSave = async (data, form) => {
      if (await this.do("givers", { id, to: data.getAll("to"), at: this.readAt(form) })) this.dialog.close();
    };
  }

  // --- tillykke ---

  /** Er man lige steget, eller er der et nyt trofæ, siden sidst der kom noget? */
  watch(before) {
    if (!before || !before.game || !this.data.game) return;
    for (const [id, now] of Object.entries(this.data.game)) {
      const old = before.game[id];
      const mine = this.me();
      if (!old || (mine && id !== mine)) continue; // på en fælles skærm gælder det alle
      const news = Object.keys(now.won).filter((k) => !old.won[k]);
      if (now.level > old.level || news.length) {
        this.cheer(id, now, now.level > old.level, news);
        return;
      }
    }
  }

  async cheer(id, row, up, news) {
    if (news.length) await this.cabinet();
    const won = (this.trophies || []).filter((x) => news.includes(x.id));
    const el = this.shadowRoot.getElementById("cheer");
    if (!this.isConnected || !el.showPopover || (!up && !won.length)) return;
    el.innerHTML = `${up ? badge(row.level) : medal(won[0], this.num(won[0].n))}<span>${esc(this.who(id) || "")}</span><b>${up ? this.t("newLevel", { n: row.level, title: row.title[this.lang] }) : this.t("newTrophy")}</b>${won.slice(0, 5).map((x) => `<div>${esc(x.name[this.lang])}</div>`).join("")}${won.length > 5 ? `<div>+${won.length - 5}</div>` : ""}${won.length > 1 || up ? `<div class="row">${won.slice(0, 4).map((x) => medal(x, this.num(x.n))).join("")}</div>` : ""}<button data-act="cheered">${this.t("nice")}</button>`;
    if (el.matches(":popover-open")) el.hidePopover();
    el.showPopover();
    clearTimeout(this.cheering);
    this.cheering = setTimeout(() => this.cheered(), 8000);
  }

  cheered() {
    const el = this.shadowRoot.getElementById("cheer");
    if (el.matches(":popover-open")) el.hidePopover();
  }

  // --- retur og fødselsdage ---

  returnRows() {
    return this.data.returns.map((r) => `<div class="post"><span>${esc(r.name || r.shop || this.t0("aParcel"))}<br><small>↩️ ${this.t("returnBy", { day: this.low(r.last) })}</small></span><button class="btn" data-act="return" data-id="${esc(r.id)}">${this.t("change")}</button><button class="btn" data-act="keep" data-id="${esc(r.id)}">${this.t("keepIt")}</button></div>`).join("");
  }

  returnForm(id) {
    const row = this.data.returns.find((r) => r.id === id);
    if (!row) return;
    this.open(`${this.head(`↩️ ${esc(row.name || row.shop || this.t0("aParcel"))}`)}<form><label>${this.t("lastReturn")}<input type="date" name="last" min="${esc(this.data.today)}" value="${esc(row.last)}" required></label><small>${this.t("returnHint")}</small><p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("move_return", { id, last: data.get("last") })) this.dialog.close();
    };
  }

  birthdayCard() {
    const rows = this.data.birthdays;
    if (!rows.length) return "";
    return `<section class="card"><h2><span>🎂 ${this.t("birthdays")}</span><button data-act="birthday" aria-label="${this.t("addBirthday")}">＋</button></h2>${rows.slice(0, 4).map((r) => this.birthday(r)).join("")}${rows.length > 4 ? `<details><summary>${this.t("showAll", { n: rows.length })}</summary>${rows.slice(4).map((r) => this.birthday(r)).join("")}</details>` : ""}</section>`;
  }

  birthday(r) {
    return `<button class="parcel" data-act="birthday" data-id="${esc(r.id)}"><span class="ico" aria-hidden="true">${r.left ? "🎁" : "🎂"}</span><span class="t"><b>${esc(r.name)}</b><small class="${r.left ? "" : "now"}">${esc(this.dayName(r.day))}${r.age ? ` · ${this.t("turns", { n: r.age })}` : ""}${this.giftCount(r.name)}</small></span>${r.left > 1 ? `<span class="tm">${this.t("inDays", { n: r.left })}</span>` : ""}</button>`;
  }

  birthdayForm(id) {
    const r = this.data.birthdays.find((x) => x.id === id) || { name: "", born: "", year: true };
    this.open(`${this.head(`🎂 ${this.t(r.id ? "editBirthday" : "addBirthday")}`)}<form><label>${this.t("name")}<input name="name" maxlength="80" value="${esc(r.name)}" required></label><label>${this.t("born")}<input type="date" name="day" value="${esc(r.born)}" required></label><label class="check"><input type="checkbox" name="noyear" ${r.year ? "" : "checked"}>${this.t("noYear")}</label>
      ${this.wishFields(r)}
      <small>${this.t("birthdayHint", { n: this.data.settings.birthday_days })}</small><p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${r.id ? `<button class="btn" type="button" data-act="gift" data-id="${esc(r.id)}">🎁 ${this.t("giftTask")}</button><button class="btn" type="button" data-act="gifts" data-name="${esc(r.name)}">💡 ${this.t("gifts")}</button>${this.data.can_guests ? `<button class="btn" type="button" data-act="guests">🎉 ${this.t("guests")}</button>` : ""}<button class="btn bad" type="button" data-act="remove_birthday" data-id="${esc(r.id)}">${this.t("remove")}</button>` : ""}</div></form>`);
    this.onSave = async (data) => {
      const birthday = { id: r.id || "", name: data.get("name"), day: data.get("day"), wishlist: String(data.get("wishlist")||"").split("\n").map(x=>x.trim()).filter(Boolean), year: !data.has("noyear") };
      for(const field of ["occasion","interest","budget"])birthday[field]=String(data.get(field)||"");
      birthday.details=Object.fromEntries((r.wishlist||[]).map((w,i)=>[w,{
        price:data.get("price"+i),url:data.get("url"+i),image:data.get("image"+i),
        shares:data.get("shares"+i),priority:data.has("priority"+i),
      }]));
      if (await this.do("birthday", { birthday })) this.dialog.close();
    };
  }

  // --- tryk ---

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    const closed = (ok) => ok && this.dialog.close();
    if (act === "player") this.showPlayer(id);
    else if (act === "cabinet") this.showCabinet(id);
    else if (act === "shelf") this.showShelf(id, data.group);
    else if (act === "game") this.go("/postmate?points");
    else if (act === "game-start") this.startGame();
    else if (act === "bonus") this.bonusForm(id);
    else if (act === "pay-out") this.payForm(id);
    else if (act === "star") this.do("star", { id, ok: !!data.ok }).then((ok) => {
      if (!ok) return;
      if (this.dialog.open) this.dialog.close();
      this.toast(this.t0(data.ok ? "approved" : "starGone"), ok.undo);
    });
    else if (act === "serve" && (data.ok || this.armed(el))) this.do("serve", { id, ok: !!data.ok }).then((ok) => ok && this.toast(this.t0(data.ok ? "given" : "refunded"), ok.undo));
    else if (act === "buyer" || act === "shop-shelf") {
      this[act === "buyer" ? "buying" : "shelf"] = id;
      this.draw();
      const again = this.main.querySelector(`[data-act=${act}][aria-pressed=true]`);
      if (again) again.focus();
    } else if (act === "item") this.itemForm(id);
    else if (act === "item-icon") el.closest("form").elements.icon.value = data.icon;
    else if (act === "remove_item" && this.armed(el)) this.do(act, { id }).then(closed);
    else if (act === "goods") this.showGoods();
    else if (act === "restore-goods") {
      el.disabled = true;
      this.do("restore_goods", { ids: id ? [id] : null }).then((ok) => {
        el.disabled = false;
        if (ok) this.showGoods();
      });
    } else if (act === "clear-goods" && this.armed(el)) this.do("clear_goods").then((ok) => {
      if (!ok) return;
      this.dialog.close();
      this.toast(this.t0("goodsCleared"), ok.undo);
    });
    else if (act === "peek") {
      this.peek = this.peek === id ? "" : id;
      this.draw();
    } else if (act === "buy") this.buyForm(id);
    else if (act === "givers") this.giversForm(id);
    else if (act === "regret" && this.regret) {
      const { key } = this.regret;
      this.regret = null;
      this._hass.callWS({ type: "mates/do", action: "undo", data: { app: "postmate", key } }).then(() => this.toast(this.t0("buyBack")), () => this.toast(this.t0("e_late")));
    } else if (act === "buy-now") {
      el.disabled = true; // to hurtige tryk er ét køb
      this.do("buy", { id, who: data.who, to: [...this.dialog.querySelectorAll("[name=to]:checked")].map((x) => x.value), at: this.readAt(this.dialog.querySelector("form")) }).then((ok) => {
        el.disabled = false;
        if (!ok) return;
        this.dialog.close();
        this.toast(this.t0(ok.undo ? "buyDone" : "powerDone"), ok.undo);
        if (!ok.undo) return;
        // Knappen bliver ved købet, så længe det kan fortrydes
        this.regret = { id: ok.id, key: ok.undo };
        this.draw();
        clearTimeout(this.regretTime);
        this.regretTime = setTimeout(() => {
          this.regret = null;
          if (this.data) this.draw();
        }, 118000);
      });
    } else if (act === "cheered") this.cheered();
    else if (act === "keep") this.do("keep", { id });
    else if (act === "return") this.returnForm(id);
    else if (act === "birthday") this.birthdayForm(id);
    else if (act === "remove_birthday" && this.armed(el)) this.do(act, { id }).then(closed);
    else if (act === "gift") this.do("gift", { id }).then((ok) => ok && this.toast(this.t0(ok.new ? "giftOn" : "giftWas")));
    else return false;
    return true;
  }
};

