/** Skoleskemaet: hvem der har hvad hvilke dage, og hvad der skal i tasken. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const withSchool = (Base) => class extends Base {
  /** "man." eller "mandag". 0 er mandag */
  weekday(n, how = "long") {
    return new Date(Date.UTC(2024, 0, 1 + n, 12)).toLocaleDateString(this._hass.language || "en", { weekday: how, timeZone: "UTC" });
  }

  /** De to næste skoledage. Uden et skema er der intet kort. */
  schoolCard() {
    const { lessons, school, today, settings } = this.data;
    if (!lessons.length) return "";
    const days = school.map(({ day, rows }) => {
      const people = [...new Set(rows.map((r) => r.who))];
      return `<h3>${esc(this.dayName(day))}</h3>${people.map((who) => {
        const mine = rows.filter((r) => r.who === who);
        const bags = [...new Set(mine.map((r) => r.bag).filter(Boolean))];
        const done = (this.data.packed[who] || "") >= day;
        const near = day === today || day === this.plus(today, 1);
        return `<div class="dare"><span aria-hidden="true">${bags.length ? "🎒" : "📘"}</span><span><b>${esc(this.who(who) || who)}</b><br><small>${esc(mine.map((r) => `${r.name}${r.at ? ` ${this.at(r.at)}` : ""}`).join(", "))}</small>${bags.length ? `<br>${esc(bags.join(", "))}` : ""}</span>${bags.length && near ? `<button class="btn ${done ? "" : "go"}" data-act="pack-bag" data-id="${esc(who)}" data-day="${esc(day)}" data-on="${done ? "" : 1}" aria-pressed="${done}">${done ? "✓ " : ""}${this.t("packed")}</button>` : ""}</div>`;
      }).join("")}`;
    }).join("");
    const off = settings.school_off >= today && this.t("offUntil", { day: this.date(settings.school_off) });
    return `<section class="card"><h2><span>🎒 ${this.t("school")}</span><button data-act="lessons" aria-label="${this.t("schoolEdit")}">✏️</button></h2>${off ? `<p class="sub">🏖️ ${off}</p>` : ""}${days || (off ? "" : `<p class="sub">${this.t("noSchool")}</p>`)}</section>`;
  }

  /** Hele skemaet, person for person og dag for dag. */
  showLessons() {
    const { lessons, settings } = this.data;
    const people = [...new Set(lessons.map((r) => r.who))].sort((a, b) => (this.who(a) || a).localeCompare(this.who(b) || b));
    const row = (r) => `<button class="parcel" data-act="lesson" data-id="${esc(r.id)}"><span class="t"><b>${r.at ? `${esc(this.at(r.at))} ` : ""}${esc(r.name)}</b>${r.bag || r.weeks ? `<small>${r.weeks ? `${this.t(r.weeks)}${r.bag ? " · " : ""}` : ""}${r.bag ? `🎒 ${esc(r.bag)}` : ""}</small>` : ""}</span></button>`;
    this.open(`${this.head(`🎒 ${this.t("school")}`)}${people.map((who) => `<h3>👤 ${esc(this.who(who) || who)}</h3>${[0, 1, 2, 3, 4, 5, 6].map((n) => {
      const rows = lessons.filter((r) => r.who === who && r.days.includes(n)).sort((a, b) => (a.at || "99").localeCompare(b.at || "99") || a.name.localeCompare(b.name));
      return rows.length ? `<p class="sub">${esc(this.weekday(n))}</p>${rows.map(row).join("")}` : "";
    }).join("")}`).join("") || `<p class="sub">${this.t("schoolWhat")}</p>`}
      <div class="acts"><button class="btn go" data-act="lesson">＋ ${this.t("addLesson")}</button></div>
      <form><label>🏖️ ${this.t("offLast")}<input type="date" name="last" value="${esc(settings.school_off)}"></label><small>${this.t("offHint")}</small><p class="err" role="alert"></p><div class="acts"><button class="btn">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("close")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("school_off", { last: data.get("last") })) this.dialog.close();
    };
  }

  lessonForm(id) {
    const { lessons, settings } = this.data;
    const last = this.pupil || settings.kids[0] || this.me();
    const r = lessons.find((x) => x.id === id) || { who: last, name: "", bag: "", days: [], weeks: "", at: "" };
    const names = [...new Set(lessons.map((x) => x.name))];
    this.open(`${this.head(`🎒 ${this.t(r.id ? "editLesson" : "addLesson")}`)}<form><label>👤 ${this.t("pupil")}<select name="who" required>${this.options([...this.people(), ...(r.who && !this.people().some(([x]) => x === r.who) ? [[r.who, r.who]] : [])], r.who)}</select></label>
      <div class="two"><label>${this.t("lesson")}<input name="name" maxlength="80" value="${esc(r.name)}" list="lessons" placeholder="${this.t("lessonEx")}" required></label><label>${this.t("lessonAt")}<input type="time" name="at" value="${esc(r.at)}"></label></div><datalist id="lessons">${names.map((n) => `<option value="${esc(n)}"></option>`).join("")}</datalist>
      <label>🎒 ${this.t("inBag")}<input name="bag" maxlength="200" value="${esc(r.bag)}" placeholder="${this.t("inBagEx")}"></label>
      <h3>${this.t("whichDays")}</h3><div class="pails">${[0, 1, 2, 3, 4, 5, 6].map((n) => `<label><input type="checkbox" name="days" value="${n}" ${r.days.includes(n) ? "checked" : ""}>${esc(this.weekday(n, "short"))}</label>`).join("")}</div>
      <label>${this.t("whichWeeks")}<select name="weeks">${this.options([["", this.t0("allWeeks")], ["even", this.t0("even")], ["odd", this.t0("odd")]], r.weeks)}</select></label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${r.id ? `<button class="btn bad" type="button" data-act="remove_lesson" data-id="${esc(r.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="lessons">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const lesson = { id: r.id || "", who: data.get("who"), name: data.get("name"), at: data.get("at"), bag: data.get("bag"), days: data.getAll("days").map(Number), weeks: data.get("weeks") };
      this.pupil = lesson.who; // det næste fag er tit til den samme
      if (await this.do("lesson", { lesson })) this.showLessons();
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "lessons") this.showLessons();
    else if (act === "lesson") this.lessonForm(id);
    else if (act === "pack-bag") this.do("pack_bag", { who: id, day: data.day, on: !!data.on });
    else if (act === "remove_lesson" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showLessons());
    else return false;
    return true;
  }
};
