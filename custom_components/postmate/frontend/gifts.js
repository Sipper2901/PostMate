import { qrSvg } from "./qr.js";
/** Gaveidéer. Serveren sender dem aldrig til den, der skal have gaven. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const safe = (url) => (/^https?:\/\//i.test(url || "") ? url : "");

export const withGifts = (Base) => class extends Base {
  wishFields(r) {
    const t=(da,en)=>this.lang?en:da;
    const age=r.age??r.current_age;
    const ideas=age==null?[["Oplevelse sammen","Day out together"],["En god bog","A book"]]:
      age<3?[["Stofbog","Cloth book"],["Blød bamse","Soft toy"]]:
      age<6?[["Billedbog","Picture book"],["Udklædningstøj","Dress-up clothes"]]:
      age<10?[["Byggesæt","Building kit"],["Tegnesæt","Drawing kit"]]:
      age<13?[["Brætspil","Board game"],["Tur i klatrepark","Adventure park"]]:
      age<18?[["Biograftur","Cinema tickets"],["Høretelefoner","Headphones"]]:
      [["Madkursus","Cooking class"],["Koncertbilletter","Concert tickets"],["Museumsårskort","Museum pass"]];
    const lines=r.wishlist||[];
    const interest=String(r.interest||"").toLowerCase();
    for(const [pattern,idea] of [[/sport|bold|ball/,["Bold","Ball"]],[/mus|sang/,["Musiktime","Music lesson"]],[/tegn|kunst|art|draw/,["Maleudstyr","Art supplies"]],[/natur|hike|dyr/,["Tur i dyrepark","Wildlife park visit"]],[/mad|cook|bag/,["Bagebog","Baking book"]]]){
      if(pattern.test(interest)&&(age==null||age>=5))ideas.unshift(idea);
    }
    const total=lines.reduce((n,w)=>n+(Number(r.details?.[w]?.price)||0),0);
    const fields=lines.map((w,i)=>{
      const x=r.details?.[w]||{};
      return `<details><summary>${x.priority?"★ ":""}${esc(w)} · ${this.cash(x.price||0)}</summary>
        <label>${t("Pris","Price")}<input type="number" step="0.01" min="0" max="1000000" name="price${i}" value="${esc(x.price)}"></label>
        <label>${t("Produktlink","Product link")}<input type="url" pattern="https://.*" maxlength="500" name="url${i}" value="${esc(x.url)}"></label>
        <label>${t("Billedlink","Image link")}<input type="url" pattern="https://.*" maxlength="500" name="image${i}" value="${esc(x.image)}"></label>
        <label>${t("Antal andele · fællesgave","Shares · group gift")}<input name="shares${i}" type="number" min="1" max="30" value="${esc(x.shares||1)}"></label>
        <label class="check"><input type="checkbox" name="priority${i}" ${x.priority?"checked":""}>★ ${t("Høj prioritet","High priority")}</label></details>`;
    }).join("");
    return `<label>${t("Anledning · fx jul eller bryllup","Occasion · e.g. Christmas or wedding")}<input name="occasion" maxlength="60" value="${esc(r.occasion)}"></label>
      <label>${t("Interesser til forslag ved næste åbning","Interests for suggestions on reopening")}<input name="interest" maxlength="60" value="${esc(r.interest)}"></label>
      <label>${t("Budget","Budget")}<input type="number" name="budget" min="0" step="0.01" value="${esc(r.budget)}"></label>
      <p>${t("Kendte priser","Known prices")} · ${this.cash(total)} ${+r.budget>0?t(" · Tilbage "," · Remaining ")+this.cash(+r.budget-total):""}</p>
      ${fields}
      <small>${t("Gem og åbn igen for at tilføje priser og links.","Save and reopen to add prices and links.")}</small>
      <label>🎁 ${t("Åben ønskeliste · ét ønske pr. linje","Shared wishes · one per line")}
      <textarea name="wishlist" rows="4" maxlength="4830" placeholder="${t("Op til 30 ønsker","Up to 30 wishes")}">${esc(lines.join("\n"))}</textarea></label>
      <small>${t("Alle i PostMate kan se listen. Brug Gaveidéer til hemmelige gaver.","Visible in PostMate. Use Gift ideas for surprises.")}</small>
      <p>${r.current_age!=null?esc(r.current_age)+t(" år nu · "," years now · "):""}${t("Forslag","Suggestions")}${age!=null?" · "+age+t(" år"," years"):""}</p>
      <div class="acts">${ideas.map(pair=>`<button type="button" class="btn" data-act="wish-add" data-text="${esc(t(...pair))}">＋ ${esc(t(...pair))}</button>`).join("")}</div>
      ${r.id && lines.length?`<small>${t("Gem, åbn igen og opdatér gæstelinket. Uændrede ønsker beholder reservationer. Nyt link, ændret navn eller fødselsdato nulstiller dem.","Save, reopen and update the guest link. Unchanged wishes keep reservations. A new link, name or birthday resets them.")}</small>
      ${this.admin?`<div class="acts"><button type="button" class="btn" data-act="wish-invite" data-id="${esc(r.id)}">${t("Del gemt liste · 30 dage","Share saved list · 30 days")}</button>
      <button type="button" class="btn" data-act="wish-update" data-id="${esc(r.id)}">${t("Opdatér eksisterende link","Update existing link")}</button>
      <button type="button" class="btn" data-act="wish-close" data-id="${esc(r.id)}">${t("Luk link","Revoke link")}</button></div><div data-wish-url role="status"></div>`:""}`:""}`;
  }

  async inviteWishes(id,close,update) {
    const en=this.lang, box=this.dialog.querySelector("[data-wish-url]");
    const profile=this.data.birthdays.find(x=>x.id===id);
    const items=profile?.wishlist,details=profile?.details||{},occasion=profile?.occasion||"";
    if(!box||!items)return;
    const warning=update?(en?"Keep reservations on unchanged wishes":"Behold reservationer på uændrede ønsker"):en?"This clears any old link and reservations.":"Tidligere link og reservationer slettes.";
    if(!window.confirm((close?(en?"Revoke link?":"Luk link?"):(en?"Anyone with this link can see and reserve these saved wishes without login:":"Alle med linket kan se og reservere disse gemte ønsker uden login:")+"\n"+[occasion,...items.map(w=>[w,...Object.values(details[w]||{})].join(" · "))].join("\n"))+"\n"+warning))return;
    const result=await this.do("share_wishes",{id,items,close,details,occasion,update});
    if(!result||!box.isConnected)return;
    if(result.updated){box.textContent=en?"Link updated":"Link opdateret";return;}
    box.textContent=close?(en?"Link revoked":"Link lukket"):(en?"Share privately. Guests need access to this address. Use HTTPS outside your home.":"Del privat. Gæster skal kunne nå adressen. Brug HTTPS uden for hjemmet.");
    if(result.path){
      const input=document.createElement("input");
      input.readOnly=true;
      input.value=new URL(result.path,result.external||location.origin).href;
      input.setAttribute("aria-label",en?"Guest link":"Gæstelink");
      input.onclick=()=>input.select();
      box.append(input);
      if(new TextEncoder().encode(input.value).length<=213){
        const code=document.createElement("div");
        code.style.maxWidth="220px";
        code.innerHTML=qrSvg(input.value,en?"Guest link":"Gæstelink");
        box.append(code);
      }
      input.select();
    }
  }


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
    if (act === "wish-add") {
      const field=this.dialog.querySelector("[name=wishlist]");
      const rows=field.value.split("\n").map(x=>x.trim()).filter(Boolean);
      if(!rows.includes(data.text)) rows.push(data.text);
      field.value=rows.join("\n");
      field.focus();
    }
    else if(act==="wish-invite" || act==="wish-update" || act==="wish-close") this.inviteWishes(id,act==="wish-close",act==="wish-update");
    else if (act === "gifts") this.showGifts(data.name || "");
    else if (act === "gift-idea") this.giftForm(id);
    else if (act === "got-gift") this.do("got_gift", { id, on: !!data.on }).then((ok) => ok && this.showGifts(this.giftName));
    else if (act === "remove_gift" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.showGifts(this.giftName));
    else return false;
    return true;
  }
};
