/** Huskelister med punkter. En løst liste ryger ned under Løst og bliver der, til man sletter den. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const EARLY = [[0, "early0"], [1, "early1"], [2, "early2"], [3, "early3"], [7, "early7"]];

export const withLists = (Base) => class extends Base {
  /** De åbne med den, der haster mest, først. De løste med den nyeste først. */
  sortedLists(solved) {
    const rows = this.data.lists.filter((x) => !!x.done === solved);
    const when = (x) => (solved ? x.done : x.day ? `${x.day}T${x.time || "99"}` : "9999");
    return rows.sort((a, b) => (solved ? when(b).localeCompare(when(a)) : when(a).localeCompare(when(b))));
  }

  listFacts(x) {
    const names = x.who.map((id) => this.who(id)).filter(Boolean);
    const due = this.dueText(x);
    return `${due ? `<small class="${this.isLate(x) ? "late" : ""}">📅 ${esc(due)}</small>` : ""}${x.done ? `<small>✓ ${this.t("solvedOn", { day: this.low(x.done) })}</small>` : ""}${x.every ? `<small>🔁 ${this.t(`r_${x.every}`)}</small>` : ""}${names.length ? `<small>👤 ${esc(names.join(", "))}</small>` : ""}`;
  }

  listPoint(x, p, cross = "") {
    return `<div class="point"><label class="check"><input type="checkbox" data-act="tick-point" data-id="${esc(x.id)}" data-thing="${esc(p.id)}" ${p.done ? "checked" : ""} ${x.done ? "disabled" : ""}><span>${p.done ? `<s>${esc(p.text)}</s>` : esc(p.text)}</span></label>${cross}</div>`;
  }

  /** En seddel på tavlen. Man kan krydse af uden at åbne den. */
  listSlip(x, max = 100) {
    const rest = x.things.length - max;
    const ready = x.things.length && x.things.every((p) => p.done);
    return `<div class="memo slip ${x.done ? "done" : ""}" ${this.slip(x.id, x.who[0])}><button class="open" data-act="list" data-id="${esc(x.id)}"><b>${esc(x.name)}</b>${this.listFacts(x)}</button>${x.things.slice(0, max).map((p) => this.listPoint(x, p)).join("")}${rest > 0 ? `<button class="btn" data-act="list" data-id="${esc(x.id)}">${this.t(rest === 1 ? "pointMore" : "pointsMore", { n: rest })}</button>` : ""}
      <div class="acts">${x.done ? `<button class="btn" data-act="solve-list" data-id="${esc(x.id)}">↺ ${this.t("openList")}</button><button class="btn" data-act="remove_list" data-id="${esc(x.id)}">${this.t("remove")}</button>` : `<button class="btn ${ready ? "go" : ""}" data-act="solve-list" data-on="1" data-id="${esc(x.id)}">✓ ${this.t("solveList")}</button>`}</div></div>`;
  }

  listCard(max = 6) {
    const rows = this.sortedLists(false);
    if (!this.data.lists.length) return "";
    return `<section class="card wall"><h2><span>🗒️ ${this.t("lists")}${rows.length ? ` <small>${rows.length}</small>` : ""}</span><button data-act="new-list" aria-label="${this.t("addList")}">＋</button></h2>${rows.length ? `<div class="slips">${rows.slice(0, max).map((x) => this.listSlip(x, 8)).join("")}</div>` : `<p class="sub">${this.t("listsDone")}</p>`}<div class="acts"><button class="btn" data-act="lists">${this.t("allLists")}</button></div></section>`;
  }

  /** Mangler og Løst ved siden af hinanden, eller under hinanden på en telefon. */
  listLanes() {
    const lane = (title, rows, empty) => `<section class="card wall"><h2><span>${title} <small>${rows.length || ""}</small></span></h2>${rows.length ? `<div class="slips">${rows.map((x) => this.listSlip(x)).join("")}</div>` : `<p class="sub">${empty}</p>`}</section>`;
    return `<div class="acts" style="margin-bottom:12px"><button class="btn go" data-act="new-list">＋ ${this.t("addList")}</button></div><div class="lanes">${lane(this.t("listsOpen"), this.sortedLists(false), this.t("listsWhat"))}${lane(this.t("solved"), this.sortedLists(true), this.t("solvedWhat"))}</div>`;
  }

  showList(id) {
    const x = this.data.lists.find((r) => r.id === id);
    if (!x) return;
    // Er man ved at skrive, når en anden sætter et kryds, bliver det stående
    const old = this.dialog.open && this.dialog.querySelector(`[data-list="${id}"] [name=text]`);
    const typed = old ? old.value : "";
    const top = old ? this.dialog.scrollTop : 0;
    const cross = (p) => (x.done ? "" : `<button class="x" type="button" data-act="remove_point" data-id="${esc(id)}" data-thing="${esc(p.id)}" aria-label="${this.t("removeThing", { what: p.text })}">✕</button>`);
    const count = this.t("solvedOf", { n: x.things.filter((p) => p.done).length, all: x.things.length });
    this.open(`${this.head(`🗒️ ${esc(x.name)}`)}<div class="facts memo">${this.listFacts(x)}${x.things.length ? `<small>${count}</small>` : ""}</div>${x.things.map((p) => this.listPoint(x, p, cross(p))).join("")}
      <form data-list="${esc(id)}">${x.done ? "" : `<label>＋ ${this.t("addPoints")}<textarea name="text" rows="2" maxlength="8000" placeholder="${this.t("pointsEx")}" required></textarea></label>`}
      <p class="err" role="alert"></p><div class="acts">${x.done ? "" : `<button class="btn">${this.t("add")}</button>`}<button class="btn ${x.done ? "" : "go"}" type="button" data-act="solve-list" data-on="${x.done ? "" : "1"}" data-id="${esc(id)}">${x.done ? `↺ ${this.t("openList")}` : `✓ ${this.t("solveList")}`}</button><button class="btn" type="button" data-act="edit-list" data-id="${esc(id)}">${this.t("edit")}</button><button class="btn" type="button" data-act="close">${this.t("close")}</button></div></form>`);
    const box = this.dialog.querySelector("[name=text]");
    if (box) box.value = typed;
    this.dialog.scrollTop = top;
    this.onSave = async (data) => {
      if (await this.do("add_points", { id, text: data.get("text") })) {
        this.dialog.querySelector("[name=text]").value = "";
        this.showList(id);
      }
    };
  }

  followList() {
    const open = this.dialog.open && this.dialog.querySelector("[data-list]");
    if (open && !open.contains(this.shadowRoot.activeElement)) this.showList(open.dataset.list);
  }

  listForm(id) {
    const x = this.data.lists.find((r) => r.id === id) || { name: "", who: [], day: "", time: "", early: 1 };
    const known = this.people();
    x.who.filter((w) => !known.some(([k]) => k === w)).forEach((w) => known.push([w, w]));
    const early = EARLY.map(([n, key]) => [String(n), this.t0(key)]);
    if (!early.some(([n]) => n === String(x.early))) early.push([String(x.early), this.t0("earlyN", { n: x.early })]);
    this.open(`${this.head(`🗒️ ${this.t(x.id ? "editList" : "addList")}`)}<form><label>${this.t("listName")}<input name="name" maxlength="80" value="${esc(x.name)}" placeholder="${this.t("listNameEx")}" required></label>
      ${x.id ? "" : `<label>${this.t("listPoints")}<textarea name="text" rows="5" maxlength="8000" placeholder="${this.t("pointsEx")}"></textarea></label><small>${this.t("listPointsHint")}</small>`}
      <label>📅 ${this.t("listDay")}<input type="date" name="day" value="${esc(x.day)}"></label>
      <div id="when" hidden><label>🕐 ${this.t("clock")}<input type="time" name="time" value="${esc(x.time)}"></label>
      <label>🔔 ${this.t("early")}<select name="early">${this.options(early, String(x.early))}</select></label><small>${this.t("earlyHint")}</small>
      <label>🔁 ${this.t("repeat")}<select name="every">${this.options([["", this.t0("never")], ...["day", "week", "weeks", "month"].map((k) => [k, this.t0(`r_${k}`)])], x.every || "")}</select></label><small>${this.t("againHint")}</small></div>
      ${known.length ? `<h3>👤 ${this.t("whoList")}</h3><div class="pails">${known.map(([k, name]) => `<label><input type="checkbox" name="who" value="${esc(k)}" ${x.who.includes(k) ? "checked" : ""}>${esc(name)}</label>`).join("")}</div><small>${this.t("whoListHint")}</small>` : ""}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${x.id ? `<button class="btn bad" type="button" data-act="remove_list" data-id="${esc(x.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="${x.id ? "list" : "close"}" data-id="${esc(x.id)}">${this.t(x.id ? "back" : "cancel")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    const fit = () => (form.querySelector("#when").hidden = !form.elements.day.value);
    form.addEventListener("input", fit);
    fit();
    this.onSave = async (data) => {
      const day = data.get("day");
      const saved = { id: x.id || "", name: data.get("name"), text: data.get("text") || "", day, time: day ? data.get("time") : "", early: data.get("early"), every: day ? data.get("every") : "", who: data.getAll("who") };
      const answer = await this.do("list", { list: saved });
      if (answer) this.showList(answer.id);
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id, thing } = data;
    const again = (ok) => ok && this.dialog.open && this.showList(id);
    if (act === "lists") this.go("/postmate?lists");
    else if (act === "list") this.showList(id);
    else if (act === "new-list" || act === "edit-list") this.listForm(id);
    else if (act === "tick-point") {
      // Gik det galt, passer krydset ikke, så tegn det, som det er
      this.do("tick_point", { id, thing, on: el.checked }).then((ok) => (this.dialog.open ? this.showList(id) : ok || this.draw()));
    } else if (act === "remove_point") this.do(act, { id, thing }).then(again);
    else if (act === "solve-list") {
      el.disabled = true; // to hurtige tryk er ét
      this.do("solve_list", { id, on: !!data.on }).then((ok) => {
        if (!ok) el.disabled = false;
        else if (!data.on) again(ok);
        else {
          if (this.dialog.open) this.dialog.close();
          this.toast(ok.day ? this.t0("solvedAgain", { day: this.low(ok.day) }) : this.t0("nowSolved"), ok.undo);
        }
      });
    } else if (act === "remove_list" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.dialog.open && this.dialog.close());
    else return false;
    return true;
  }
};
