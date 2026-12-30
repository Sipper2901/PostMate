// Det, man er fælles om: opsparing af point, ønsker til butikken og pakker med opgaver.
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const ICONS = ["🎡", "🏖️", "🎬", "🍕", "🎢", "🏕️", "✈️", "🎮", "🐶", "🚲", "🎂", "🌟"];

export const withTogether = (Base) => class extends Base {
  chips() {
    return `<div class="chips">${ICONS.map((i) => `<button class="chip" type="button" data-act="item-icon" data-icon="${i}" aria-label="${i}">${i}</button>`).join("")}</div>`;
  }

  buttons(extra = "") {
    return `<p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${extra}<button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div>`;
  }

  // --- fælles opsparing ---

  potCard() {
    const { pots } = this.data;
    if (!pots.length && !this.grown) return "";
    const rows = pots.map((p) => {
      const have = Object.values(p.paid).reduce((a, b) => a + b, 0);
      const who = Object.entries(p.paid).sort((a, b) => b[1] - a[1]).map(([id, n]) => `${esc(this.who(id) || id)} ${this.num(n)}`).join(" · ");
      if (p.auto) return this.goalRow(p, have, who);
      return `<div class="pot"><b>${esc(p.icon)} ${esc(p.name)}</b>${this.meter(have, 0, p.price)}<small>${p.day ? this.t("goalMet") : this.t("potHave", { have: this.num(have), want: this.num(p.price) })}${who ? ` · ${who}` : ""}</small>
        <div class="acts">${p.day ? "" : `<button class="btn go" data-act="put" data-id="${esc(p.id)}">⭐ ${this.t("putIn")}</button>`}${this.grown ? `${p.day ? `<button class="btn go" data-act="remove_pot" data-id="${esc(p.id)}">✓ ${this.t("potUsed")}</button>` : `<button class="btn" data-act="pot" data-id="${esc(p.id)}" aria-label="${this.t("editItem", { name: p.name })}">✏️</button>`}` : ""}</div></div>`;
    });
    return `<section class="card"><h2><span>🐷 ${this.t("pots")}</span>${this.grown ? `<button data-act="pot" aria-label="${this.t("addPot")}">＋</button>` : ""}</h2>${rows.join("") || `<p class="sub">${this.t("noPots")}</p><div class="acts"><button class="btn" data-act="pot">＋ ${this.t("addPot")}</button></div>`}</section>`;
  }

  /** Familiens mål: alles point tæller med af sig selv, og ingen betaler. */
  goalRow(p, have, who) {
    const done = p.day && this.grown;
    return `<div class="pot"><b>${esc(p.icon)} ${esc(p.name)}</b> <span class="who">👨‍👩‍👧 ${this.t("famGoal")}</span>${this.meter(have, 0, p.price)}<small>${p.day ? this.t("goalMet") : this.t("potHave", { have: this.num(have), want: this.num(p.price) })}${who ? ` · ${who}` : ""}</small>
      ${this.grown ? `<div class="acts">${done ? `<button class="btn go" data-act="remove_pot" data-id="${esc(p.id)}">✓ ${this.t("goalUsed")}</button>` : `<button class="btn" data-act="pot" data-id="${esc(p.id)}" aria-label="${this.t("editItem", { name: p.name })}">✏️</button>`}</div>` : ""}</div>`;
  }

  potForm(id) {
    const p = this.data.pots.find((x) => x.id === id) || { icon: "🎡", name: "", price: "" };
    this.open(`${this.head(p.id ? this.t("editItem", { name: p.name }) : this.t("addPot"))}<form><label>${this.t("potFor")}<input name="name" maxlength="80" value="${esc(p.name)}" required placeholder="${this.t("potIdea")}"></label><div class="two"><label>${this.t("icon")}<input name="icon" maxlength="8" value="${esc(p.icon)}"></label><label>${this.t("price")}<input name="price" type="number" inputmode="numeric" min="1" max="1000000" value="${p.price}" required></label></div>${this.chips()}
      ${p.id ? `<small>${this.t(p.auto ? "goalDrop" : "potBack")}</small>` : `<h3>${this.t("potHow")}</h3><div class="pails">${[["", "potPay"], ["1", "potAuto"]].map(([v, key]) => `<label><input type="radio" name="auto" value="${v}" ${v ? "" : "checked"}>${this.t(key)}</label>`).join("")}</div><small>${this.t("potHowHint")}</small>`}${this.buttons(p.id ? `<button class="btn bad" type="button" data-act="remove_pot" data-id="${esc(p.id)}">${this.t("remove")}</button>` : "")}</form>`);
    this.onSave = async (data) => {
      if (await this.do("pot", { pot: { id: p.id || "", icon: data.get("icon"), name: data.get("name"), price: data.get("price"), auto: !!data.get("auto") } })) this.dialog.close();
    };
  }

  putForm(id) {
    const p = this.data.pots.find((x) => x.id === id);
    const me = this.buyer();
    if (!p || !this.data.game[me]) return;
    const left = p.price - Object.values(p.paid).reduce((a, b) => a + b, 0);
    const people = this.grown ? this.players() : [me];
    this.open(`${this.head(`${esc(p.icon)} ${esc(p.name)}`)}<form><p>${this.t("potLeft", { n: this.num(left) })}</p><div class="two"><label>${this.t("putWho")}<select name="who">${this.options(people.map((x) => [x, `${this.who(x) || x} (⭐ ${this.num(this.data.game[x].points)})`]), me)}</select></label><label>${this.t("points")}<input name="points" type="number" inputmode="numeric" min="1" max="${left}" value="${Math.max(1, Math.min(left, 10, this.data.game[me].points))}" required></label></div><small>${this.t("putRegret")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("putIn")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    this.onSave = async (data) => {
      const ok = await this.do("put", { id, who: data.get("who"), points: data.get("points") });
      if (!ok) return;
      this.dialog.close();
      this.toast(this.t0(ok.full ? "goalMet" : "putDone"), ok.undo);
    };
  }

  // --- ønsker ---

  wishCard() {
    const rows = this.data.wishes.map((w) => `<div class="post"><span>${esc(w.icon)} ${esc(w.name)}<br><small>${esc(this.who(w.who) || "")}</small></span>${this.pays ? `<button class="btn go" data-act="wish-yes" data-id="${esc(w.id)}">${this.t("setPrice")}</button>` : ""}${this.grown || w.who === this.me() ? `<button class="btn" data-act="remove_wish" data-id="${esc(w.id)}" aria-label="${this.t("removeWish", { name: w.name })}">✕</button>` : ""}</div>`);
    return `<section class="card"><h2><span>🌠 ${this.t("wishes")}</span><button data-act="wish" aria-label="${this.t("addWish")}">＋</button></h2>${rows.join("") || `<p class="sub">${this.t("noWishes")}</p>`}<div class="acts"><button class="btn" data-act="wish">＋ ${this.t("addWish")}</button></div></section>`;
  }

  wishForm() {
    this.open(`${this.head(`🌠 ${this.t("addWish")}`)}<form><label>${this.t("wishFor")}<input name="name" maxlength="80" required></label><label>${this.t("icon")}<input name="icon" maxlength="8" value="🌟"></label>${this.chips()}<small>${this.t("shopWish")}</small>${this.buttons()}</form>`);
    this.onSave = async (data) => {
      if (!(await this.do("wish", { wish: { name: data.get("name"), icon: data.get("icon") } }))) return;
      this.dialog.close();
      this.toast(this.t0("wishSent"));
    };
  }

  // --- opgavepakker ---

  showPacks() {
    this.open(`${this.head(`📋 ${this.t("packs")}`)}<p class="sub">${this.t("packsHint")}</p>${this.data.packs.map((p) => `<div class="post"><span>${esc(p.icon)} <b>${esc(p.name)}</b><br><small>${esc(p.rows.map((r) => r.text).join(" · "))}</small></span><button class="btn go" data-act="use-pack" data-id="${esc(p.id)}">${this.t("usePack")}</button>${this.pays ? `<button class="btn" data-act="pack" data-id="${esc(p.id)}" aria-label="${this.t("editItem", { name: p.name })}">✏️</button>` : ""}</div>`).join("") || `<p class="sub">${this.t("noPacks")}</p>`}
      <div class="acts">${this.pays ? `<button class="btn" data-act="pack">＋ ${this.t("addPack")}</button>` : ""}<button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  packForm(id) {
    const p = this.data.packs.find((x) => x.id === id) || { icon: "📋", name: "", rows: [] };
    const pay = this.players().length > 0;
    const { std_points: points, std_xp: xp } = this.data.settings;
    const row = (r = { text: "", stars: points, xp }) => `<div class="packrow"><input name="text" maxlength="200" value="${esc(r.text)}" aria-label="${this.t("task")}" placeholder="${this.t("task")}">${pay ? `<input name="stars" type="number" inputmode="numeric" min="0" max="1000" value="${r.stars}" aria-label="${this.t("points")}" title="${this.t("points")}"><input name="xp" type="number" inputmode="numeric" min="0" max="500" value="${r.xp}" aria-label="XP" title="XP">` : `<input type="hidden" name="stars" value="${r.stars}"><input type="hidden" name="xp" value="${r.xp}">`}</div>`;
    this.open(`${this.head(p.id ? this.t("editItem", { name: p.name }) : this.t("addPack"))}<form><div class="two"><label>${this.t("name")}<input name="name" maxlength="80" value="${esc(p.name)}" required></label><label>${this.t("icon")}<input name="icon" maxlength="8" value="${esc(p.icon)}"></label></div>
      <h3>☑️ ${this.t("tasks")}</h3>${pay ? `<small>${this.t("packPay")}</small>` : ""}<div id="rows">${[...p.rows.map(row), row(), ...(p.rows.length ? [] : [row(), row()])].join("")}</div><div class="acts"><button class="btn" type="button" data-act="pack-row">＋ ${this.t("addTask")}</button></div><small>${this.t("packEmpty")}</small>
      ${this.buttons(p.id ? `<button class="btn bad" type="button" data-act="remove_pack" data-id="${esc(p.id)}">${this.t("remove")}</button>` : "")}</form>`);
    this.addRow = () => {
      const box = this.dialog.querySelector("#rows");
      if (box.children.length >= 30) return;
      box.insertAdjacentHTML("beforeend", row());
      box.lastElementChild.querySelector("input").focus();
    };
    this.onSave = async (data) => {
      const [text, stars, exp] = ["text", "stars", "xp"].map((k) => data.getAll(k));
      const pack = { id: p.id || "", name: data.get("name"), icon: data.get("icon"), rows: text.map((x, i) => ({ text: x, stars: stars[i], xp: exp[i] })) };
      if (await this.do("pack", { pack })) this.showPacks();
    };
  }

  usePack(id) {
    const p = this.data.packs.find((x) => x.id === id);
    if (!p) return;
    this.open(`${this.head(`${esc(p.icon)} ${esc(p.name)}`)}<form><ul>${p.rows.map((r) => `<li>${esc(r.text)} <small>${this.taskPrice(r)}</small></li>`).join("")}</ul>
      <h3>👤 ${this.t("whoDoes")}</h3><div class="pails">${this.people().map(([who, name]) => `<label><input type="checkbox" name="who" value="${esc(who)}">${esc(name)}</label>`).join("")}</div>
      <div class="two"><label>📅 ${this.t("deadline")}<input type="date" name="day" value="${esc(this.data.today)}"></label><label>🔁 ${this.t("repeat")}<select name="every">${this.options([["", this.t0("never")], ...["day", "week", "weeks", "month"].map((x) => [x, this.t0(`r_${x}`)])], "")}</select></label></div>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("usePack")}</button><button class="btn" type="button" data-act="packs">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const ok = await this.do("use_pack", { id, who: data.getAll("who"), day: data.get("day"), every: data.get("every") });
      if (!ok) return;
      this.dialog.close();
      this.toast(this.t0("packOn", { n: ok.ids.length }));
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "pot") this.potForm(id);
    else if (act === "next_dare") this.do(act);
    else if (act === "put") this.putForm(id);
    else if (act === "wish") this.wishForm();
    else if (act === "wish-yes") {
      const w = this.data.wishes.find((x) => x.id === id);
      if (w) this.itemForm("", w);
    } else if (act === "packs") this.showPacks();
    else if (act === "pack") this.packForm(id);
    else if (act === "pack-row") this.addRow();
    else if (act === "use-pack") this.usePack(id);
    else if (act === "remove_pack" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showPacks());
    else if ((act === "remove_pot" || act === "remove_wish") && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.dialog.close());
    else return false;
    return true;
  }
};
