/** Gaveidéer. Serveren sender dem aldrig til den, der skal have gaven. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const safe = (url) => (/^https?:\/\//i.test(url || "") ? url : "");

export const withGifts = (Base) => class extends Base {
  cash(n) {
    return n.toLocaleString(this.lang ? "en-GB" : "da-DK", { style: "currency", currency: this.data.currency || "DKK", maximumFractionDigits: n % 1 ? 2 : 0 });
  }

  /** Den samme person kan være skrevet med og uden efternavn. */
  same(a, b) {
    const [x, y] = [a, b].map((s) => String(s || "").toLowerCase().split(/\s+/).filter(Boolean));
    return !!x.length && !!y.length && (x.join(" ") === y.join(" ") || (x[0] === y[0] && Math.min(x.length, y.length) === 1));
  }

  giftsFor(name) {
    return this.data.gifts.filter((g) => this.same(g.name, name));
  }

  /** Så mange idéer er der til en fødselsdag, som ikke er købt. */
  giftCount(name) {
    const n = this.giftsFor(name).filter((g) => !g.got).length;
    return n ? ` · 💡 ${this.t(n === 1 ? "giftIdea1" : "giftIdeaN", { n })}` : "";
  }

  giftRow(g) {
    const about = [g.price === null ? "" : this.cash(g.price), g.got ? this.t("giftBought", { day: this.dayName(g.got) }) : ""].filter(Boolean).join(" · ");
    return `<div class="dare"><button class="x" style="flex:none" data-act="got-gift" data-id="${esc(g.id)}" data-on="${g.got ? "" : 1}" aria-pressed="${!!g.got}" aria-label="${this.t("giftGot")}: ${esc(g.text)}">${g.got ? "✅" : "⬜"}</button><span><b>${esc(g.text)}</b>${about ? `<br><small>${esc(about)}</small>` : ""}</span>${safe(g.url) ? `<a class="btn" style="color:inherit;text-decoration:none" href="${esc(safe(g.url))}" target="_blank" rel="noopener noreferrer" aria-label="${this.t("giftSee")}: ${esc(g.text)}">🔗</a>` : ""}<button class="btn" data-act="gift-idea" data-id="${esc(g.id)}" aria-label="${this.t("edit")}: ${esc(g.text)}">✏️</button></div>`;
  }

  showGifts(name = "") {
    this.giftName = name;
    const rows = name ? this.giftsFor(name) : this.data.gifts;
    const names = [...new Set(rows.map((g) => g.name))];
    this.open(`${this.head(`💡 ${name ? this.t("giftsTo", { name: esc(name) }) : this.t("gifts")}`)}${rows.length ? names.map((who) => `${name ? "" : `<h3>${esc(who)}</h3>`}${rows.filter((g) => g.name === who).map((g) => this.giftRow(g)).join("")}`).join("") : `<p class="sub">${this.t("noGifts")}</p>`}
      <p class="sub">🙈 ${this.t(this.me() ? "giftHidden" : "giftShared")}</p><div class="acts"><button class="btn go" data-act="gift-idea">＋ ${this.t("addGift")}</button><button class="btn" data-act="close">${this.t("close")}</button></div>`);
  }

  giftForm(id) {
    const g = this.data.gifts.find((x) => x.id === id) || { name: this.giftName || "", who: "", text: "", price: null, url: "" };
    const me = this.me();
    const people = this.people().filter(([x]) => x !== me);
    const mine = g.who || (people.find(([, name]) => this.same(name, g.name)) || [""])[0];
    // Dem, der har fødselsdag, og ikke er en af dem i huset
    const names = [...new Set([...this.data.birthdays, ...this.data.gifts].map((x) => x.name))].filter((name) => !this.people().some(([, other]) => this.same(name, other)));
    this.open(`${this.head(`💡 ${this.t(g.id ? "editGift" : "addGift")}`)}<form>
      <label>${this.t("giftFor")}<select name="who">${this.options([["", this.t0("giftOther")], ...people], mine)}</select></label>
      <label class="other">${this.t("giftName")}<input name="name" maxlength="80" list="gift-names" autocomplete="off" value="${esc(mine ? "" : g.name)}"></label><datalist id="gift-names">${names.map((x) => `<option value="${esc(x)}"></option>`).join("")}</datalist>
      <label>${this.t("giftWhat")}<input name="text" maxlength="200" required value="${esc(g.text)}"></label>
      <label>${this.t("giftPrice")}<input name="price" inputmode="decimal" value="${esc(g.price === null ? "" : String(g.price).replace(".", this.lang ? "." : ","))}"></label>
      <label>${this.t("giftLink")}<input name="url" type="url" maxlength="2000" placeholder="https://" value="${esc(g.url)}"></label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${g.id ? `<button class="btn bad" type="button" data-act="remove_gift" data-id="${esc(g.id)}">${this.t("remove")}</button>` : ""}<button class="btn" type="button" data-act="gifts" data-name="${esc(this.giftName)}">${this.t("back")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    const fit = () => {
      form.querySelector(".other").style.display = form.elements.who.value ? "none" : "";
      form.elements.name.required = !form.elements.who.value;
    };
    form.elements.who.addEventListener("change", fit);
    fit();
    this.onSave = async (data) => {
      if (await this.do("gift_idea", { gift: { id: g.id || "", ...Object.fromEntries(data) } })) this.showGifts(this.giftName);
    };
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "gifts") this.showGifts(data.name || "");
    else if (act === "gift-idea") this.giftForm(id);
    else if (act === "got-gift") this.do("got_gift", { id, on: !!data.on }).then((ok) => ok && this.showGifts(this.giftName));
    else if (act === "remove_gift" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showGifts(this.giftName));
    else return false;
    return true;
  }
};
