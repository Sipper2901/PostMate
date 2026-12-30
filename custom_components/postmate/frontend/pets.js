/** Kæledyrene: mad, vaccine, ormekur og dyrlæge. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const KINDS = { dog: "🐶", cat: "🐱", rabbit: "🐰", bird: "🐦", fish: "🐠", horse: "🐴", other: "🐾" };
const CARES = { vaccine: "💉", worm: "💊", flea: "🐜", vet: "🩺", claws: "✂️", other: "🐾" };

export const withPets = (Base) => class extends Base {
  careName(c) {
    return c.name || this.t0(`care_${c.kind}`);
  }

  /** Næste gang, eller hvornår det blev gjort. */
  careWhen(c) {
    if (!c.day) return this.t0("careDone", { day: this.dayName(c.last) });
    return c.day < this.data.today ? this.t0("careLate", { day: this.dayName(c.day) }) : this.dayName(c.day);
  }

  mealRow(p, m) {
    const late = !m.at && m.meal < `${this.data.today}T${this.hour()}`;
    const who = m.at ? [this.t0("petAt", { time: this.at(m.at) }), this.who(m.by)].filter(Boolean).join(" · ") : p.food;
    return `<div class="dare"><span aria-hidden="true">${m.at ? "✅" : late ? "⏰" : "🥣"}</span><span><b>${esc(this.at(m.meal.slice(11)))} ${esc(p.name)}</b>${who ? `<br><small>${esc(who)}</small>` : ""}</span><button class="btn ${m.at ? "" : "go"}" data-act="feed" data-id="${esc(p.id)}" data-meal="${esc(m.meal)}" data-on="${m.at ? "" : 1}" aria-pressed="${!!m.at}">${m.at ? "✓ " : ""}${this.t("petFed")}</button></div>`;
  }

  careRow(p, c, name = false) {
    const soon = c.day && c.day <= this.plus(this.data.today, 7);
    return `<div class="dare"><span aria-hidden="true">${CARES[c.kind]}</span><span><b>${esc(name ? `${p.name}: ${this.careName(c)}` : this.careName(c))}</b><br><small>${esc(this.careWhen(c))}</small></span>${soon ? `<button class="btn go" data-act="cared" data-id="${esc(p.id)}" data-care="${esc(c.id)}">${this.t("careDid")}</button>` : ""}${name ? "" : `<button class="btn" data-act="care" data-id="${esc(p.id)}" data-care="${esc(c.id)}" aria-label="${this.t("edit")}: ${esc(this.careName(c))}">✏️</button>`}</div>`;
  }

  petCard() {
    const { pets, today } = this.data;
    if (!pets.length) return "";
    const meals = pets.flatMap((p) => p.today.map((m) => [p, m])).sort((a, b) => a[1].meal.localeCompare(b[1].meal));
    const cares = pets.flatMap((p) => p.cares.filter((c) => c.day && c.day <= this.plus(today, 7)).map((c) => [p, c]));
    return `<section class="card"><h2><span>🐾 ${this.t("pets")}</span><button data-act="pets" aria-label="${this.t("petsAll")}">✏️</button></h2>${meals.map(([p, m]) => this.mealRow(p, m)).join("")}${cares.map(([p, c]) => this.careRow(p, c, true)).join("")}${meals.length || cares.length ? "" : `<p class="sub">${esc(pets.map((p) => `${KINDS[p.kind]} ${p.name}`).join(", "))}</p>`}</section>`;
  }

  showPets() {
    const row = (p) => `<button class="parcel" data-act="pet" data-id="${esc(p.id)}"><span class="ico" aria-hidden="true">${KINDS[p.kind]}</span><span class="t"><b>${esc(p.name)}</b><small>${esc([p.food, p.today.map((m) => this.at(m.meal.slice(11))).join(", ")].filter(Boolean).join(" · "))}</small></span></button>`;
    this.open(`${this.head(`🐾 ${this.t("pets")}`)}${this.data.pets.map(row).join("")}<p class="sub">${this.t("petsHint")}</p><div class="acts"><button class="btn go" data-act="edit-pet">＋ ${this.t("addPet")}</button><button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  showPet(id) {
    const p = this.data.pets.find((x) => x.id === id);
    if (!p) {
      this.showPets();
      return;
    }
    const line = (icon, text) => (text ? `<p>${icon} ${esc(text)}</p>` : "");
    this.open(`${this.head(`${KINDS[p.kind]} ${esc(p.name)}`)}${p.today.map((m) => this.mealRow(p, m)).join("")}${p.today.length ? "" : line("🥣", p.food)}
      <h3>${this.t("cares")}</h3>${p.cares.map((c) => this.careRow(p, c)).join("") || `<p class="sub">${this.t("noCares")}</p>`}
      ${line("🩺", p.vet)}${p.phone ? `<p><a class="btn" style="color:inherit;text-decoration:none" href="tel:${esc(p.phone.replace(/[^\d+]/g, ""))}">📞 ${this.t("petCall")}</a></p>` : ""}${line("🔖", p.chip)}${line("📝", p.note)}
      <div class="acts"><button class="btn go" data-act="care" data-id="${esc(id)}">＋ ${this.t("addCare")}</button><button class="btn" data-act="edit-pet" data-id="${esc(id)}">✏️ ${this.t("edit")}</button><button class="btn" data-act="pets">${this.t("back")}</button></div>`);
  }

  petForm(id) {
    const p = this.data.pets.find((x) => x.id === id) || { name: "", kind: "dog", meals: ["07:00", "17:00"], food: "", vet: "", phone: "", chip: "", note: "", remind: true };
    const times = [...p.meals, "", "", "", "", "", ""].slice(0, 6);
    this.open(`${this.head(`🐾 ${this.t(p.id ? "editPet" : "addPet")}`)}<form>
      <label>${this.t("petName")}<input name="name" maxlength="80" required value="${esc(p.name)}"></label>
      <label>${this.t("petKind")}<select name="kind">${this.options(Object.entries(KINDS).map(([k, icon]) => [k, `${icon} ${this.t0(`pet_${k}`)}`]), p.kind)}</select></label>
      <h3>🥣 ${this.t("petMeals")}</h3><div class="two">${times.map((x, i) => `<label><input type="time" name="meals" value="${esc(x)}" aria-label="${this.t("petMeals")} ${i + 1}"></label>`).join("")}</div>
      <label>${this.t("petFood")}<input name="food" maxlength="200" value="${esc(p.food)}" placeholder="${this.t("petFoodEx")}"></label>
      <label class="check"><input type="checkbox" name="remind" ${p.remind ? "checked" : ""}>${this.t("petRemind")}</label>
      <div class="two"><label>${this.t("petVet")}<input name="vet" maxlength="80" value="${esc(p.vet)}"></label><label>${this.t("petPhone")}<input name="phone" type="tel" maxlength="30" value="${esc(p.phone)}"></label></div>
      <label>${this.t("petChip")}<input name="chip" maxlength="40" autocomplete="off" value="${esc(p.chip)}"></label>
      <label>${this.t("petNote")}<textarea name="note" maxlength="500" rows="2">${esc(p.note)}</textarea></label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${p.id ? `<button class="btn bad" type="button" data-act="remove_pet" data-id="${esc(p.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="${p.id ? "pet" : "pets"}" data-id="${esc(p.id)}">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      const pet = { ...Object.fromEntries(data), id: p.id || "", meals: data.getAll("meals").filter(Boolean), remind: data.has("remind") };
      const ok = await this.do("pet", { pet });
      if (ok) this.showPet(ok.id);
    };
  }

  careForm(id, care) {
    const p = this.data.pets.find((x) => x.id === id);
    if (!p) return;
    const c = p.cares.find((x) => x.id === care) || { kind: "vaccine", name: "", day: "", every: 12 };
    const every = [[0, "careOnce"], [1, "careMonth"], [3, "care3"], [6, "care6"], [12, "careYear"], [36, "care36"]].map(([n, key]) => [String(n), this.t0(key)]);
    if (!every.some(([n]) => n === String(c.every))) every.push([String(c.every), String(c.every)]);
    this.open(`${this.head(`${KINDS[p.kind]} ${this.t(c.id ? "editCare" : "addCare")}`)}<form>
      <label>${this.t("careKind")}<select name="kind">${this.options(Object.entries(CARES).map(([k, icon]) => [k, `${icon} ${this.t0(`care_${k}`)}`]), c.kind)}</select></label>
      <label>${this.t("careName")}<input name="name" maxlength="80" value="${esc(c.name)}"></label>
      <label>${this.t("careDay")}<input type="date" name="day" required value="${esc(c.day)}"></label>
      <label>${this.t("careEvery")}<select name="every">${this.options(every, String(c.every))}</select></label><small>${this.t("careHint")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${c.id ? `<button class="btn bad" type="button" data-act="remove_care" data-id="${esc(id)}" data-care="${esc(c.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="pet" data-id="${esc(id)}">${this.t("back")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("care", { id, care: { ...Object.fromEntries(data), id: c.id || "" } })) this.showPet(id);
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id, care } = data;
    const again = (ok) => ok && this.dialog.open && this.showPet(id);
    if (act === "pets") this.showPets();
    else if (act === "pet") this.showPet(id);
    else if (act === "edit-pet") this.petForm(id);
    else if (act === "care") this.careForm(id, care);
    else if (act === "feed") {
      el.disabled = true; // to hurtige tryk er ét
      this.do(act, { id, meal: data.meal, on: !!data.on }).then((ok) => (ok ? again(ok) : (el.disabled = false)));
    } else if (act === "cared") {
      el.disabled = true;
      this.do(act, { id, care }).then((ok) => (ok ? again(ok) : (el.disabled = false)));
    } else if (act === "remove_care" && this.armed(el)) this.do(act, { id, care }).then(again);
    else if (act === "remove_pet" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showPets());
    else return false;
    return true;
  }
};
