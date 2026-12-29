// Når en anden har lavet opgaven: et billede af det, der er gjort, og et ja, før der er point.
// Og maskinerne, der selv lægger en opgave på tavlen, når de er færdige.
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const BIG = 1600; // punkter på den lange led
const MACHINES = { dishwasher: "🍽️", washer: "🧺", dryer: "🌀" };

/** Billedet som en jpeg, der er lille nok. Browseren læser det selv, også HEIC fra en iPhone. */
async function shrink(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const scale = Math.min(1, BIG / Math.max(img.naturalWidth, img.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    return await new Promise((done, fail) => canvas.toBlob((b) => (b ? done(b) : fail(new Error("photo"))), "image/jpeg", 0.85));
  } finally {
    URL.revokeObjectURL(url);
  }
}

export const withProof = (Base) => class extends Base {
  /** Den, der får pointene, når jeg sætter krydset. Som i game.py. */
  earner(task) {
    const me = this.me();
    const mine = this.turn(task).filter((x) => this.players().includes(x));
    const own = this.players().includes(me) && (mine.includes(me) || this.kids().includes(me) || !mine.length);
    return own ? me : mine[0] || "";
  }

  /** Den, der skal sige ja, når jeg sætter krydset. Tom, når ingen skal. */
  judge(task) {
    const who = this.earner(task);
    const { by } = task;
    if (!this.data.settings.owner_check || !who || !by || by === who || by === this.me()) return "";
    return this.pointsOf(task, who) || task.xp ? by : "";
  }

  /** Må jeg sige ja til den? Som may_approve i game.py. */
  mayApprove(row) {
    const me = this.me();
    if (!row.owner || !this.data.settings.owner_check) return this.grown;
    if (me && (me === row.who || me === row.owner)) return me === row.owner;
    return this.grown && (this.kids().includes(row.who) || this.players().includes(me));
  }

  waitsFor(task) {
    const row = this.data.waiting.find((r) => r.task === task.id);
    if (!row) return "";
    return row.owner && this.who(row.owner) ? this.t("waitsFor", { who: this.who(row.owner) }) : this.t("pointsWaits");
  }

  // --- billedet ---

  /** Tag et billede, og se det, før det bliver sendt. send(id) gør resten. */
  photoForm(title, text, send) {
    const pick = (label, more, css) => `<label class="btn file ${css}">${label}<input type="file" accept="image/*" ${more}></label>`;
    this.open(`${this.head(title)}<p>${text}</p><img class="proof" alt="${this.t("yourPhoto")}" hidden>
      <div class="acts">${pick(`📷 ${this.t("takePhoto")}`, 'capture="environment"', "go")}${pick(`🖼️ ${this.t("pickPhoto")}`, "", "")}</div>
      <p class="err" role="status"></p><div class="acts"><button class="btn go" type="button" data-act="send-photo" hidden>${this.t("sendPhoto")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div>`);
    const box = this.dialog.querySelector(".box");
    const img = box.querySelector(".proof");
    const button = box.querySelector("[data-act=send-photo]");
    let photo = null;
    box.addEventListener("change", async (e) => {
      const [file] = e.target.files || [];
      e.target.value = ""; // så det samme billede kan vælges igen
      if (!file) return;
      this.note("loading");
      const small = await shrink(file).catch(() => null);
      if (!box.isConnected) return;
      this.note(small ? "" : "e_photo");
      if (!small) return;
      photo = small;
      URL.revokeObjectURL(img.src);
      img.src = URL.createObjectURL(small);
      img.hidden = button.hidden = false;
      button.focus();
    });
    this.sendPhoto = async () => {
      if (!photo || button.disabled) return;
      button.disabled = true;
      this.note("loading");
      const id = await this.upload(photo);
      if (id && box.isConnected && (await send(id))) {
        URL.revokeObjectURL(img.src);
        if (box.isConnected) this.dialog.close();
      }
      button.disabled = false;
    };
  }

  /** Svarer med billedets id, eller med ingenting, når det gik galt og er sagt. */
  async upload(photo) {
    let answer = null;
    let body = {};
    try {
      answer = await this._hass.fetchWithAuth("/api/postmate/photo", { method: "POST", body: photo });
      body = await answer.json().catch(() => ({}));
    } catch {
      // siges herunder
    }
    const ok = answer && answer.ok && body.id;
    this.note(ok ? "" : body.message === "photo" ? "e_photo" : body.message === "full" ? "e_full" : "e_failed");
    return ok || "";
  }

  async finish(id) {
    const task = this.data.tasks.find((x) => x.id === id);
    const judge = task && !task.done && this.judge(task);
    if (!judge) return super.finish(id);
    const who = this.who(judge);
    const done = async (photo) => {
      const did = await this.do("move_task", { id, status: "done", photo });
      if (did) this.toast(this.t0("sentTo", { who }), did.undo);
      return !!did;
    };
    if (this.data.settings.owner_check !== "photo") return done("");
    this.photoForm(`📷 ${esc(task.text)}`, this.t("photoWhy", { who }), done);
    return false; // først når billedet er sendt
  }

  /** Billedet stort, med ja og nej. */
  async showProof(id) {
    const row = this.data.waiting.find((r) => r.id === id);
    if (!row) return;
    const may = this.mayApprove(row);
    this.open(`${this.head(`⏳ ${esc(row.text)}`)}<p>${this.t("pointsWait", { who: this.who(row.who) || "?", text: row.text, n: row.stars, xp: row.xp })}</p>${row.photo ? `<img class="proof" alt="${this.t("photoOf", { text: row.text })}" hidden>` : `<p class="sub">${this.t("noPhoto")}</p>`}
      <p class="err" role="status"></p><div class="acts">${may ? `<button class="btn go" data-act="star" data-id="${esc(id)}" data-ok="1">✓ ${this.t("approve")}</button><button class="btn" data-act="star" data-id="${esc(id)}">✕ ${this.t("starNo")}</button>` : ""}${row.who === this.me() ? `<button class="btn" data-act="add-photo" data-id="${esc(id)}">📷 ${this.t(row.photo ? "newPhoto" : "addPhoto")}</button>` : ""}<button class="btn" data-act="close">${this.t("close")}</button></div>`);
    if (!row.photo) return;
    const img = this.dialog.querySelector(".proof");
    const gone = () => img.isConnected && this.note("photoGone");
    try {
      const { path } = await this._hass.callWS({ type: "auth/sign_path", path: `/api/postmate/photo/${row.photo}`, expires: 300 });
      img.onload = () => (img.hidden = false);
      img.onerror = gone;
      img.src = this._hass.hassUrl ? this._hass.hassUrl(path) : path;
    } catch {
      gone();
    }
  }

  // --- forskel på point ---

  /** Det, opgaven giver den ene. */
  pointsOf(task, who) {
    return (task.own || {})[who] ?? task.stars;
  }

  ownPoints(own = {}) {
    const rows = this.players().map((id) => `<label>👤 ${esc(this.who(id) || id)}<input name="own-${esc(id)}" type="number" inputmode="numeric" min="0" max="1000" value="${own[id] ?? ""}" placeholder="${this.t("sameAll")}"></label>`);
    return rows.length > 1 ? `<details ${Object.keys(own).length ? "open" : ""}><summary>${this.t("ownPoints")}</summary><small>${this.t("ownPointsHint")}</small><div class="two">${rows.join("")}</div></details>` : "";
  }

  readOwn(data) {
    return Object.fromEntries(this.players().filter((id) => data.has(`own-${id}`)).map((id) => [id, data.get(`own-${id}`)]));
  }

  // --- maskiner ---

  async showMachines() {
    this.open(`${this.head(`🧺 ${this.t("machines")}`)}<p>${this.t("loading")}</p><p class="err"></p>`);
    const box = this.dialog.querySelector(".box");
    const answer = await this.do("machines");
    if (!answer || !box.isConnected || !this.dialog.open) return;
    const on = this.data.machines;
    this.machines = answer.found.map((x) => on.find((m) => m.id === x.id) ? { ...x, ...on.find((m) => m.id === x.id), name: x.name, on: true } : x);
    for (const m of on) if (!this.machines.some((x) => x.id === m.id)) this.machines.push({ ...m, on: true, lost: true });
    const next = (m) => (!m.who.length ? this.t("firstOne") : m.turn ? this.t("nextOne", { who: this.who(m.who[0]) || "?" }) : m.who.map((x) => esc(this.who(x) || x)).join(", "));
    this.open(`${this.head(`🧺 ${this.t("machines")}`)}<p class="sub">${this.t("machinesHint")}</p>${this.machines.map((m) => `<div class="post"><span>${MACHINES[m.kind] || "🔌"} <b>${esc(m.name)}</b><br><small>${m.on ? `✓ ${esc(m.text)} · ${next(m)}${m.lost ? ` · ⚠️ ${this.t("machineLost")}` : ""}` : this.t("machineOff")}</small></span><button class="btn ${m.on ? "" : "go"}" data-act="machine" data-id="${esc(m.id)}">${this.t(m.on ? "edit" : "choose")}</button></div>`).join("") || `<p>${this.t("noMachines")}</p>`}
      <div class="acts"><button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  machineForm(id) {
    const m = (this.machines || []).find((x) => x.id === id);
    if (!m) return;
    const { std_points: points, std_xp: xp } = this.data.settings;
    const who = m.who || this.players();
    const known = this.people();
    who.filter((x) => !known.some(([p]) => p === x)).forEach((x) => known.push([x, x]));
    this.open(`${this.head(`${MACHINES[m.kind] || "🔌"} ${esc(m.name)}`)}<form><label>${this.t("task")}<input name="text" maxlength="200" value="${esc(m.text)}" required></label>
      <h3>👤 ${this.t("whoDoes")}</h3><div class="pails">${known.map(([p, name]) => `<label><input type="checkbox" name="who" value="${esc(p)}" ${who.includes(p) ? "checked" : ""}>${esc(name)}</label>`).join("")}</div><small>${this.t("machineWho")}</small>
      <label class="check"><input type="checkbox" name="turn" ${m.turn === false ? "" : "checked"}>${this.t("takeTurns")}</label>
      ${this.players().length ? `<h3>⭐ ${this.t("pointsFor")}</h3><div class="two">${this.amount("stars", "points", m.stars ?? points, 1000)}${this.amount("xp", "xp", m.xp ?? xp, 500)}</div>${this.ownPoints(m.own)}` : `<input type="hidden" name="stars" value="${m.stars ?? points}"><input type="hidden" name="xp" value="${m.xp ?? xp}">`}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${m.on ? `<button class="btn bad" type="button" data-act="remove_machine" data-id="${esc(id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="machines">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const machine = { id, name: m.name, text: data.get("text"), who: data.getAll("who"), turn: data.has("turn"), stars: data.get("stars"), xp: data.get("xp"), own: this.readOwn(data) };
      if (await this.do("machine", { machine })) this.showMachines();
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "send-photo") this.sendPhoto();
    else if (act === "proof") this.showProof(id);
    else if (act === "add-photo") {
      const row = this.data.waiting.find((r) => r.id === id);
      if (row) this.photoForm(`📷 ${esc(row.text)}`, this.t("photoWhy", { who: this.who(row.owner) || this.t0("adult") }), (photo) => this.do("photo", { id, photo }));
    } else if (act === "machines") this.showMachines();
    else if (act === "machine") this.machineForm(id);
    else if (act === "remove_machine" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showMachines());
    else return false;
    return true;
  }
};
