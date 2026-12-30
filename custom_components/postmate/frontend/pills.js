/** Medicin: dagens doser og hele listen. Serveren sender kun det, den, der ser på, må se. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const ALL = [0, 1, 2, 3, 4, 5, 6];

export const withPills = (Base) => class extends Base {
  /** Er der snart ikke mere? */
  pillLow(p) {
    if (p.lasts === null || p.lasts > 7) return "";
    return p.lasts === 0 ? this.t("pillOut") : p.lasts === 1 ? this.t("pillLast") : this.t("pillLasts", { n: p.lasts });
  }

  pillCard() {
    const rows = this.data.pills.flatMap((p) => p.today.map((d) => ({ ...d, p }))).sort((a, b) => a.dose.localeCompare(b.dose) || a.p.name.localeCompare(b.p.name));
    if (!this.data.pills.length) return "";
    const now = `${this.data.today}T${this.hour()}`;
    return `<section class="card"><h2><span>💊 ${this.t("pills")}</span><button data-act="pills" aria-label="${this.t("pillsAll")}">✏️</button></h2>${rows.map(({ dose, taken, p }) => `<div class="dare"><span aria-hidden="true">${taken ? "✅" : dose < now ? "⏰" : "💊"}</span><span><b>${esc(this.at(dose.slice(11)))} ${esc(p.name)}</b><br><small>${esc([this.who(p.who) || p.who, p.dose, taken && this.t("pillAt", { time: this.at(taken) })].filter(Boolean).join(" · "))}</small>${this.pillLow(p) ? `<br><small>⚠️ ${this.pillLow(p)}</small>` : ""}</span><button class="btn ${taken ? "" : "go"}" data-act="take-pill" data-id="${esc(p.id)}" data-dose="${esc(dose)}" data-on="${taken ? "" : 1}" aria-pressed="${!!taken}">${taken ? "✓ " : ""}${this.t("pillTaken")}</button></div>`).join("") || `<p class="sub">${this.t("noPillsToday")}</p>`}</section>`;
  }

  showPills() {
    const row = (p) => `<button class="parcel" data-act="pill" data-id="${esc(p.id)}"><span class="ico" aria-hidden="true">${p.private ? "🔒" : "💊"}</span><span class="t"><b>${esc(p.name)}</b><small>${esc([this.who(p.who) || p.who, p.dose, p.times.map((x) => this.at(x)).join(", ")].filter(Boolean).join(" · "))}</small>${p.week[1] ? `<small>${this.t("pillWeek", { n: p.week[0], all: p.week[1] })}</small>` : ""}${this.pillLow(p) ? `<small class="now">${this.pillLow(p)}</small>` : ""}</span></button>`;
    this.open(`${this.head(`💊 ${this.t("pills")}`)}${this.data.pills.map(row).join("")}<p class="sub">${this.t("pillsHint")}</p>
      <div class="acts">${!this.grown ? "" : `<button class="btn go" data-act="pill">＋ ${this.t("addPill")}</button>`}<button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  pillForm(id) {
    if (!this.grown) return;
    const me = this.me();
    const p = this.data.pills.find((x) => x.id === id) || { who: me, name: "", dose: "", times: ["08:00"], days: ALL, until: "", left: null, per: 1, private: !!me };
    const people = this.people();
    if (p.who && !people.some(([x]) => x === p.who)) people.push([p.who, p.who]);
    const times = [...p.times, "", "", "", "", "", ""].slice(0, 6);
    const number = (n) => (n === null ? "" : String(n).replace(".", this.lang ? "." : ","));
    this.open(`${this.head(`💊 ${this.t(p.id ? "editPill" : "addPill")}`)}<form><label>👤 ${this.t("pupil")}<select name="who" required>${this.options(people, p.who)}</select></label>
      <label>${this.t("pillName")}<input name="name" maxlength="80" value="${esc(p.name)}" required></label>
      <label>${this.t("pillDose")}<input name="dose" maxlength="120" value="${esc(p.dose)}" placeholder="${this.t("pillDoseEx")}"></label>
      <h3>⏰ ${this.t("pillTimes")}</h3><div class="two">${times.map((x, i) => `<label><input type="time" name="times" value="${esc(x)}" aria-label="${this.t("pillTimes")} ${i + 1}"></label>`).join("")}</div>
      <h3>${this.t("whichDays")}</h3><div class="pails">${ALL.map((n) => `<label><input type="checkbox" name="days" value="${n}" ${p.days.includes(n) ? "checked" : ""}>${esc(this.weekday(n, "short"))}</label>`).join("")}</div>
      <label>${this.t("pillUntil")}<input type="date" name="until" value="${esc(p.until)}"></label>
      <div class="two"><label>${this.t("pillLeft")}<input name="left" inputmode="decimal" value="${esc(number(p.left))}"></label><label>${this.t("pillPer")}<input name="per" inputmode="decimal" value="${esc(number(p.per))}"></label></div><small>${this.t("pillLeftHint")}</small>
      ${me || p.private ? `<label class="check"><input type="checkbox" name="private" ${p.private ? "checked" : ""}>🔒 ${this.t("pillPrivate")}</label><small>${this.t("pillPrivateHint")}</small>` : `<p class="sub">${this.t("pillShared")}</p>`}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${p.id ? `<button class="btn bad" type="button" data-act="remove_pill" data-id="${esc(p.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="pills">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const pill = { id: p.id || "", ...Object.fromEntries(["who", "name", "dose", "until", "left", "per"].map((k) => [k, data.get(k)])), times: data.getAll("times").filter(Boolean), days: data.getAll("days").map(Number), private: data.has("private") };
      if (await this.do("pill", { pill })) this.showPills();
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "pills") this.showPills();
    else if (act === "pill") this.pillForm(id);
    else if (act === "take-pill") {
      el.disabled = true; // to hurtige tryk er ét
      this.do("take_pill", { id, dose: data.dose, on: !!data.on }).then((ok) => ok || (el.disabled = false));
    } else if (act === "remove_pill" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showPills());
    else return false;
    return true;
  }
};
