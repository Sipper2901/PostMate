/** Hente og bringe: den faste plan, og hvem der tager turen i dag i stedet. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const withRides = (Base) => class extends Base {
  /** Én tur på én dag. Uden nogen til at køre den er den rød. */
  tripRow(r) {
    const me = this.me();
    const open = !r.who && !r.off;
    const who = r.off ? this.t("rideOff") : open ? this.t("rideOpen") : esc(this.who(r.who) || r.who);
    const take = open && me && this.grown;
    return `<div class="dare"><button class="parcel" style="flex:1;min-width:0;border:0" data-act="trip" data-id="${esc(r.id)}" data-day="${esc(r.day)}"><span class="ico" aria-hidden="true">${r.what === "bring" ? "🚗" : "🏠"}</span><span class="t"><b>${r.off ? "<s>" : ""}${esc(this.at(r.at))} ${this.t(r.what, { name: r.name })}${r.off ? "</s>" : ""}</b><small>${esc(r.place)}${r.place ? " · " : ""}${open ? `<b class="err" style="display:inline">${who}</b>` : who}</small></span></button>${take ? `<button class="btn go" data-act="ride-take" data-id="${esc(r.id)}" data-day="${esc(r.day)}">🙋 ${this.t("rideMine")}</button>` : ""}</div>`;
  }

  /** I dag og i morgen. Ture, der er kørt, er væk en time efter. */
  rideCard() {
    const { trips, today, away } = this.data;
    if (!this.data.rides.length || away) return "";
    const hour = new Date(Date.now() - 36e5).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", ...this.zone() });
    const late = this.hour() >= hour; // lige efter midnat er for en time siden i går
    const days = trips.filter((d) => d.day <= this.plus(today, 1)).map((d) => ({ day: d.day, rows: d.rows.filter((r) => d.day > today || !late || r.at >= hour) })).filter((d) => d.rows.length);
    return `<section class="card"><h2><span>🚗 ${this.t("rides")}</span><button data-act="rides" aria-label="${this.t("ridesEdit")}">✏️</button></h2>${days.map((d) => `<h3>${esc(this.dayName(d.day))}</h3>${d.rows.map((r) => this.tripRow(r)).join("")}`).join("") || `<p class="sub">${this.t("ridesNone")}</p>`}</section>`;
  }

  showRides() {
    const { rides, trips } = this.data;
    const days = (r) => r.days.map((n) => this.weekday(n, "short")).join(", ");
    const plan = [...rides].sort((a, b) => a.at.localeCompare(b.at) || a.name.localeCompare(b.name));
    this.open(`${this.head(`🚗 ${this.t("rides")}`)}${rides.length ? `<h3>${this.t("ridesNow")}</h3>${trips.map((d) => `<p class="sub">${esc(this.dayName(d.day))}</p>${d.rows.map((r) => this.tripRow(r)).join("")}`).join("") || `<p class="sub">${this.t("ridesNone")}</p>`}<h3>${this.t("ridesPlan")}</h3>${plan.map((r) => `<button class="parcel" data-act="ride" data-id="${esc(r.id)}"><span class="t"><b>${esc(this.at(r.at))} ${this.t(r.what, { name: r.name })}</b><small>${esc([r.place, days(r), r.weeks && this.t0(r.weeks), this.who(r.who) || this.t0("rideNobody")].filter(Boolean).join(" · "))}</small></span></button>`).join("")}` : `<p class="sub">${this.t("ridesWhat")}</p>`}
      <div class="acts"><button class="btn go" data-act="ride">＋ ${this.t("addRide")}</button><button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  rideForm(id) {
    const { rides } = this.data;
    const last = rides[rides.length - 1] || {};
    const r = rides.find((x) => x.id === id) || { what: "fetch", name: last.name || "", place: last.place || "", at: "", days: [0, 1, 2, 3, 4], weeks: "", who: this.me(), pause: true };
    const people = this.people();
    if (r.who && !people.some(([x]) => x === r.who)) people.push([r.who, r.who]);
    const names = (key) => [...new Set(rides.map((x) => x[key]).filter(Boolean))].map((n) => `<option value="${esc(n)}"></option>`).join("");
    this.open(`${this.head(`🚗 ${this.t(r.id ? "editRide" : "addRide")}`)}<form><h3>${this.t("rideWhat")}</h3><div class="pails">${[["bring", "rideBring"], ["fetch", "rideFetch"]].map(([v, key]) => `<label><input type="radio" name="what" value="${v}" ${v === r.what ? "checked" : ""}>${this.t(key)}</label>`).join("")}</div>
      <div class="two"><label>${this.t("rideName")}<input name="name" maxlength="80" value="${esc(r.name)}" list="ridenames" placeholder="${this.t("rideNameEx")}" required></label><label>🕐 ${this.t("rideAt")}<input type="time" name="at" value="${esc(r.at)}" required></label></div><datalist id="ridenames">${names("name")}</datalist>
      <label>📍 ${this.t("ridePlace")}<input name="place" maxlength="80" value="${esc(r.place)}" list="rideplaces" placeholder="${this.t("ridePlaceEx")}"></label><datalist id="rideplaces">${names("place")}</datalist>
      <h3>${this.t("whichDays")}</h3><div class="pails">${[0, 1, 2, 3, 4, 5, 6].map((n) => `<label><input type="checkbox" name="days" value="${n}" ${r.days.includes(n) ? "checked" : ""}>${esc(this.weekday(n, "short"))}</label>`).join("")}</div>
      <div class="two"><label>${this.t("whichWeeks")}<select name="weeks">${this.options([["", this.t0("allWeeks")], ["even", this.t0("even")], ["odd", this.t0("odd")]], r.weeks)}</select></label><label>👤 ${this.t("rideWho")}<select name="who">${this.options([["", this.t0("rideNobody")], ...people], r.who)}</select></label></div>
      <label class="check"><input type="checkbox" name="pause" ${r.pause ? "checked" : ""}>${this.t("ridePause")}</label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${r.id ? `<button class="btn bad" type="button" data-act="remove_ride" data-id="${esc(r.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="rides">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const ride = { id: r.id || "", what: data.get("what"), name: data.get("name"), place: data.get("place"), at: data.get("at"), days: data.getAll("days").map(Number), weeks: data.get("weeks"), who: data.get("who"), pause: data.has("pause") };
      if (await this.do("ride", { ride })) this.showRides();
    };
  }

  /** Kun den ene dag: en anden kører, ingen kan, eller turen er aflyst. */
  tripForm(id, day) {
    const r = ((this.data.trips.find((d) => d.day === day) || {}).rows || []).find((x) => x.id === id);
    if (!r) return;
    const people = this.people();
    if (r.who && !people.some(([x]) => x === r.who)) people.push([r.who, r.who]);
    this.open(`${this.head(`🚗 ${this.t(r.what, { name: r.name })}`)}<div class="facts">📅 ${esc(this.when(day, r.at))}${r.place ? `<br>📍 ${esc(r.place)}` : ""}</div><form><label>👤 ${this.t("rideDay")}<select name="who">${this.options([...people, ["", this.t0("rideAsk")], ["off", this.t0("rideSkip")]], r.off ? "off" : r.who)}</select></label><small>${this.t("rideDayHint")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="ride" data-id="${esc(id)}">${this.t("editRide")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("swap_ride", { id, day, who: data.get("who") })) this.dialog.close();
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "rides") this.showRides();
    else if (act === "ride") this.rideForm(id);
    else if (act === "trip") this.tripForm(id, data.day);
    else if (act === "ride-take") this.do("swap_ride", { id, day: data.day, who: this.me() }).then((ok) => ok && this.dialog.open && this.showRides());
    else if (act === "remove_ride" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showRides());
    else return false;
    return true;
  }
};
