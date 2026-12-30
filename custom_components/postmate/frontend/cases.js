/** Pakkelister til ferie og weekend, som alle hjemme kan krydse af på. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const withCases = (Base) => class extends Base {
  caseRow(c) {
    const done = c.things.filter((x) => x.done).length;
    const all = c.things.length;
    return `<button class="parcel" data-act="case" data-id="${esc(c.id)}"><span class="ico" aria-hidden="true">${all && done === all ? "✅" : "🧳"}</span><span class="t"><b>${esc(c.name)}</b><small>${c.day ? `${esc(this.dayName(c.day))} · ` : ""}${this.t("packedOf", { n: done, all })}</small></span></button>`;
  }

  /** De lister, der er en dag på, eller som er i gang. */
  caseCard() {
    const { cases, today } = this.data;
    if (!cases.length) return "";
    const rows = cases.filter((c) => c.day >= today || (!c.day && c.things.some((x) => x.done) && c.things.some((x) => !x.done))).sort((a, b) => (a.day || "9999").localeCompare(b.day || "9999"));
    return `<section class="card"><h2><span>🧳 ${this.t("cases")}</span><button data-act="cases" aria-label="${this.t("casesAll")}">✏️</button></h2>${rows.map((c) => this.caseRow(c)).join("") || `<p class="sub">${this.t("noTrip")}</p>`}</section>`;
  }

  showCases() {
    this.open(`${this.head(`🧳 ${this.t("cases")}`)}${this.data.cases.map((c) => this.caseRow(c)).join("") || `<p class="sub">${this.t("casesWhat")}</p>`}
      <div class="acts"><button class="btn go" data-act="new-case">＋ ${this.t("addCase")}</button><button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  showCase(id) {
    const c = this.data.cases.find((x) => x.id === id);
    if (!c) return;
    const owners = [...new Set(c.things.map((x) => x.who))].sort((a, b) => (a ? 1 : 0) - (b ? 1 : 0) || (this.who(a) || a).localeCompare(this.who(b) || b));
    const row = (x) => `<div class="post"><label class="check" style="flex:1;margin:0"><input type="checkbox" data-act="tick-thing" data-id="${esc(id)}" data-thing="${esc(x.id)}" ${x.done ? "checked" : ""}>${x.done ? `<s>${esc(x.text)}</s>` : esc(x.text)}</label><button class="x" type="button" data-act="remove_thing" data-id="${esc(id)}" data-thing="${esc(x.id)}" aria-label="${this.t("removeThing", { what: x.text })}">✕</button></div>`;
    const done = c.things.filter((x) => x.done).length;
    // Er man ved at skrive, når nogen sætter et kryds, bliver det stående
    const old = this.dialog.open && this.dialog.querySelector(`[data-case="${id}"] [name=text]`);
    const typed = old ? old.value : "";
    const top = old ? this.dialog.scrollTop : 0;
    this.open(`${this.head(`🧳 ${esc(c.name)}`)}<p class="sub">${c.day ? `${esc(this.dayName(c.day))} · ` : ""}${this.t("packedOf", { n: done, all: c.things.length })}</p>
      ${owners.map((who) => `<h3>${who ? `👤 ${esc(this.who(who) || who)}` : `🏠 ${this.t("caseShared")}`}</h3>${c.things.filter((x) => x.who === who).map(row).join("")}`).join("")}
      <form data-case="${esc(id)}"><label>＋ ${this.t("addThings")}<input name="text" maxlength="2000" placeholder="${this.t("addThingsEx")}" autocomplete="off" required></label>${this.personSelect("who", this.packer || "")}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("add")}</button><button class="btn" type="button" data-act="edit-case" data-id="${esc(id)}">${this.t("edit")}</button>${done ? `<button class="btn" type="button" data-act="reset_case" data-id="${esc(id)}">↺ ${this.t("packAgain")}</button>` : ""}<button class="btn" type="button" data-act="close">${this.t("close")}</button></div></form>`);
    this.dialog.querySelector("[name=text]").value = typed;
    this.dialog.scrollTop = top;
    this.onSave = async (data) => {
      this.packer = data.get("who") || "";
      if (await this.do("add_things", { id, text: data.get("text"), who: this.packer })) {
        this.dialog.querySelector("[name=text]").value = "";
        this.showCase(id);
      }
    };
  }

  /** Flere kan pakke samtidig, så en åben liste følger med. */
  followCase() {
    const open = this.dialog.open && this.dialog.querySelector("[data-case]");
    if (open && !open.contains(this.shadowRoot.activeElement)) this.showCase(open.dataset.case);
  }

  caseForm(id) {
    const c = this.data.cases.find((x) => x.id === id) || { name: "", day: "" };
    const kinds = [["weekend", "caseWeekend"], ["sun", "caseSun"], ["snow", "caseSnow"], ["camping", "caseCamping"], ["", "caseEmpty"]].map(([k, name]) => [k, this.t0(name)]);
    this.open(`${this.head(`🧳 ${this.t(c.id ? "editCase" : "addCase")}`)}<form><label>${this.t("caseName")}<input name="name" maxlength="80" value="${esc(c.name)}" placeholder="${this.t("caseNameEx")}" required></label>
      <label>${this.t("caseDay")}<input type="date" name="day" value="${esc(c.day)}"></label><small>${this.t("caseDayHint")}</small>
      ${c.id ? "" : `<label>${this.t("caseKind")}<select name="kind">${this.options(kinds, "weekend")}</select></label>${this.people().length ? `<h3>👤 ${this.t("casePeople")}</h3><div class="pails">${this.people().map(([x, name]) => `<label><input type="checkbox" name="people" value="${esc(x)}" checked>${esc(name)}</label>`).join("")}</div>` : ""}<label class="check"><input type="checkbox" name="baby">🍼 ${this.t("caseBaby")}</label>`}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${c.id ? `<button class="btn bad" type="button" data-act="remove_case" data-id="${esc(c.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="${c.id ? "case" : "cases"}" data-id="${esc(c.id)}">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const answer = await this.do("case", { case: { id: c.id || "", name: data.get("name"), day: data.get("day"), kind: data.get("kind") || "", people: data.getAll("people"), baby: data.has("baby") } });
      if (answer) this.showCase(answer.id);
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id, thing } = data;
    if (act === "cases") this.showCases();
    else if (act === "case") this.showCase(id);
    else if (act === "new-case" || act === "edit-case") this.caseForm(id);
    else if (act === "tick-thing") this.do("tick_thing", { id, thing, on: el.checked }).then(() => this.dialog.open && this.showCase(id));
    else if (act === "remove_thing") this.do(act, { id, thing }).then((ok) => ok && this.showCase(id));
    else if (act === "reset_case" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showCase(id));
    else if (act === "remove_case" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showCases());
    else return false;
    return true;
  }
};
