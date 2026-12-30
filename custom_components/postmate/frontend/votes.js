/** Afstemninger på opslagstavlen. */

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** [[valg, stemmer, hvem, foran]] i den rækkefølge, de blev skrevet. */
export function tally(note) {
  const rows = note.choices.map((c) => [c, note.to.filter((x) => note.replies[x] === c)]);
  const most = Math.max(...rows.map(([, who]) => who.length), 0);
  return rows.map(([c, who]) => [c, who.length, who, most > 0 && who.length === most]);
}

export const withVotes = (Base) => class extends Base {
  voteBox(n) {
    const me = this.me();
    const count = Object.keys(n.replies).length;
    // Stillingen er skjult, til man selv har stemt, så ingen bliver påvirket
    const open = n.closed || !n.to.includes(me) || n.replies[me];
    const won = tally(n).filter((r) => r[3]).map((r) => r[0]);
    const state = !n.closed ? this.t("voted", { n: count, all: n.to.length }) : !won.length ? this.t("voteNone") : this.t(won.length > 1 ? "voteTie" : "voteWon", { what: won.join(", ") });
    const may = !n.closed && (n.to.includes(me) || !me);
    const mine = !n.closed && (!n.by || !me || n.by === me || this.data.pays);
    return `<small>${this.who(n.by) ? `${this.t("from", { who: this.who(n.by) })} · ` : ""}🗳️ ${state}</small>
      ${open ? tally(n).map(([c, m, who, top]) => `<div class="vote"><small><b>${n.closed && top ? "🏆 " : ""}${esc(c)}</b> ${m}${who.length ? ` · ${esc(who.map((x) => this.who(x) || "?").join(", "))}` : ""}</small>${m ? `<i style="width:${Math.round((m / n.to.length) * 100)}%"></i>` : ""}</div>`).join("") : ""}
      ${may || mine ? `<div class="acts">${may ? `<button class="btn" data-act="reply" data-id="${esc(n.id)}">${this.t(n.replies[me] ? "voteChange" : "voteNow")}</button>` : ""}${mine ? `<button class="btn" data-act="end_vote" data-id="${esc(n.id)}">${this.t("voteEnd")}</button>` : ""}${mine && count < n.to.length ? `<button class="btn" data-act="ask-again" data-id="${esc(n.id)}">${this.t("askAgain")}</button>` : ""}</div>` : ""}`;
  }

  voteForm(n) {
    const me = this.me();
    const people = n.to.includes(me) ? [me] : n.to;
    this.open(`${this.head(`🗳️ ${this.t("voteNow")}`)}<p style="white-space:pre-line;overflow-wrap:anywhere">${esc(n.text)}</p><form>${people.length > 1 ? `<label>👤 ${this.t("whoReplies")}<select name="who">${this.options(people.map((x) => [x, this.who(x) || x]), people[0])}</select></label>` : `<input type="hidden" name="who" value="${esc(people[0])}">`}
      <div class="acts">${n.choices.map((c) => `<button class="btn ${n.replies[me] === c ? "" : "go"}" type="button" data-act="answer" data-id="${esc(n.id)}" data-text="${esc(c)}">${n.replies[me] === c ? "✓ " : ""}${esc(c)}</button>`).join("")}</div><p class="err" role="alert"></p></form>`);
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    if (act === "end_vote" && this.armed(el)) this.do(act, { id: data.id });
    else return false;
    return true;
  }
};
