/** Sygedage: temperatur, medicin og bemærkninger time for time. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const W = 320;
const H = 130;

/** Punkterne på kurven: {x, y, heat, at}. Tiden er vandret, og der er luft over og under. */
export function curve(rows) {
  const seen = rows.filter((r) => r.heat !== null);
  if (seen.length < 2) return [];
  const [from, to] = [seen[0], seen[seen.length - 1]].map((r) => Date.parse(`${r.at}:00Z`));
  const heats = seen.map((r) => r.heat);
  const [low, top] = [Math.min(...heats) - 0.3, Math.max(...heats) + 0.3];
  return seen.map((r) => ({
    x: to === from ? W / 2 : 14 + ((Date.parse(`${r.at}:00Z`) - from) / (to - from)) * (W - 28),
    y: 24 + (1 - (r.heat - low) / (top - low)) * (H - 40),
    heat: r.heat, at: r.at,
  }));
}

export const withSick = (Base) => class extends Base {
  heat(n) {
    return `${n.toLocaleString(this.lang ? "en-GB" : "da-DK", { minimumFractionDigits: 1 })} ${n > 60 ? "°F" : "°C"}`;
  }

  sickAt(at) {
    return `${this.dayName(at.slice(0, 10))} ${this.at(at.slice(11))}`;
  }

  /** Den sidste temperatur og den sidste medicin. */
  sickNow(s) {
    const last = [...s.rows].reverse();
    const [heat, med] = [last.find((r) => r.heat !== null), last.find((r) => r.med)];
    return [heat && `🌡️ ${this.heat(heat.heat)} (${this.sickAt(heat.at)})`, med && `💊 ${med.med} (${this.sickAt(med.at)})`].filter(Boolean).join(" · ");
  }

  sickCard() {
    const ill = this.data.sick.filter((s) => !s.until);
    if (!ill.length) return "";
    return `<section class="card"><h2><span>🤒 ${this.t("sick")}</span><button data-act="sick" aria-label="${this.t("sickAll")}">✏️</button></h2>${ill.map((s) => `<div class="dare"><button class="parcel" style="flex:1;min-width:0" data-act="sick-one" data-id="${esc(s.id)}"><span class="t"><b>${esc(this.who(s.who) || s.who)}</b><small>${esc(this.sickNow(s) || this.t("sickSince", { day: this.dayName(s.since) }))}</small></span></button><button class="btn go" data-act="sick-note" data-id="${esc(s.id)}">＋ ${this.t("sickWrite")}</button></div>`).join("")}</section>`;
  }

  showSick() {
    const rows = this.data.sick;
    const ill = new Set(rows.filter((s) => !s.until).map((s) => s.who));
    const well = this.people().filter(([x]) => !ill.has(x) && (this.grown || x === this.me()));
    this.open(`${this.head(`🤒 ${this.t("sick")}`)}${rows.map((s) => `<button class="parcel" data-act="sick-one" data-id="${esc(s.id)}"><span class="ico" aria-hidden="true">${s.until ? "📋" : "🤒"}</span><span class="t"><b>${esc(this.who(s.who) || s.who)}</b><small>${esc(s.until ? `${this.dayName(s.since)} – ${this.dayName(s.until)}` : this.t("sickSince", { day: this.dayName(s.since) }))}</small></span></button>`).join("")}<p class="sub">${this.t("sickHint")}</p>
      ${well.length ? `<h3>${this.t("sickNew")}</h3><div class="acts">${well.map(([x, name]) => `<button class="btn" data-act="sick-new" data-id="${esc(x)}">${esc(name)}</button>`).join("")}</div>` : ""}<div class="acts"><button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  sickChart(s) {
    const points = curve(s.rows);
    if (!points.length) return "";
    const top = points.reduce((a, b) => (b.heat > a.heat ? b : a));
    const last = points[points.length - 1];
    const mark = (p) => `<text x="${Math.min(W - 30, Math.max(30, p.x)).toFixed(1)}" y="${(p.y - 10).toFixed(1)}" text-anchor="middle" font-size="12" font-weight="650" fill="currentColor">${esc(this.heat(p.heat))}</text>`;
    const apart = top !== last && Math.abs(top.x - last.x) > 70;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${this.t("sickCurve")}: ${esc(this.heat(top.heat))}" style="width:100%;height:auto;display:block"><line x1="8" x2="${W - 8}" y1="${H - 8}" y2="${H - 8}" stroke="var(--line)"></line><polyline points="${points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ")}" fill="none" stroke="var(--po)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></polyline>${points.map((p) => `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4" fill="var(--po)" stroke="var(--card-background-color, #fff)" stroke-width="2"><title>${esc(`${this.sickAt(p.at)}: ${this.heat(p.heat)}`)}</title></circle>`).join("")}${mark(top)}${apart ? mark(last) : ""}</svg>`;
  }

  sickLine(r) {
    return [r.heat === null ? "" : `🌡️ ${this.heat(r.heat)}`, r.med && `💊 ${r.med}`, r.note].filter(Boolean).join(" · ");
  }

  sickOne(id) {
    const s = this.data.sick.find((x) => x.id === id);
    if (!s) {
      this.showSick();
      return;
    }
    const days = [...new Set(s.rows.map((r) => r.at.slice(0, 10)))].reverse();
    const row = (r) => `<div class="dare"><b style="flex:none;min-width:48px">${esc(this.at(r.at.slice(11)))}</b><span>${esc(this.sickLine(r))}${r.by && this.who(r.by) ? `<br><small>${esc(this.who(r.by))}</small>` : ""}</span><button class="btn bad" data-act="remove_sick_note" data-id="${esc(id)}" data-note="${esc(r.id)}">${this.t("remove")}</button></div>`;
    this.open(`${this.head(`🤒 ${esc(this.who(s.who) || s.who)}`)}<p class="sub">${esc(s.until ? `${this.dayName(s.since)} – ${this.dayName(s.until)}` : this.t("sickSince", { day: this.dayName(s.since) }))}</p>${this.sickChart(s)}
      <div class="acts">${s.until ? "" : `<button class="btn go" data-act="sick-note" data-id="${esc(id)}">＋ ${this.t("sickWrite")}</button>`}<button class="btn" data-act="well" data-id="${esc(id)}" data-on="${s.until ? "" : 1}">${s.until ? `🤒 ${this.t("sickAgain")}` : `💪 ${this.t("sickWell")}`}</button>${s.rows.length ? `<button class="btn" data-act="sick-copy" data-id="${esc(id)}">📋 ${this.t("sickCopy")}</button>` : ""}${this.grown ? `<button class="btn bad" data-act="remove_sick" data-id="${esc(id)}">${this.t("remove")}</button>` : ""}</div>
      ${days.map((day) => `<h3>${esc(this.dayName(day))}</h3>${s.rows.filter((r) => r.at.startsWith(day)).reverse().map(row).join("")}`).join("") || `<p class="sub">${this.t("noSick")}</p>`}<div class="acts"><button class="btn" data-act="sick">${this.t("back")}</button></div>`);
  }

  sickForm(id) {
    const s = this.data.sick.find((x) => x.id === id);
    if (!s) return;
    const now = `${this.data.today}T${this.hour()}`;
    const meds = [...new Set([...s.rows.map((r) => r.med), ...this.data.pills.filter((p) => p.who === s.who).map((p) => p.name)].filter(Boolean))];
    this.open(`${this.head(`🤒 ${esc(this.who(s.who) || s.who)}`)}<form>
      <label>🌡️ ${this.t("sickHeat")}<input name="heat" inputmode="decimal" maxlength="6" placeholder="${this.lang ? "38.2" : "38,2"}"></label>
      <label>💊 ${this.t("sickMed")}<input name="med" maxlength="120" list="sick-meds" autocomplete="off" placeholder="${this.t("sickMedEx")}"></label><datalist id="sick-meds">${meds.map((x) => `<option value="${esc(x)}"></option>`).join("")}</datalist>
      <label>${this.t("sickNote")}<input name="note" maxlength="300" placeholder="${this.t("sickNoteEx")}"></label>
      <label>⏰ ${this.t("sickWhen")}<input type="datetime-local" name="at" required value="${esc(now)}"></label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="sick-one" data-id="${esc(id)}">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("sick_note", { id, note: Object.fromEntries(data) })) this.sickOne(id);
    };
  }

  /** Som ren tekst, man kan sende til lægen eller læse op. */
  async copySick(id) {
    const s = this.data.sick.find((x) => x.id === id);
    if (!s) return;
    const text = [`${this.who(s.who) || s.who}, ${this.t0("sickSince", { day: this.dayName(s.since) })}`, ...s.rows.map((r) => `${this.sickAt(r.at)}: ${this.sickLine(r)}`)].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      this.toast(this.t0("sickCopied"));
    } catch {
      this.toast(this.t0("sickNoCopy"));
    }
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "sick") this.showSick();
    else if (act === "sick-new") this.do("sick", { who: id }).then((ok) => ok && this.sickForm(ok.id));
    else if (act === "sick-one") this.sickOne(id);
    else if (act === "sick-note") this.sickForm(id);
    else if (act === "sick-copy") this.copySick(id);
    else if (act === "well") this.do(act, { id, on: !!data.on }).then((ok) => ok && this.sickOne(id));
    else if (act === "remove_sick_note" && this.armed(el)) this.do(act, { id, note: data.note }).then((ok) => ok && this.sickOne(id));
    else if (act === "remove_sick" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showSick());
    else return false;
    return true;
  }
};
