/** Barnepigesiden: skriv det ind én gang, og del det med et link, der selv udløber. */

import { qrSvg } from "./qr.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const NUMBERS = 10;
const KIDS = 8;

export const withSitter = (Base) => class extends Base {
  /** Første gang er børnene og de numre, alle kan bruge, skrevet ind. */
  sitterNow() {
    if (this.data.sitter.numbers) return this.data.sitter;
    const kids = this.people().filter(([x]) => this.kids().includes(x)).map(([, name]) => ({ name, bed: "", allergy: "", note: "" }));
    const numbers = [{ name: this.t0("sitterMe"), number: "" }, { name: this.t0("sitter112"), number: "112" }];
    if (!this.lang) numbers.push({ name: "Giftlinjen", number: "82 12 12 12" });
    return { address: "", numbers, kids, jobs: "", info: "" };
  }

  showSitter() {
    if (!this.grown) return;
    const { sitter, sitter_link: link } = this.data;
    if (!sitter.numbers) {
      this.sitterForm();
      return;
    }
    const url = link.links && (link.links.find((x) => x.kind === this.sitterKind) || link.links[0]);
    const path = link.path && (url ? url.url : `${location.origin}${link.path}`);
    const time = link.until ? new Date(link.until).toLocaleString(this.lang ? "en-GB" : "da-DK", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: this.data.zone }) : "";
    this.open(`${this.head(`🧸 ${this.t("sitter")}`)}${path ? `<p>✅ ${this.t("sitterOpen", { when: time })}</p>
      ${(link.links || []).length > 1 ? `<div class="acts">${link.links.map((x) => `<button class="btn" data-act="sitter-kind" data-id="${esc(x.kind)}" aria-pressed="${x === url}">${this.t(x.kind === "internal" ? "sitterHome" : "sitterAway")}</button>`).join("")}</div>` : ""}
      ${(link.done || []).length ? `<h3>${this.t("sitterDone")}</h3>${link.done.map((x) => `<p>${x.at ? "✅" : "⬜"} ${esc(x.text)}${x.at ? ` <small>${esc(this.at(x.at))}</small>` : ""}</p>`).join("")}` : ""}
      <div class="qrbox">${qrSvg(path, this.t("sitter"))}</div><p class="sub" style="overflow-wrap:anywhere;user-select:text">${esc(path)}</p>${url && url.kind === "internal" ? `<small>${this.t("sitterWifi")}</small>` : ""}
      <div class="acts"><button class="btn go" data-act="sitter-send" data-url="${esc(path)}">${this.t("sitterSend")}</button><a class="btn" style="color:inherit;text-decoration:none" href="${esc(path)}" target="_blank" rel="noopener noreferrer">${this.t("sitterSee")}</a><button class="btn bad" data-act="sitter-stop">${this.t("sitterStop")}</button></div>` : `<p class="sub">${this.t("sitterWhat")}</p>
      <form><label>${this.t("sitterHours")}<select name="hours">${this.options([["6", this.t0("sitterH", { n: 6 })], ["12", this.t0("sitterH", { n: 12 })], ["24", this.t0("sitterH", { n: 24 })], ["72", this.t0("sitterD", { n: 3 })], ["168", this.t0("sitterD", { n: 7 })]], "12")}</select></label><small>${this.t("sitterSafe")}</small><p class="err" role="alert"></p><div class="acts"><button class="btn go">🔗 ${this.t("sitterMake")}</button></div></form>`}
      <div class="acts"><button class="btn" data-act="sitter-edit">✏️ ${this.t("edit")}</button><button class="btn" data-act="close">${this.t("close")}</button></div>`);
    this.onSave = async (data) => {
      if (await this.do("sitter_link", { hours: Number(data.get("hours")) })) this.showSitter();
    };
  }

  sitterForm() {
    if (!this.grown) return;
    const s = this.sitterNow();
    const fill = (rows, empty, most) => [...rows, ...Array(Math.min(2, most - rows.length)).fill(empty)];
    const field = (name, label, value, more = "") => `<label>${this.t(label)}<input name="${name}" value="${esc(value)}" ${more}></label>`;
    const area = (name, label, value, rows, most, more = "") => `<label>${this.t(label)}<textarea name="${name}" rows="${rows}" maxlength="${most}" ${more}>${esc(value)}</textarea></label>`;
    this.open(`${this.head(`🧸 ${this.t("sitter")}`)}<form><h3>📞 ${this.t("sitterNumbers")}</h3>${fill(s.numbers, { name: "", number: "" }, NUMBERS).map((x) => `<div class="two">${field("nname", "sitterWho", x.name, 'maxlength="60"')}${field("number", "sitterPhone", x.number, 'type="tel" maxlength="30"')}</div>`).join("")}
      ${field("address", "sitterAddress", s.address, 'maxlength="200" autocomplete="off"')}<small>${this.t("sitterAddressHint")}</small>
      <h3>🧒 ${this.t("sitterKids")}</h3>${fill(s.kids, { name: "", bed: "", allergy: "", note: "" }, KIDS).map((x) => `<fieldset class="kid"><div class="two">${field("kname", "sitterName", x.name, 'maxlength="60"')}${field("bed", "sitterBed", x.bed, 'type="time"')}</div>${field("allergy", "sitterAllergy", x.allergy, 'maxlength="200"')}${area("knote", "sitterNote", x.note, 2, 500)}</fieldset>`).join("")}
      ${area("jobs", "sitterJobs", s.jobs, 3, 1500, `placeholder="${this.t("sitterJobsEx")}"`)}${area("info", "sitterInfo", s.info, 4, 3000, `placeholder="${this.t("sitterInfoEx")}"`)}
      <small>${this.t("sitterTick")}</small>
      <p class="sub">${this.t("sitterMore")}</p><p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="${this.data.sitter.numbers ? "sitter" : "close"}">${this.t("cancel")}</button></div></form>`);
    this.onSave = async (data) => {
      const [names, numbers, kids, beds, allergies, notes] = ["nname", "number", "kname", "bed", "allergy", "knote"].map((k) => data.getAll(k));
      const sitter = {
        address: data.get("address"), jobs: data.get("jobs"), info: data.get("info"),
        // En linje, der kun har et navn, er ikke fyldt ud endnu
        numbers: names.map((name, i) => ({ name, number: numbers[i] })).filter((x) => x.number.trim()),
        kids: kids.map((name, i) => ({ name, bed: beds[i], allergy: allergies[i], note: notes[i] })),
      };
      if (!(await this.do("sitter", { sitter }))) return;
      if (this.data.sitter.numbers) this.showSitter();
      else this.dialog.close();
    };
  }

  async sendSitter(url) {
    const data = { title: this.t0("sitter"), url };
    try {
      if (navigator.share) await navigator.share(data);
      else {
        await navigator.clipboard.writeText(url);
        this.toast(this.t0("sitterCopied"));
      }
    } catch (err) {
      if (!err || err.name !== "AbortError") this.toast(this.t0("sitterCopy"));
    }
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    if (act === "sitter") this.showSitter();
    else if (act === "sitter-edit") this.sitterForm();
    else if (act === "sitter-kind") {
      this.sitterKind = data.id;
      this.showSitter();
    } else if (act === "sitter-send") this.sendSitter(data.url);
    else if (act === "sitter-stop" && this.armed(el)) this.do("sitter_link", { hours: 0 }).then((ok) => ok && this.showSitter());
    else return false;
    return true;
  }
};
