import { openPlanner } from "./planner.js";
// PostMates side, gangskærm og kort. Al data kommer fra Home Assistant; her bliver det kun vist.
import { dress, follow, lookCss, lookTitle, openLook, wear } from "./look.js";
import { GAME_CSS, withGame } from "./game.js";
import { withProof } from "./proof.js";
import { withCases } from "./cases.js";
import { withLists } from "./lists.js";
import { withGifts } from "./gifts.js";
import { withPets } from "./pets.js";
import { withSick } from "./sick.js";
import { withPills } from "./pills.js";
import { withSitter } from "./sitter.js";
import { withVotes } from "./votes.js";
import { withRides } from "./rides.js";
import { withSchool } from "./school.js";
import { withTogether } from "./together.js";
import { hubTitle, offerUndo, openHub } from "./hub.js";
import { CARRIER_NAMES, trackLink, wasteIcon } from "./read.js";
import { TEXT, say, overlaps } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const SCREEN = "postmate-hall"; // husker gangskærmen på netop denne skærm
const ICONS = { at_pickup_point: "📦", out_for_delivery: "🚚", problem: "⚠️", returning: "↩️", in_transit: "🛣️", registered: "🛒", unknown: "❔", delivered: "✅" };
const SKY = { sunny: "☀️", "clear-night": "🌙", partlycloudy: "⛅", cloudy: "☁️", rainy: "🌧️", pouring: "🌧️", snowy: "🌨️", "snowy-rainy": "🌨️", fog: "🌫️", lightning: "⛈️", "lightning-rainy": "⛈️", hail: "🌨️", windy: "💨", "windy-variant": "💨", exceptional: "⚠️" };
const COLORS = ["#4a7fb5", "#c2603f", "#4f8f5b", "#8a5fb0", "#b58a2c", "#c04a7a"];
const CSS = `
:host { display: block; color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); --po: #b5452f; --po-text: color-mix(in srgb, var(--po) 60%, var(--primary-text-color, #222)); --po-soft: color-mix(in srgb, var(--po) 14%, transparent); --line: var(--divider-color, #ddd); --card: var(--ha-card-background, var(--card-background-color, #fff)); }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input, select, textarea { font: inherit; color: inherit; }
button { cursor: pointer; }
:focus-visible { outline: 2px solid var(--po); outline-offset: 2px; }
.page { min-height: 100vh; background: var(--primary-background-color, #f4f4f4); padding-bottom: 40px; }
header { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 8px; padding: 10px 12px; padding-top: max(10px, env(safe-area-inset-top)); background: var(--po); color: var(--on, #fff); }
header h1 { margin: 0; font-size: 1.2rem; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 420px) { header { gap: 0; padding-inline: 6px; } header h1 { font-size: 1.05rem; padding-left: 4px; } }
header button { width: 44px; height: 44px; border: 0; border-radius: 12px; background: transparent; font-size: 1.3rem; }
main { max-width: 1400px; margin: 0 auto; padding: 0 12px; }
h2 { font-size: 1rem; margin: 22px 2px 8px; }
h3 { font-size: .95rem; margin: 18px 0 6px; }
small, .sub { color: var(--secondary-text-color); font-size: .85rem; }
.link { min-height: 44px; border: 0; background: none; padding: 0; text-align: left; }
.ico { font-size: 1.6rem; }
.btn { min-height: 44px; padding: 8px 14px; border-radius: 12px; border: 1px solid var(--line); background: var(--card); }
.btn.go { background: var(--po); border-color: var(--po); color: var(--on, #fff); font-weight: 600; }
.btn.bad { color: color-mix(in srgb, #b3261e 62%, var(--primary-text-color, #222)); }
.btn:disabled { opacity: .5; }
.acts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.pick { max-height: 40vh; overflow-y: auto; margin-top: 8px; padding: 0 10px; border: 1px solid var(--line); border-radius: 12px; }
.pick label.check { border-bottom: 1px solid var(--line); padding: 4px 0; }
.pick label.check:last-child { border: 0; }
.pick span { min-width: 0; overflow-wrap: anywhere; }
.pick small { display: block; }
.file { position: relative; display: inline-flex; align-items: center; margin-top: 10px; color: inherit; font-size: 1rem; }
.file input { position: absolute; inset: 0; width: 100%; height: 100%; min-height: 0; margin: 0; padding: 0; opacity: 0; cursor: pointer; }
.empty { padding: 24px 16px; text-align: center; }
dialog { width: min(560px, 100%); max-width: 100%; max-height: 92%; border: 0; border-radius: 20px; padding: 0; background: var(--card); color: inherit; }
dialog::backdrop { background: #0008; }
.box { padding: 18px 16px; }
.head { display: flex; align-items: center; gap: 10px; }
.head h2 { flex: 1; margin: 0; font-size: 1.15rem; overflow-wrap: anywhere; }
.x { width: 44px; height: 44px; border: 0; background: none; font-size: 1.3rem; }
label { display: block; margin-top: 10px; font-size: .85rem; color: var(--secondary-text-color); }
label > input, label > select, label > textarea, .packrow input { display: block; width: 100%; min-height: 44px; margin-top: 4px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--primary-background-color, #fff); color: var(--primary-text-color); font-size: 16px; }
label.check { display: flex; gap: 10px; align-items: center; min-height: 44px; margin: 0; color: inherit; font-size: 1rem; }
label.check input { width: 22px; min-height: 22px; margin: 0; flex: none; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.facts { margin: 10px 0; line-height: 1.6; overflow-wrap: anywhere; }
.err { min-height: 1.4em; margin: 8px 0 0; color: color-mix(in srgb, #b3261e 62%, var(--primary-text-color, #222)); }
.best { margin-top: 10px; padding: 10px 12px; border-radius: 12px; background: var(--po-soft); line-height: 1.6; }
.card { padding: 14px; margin-bottom: 10px; border-radius: 16px; border: 1px solid var(--line); background: var(--card); }
.card .top { display: flex; align-items: center; gap: 10px; }
.card .top .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.card .top b { display: block; }
ha-card { padding: 14px; }
.board { columns: 290px; column-gap: 12px; }
.board .card { break-inside: avoid; margin: 0 0 12px; }
.card h2 { display: flex; align-items: center; gap: 8px; margin: 0 0 8px; font-size: 1.05rem; }
.card h2 span { flex: 1; }
.card h2 small { font-weight: 400; }
.card h2 button { width: 44px; height: 44px; margin: -10px -8px -10px 0; border: 0; background: none; font-size: 1.2rem; color: var(--po-text); }
.sky { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 16px; padding: 12px 2px; }
.sky b { font-size: 1.25rem; flex: 1; }
.sky b::first-letter { text-transform: uppercase; }
.tonight { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 12px 14px; margin-bottom: 12px; border-radius: 16px; background: var(--po); color: var(--on, #fff); }
.tonight.calm { background: var(--card); color: inherit; border: 1px solid var(--line); }
.tonight .t { flex: 1 1 200px; min-width: 0; overflow-wrap: anywhere; }
.tonight .t b { display: block; font-size: 1.1rem; }
.tonight .btn { color: var(--primary-text-color); background: var(--solid); }
.ways { display: grid; gap: 10px; margin-top: 12px; }
.ways button { display: grid; grid-template-columns: 2.2rem 1fr; align-items: center; gap: 2px 10px; width: 100%; padding: 14px; text-align: left; border: 1px solid var(--line); border-radius: 14px; background: none; font-weight: 600; }
.ways i { grid-row: 1 / 3; font-style: normal; font-size: 1.6rem; }
.ways small { font-weight: 400; }
.pails { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0 12px; }
.pails label { position: relative; display: inline-flex; align-items: center; gap: 6px; min-height: 44px; margin: 0; padding: 6px 12px; border: 1px solid var(--line); border-radius: 12px; cursor: pointer; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0; }
.chip { min-height: 44px; padding: 6px 14px; border: 1px solid var(--line); border-radius: 12px; background: none; color: inherit; font: inherit; cursor: pointer; }
.chip[aria-pressed=true] { background: var(--po); border-color: var(--po); color: var(--on, #fff); font-weight: 600; }
.ways button:disabled { opacity: 0.5; }
.pails + label { margin-bottom: 12px; }
.pails span { font-size: 1rem; color: inherit; }
form > input[type=date], #day input, #trash select { width: 100%; min-height: 48px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--card); color: inherit; font: inherit; }
.pails input { position: absolute; opacity: 0; width: 1px; height: 1px; }
.pails label:has(:checked) { background: var(--po); border-color: var(--po); color: var(--on, #fff); font-weight: 600; }
.pails label:has(:focus-visible) { outline: 3px solid var(--po); outline-offset: 2px; }
.ev { display: flex; gap: 10px; padding: 8px 0; border-top: 1px solid var(--line); }
.card h2 + .ev, h3 + .ev { border-top: 0; }
.ev i { flex: none; width: 5px; border-radius: 3px; }
.ev .tm { flex: none; min-width: 3.2em; font-variant-numeric: tabular-nums; }
.ev .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.ev .t small { display: block; }
.ev.past { opacity: .5; }
.bin { display: inline-flex; gap: 6px; margin: 0 12px 6px 0; }
.parcel { display: flex; align-items: center; gap: 10px; width: 100%; padding: 10px 0; border: 0; border-top: 1px solid var(--line); background: none; text-align: left; }
h2 + .parcel, h2 + .hold .parcel { border-top: 0; }
.parcel .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.parcel .t b, .parcel .t small { display: block; }
.parcel .now { color: var(--po-text); font-weight: 600; }
.parcel .tm { flex: none; font-variant-numeric: tabular-nums; }
.parcel.now b { color: var(--po-text); }
.parcel.running, .parcel.info { color: var(--secondary-text-color); }
.unpack { padding: 0 0 12px 2.4rem; }
.unpack .acts { margin-top: 6px; }
.hold .unpack .btn { margin: 0; }
ha-card section.card { padding: 0; margin: 12px 0 0; border: 0; }
.who { display: inline-block; padding: 1px 8px; border-radius: 10px; background: var(--po-soft); font-size: .8rem; font-weight: 400; }
.hold .btn { margin: 0 0 10px 2.4rem; }
.pin { font-size: 1.3rem; letter-spacing: .08em; font-weight: 700; }
.proof { display: block; max-width: 100%; max-height: 55vh; margin: 12px auto; border-radius: 12px; }
.proof[hidden], .btn[hidden] { display: none; }
.file:focus-within { outline: 2px solid var(--po-text); outline-offset: 2px; }
.post { display: flex; align-items: center; gap: 8px; padding: 8px 0; border-top: 1px solid var(--line); overflow-wrap: anywhere; }
h2 + .post { border-top: 0; }
.post span { flex: 1; min-width: 0; white-space: pre-line; }
.task { display: flex; align-items: center; gap: 4px; border-top: 1px solid var(--line); }
h2 + .task, .tabs + .task { border-top: 0; }
.memo.slip { padding: 10px 0; border-top: 1px solid var(--line); overflow-wrap: anywhere; }
.memo .open { display: block; width: 100%; min-height: 44px; padding: 4px 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; }
.memo b, .memo small { display: block; } .memo b { font-size: 1.05rem; } .memo small.late { color: var(--error-color, #b3261e); font-weight: 600; }
.point { display: flex; align-items: center; gap: 4px; } .point .check { flex: 1; min-width: 0; margin: 0; } .point .check span { flex: 1; min-width: 0; overflow-wrap: anywhere; } .point s { opacity: .65; }
.task .tick { flex: none; display: grid; place-items: center; width: 44px; height: 44px; margin-left: -10px; border: 0; background: none; color: inherit; }
.task .tick i { display: grid; place-items: center; width: 24px; height: 24px; border: 2px solid var(--secondary-text-color); border-radius: 50%; font-style: normal; font-size: .9rem; line-height: 1; color: transparent; }
.task .tick:hover i, .task .tick:focus-visible i { color: var(--po-text); border-color: var(--po-text); }
.task.doing .tick i { border-color: var(--po-text); background: linear-gradient(90deg, var(--po-text) 50%, transparent 50%); }
.task.done .tick i { background: var(--po); border-color: var(--po); color: var(--on, #fff); }
.task.done .t b { text-decoration: line-through; font-weight: 400; color: var(--secondary-text-color); }
.task .open { flex: 1; min-width: 0; min-height: 48px; padding: 8px 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; overflow-wrap: anywhere; }
.task .open b, .task .open small { display: block; }
.task .said { display: -webkit-box; margin-top: 4px; font-size: .85rem; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 3; }
.task small.late, .post small.late { color: var(--error-color, #b3261e); font-weight: 600; }
.lanes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 270px), 1fr)); gap: 12px; align-items: start; }
.tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
header + main > .tabs:first-child { margin-top: 12px; }
details > textarea { width: 100%; }
.tabs button { min-height: 44px; padding: 6px 16px; border: 1px solid var(--line); border-radius: 22px; background: none; color: inherit; font: inherit; }
.tabs button[aria-pressed=true] { background: var(--po); border-color: var(--po); color: var(--on, #fff); font-weight: 600; }
.words p { margin: 8px 0; padding: 8px 12px; border-radius: 12px; background: var(--po-soft); overflow-wrap: anywhere; white-space: pre-line; }
.words small { display: block; }
/* Opslagstavlen. Uden et valg er det almindelige kort */
.slips { display: contents; }
:host([data-board]) .wall { --ink: #2b2620; position: relative; border: 10px solid #9a6a3c; border-radius: 6px; background-color: #c99a63; box-shadow: inset 0 0 14px #0006, 0 2px 6px #0004; color: #2b2015; background-image: radial-gradient(#0002 1px, transparent 1.6px), radial-gradient(#7d50251f 1.4px, transparent 2px), radial-gradient(#fff3 1px, transparent 1.5px); background-size: 13px 11px, 19px 23px, 29px 17px; background-position: 0 0, 5px 9px, 11px 3px; }
:host([data-board]) .wall h2 { width: fit-content; max-width: 100%; padding: 4px 12px; border-radius: 3px; background: #fffaf0; color: #2b2620; box-shadow: 0 1px 3px #0005; }
:host([data-board]) .wall h2 button { color: #7a2c1c; }
:host([data-board]) .wall h2 small, :host([data-board]) .wall .sub { color: inherit; }
:host([data-board]) .slips { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 130px), 1fr)); gap: 20px 14px; padding: 14px 4px 6px; align-items: start; }
:host([data-board]) .lanes .slips { grid-template-columns: 1fr; }
:host([data-board]) .slip { position: relative; min-width: 0; margin: 0; padding: 20px 10px 8px; border: 0; border-radius: 2px; background: var(--paper); color: var(--ink); --secondary-text-color: #4d453b; --po-text: #7a2c1c; --po-soft: #0000001a; --error-color: #9c1c12; box-shadow: 0 3px 6px #0005; transform: rotate(var(--lean)); }
:host([data-board]) .slip:focus-within { transform: none; }
:host([data-board]) .slip.post { display: block; min-height: 96px; }
:host([data-board]) .slip.post span { display: block; }
:host([data-board]) .slip.post .x { display: block; margin: 4px -4px -4px auto; color: inherit; }
.slip::before { display: none; }
:host([data-board]) .slip::before { content: ""; display: block; position: absolute; z-index: 1; top: -7px; left: 50%; width: 18px; height: 18px; margin-left: -9px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #fff9 0 12%, transparent 30%), radial-gradient(circle, var(--pin) 0 45%, color-mix(in srgb, var(--pin) 70%, #000) 48% 100%); box-shadow: 2px 5px 4px #0006; }
:host([data-pin=magnet]) .slip::before { top: -9px; width: 26px; height: 26px; margin-left: -13px; background: radial-gradient(circle at 40% 30%, #fff7, transparent 45%), var(--pin); box-shadow: 0 2px 3px #0007, inset 0 -2px 3px #0005; }
:host([data-pin=tape]) .slip::before { top: -10px; width: 64px; height: 20px; margin-left: -32px; border-radius: 1px; background: #fffbe199; box-shadow: 0 1px 2px #0003; transform: rotate(-3deg); }
:host([data-pin=clip]) .slip::before { top: -14px; width: 14px; height: 32px; margin-left: -7px; border-radius: 3px; background: linear-gradient(90deg, #0000 45%, #0004 46% 54%, #0000 55%), linear-gradient(#e3b981, #c18f55); box-shadow: 1px 2px 3px #0006; }
.qrbox { max-width: 260px; margin: 12px auto; } .qrbox svg { display: block; width: 100%; border-radius: 12px; } fieldset.kid { border: 1px solid var(--po-soft); border-radius: 12px; padding: 0 12px 12px; margin: 10px 0; }
.vote { margin-top: 6px; } .vote small { display: block; overflow-wrap: anywhere; } .vote i { display: block; height: 8px; min-width: 3px; border-radius: 4px; background: currentColor; opacity: .55; }
.answers small { display: block; } .answers b { font-weight: 700; } .slip .acts { flex-wrap: wrap; gap: 6px; margin-top: 8px; } .post .btn { padding: 6px 12px; }
.p-yellow { --paper: #ffec8a; } .p-pink { --paper: #ffc4d6; } .p-blue { --paper: #bfe3ff; } .p-green { --paper: #cdeeb4; } .p-orange { --paper: #ffd2a1; } .p-white { --paper: #fffdf6; }
:host([data-paper=white]) .slip[data-auto="1"] { --paper: #fffdf6; } :host([data-paper=yellow]) .slip[data-auto="1"] { --paper: #ffec8a; } :host([data-paper=kraft]) .slip[data-auto="1"] { --paper: #e2c08f; }
:host([data-paper=lines]) .slip { background: repeating-linear-gradient(transparent 0 23px, #4a7fb540 23px 24px), var(--paper); } :host([data-paper=lines]) .slip[data-auto="1"] { --paper: #fffdf6; }
:host([data-board=white]) .wall { border: 6px solid #b9bfc4; border-radius: 8px; background: linear-gradient(115deg, #fff 40%, #f0f4f6 55%, #fff 70%); box-shadow: 0 2px 6px #0004; color: #23282c; }
:host([data-board=chalk]) .wall { border-color: #8a6239; background: radial-gradient(90% 60% at 30% 20%, #ffffff14, transparent), #2c3f38; color: #f2f0e6; }
:host([data-board=chalk]) .wall h2, :host([data-board=slate]) .wall h2 { padding: 0; background: none; box-shadow: none; color: #f2f0e6; } :host([data-board=chalk]) .wall h2 button, :host([data-board=slate]) .wall h2 button { color: #f2f0e6; }
:host([data-board=felt]) .wall { border-color: #3b342e; background: radial-gradient(#0000001f 1px, transparent 1.5px) 0 0 / 5px 5px, color-mix(in srgb, var(--po) 82%, #000); color: #fff; }
:host([data-board=wood]) .wall { border-color: #5a3c22; background: repeating-linear-gradient(90deg, #0003 0 2px, transparent 2px 84px), repeating-linear-gradient(90deg, #ffffff0d 0 7px, transparent 7px 19px), #8d6440; color: #fff7ea; }
:host([data-board=slate]) .wall { border: 0; border-radius: 14px; background: #23272b; color: #f2f0e6; }
:host([data-board=line]) .wall { border: 0; background: none; box-shadow: none; color: inherit; }
:host([data-board=line]) .slips { background: linear-gradient(#8d7a63, #8d7a63) 0 14px / 100% 2px no-repeat; }
:host([data-hand=pen]) .slip :is(span, b), :host([data-hand=pen]) .wall h2 span { font-family: "Bradley Hand", "Segoe Print", "Noteworthy", "Comic Sans MS", cursive; }
@media (forced-colors: active) { .slip { border: 1px solid; } }
.papers label { width: 44px; justify-content: center; background: var(--paper, none); color: #2b2620; } .papers label:has(:checked) { background: var(--paper, var(--po)); color: #2b2620; outline: 3px solid var(--po-text); outline-offset: 2px; } .papers .p-auto { width: auto; color: inherit; } .papers .p-auto:has(:checked) { color: var(--on, #fff); }
.when { display: flex; gap: 10px; padding: 6px 0; overflow-wrap: anywhere; }
.when > small { flex: none; width: 6.5em; padding-top: 2px; }
.plan, .mail { margin-top: 10px; padding: 4px 12px 12px; border: 1px solid var(--line); border-radius: 12px; }
.plan .btn { margin-top: 8px; }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; }
summary::before { content: "▸"; margin-right: 8px; }
details[open] > summary::before { content: "▾"; }
.cal { display: flex; align-items: center; }
.cal label.check { flex: 1; min-width: 0; }
.cal input[type=color] { flex: none; width: 44px; height: 36px; border: 0; background: none; }
#hall { width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; border-radius: 0; background: var(--primary-background-color, #f4f4f4); overflow-y: auto; }
.hall { min-height: 100%; padding: 20px max(20px, env(safe-area-inset-right)) 20px max(20px, env(safe-area-inset-left)); font-size: 1.15rem; }
.hall .top { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 24px; margin-bottom: 14px; }
.hall .top .clock { font-size: clamp(3rem, 9vw, 6rem); line-height: 1; font-weight: 300; font-variant-numeric: tabular-nums; }
.hall .sky { flex: 1; padding: 0; font-size: 1.2rem; }
.hall small, .hall .sub { font-size: 1rem; }
.hall .top .x { opacity: .5; }
#hall.night { --primary-background-color: #000; --card: #0c0c0c; --line: #222; --primary-text-color: #9a8f86; --secondary-text-color: #6f6862; --po: #5e2a1e; color: #9a8f86; color-scheme: dark; }
#hall.night .tonight { color: #c9b5ab; }
#toast { position: fixed; inset: auto; left: 50%; bottom: 88px; transform: translateX(-50%); margin: 0; padding: 12px 18px; border: 0; border-radius: 12px; background: #222; color: #fff; z-index: 9; width: max-content; max-width: 90vw; }
#toast:empty { display: none; }
`;

/** Fælles for siden og kortet: forbindelsen, teksterne og knapperne. */
class Plain extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${CSS}${GAME_CSS}${lookCss("--po")}</style><div id="main"></div><dialog id="hall"><div class="hall"></div></dialog><dialog id="box"></dialog><div id="toast" role="status" popover="manual"></div><div id="cheer" role="status" popover="manual"></div>`;
    this.main = this.shadowRoot.getElementById("main");
    this.dialog = this.shadowRoot.getElementById("box");
    this.shadowRoot.addEventListener("click", (e) => {
      const el = e.target.closest("[data-act]");
      if (el) this.act(el.dataset.act, el.dataset, el);
    });
    this.shadowRoot.addEventListener("submit", (e) => {
      e.preventDefault();
      if (this.onSave) this.onSave(new FormData(e.target), e.target);
    });
    this.dialog.addEventListener("close", () => {
      this.onSave = null;
    });
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this.connect();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this.connect();
  }

  disconnectedCallback() {
    if (this.link) this.link.removeEventListener("ready", this.reopen);
    this.link = null;
    this.hangUp();
  }

  hangUp() {
    clearTimeout(this.retry);
    if (this.stop) this.stop.then((stop) => stop()).catch(() => {});
    this.stop = null;
  }

  /** Efter en genstart er Home Assistant klar, før PostMate er det. Derfor åbner siden selv igen. */
  reopen = () => {
    this.hangUp();
    this.connect();
  };

  connect() {
    if (!this._hass || !this.isConnected || this.stop) return;
    wear(this, "postmate", this._hass, (look) => {
      dress(this, look, "--po");
      const plain = !look.board || look.board === "app";
      const pin = { white: "magnet", chalk: "magnet", slate: "magnet", line: "clip" }[look.board];
      for (const [key, value] of [["board", look.board], ["pin", plain ? "" : look.pin || pin], ["paper", look.paper], ["hand", plain ? "" : look.hand]]) {
        if (value && !(key !== "board" && plain)) this.dataset[key] = value;
        else delete this.dataset[key];
      }
    });
    this.draw();
    if (!this.link) {
      this.link = this._hass.connection;
      this.link.addEventListener("ready", this.reopen);
    }
    const stop = (this.stop = follow(this.link, (data) => {
      const before = this.data;
      this.data = data;
      this.draw();
      this.watch(before);
      // Et åbent vindue med aftensmaden følger med, men ikke mens man skriver
      this.followCase();
      this.followList();
      const open = this.dialog.open && this.dialog.querySelector("#dinner");
      const wish = open && open.querySelector("[name=wish]");
      if (open && !(wish && (wish.value || this.shadowRoot.activeElement === wish))) this.showDinner(open.dataset.day);
    }, { type: "postmate/subscribe" }));
    stop.catch(() => {
      if (this.stop !== stop) return; // en nyere er i gang
      // Home Assistant er måske ved at starte
      this.stop = null;
      this.failed = true;
      this.draw();
      this.retry = setTimeout(() => this.connect(), 5000);
    });
  }

  get lang() {
    return (this._hass.language || "en").startsWith("da") ? 0 : 1;
  }

  t(key, values) {
    return esc(say(this.lang, key, values));
  }

  /** "I dag", "I morgen" eller "ons. 30. dec." for en dag som "2026-12-30" */
  dayName(day, weekday = "short") {
    const away = Math.round((Date.parse(day) - Date.parse(this.data.today)) / 864e5);
    if (away === 0 || away === 1) return say(this.lang, away ? "tomorrow" : "today");
    return this.date(day, { weekday });
  }

  date(day, more = {}) {
    return new Date(`${day}T12:00:00Z`).toLocaleDateString(this._hass.language || "en", { day: "numeric", month: "short", timeZone: "UTC", ...more });
  }

  /** Hjemmets tidszone, også når telefonen er på rejse. */
  zone() {
    const zone = this._hass.config && this._hass.config.time_zone;
    return zone ? { timeZone: zone } : {};
  }

  /** Som man selv har valgt i Home Assistant: 14.05 eller 2:05 PM */
  clock(at, zone = this.zone()) {
    const pick = (this._hass.locale || {}).time_format;
    const hours = pick === "12" ? { hourCycle: "h12" } : pick === "24" ? { hourCycle: "h23" } : {};
    return new Date(at).toLocaleTimeString(this._hass.language || "en", { hour: "numeric", minute: "2-digit", ...hours, ...zone });
  }

  /** "17:00" fra serveren, skrevet som resten af urene */
  at(time) {
    return time ? this.clock(`2000-01-01T${time === "24:00" ? "00:00" : time}:00Z`, { timeZone: "UTC" }) : "";
  }

  /** En besked nederst. Med en nøgle fra serveren kan det, der lige skete, fortrydes. */
  toast(text, undo) {
    if (undo) return void offerUndo(this._hass, "postmate", undo, text);
    const el = this.shadowRoot.getElementById("toast");
    el.textContent = text;
    if (el.showPopover && this.isConnected) {
      // Øverst, også over gangskærmen
      if (el.matches(":popover-open")) el.hidePopover();
      el.showPopover();
    }
    clearTimeout(this.toasting);
    this.toasting = setTimeout(() => {
      if (el.hidePopover && el.matches(":popover-open")) el.hidePopover();
      el.textContent = "";
    }, 3500);
  }

  /** En linje nederst i vinduet: "Henter …" eller det, der gik galt. */
  note(key) {
    const place = this.dialog.querySelector(".err");
    if (place) place.textContent = key ? say(this.lang, key) : "";
  }

  problem(err) {
    const code = `e_${(err && err.code) || "failed"}`;
    return say(this.lang, TEXT[code] ? code : "e_failed");
  }

  async do(action, data = {}) {
    try {
      const answer = (await this._hass.connection.sendMessagePromise({ type: "postmate/do", action, data })) || {};
      if (answer.undo && action.startsWith("remove_")) offerUndo(this._hass, "postmate", answer.undo);
      return answer;
    } catch (err) {
      const text = this.problem(err);
      const place = this.dialog.open && this.dialog.querySelector(".err");
      if (place) place.textContent = text;
      else this.toast(text);
      return null;
    }
  }

  open(html) {
    this.dialog.innerHTML = `<div class="box">${html}</div>`;
    this.onSave = null;
    if (!this.dialog.open && this.isConnected) this.dialog.showModal(); // siden kan være forladt imens
  }

  head(title) {
    return `<div class="head"><h2>${title}</h2><button class="x" type="button" data-act="close" aria-label="${this.t("close")}">✕</button></div>`;
  }

  /** Slet kræver to tryk på den samme knap. */
  armed(el) {
    if (el.dataset.armed) return true;
    el.dataset.armed = "1";
    const text = el.textContent;
    el.textContent = say(this.lang, "sure");
    setTimeout(() => {
      delete el.dataset.armed;
      el.textContent = text;
    }, 4000);
    return false;
  }

  // --- det, både siden, gangskærmen og kortet viser ---

  get admin() {
    return !!(this.data && this.data.admin);
  }

  /** Må bestemme point, priser og bonus. */
  get pays() {
    return this.grown && this.data.pays;
  }

  /** Klokken i huset som "14:05", så den kan sammenlignes med aftalerne. */
  hour() {
    return new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", ...this.zone() });
  }

  bins(what) {
    return what.map((w) => `<span class="bin">${wasteIcon(w)} ${esc(w)}</span>`).join("");
  }

  plus(day, n) {
    return new Date(Date.parse(day) + n * 864e5).toISOString().slice(0, 10);
  }

  /** Spandene, der skal ud i aften, og dem, der bliver tømt i dag. */
  tonight() {
    const { waste, today } = this.data;
    const at = (day) => waste.find((w) => w.day === day);
    const now = at(today);
    const next = at(this.plus(today, 1));
    return `${now ? `<div class="tonight calm"><div class="t"><b>${this.t("collected")}</b>${this.bins(now.what)}</div></div>` : ""}
      ${next ? `<div class="tonight ${next.out ? "calm" : ""}"><div class="t"><b>${next.out ? "✓ " : ""}${this.t(next.out ? "isOut" : "putOut")}</b>${this.bins(next.what)}</div><button class="btn" data-act="out" data-id="${esc(next.day)}" data-out="${next.out ? "" : "1"}">${this.t(next.out ? "undo" : "outNow")}</button></div>` : ""}`;
  }

  event(e) {
    const past = e.day === this.data.today && (e.to || e.from) && !e.all_day && (e.to || e.from) < this.hour();
    const more = [overlaps(e, this.data.events) ? this.t("overlap") : "", e.from && e.to ? say(this.lang, "until", { time: this.at(e.to) }) : "", e.place].filter(Boolean).join(" · ");
    return `<div class="ev ${past ? "past" : ""}"><i style="background:${esc(e.color)}"></i><span class="tm">${e.all_day ? "" : esc(e.from ? this.at(e.from) : `→ ${this.at(e.to)}`)}</span><div class="t"><b>${esc(e.title)}</b><small>${e.all_day ? this.t("allDay") : esc(more)}${e.all_day && e.place ? ` · ${esc(e.place)}` : ""}</small></div></div>`;
  }

  dayCard(day) {
    const rows = this.data.events.filter((e) => e.day === day);
    return `<section class="card"><h2><span>${esc(this.dayName(day))}</span><small>${esc(this.date(day, { weekday: "long" }))}</small></h2>${rows.map((e) => this.event(e)).join("") || `<p class="sub">${this.t("free")}</p>`}</section>`;
  }

  /** De næste dage samlet: aftaler og tømmedage under hinanden. */
  later() {
    const { events, waste, today, settings } = this.data;
    const days = Array.from({ length: Math.max(0, settings.days - 2) }, (_, i) => this.plus(today, i + 2));
    const rows = days.map((day) => {
      const list = events.filter((e) => e.day === day);
      const bin = waste.find((w) => w.day === day);
      if (!list.length && !bin) return "";
      return `<div class="when"><small>${esc(this.dayName(day))}</small><div>${bin ? this.bins(bin.what) : ""}${list.map((e) => `<div><span style="color:${esc(e.color)}">●</span> ${e.from ? `${esc(this.at(e.from))} ` : ""}${esc(e.title)}${overlaps(e, list) ? ` · ${esc(this.t("overlap"))}` : ""}</div>`).join("")}</div></div>`;
    }).join("");
    return `<section class="card"><h2><span>${this.t("later")}</span></h2>${rows || `<p class="sub">${this.t("quiet")}</p>`}</section>`;
  }

  hasWaste(s) {
    return s.waste.length || s.addresses.length || s.plans.length;
  }

  wasteCard() {
    const { waste, settings } = this.data;
    if (!this.hasWaste(settings)) return "";
    return `<section class="card"><h2><span>${this.t("waste")}</span>${this.admin && this.hall ? `<button data-act="trash" aria-label="${this.t("trash")}">✏️</button>` : ""}</h2>${waste.slice(0, 5).map((w) => `<div class="when"><small>${esc(this.dayName(w.day))}</small><div>${this.bins(w.what)}</div></div>`).join("") || `<p class="sub">${this.t("noWaste")}</p>`}</section>`;
  }

  /** "I morgen 10:00–12:30", eller den dag, den senest skal hentes. */
  expected(p) {
    if (p.status === "at_pickup_point") {
      const day = p.until ? this.dayName(p.until) : "";
      return day && say(this.lang, "collectBy", { day: /\d/.test(day) ? day : day.toLowerCase() });
    }
    if (p.status === "delivered" || !p.day || p.day < this.data.today) return "";
    return `${this.dayName(p.day)} ${this.at(p.from)}${p.to && p.to !== p.from ? `–${this.at(p.to)}` : ""}`.trim();
  }

  /** Navnet på den, pakken er til. */
  who(id) {
    return id ? String(((this._hass.states[id] || {}).attributes || {}).friendly_name || "") : "";
  }

  title(p) {
    return p.name || p.carrier || say(this.lang, "aParcel");
  }

  parcel(p) {
    const more = [p.name ? p.carrier : "", p.status === "at_pickup_point" ? p.place : "", this.expected(p)].filter(Boolean).join(" · ");
    const shown = !this.data.settings.hide || (this.shown && this.shown === p.id);
    return `<div class="hold"><button class="parcel" data-act="parcel" data-id="${esc(p.id)}"><span class="ico" aria-hidden="true">${ICONS[p.status]}</span><span class="t"><b>${esc(this.title(p))}${this.who(p.who) ? ` <span class="who">${esc(this.who(p.who))}</span>` : ""}</b><small class="${["at_pickup_point", "out_for_delivery"].includes(p.status) ? "now" : ""}">${this.t(`s_${p.status}`)}</small>${more ? `<small>${esc(more)}</small>` : ""}</span></button>
      ${p.code && p.status === "at_pickup_point" ? `<button class="btn" data-act="code" data-id="${esc(p.id)}">${shown ? `<span class="pin">${esc(p.code)}</span>` : `🔑 ${this.t("showCode")}`}</button>` : ""}${this.unpack(p)}</div>`;
  }

  /** "Hvad var der i?" Kun når en af apps'ene, der kan bruge svaret, er her. */
  unpack(p) {
    if (!(p.unpack || []).length) return "";
    const names = { filament: this.t("isFilament"), bottle: this.t("isBottle"), new: this.t("isNew") };
    return `<div class="unpack"><small>${this.t("unpack")}</small><div class="acts">${p.unpack.map((x) => `<button class="btn" data-act="unpack" data-id="${esc(p.id)}" data-url="${esc(x.url)}">${names[x.kind]}</button>`).join("")}<button class="btn" data-act="unpack" data-id="${esc(p.id)}">${this.t("isOther")}</button></div></div>`;
  }

  go(url) {
    history.pushState(null, "", url);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  parcelCard(add = true) {
    return `<section class="card"><h2><span>${this.t("parcels")}</span>${add ? `<button data-act="new-parcel" aria-label="${this.t("addParcel")}">＋</button>` : ""}</h2>${this.data.parcels.map((p) => this.parcel(p)).join("") || `<p class="sub">${this.t("noParcels")}</p>`}${this.returnRows()}</section>`;
  }

  /** Det, de andre Mate-apps har til i dag. Uden dem er der intet kort. */
  homeCard() {
    const { can_guests: guests, dinner } = this.data;
    const overview = this.data.overview.filter((r) => !dinner.length || r.id !== "menumate:dinner"); // den har sit eget kort
    if (!overview.length && !guests) return "";
    const rows = overview.map((r) => {
      const body = `<span class="ico" aria-hidden="true">${esc(r.icon)}</span><span class="t"><b>${esc(r.text)}</b>${r.note ? `<small>${esc(r.note)}</small>` : ""}</span>${r.when ? `<span class="tm">${esc(this.soon(r.when))}</span>` : ""}`;
      return r.url || r.entity ? `<button class="parcel ${r.level}" data-act="go" data-url="${esc(r.url)}" data-entity="${esc(r.entity)}">${body}</button>` : `<div class="parcel ${r.level}">${body}</div>`;
    });
    return `<section class="card"><h2><span>${this.t("home")}</span></h2>${rows.join("") || `<p class="sub">${this.t("homeQuiet")}</p>`}${guests ? `<div class="acts"><button class="btn" data-act="guests">🎉 ${this.t("guests")}</button></div>` : ""}</section>`;
  }

  /** Aftensmaden fra MenuMate, og hvem der laver den. Kun når det er slået til. */
  dinnerCard() {
    const [now, next] = this.data.dinner;
    if (!now) return "";
    const me = this.me();
    const cook = now.cook ? `👩‍🍳 ${now.who === me && me ? this.t("youCook") : this.t("cooks", { who: now.cook })}` : this.t("noCook");
    const when = now.start && !now.done ? ` · ${this.t("cookStart", { time: this.clock(now.start) })}` : "";
    const mine = me && now.who !== me && now.people.some((p) => this.sameName(p, me));
    return `<section class="card"><h2><span>🍽️ ${this.t("dinner")}</span></h2><button class="parcel" data-act="dinner" data-id="${esc(now.day)}"><span class="t"><b>${now.dish ? esc(now.dish) : this.t("noDish")}</b><small>${this.dinnerState(now) || `${cook}${when}`}</small></span></button>
      ${next ? `<p class="sub">${esc(this.dayName(next.day))}: ${esc(next.dish)}${next.cook ? ` (${esc(next.cook)})` : ""}</p>` : ""}
      ${now.done ? "" : `<div class="acts">${mine ? `<button class="btn go" data-act="cook" data-id="${esc(now.day)}" data-who="${esc(now.people.find((p) => this.sameName(p, me)))}">🙋 ${this.t("iCook")}</button>` : ""}<button class="btn" data-act="dinner" data-id="${esc(now.day)}">${this.t("dinnerChange")}</button></div>`}</section>`;
  }

  dinnerState(row) {
    return row.state === "busy" ? `⏳ ${this.t("dinnerBusy")}` : row.state === "failed" ? `⚠️ ${this.t("dinnerFailed")}` : "";
  }

  /** "Anna" i MenuMate er "Anna Jensen" i Home Assistant. Serveren regner på samme måde. */
  sameName(name, person) {
    const state = this._hass.states[person];
    const [a, b] = [name, (state && state.attributes.friendly_name) || ""].map((x) => String(x).toLowerCase().split(/\s+/).filter(Boolean));
    return a.length > 0 && b.length > 0 && (a.join(" ") === b.join(" ") || (a[0] === b[0] && (a.length === 1 || b.length === 1)));
  }

  /** Én dags aftensmad: hvem laver den, og hvad skal den være? */
  showDinner(day) {
    const rows = this.data.dinner;
    const row = rows.find((r) => r.day === day) || rows[0];
    if (!row) return;
    const locked = this.data.settings.dinner_own && row.who && row.who !== this.me();
    const busy = row.state === "busy" || row.busy;
    const seg = (act, id, on, text, more = "") => `<button type="button" class="chip" data-act="${act}" data-id="${esc(id)}" ${more} aria-pressed="${on}">${esc(text)}</button>`;
    this.open(`${this.head(`🍽️ ${this.t("dinner")}`)}<div id="dinner" data-day="${esc(row.day)}">
      ${rows.length > 1 ? `<div class="chips">${rows.map((r) => seg("dinner", r.day, r === row, this.dayName(r.day))).join("")}</div>` : ""}
      <h3>${row.dish ? esc(row.dish) : this.t("noDish")}</h3>${row.minutes ? `<p class="sub">${this.t("minutes", { n: row.minutes })}</p>` : ""}
      <h3>👩‍🍳 ${this.t("whoCooks")}</h3><div class="chips">${row.people.map((p) => seg("cook", row.day, p === row.cook, p, `data-who="${esc(p)}"`)).join("")}${seg("cook", row.day, !row.cook, say(this.lang, "noPick"), 'data-who=""')}</div>
      ${row.done ? `<p>✓ ${this.t("dinnerDone")}</p>` : !row.can_change ? (row.dish ? `<p class="sub">${this.t("dinnerLeft")}</p>` : `<p class="sub">${this.t("dinnerPlan")}</p>`) : locked ? `<p class="sub">🔒 ${this.t("onlyCook", { who: row.cook })}</p>` : `<h3>${this.t("otherDish")}</h3>
      ${row.state ? `<p role="status">${this.dinnerState(row)}</p>` : ""}
      ${row.options.length ? `<div class="ways">${row.options.map((o) => `<button type="button" data-act="dish" data-id="${esc(row.day)}" data-dish="${esc(o.dish)}" ${busy ? "disabled" : ""}><i aria-hidden="true">🍲</i><span>${esc(o.dish)}</span><small>${this.t("minutes", { n: o.minutes })}</small></button>`).join("")}</div>` : ""}
      <form><label>${this.t("wishDish")}<input name="wish" maxlength="200" placeholder="${this.t("wishEx")}" autocomplete="off"></label><small>${this.t("wishHint")}</small><div class="acts"><button class="btn go" ${busy ? "disabled" : ""}>✨ ${this.t("findDish")}</button></div></form>`}
      <p class="err" role="alert"></p></div>`);
    this.onSave = async (data) => {
      if (await this.do("dinner", { day: row.day, wish: data.get("wish") })) this.toast(say(this.lang, "dinnerBusy"));
    };
  }

  /** Klokkeslæt i dag, ellers også dagen. */
  soon(iso) {
    const at = new Date(iso);
    const day = at.toLocaleDateString("sv", this.zone());
    return `${day === this.data.today ? "" : `${this.dayName(day)} `}${this.clock(at)}`;
  }

  /** Papir, nål og hældning på en seddel. De følger sedlen, så den ikke flytter sig. Samme person, samme farve. */
  slip(id, who = "", color = "") {
    const sum = (text) => [...text].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 9973, 7);
    const n = sum(id);
    const names = ["yellow", "blue", "pink", "green", "orange"];
    const auto = names[(who ? sum(who) : n) % 5];
    const paper = { yellow: "#ffec8a", blue: "#bfe3ff", pink: "#ffc4d6", green: "#cdeeb4", orange: "#ffd2a1", white: "#fffdf6" }[color || auto];
    const pin = ["#d43c2f", "#2f7fd4", "#2e9c56", "#e0a21a", "#8a4bc0"][n % 5];
    return `style="--lean:${((n % 7) - 3) * 0.6}deg;--pin:${pin};${color || !["white", "yellow", "kraft", "lines"].includes(this.dataset.paper) ? `--paper:${paper}` : ""}" data-auto="${color ? "" : 1}"`;
  }

  /** Hvem der har svaret, hvem der mangler, og knapper til en selv. */
  replies(n) {
    if (n.vote) return this.voteBox(n);
    const { to = [], choices = [], replies = {}, ask, by } = n;
    const from = this.who(by) ? `<small>${this.t("from", { who: this.who(by) })}</small>` : "";
    if (!to.length) return from;
    if (!ask) return `<small>${[this.who(by) && this.t("from", { who: this.who(by) }), this.t("forWho", { who: to.map((x) => this.who(x)).join(", ") })].filter(Boolean).join(" · ")}</small>`;
    const me = this.me();
    const waits = to.filter((x) => !replies[x]);
    const mine = waits.includes(me) || (!to.includes(me) && !me && waits.length);
    return `${from}<div class="answers">${to.map((x) => `<small>${replies[x] ? "✓" : "⏳"} <b>${esc(this.who(x) || "?")}</b>${replies[x] ? `: ${esc(replies[x])}` : ` ${this.t("waiting")}`}</small>`).join("")}</div>${waits.length ? `<div class="acts">${mine && waits.length === 1 ? choices.map((c) => `<button class="btn" data-act="answer" data-id="${esc(n.id)}" data-who="${esc(waits.includes(me) ? me : waits[0])}" data-text="${esc(c)}">${esc(c)}</button>`).join("") : ""}${mine ? `<button class="btn" data-act="reply" data-id="${esc(n.id)}">${this.t("reply")}</button>` : `<button class="btn" data-act="ask-again" data-id="${esc(n.id)}">${this.t("askAgain")}</button>`}</div>` : ""}`;
  }

  replyForm(id) {
    const n = this.data.notes.find((x) => x.id === id);
    if (!n) return;
    if (n.vote) return void (n.closed || this.voteForm(n));
    const waits = n.to.filter((x) => !n.replies[x]);
    const people = waits.length ? waits : n.to;
    const me = people.includes(this.me()) ? this.me() : people[0];
    this.open(`${this.head(this.t("reply"))}<p style="white-space:pre-line;overflow-wrap:anywhere">${esc(n.text)}</p><form>${people.length > 1 ? `<label>👤 ${this.t("whoReplies")}<select name="who">${this.options(people.map((x) => [x, this.who(x) || x]), me)}</select></label>` : `<input type="hidden" name="who" value="${esc(people[0])}">`}
      ${n.choices.length ? `<div class="acts">${n.choices.map((c) => `<button class="btn go" type="button" data-act="answer" data-id="${esc(id)}" data-text="${esc(c)}">${esc(c)}</button>`).join("")}</div>` : ""}<label>${this.t("ownReply")}<textarea name="text" rows="2" maxlength="300" required></textarea></label><p class="err" role="alert"></p><div class="acts"><button class="btn">${this.t("send")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("answer", { id, who: data.get("who"), text: data.get("text") })) this.dialog.close();
    };
  }

  noteCard() {
    return `<section class="card wall"><h2><span>${this.t("notes")}</span><button data-act="new-note" aria-label="${this.t("addNote")}">＋</button></h2>${this.data.notes.length ? `<div class="slips">${this.data.notes.map((n) => `<div class="post slip" ${this.slip(n.id, "", n.color)}><span>${esc(n.text)}${this.replies(n)}</span><button class="x" data-act="remove_note" data-id="${esc(n.id)}" aria-label="${this.t("done")}">✓</button></div>`).join("")}</div>` : `<p class="sub">${this.t("noNotes")}</p>`}${this.people().length > 1 || this.grown ? `<div class="acts">${this.people().length > 1 ? `<button class="btn" data-act="new-vote">🗳️ ${this.t("newVote")}</button>` : ""}${this.grown ? `<button class="btn" data-act="sitter">🧸 ${this.t("sitter")}</button>` : ""}</div>` : ""}<div class="acts"><button class="btn" data-act="gifts">💡 ${this.t("gifts")}</button>${this.people().length ? `<button class="btn" data-act="sick">🤒 ${this.t("sick")}</button>` : ""}${this.data.pets.length ? "" : `<button class="btn" data-act="pets">🐾 ${this.t("addPet")}</button>`}</div>${this.data.birthdays.length ? "" : `<div class="acts"><button class="btn" data-act="birthday">🎂 ${this.t("addBirthday")}</button></div>`}${this.data.lessons.length || !this.people().length ? "" : `<div class="acts"><button class="btn" data-act="lessons">🎒 ${this.t("addSchool")}</button></div>`}${this.data.rides.length || !this.people().length ? "" : `<div class="acts"><button class="btn" data-act="rides">🚗 ${this.t("addRides")}</button></div>`}${this.data.pills.length || !this.people().length || !this.grown ? "" : `<div class="acts"><button class="btn" data-act="pills">💊 ${this.t("addPills")}</button></div>`}${this.data.lists.length ? "" : `<div class="acts"><button class="btn" data-act="new-list">🗒️ ${this.t("addList")}</button></div>`}${this.data.cases.length ? "" : `<div class="acts"><button class="btn" data-act="cases">🧳 ${this.t("addCases")}</button></div>`}</section>`;
  }

  people() {
    return Object.values(this._hass.states).filter((s) => s.entity_id.startsWith("person.")).map((s) => [s.entity_id, String(s.attributes.friendly_name || s.entity_id)]).sort((a, b) => a[1].localeCompare(b[1]));
  }

  /** Den person i huset, der er logget ind her. */
  me() {
    const mine = Object.values(this._hass.states).find((s) => s.entity_id.startsWith("person.") && s.attributes.user_id && s.attributes.user_id === (this._hass.user || {}).id);
    return mine ? mine.entity_id : "";
  }

  options(rows, chosen) {
    return rows.map(([v, name]) => `<option value="${esc(v)}" ${v === chosen ? "selected" : ""}>${esc(name)}</option>`).join("");
  }

  personSelect(name, chosen) {
    const rows = this.people();
    if (chosen && !rows.some(([id]) => id === chosen)) rows.push([chosen, chosen]);
    return rows.length ? `<label>👤 ${this.t("who")}<select name="${name}">${this.options([["", say(this.lang, "everyone")], ...rows], chosen || "")}</select></label>` : "";
  }

  // --- opgaver ---

  /** Dem, der skal gøre det nu. Går den på skift, er det kun den første. */
  turn(task) {
    return task.turn ? task.who.slice(0, 1) : task.who;
  }

  /** "Senest i morgen", "Skulle være lavet 3. dec." */
  dueText(task) {
    if (task.done || !task.day) return "";
    if (task.time === "now" && task.day === this.data.today) return `⚡ ${this.t("now")}`;
    const day = this.when(task.day, task.time);
    return this.t(this.isLate(task) ? "taskLate" : "taskDue", { day });
  }

  isLate({ day, time }) {
    const { today } = this.data;
    return day < today || (day === today && !!time && time !== "now" && time < this.hour());
  }

  /** "i dag kl. 17:30" midt i en sætning */
  when(day, time) {
    const name = day < this.data.today ? this.date(day) : this.low(day);
    return time && time !== "now" ? say(this.lang, "atTime", { day: name, time: this.at(time) }) : name;
  }

  /** Nu, en dag, eventuelt med klokkeslæt, eller lige meget. Fælles for opgaver og køb. */
  moment(day, time) {
    const { today } = this.data;
    const now = time === "now";
    const days = [["now", `⚡ ${say(this.lang, "now")}`], ["", say(this.lang, "noDay")], [today, say(this.lang, "today")], [this.plus(today, 1), say(this.lang, "tomorrow")]];
    const other = !now && day && !days.some(([d]) => d === day);
    return `<div class="pails">${days.map(([d, name]) => `<label><input type="radio" name="quick" value="${d}" ${(now ? "now" : day || "") === d ? "checked" : ""}>${esc(name)}</label>`).join("")}<label><input type="radio" name="quick" value="-" ${other ? "checked" : ""}>${this.t("otherDay")}</label></div>
      <div id="day" hidden><input type="date" name="day" aria-label="${this.t("deadline")}" value="${esc(now ? today : day || today)}"></div>
      <label id="clock" hidden>🕐 ${this.t("clock")}<input type="time" name="time" value="${esc(now ? "" : time)}"></label>`;
  }

  /** Vis dagen og klokkeslættet, når de kan bruges. */
  fitMoment(form) {
    const data = new FormData(form);
    const quick = data.get("quick");
    form.querySelector("#day").hidden = quick !== "-";
    form.querySelector("#clock").hidden = quick === "now" || (!quick && !data.get("every"));
  }

  readMoment(data) {
    const quick = data.get("quick");
    if (quick === "now") return { day: "", time: "now" };
    const day = quick === "-" ? data.get("day") : quick || "";
    return { day, time: day || data.get("every") ? data.get("time") || "" : "" };
  }

  /** "i morgen" midt i en sætning */
  low(day) {
    const name = this.dayName(day);
    return /\d/.test(name) ? name : name.toLowerCase();
  }

  task(task) {
    const names = this.turn(task).map((x) => this.who(x)).filter(Boolean);
    const did = task.done && this.who((task.last || {}).by);
    const more = [did ? this.t("doneBy", { who: did }) : "", task.status === "doing" ? this.t("t_doing") : "", task.every ? `🔁 ${this.t(`r_${task.every}`)}` : "", this.taskPrice(task), this.waitsFor(task) && `⏳ ${this.waitsFor(task)}`].filter(Boolean).join(" · ");
    const due = this.dueText(task);
    return `<div class="task slip ${task.status}" ${this.slip(task.id, this.turn(task)[0])}><button class="tick" data-act="${task.done ? "task-open" : "task-done"}" data-id="${esc(task.id)}" aria-label="${this.t(task.done ? "t_reopen" : "t_finish", { text: task.text })}"><i aria-hidden="true">✓</i></button>
      <button class="open" data-act="task" data-id="${esc(task.id)}"><b>${task.high ? "❗ " : ""}${esc(task.text)}${names.map((x) => ` <span class="who">${esc(x)}</span>`).join("")}</b>${due ? `<small class="${this.isLate(task) || task.time === "now" ? "late" : ""}">${due}</small>` : ""}${more ? `<small>${more}</small>` : ""}${this.said(task)}</button></div>`;
  }

  /** Noten og de seneste kommentarer, så man ser dem uden at åbne opgaven. */
  said({ note, words }) {
    const last = words.slice(-2);
    const older = words.length - last.length;
    return `${note ? `<span class="said">📝 ${esc(note)}</span>` : ""}${older ? `<small>💬 ${this.t(older === 1 ? "wordOlder" : "wordsOlder", { n: older })}</small>` : ""}${last.map((w) => `<span class="said">💬 ${this.who(w.by) ? `<strong>${esc(this.who(w.by))}:</strong> ` : ""}${esc(w.text)}</span>`).join("")}`;
  }

  /** Alle, ens egne eller kun dem, ingen har taget. */
  chosen() {
    const me = this.me();
    const pick = this.picked || "";
    return this.data.tasks.filter((x) => !pick || (pick === "me" ? this.turn(x).includes(me) : pick === "free" ? !x.who.length : this.turn(x).includes(pick)));
  }

  taskCard(max = 7) {
    const { today } = this.data;
    const all = this.data.tasks.filter((x) => !x.done || x.done === today);
    const still = all.filter((x) => !x.done).length;
    const rows = all.slice(0, max);
    const ideas = [1, 2, 3, 4].map((n) => `<button class="btn" data-act="new-task" data-text="${this.t(`idea${n}`)}">${this.t(`idea${n}`)}</button>`).join("");
    return `<section class="card wall"><h2><span>${this.t("tasks")}${still ? ` <small>${still}</small>` : ""}</span><button data-act="new-task" aria-label="${this.t("addTask")}">＋</button></h2>${rows.length ? `<div class="slips">${rows.map((x) => this.task(x)).join("")}</div>` : `<p class="sub">${this.t(this.data.tasks.length ? "allDone" : "noTasks")}</p>${this.data.tasks.length ? "" : `<div class="acts">${ideas}</div>`}`}${this.data.tasks.length ? `<div class="acts"><button class="btn" data-act="tasks">${this.t("allTasks")}</button></div>` : ""}</section>`;
  }

  /** Tavlen: ikke startet, i gang og lavet ved siden af hinanden, eller under hinanden på en telefon. */
  lanes() {
    const rows = this.chosen();
    const pick = this.picked || "";
    const me = this.me();
    const others = this.people().filter(([id]) => id !== me && this.data.tasks.some((x) => x.who.includes(id)));
    const tabs = [["", say(this.lang, "all")], ...(me ? [["me", say(this.lang, "mine")]] : []), ...others, ...(this.data.tasks.some((x) => !x.who.length) ? [["free", say(this.lang, "nobody")]] : [])];
    return `${this.data.away ? `<p class="sub">🧳 ${this.t("tasksPaused")}</p>` : ""}${this.grown ? `<div class="acts" style="margin-bottom:12px"><button class="btn" data-act="packs">📋 ${this.t("packs")}</button>${this.pays ? `<button class="btn" data-act="machines">🧺 ${this.t("machines")}</button>` : ""}</div>` : ""}<div class="tabs" role="group" aria-label="${this.t("show")}">${tabs.map(([id, name]) => `<button data-act="pick" data-id="${esc(id)}" aria-pressed="${pick === id}">${esc(name)}</button>`).join("")}<button class="btn go" data-act="new-task">＋ ${this.t("addTask")}</button></div>
      <div class="lanes">${["open", "doing", "done"].map((status) => {
        const list = rows.filter((x) => x.status === status);
        return `<section class="card wall"><h2><span>${this.t(`t_${status}`)} <small>${list.length || ""}</small></span></h2>${list.length ? `<div class="slips">${list.slice(0, status === "done" ? 30 : 300).map((x) => this.task(x)).join("")}</div>` : `<p class="sub">${this.t(`l_${status}`)}</p>`}</section>`;
      }).join("")}</div>${this.gameCard()}`;
  }

  /** Krydset. Den, der gentages, fortæller, hvornår den kommer igen. */
  async finish(id) {
    const did = await this.do("move_task", { id, status: "done" });
    if (!did) return false;
    const task = this.data.tasks.find((x) => x.id === id);
    if (!task || !task.every) this.toast(say(this.lang, "wellDone"), did.undo);
    else this.toast(say(this.lang, "nextTime", { day: this.low(task.day) }), did.undo);
    return true;
  }

  showTask(id) {
    const task = this.data.tasks.find((x) => x.id === id);
    if (!task) return;
    const { last, words } = task;
    const people = task.who.map((x) => this.who(x)).filter(Boolean);
    const facts = [people.length ? `👤 ${this.t(task.turn ? "turnOf" : "forWho", { who: people.join(task.turn ? " → " : ", ") })}` : `👤 ${this.t("forAll")}`, this.dueText(task) && `📅 ${this.dueText(task)}`, task.every && `🔁 ${this.t(`r_${task.every}`)}`, this.taskPrice(task), ...this.players().filter((x) => (task.own || {})[x] !== undefined).map((x) => `👤 ${this.t("ownGets", { who: this.who(x) || x, n: this.num(task.own[x]) })}`), this.waitsFor(task) && `⏳ ${this.waitsFor(task)}`, this.who(task.by) && `✍️ ${this.t("from", { who: this.who(task.by) })}`, last && `✓ ${this.t(this.who(last.by) ? "lastBy" : "lastDone", { who: this.who(last.by), day: this.low(last.day) })}`].filter(Boolean);
    const me = this.me();
    this.open(`${this.head(`${task.high ? "❗ " : ""}${esc(task.text)}`)}<div class="facts">${facts.join("<br>")}</div>${task.note ? `<p style="white-space:pre-line;overflow-wrap:anywhere">${esc(task.note)}</p>` : ""}
      <div class="tabs" role="group" aria-label="${this.t("status")}" style="margin-top:12px">${["open", "doing", "done"].map((s) => `<button data-act="task-to" data-id="${esc(id)}" data-to="${s}" aria-pressed="${task.status === s}">${this.t(`t_${s}`)}</button>`).join("")}</div>
      <div class="acts">${me && !task.who.includes(me) && !task.done ? `<button class="btn go" data-act="take-task" data-id="${esc(id)}">🙋 ${this.t("take")}</button>` : ""}${last && last.before ? `<button class="btn" data-act="undo-task" data-id="${esc(id)}">↩︎ ${this.t("notDone")}</button>` : ""}<button class="btn" data-act="edit-task" data-id="${esc(id)}">${this.t("edit")}</button><button class="btn bad" data-act="remove_task" data-id="${esc(id)}">${this.t("remove")}</button></div>
      <div class="words">${words.map((w) => `<p><small>${esc([this.who(w.by), this.dayName(w.day)].filter(Boolean).join(" · "))}</small>${esc(w.text)}</p>`).join("")}</div>
      <form><label>💬 ${this.t("word")}<textarea name="word" rows="2" maxlength="500" required></textarea></label><p class="err" role="alert"></p><div class="acts"><button class="btn">${this.t("send")}</button></div></form>`);
    this.onSave = async (data) => {
      if (await this.do("task_word", { id, text: data.get("word") })) this.showTask(id);
    };
  }

  taskForm(task) {
    const isNew = !task.id;
    const who = task.who || [];
    const known = this.people();
    who.filter((x) => !known.some(([id]) => id === x)).forEach((x) => known.push([x, x]));
    this.open(`${this.head(this.t(isNew ? "addTask" : "editTask"))}<form>
      <label>${this.t("task")}<textarea name="text" rows="2" maxlength="${isNew ? 3000 : 200}" required placeholder="${this.t("taskFor")}">${esc(task.text || "")}</textarea></label>${isNew ? `<small>${this.t("taskLines")}</small>` : ""}
      ${known.length ? `<h3>👤 ${this.t("whoDoes")}</h3><div class="pails">${known.map(([id, name]) => `<label><input type="checkbox" name="who" value="${esc(id)}" ${who.includes(id) ? "checked" : ""}>${esc(name)}</label>`).join("")}</div><small>${this.t("whoHint")}</small>` : ""}
      <h3>📅 ${this.t("deadline")}</h3>${this.moment(task.day || "", task.time || "")}
      <label>🔁 ${this.t("repeat")}<select name="every">${this.options([["", say(this.lang, "never")], ...["day", "week", "weeks", "month"].map((x) => [x, say(this.lang, `r_${x}`)])], task.every || "")}</select></label>
      <label class="check" id="turn" hidden><input type="checkbox" name="turn" ${task.turn ? "checked" : ""}>${this.t("takeTurns")}</label>
      <label class="check"><input type="checkbox" name="high" ${task.high ? "checked" : ""}>❗ ${this.t("important")}</label>
      ${this.taskPay(task)}
      <details ${task.note ? "open" : ""}><summary>${this.t("details")}</summary><textarea name="note" rows="3" maxlength="1000" aria-label="${this.t("details")}">${esc(task.note || "")}</textarea></details>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    const fit = () => {
      const data = new FormData(form);
      this.fitMoment(form);
      form.querySelector("#turn").hidden = !data.get("every") || data.getAll("who").length < 2;
    };
    form.addEventListener("input", fit);
    fit();
    this.onSave = async (data) => {
      // Rækkefølgen i turnusen bliver, som den var
      const on = data.getAll("who");
      const people = [...who.filter((x) => on.includes(x)), ...on.filter((x) => !who.includes(x))];
      const saved = { id: task.id || "", text: data.get("text"), note: data.get("note"), who: people, ...this.readMoment(data), every: data.get("every"), turn: data.has("turn") && people.length > 1, high: data.has("high"), ...(data.has("stars") && { own: this.readOwn(data), stars: data.get("stars"), xp: data.get("xp") }) };
      if (await this.do("task", { task: saved })) this.dialog.close();
    };
  }

  sky() {
    const w = this.data.weather;
    const rain = w && w.rain ? (Date.parse(w.rain) - Date.now() < 9e5 ? this.t("raining") : this.t("rain", { time: this.clock(w.rain) })) : "";
    const warm = w && typeof w.temperature === "number" ? `${Math.round(w.temperature)}${w.unit || "°"}` : "";
    return `<div class="sky"><b>${esc(this.date(this.data.today, { weekday: "long", month: "long" }))}</b>${w ? `<span>${SKY[w.state] || ""} ${esc(warm)}</span>` : ""}${rain ? `<span>☔ ${rain}</span>` : ""}</div>`;
  }

  board() {
    const { today, settings, late } = this.data;
    const set = settings.calendars.length;
    const start = !set && !this.hasWaste(settings);
    return `${this.tonight()}${late.length ? `<p class="sub">⚠️ ${this.t("late", { names: late.map((id) => id === "bins" ? say(this.lang, "waste") : ((this._hass.states[id] || {}).attributes || {}).friendly_name || id).join(", ") })}</p>` : ""}
      <div class="board">${start ? `<section class="card"><h2><span>📅 ${this.t("today")}</span></h2><p>${this.t(this.admin ? "start" : "askAdmin")}</p>${this.admin ? `<div class="acts"><button class="btn go" data-act="settings">${this.t("choose")}</button>${this.hall ? `<button class="btn" data-act="trash">🗑️ ${this.t("trash")}</button>` : ""}</div>` : ""}</section>` : ""}
        ${set ? this.dayCard(today) + (settings.days > 1 ? this.dayCard(this.plus(today, 1)) : "") : ""}${this.sickCard()}${this.pillCard()}${this.petCard()}${this.dinnerCard()}${this.rideCard()}${this.schoolCard()}${this.caseCard()}${this.homeCard()}${this.listCard()}${this.data.settings.tasks ? this.taskCard() + this.gameCard() : ""}${this.parcelCard()}${this.noteCard()}${this.birthdayCard()}${set && settings.days > 2 ? this.later() : ""}${this.wasteCard()}</div>`;
  }

  // --- tryk, som alle tre har ---

  act(act, data, el) {
    const { id } = data;
    if (act === "close") this.dialog.close();
    else if (act === "out") this.do("out", { day: id, out: !!data.out });
    else if (act === "go" && data.url) this.go(data.url);
    else if (act === "go") this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: data.entity } }));
    else if (act === "new-task") this.taskForm({ text: data.text || "", who: [] });
    else if (act === "reply") this.replyForm(id);
    else if (act === "dinner") this.showDinner(id);
    else if (act === "cook") this.do("dinner", { day: id, cook: data.who }).then((ok) => ok && this.dialog.open && this.showDinner(id));
    else if (act === "dish") this.do("dinner", { day: id, dish: data.dish }).then((ok) => ok && this.toast(say(this.lang, "dinnerBusy")));
    else if (act === "answer") {
      const form = el.closest("form");
      this.do("answer", { id, who: data.who || (form && new FormData(form).get("who")), text: data.text }).then((ok) => {
        if (!ok) return;
        if (this.dialog.open) this.dialog.close();
        this.toast(say(this.lang, "replySent"));
      });
    } else if (act === "ask-again") this.do("ask_again", { id }).then((ok) => ok && this.toast(say(this.lang, "askedAgain")));
    else if (act === "task") this.showTask(id);
    else if (act === "task-done") {
      el.disabled = true; // to hurtige tryk er ét
      this.finish(id).then((ok) => ok || (el.disabled = false));
    } else if (act === "task-open") this.do("move_task", { id, status: "open" });
    else if (act === "task-to") (data.to === "done" ? this.finish(id) : this.do("move_task", { id, status: data.to })).then((ok) => ok && (data.to === "done" ? this.dialog.close() : this.showTask(id)));
    else if (act === "take-task") this.do("take_task", { id }).then((ok) => ok && this.showTask(id));
    else if (act === "undo-task") this.do("undo_task", { id }).then((ok) => ok && this.showTask(id));
    else if (act === "edit-task") this.taskForm(this.data.tasks.find((x) => x.id === id) || {});
    else if (act === "remove_task" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.dialog.close());
    else if (act === "tasks") this.go("/postmate?tasks");
    else if (act === "unpack") this.do("place", { id }).then((ok) => ok && data.url && this.go(data.url));
    else if (act === "guests" && this.armed(el)) this.do("guests").then((ok) => ok && this.toast(say(this.lang, "guestsOn")));
    else if (act === "code") {
      clearTimeout(this.hiding);
      this.shown = this.shown === id ? null : id;
      // Koden bliver ikke stående, når man er gået
      this.hiding = setTimeout(() => {
        this.shown = null;
        this.draw();
      }, 30000);
      this.draw();
    } else return false;
    return true;
  }
}

const Home = withLists(withCases(withPills(withSchool(withProof(withTogether(withGame(withGifts(Plain))))))));
const Base = withRides(withPets(withSick(withSitter(withVotes(Home)))));

class PostMatePanel extends Base {
  constructor() {
    super();
    this.hall = this.shadowRoot.getElementById("hall");
    // Esc og tilbage-knappen lukker også gangskærmen
    this.hall.addEventListener("close", () => {
      this.keep(false);
      this.awake(false);
    });
    this.following = () => this._hass && this.follow();
    this.waking = () => {
      if (document.visibilityState === "visible" && this.hall.open) this.awake(true);
    };
  }

  set narrow(value) {
    this._narrow = value;
    if (this._hass) this.draw();
  }

  connectedCallback() {
    super.connectedCallback();
    clearInterval(this.ticking);
    this.ticking = setInterval(() => this.tick(), 5000);
    document.addEventListener("visibilitychange", this.waking);
    window.addEventListener("location-changed", this.following);
    try {
      if (localStorage.getItem(SCREEN) === "1" && !this.hall.open) this.enter();
    } catch {
      // uden lagring åbner man den selv
    }
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this.ticking);
    clearTimeout(this.hiding);
    document.removeEventListener("visibilitychange", this.waking);
    window.removeEventListener("location-changed", this.following);
    this.hall.removeAttribute("open"); // uden at skærmen glemmer den
    this.awake(false);
  }

  tick() {
    const now = this._hass ? this.hour() : "";
    if (now === this.minute) return;
    this.minute = now;
    this.draw(); // uret, og aftaler, der er forbi
  }

  // --- gangskærmen ---

  enter() {
    this.hall.showModal();
    this.awake(true);
    this.draw();
  }

  keep(on) {
    try {
      if (on) localStorage.setItem(SCREEN, "1");
      else localStorage.removeItem(SCREEN);
    } catch {
      // så husker skærmen det bare ikke
    }
  }

  /** Hold skærmen tændt, hvor browseren kan. */
  async awake(on) {
    const old = this.lock;
    this.lock = null;
    if (old) old.release().catch(() => {});
    if (!on || !navigator.wakeLock) return;
    try {
      const lock = await navigator.wakeLock.request("screen");
      if (this.hall.open && !this.lock) this.lock = lock;
      else lock.release().catch(() => {});
    } catch {
      // fx ved lavt batteri
    }
  }

  draw() {
    if (!this._hass) return;
    const wait = `<div class="empty">${this.t(this.failed ? "off" : "loading")}</div>`;
    this.main.innerHTML = `<div class="page"><header>
        <button data-act="menu" aria-label="${this.t("menu")}">☰</button><h1>📬 PostMate</h1>
        <button data-act="planner" ${this.data ? "" : "disabled"} aria-label="${this.lang ? "My morning" : "Min morgen"}" title="${this.lang ? "My morning" : "Min morgen"}">📋</button>
        <button data-act="hub" aria-label="${esc(hubTitle(this._hass))}" title="${esc(hubTitle(this._hass))}">✨</button>
        <button data-act="look" aria-label="${esc(lookTitle(this._hass))}" title="${esc(lookTitle(this._hass))}">🎨</button>
        ${this.data ? `<button data-act="hall" aria-label="${this.t("hall")}" title="${this.t("hall")}">🖥️</button>` : ""}${this.data && this.admin ? `<button data-act="settings" aria-label="${this.t("settings")}">⚙️</button>` : ""}</header>
      <main>${this.data ? `${this.data.settings.tasks || this.data.lists.length || this.lane ? this.views() : ""}${this.lane === "lists" ? this.listLanes() : this.lane === "points" ? this.gameBoard() : this.lane ? this.lanes() : `${this.sky()}${this.board()}`}` : wait}</main></div>`;
    this.follow();
    if (!this.hall.open) return;
    const hour = Number(this.hour().slice(0, 2));
    this.hall.classList.toggle("night", hour >= 22 || hour < 6);
    this.hall.querySelector(".hall").innerHTML = `<div class="top"><div class="clock">${esc(this.clock(new Date()))}</div>${this.data ? this.sky() : ""}<button class="x" data-act="leave" aria-label="${this.t("leave")}" title="${this.t("leave")}">✕</button></div>${this.data ? this.board() : wait}`;
  }

  looks() {
    const pick = (key, ...values) => ({ key, label: say(this.lang, key), options: values.map((v) => [v, say(this.lang, `${key}_${v || "std"}`)]) });
    openLook(this._hass, "postmate", { accent: "#b5452f", more: [pick("board", "", "cork", "white", "chalk", "felt", "wood", "slate", "line"), pick("pin", "", "pin", "magnet", "tape", "clip"), pick("paper", "", "yellow", "white", "lines", "kraft"), pick("hand", "", "pen")] });
  }

  views() {
    const still = this.data.tasks.filter((x) => !x.done && this.turn(x).includes(this.me())).length;
    const open = this.sortedLists(false).length;
    return `<div class="tabs" role="group" aria-label="${this.t("show")}"><button data-act="view" data-id="" aria-pressed="${!this.lane}">${this.t("overviewTab")}</button>${this.data.settings.tasks ? `<button data-act="view" data-id="1" aria-pressed="${this.lane === "1"}">☑️ ${this.t("tasks")}${still ? ` (${still})` : ""}</button><button data-act="view" data-id="points" aria-pressed="${this.lane === "points"}">🏆 ${this.t("game")}</button>` : ""}<button data-act="view" data-id="lists" aria-pressed="${this.lane === "lists"}">🗒️ ${this.t("lists")}${open ? ` (${open})` : ""}</button></div>`;
  }

  /** Et tryk på en besked på telefonen åbner opgaven: /postmate?task=… */
  follow() {
    if (!this.data || location.pathname !== "/postmate" || !location.search) return;
    const want = new URLSearchParams(location.search);
    if (want.has("message")) {
      history.replaceState(history.state, "", "/postmate");
      if (this.hall.open) this.hall.close();
      this.parcelForm({});
      const { paste } = this.dialog.querySelector("form").elements;
      paste.value = want.get("message");
      paste.dispatchEvent(new Event("input"));
      return;
    }
    if (!["task", "tasks", "note", "dinner", "points", "parcel", "school", "pills", "case", "list", "lists", "pets", "gifts", "rides"].some((x) => want.has(x))) return;
    history.replaceState(history.state, "", "/postmate");
    const lane = want.has("points") ? "points" : want.has("task") || want.has("tasks") ? "1" : "";
    this.lane = want.has("lists") ? "lists" : this.data.settings.tasks ? lane : "";
    if (this.hall.open) this.hall.close();
    this.draw();
    if (want.get("points")) this.showProof(want.get("points"));
    if (want.get("task")) this.showTask(want.get("task"));
    const parcel = this.data.parcels.find((x) => x.id === want.get("parcel"));
    if (parcel) this.showParcel(parcel);
    if (want.has("school")) this.showLessons();
    if (want.has("pills")) this.showPills();
    if (want.has("rides")) this.showRides();
    if (want.has("pets")) this.showPets();
    if (want.has("gifts")) this.showGifts();
    if (want.get("list")) this.showList(want.get("list"));
    if (want.get("case")) this.showCase(want.get("case"));
    if (want.has("dinner")) this.showDinner(want.get("dinner"));
    const note = this.data.notes.find((x) => x.id === want.get("note"));
    if (note && note.ask && note.to.includes(this.me()) && !note.replies[this.me()]) this.replyForm(note.id);
    else if (note) this.main.querySelector(`[data-act="remove_note"][data-id="${note.id}"]`).closest(".slip").scrollIntoView({ block: "center" });
  }

  // --- pakker ---

  showParcel(p) {
    if (!p) return;
    const url = trackLink(p);
    this.open(`${this.head(`${ICONS[p.status]} ${esc(this.title(p))}`)}<div class="facts"><b>${this.t(`s_${p.status}`)}</b><br>${[this.who(p.who), p.carrier, p.number, this.expected(p), p.place].filter(Boolean).map(esc).join("<br>")}${p.code ? `<br><span class="pin">🔑 ${this.t("codeIs", { code: p.code })}</span>` : ""}</div>
      <p class="err" role="alert"></p><div class="acts">${p.status === "delivered" ? "" : `<button class="btn go" data-act="got" data-id="${esc(p.id)}">${this.t("got")}</button>`}${url ? `<a class="btn" style="color:inherit;text-decoration:none;display:inline-flex;align-items:center" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${this.t("track")} ↗</a>` : ""}<button class="btn" data-act="edit-parcel" data-id="${esc(p.id)}">${this.t("edit")}</button>${p.own ? `<button class="btn bad" data-act="remove_parcel" data-id="${esc(p.own)}">${this.t("remove")}</button>` : ""}</div>`);
  }

  async parcelForm(p) {
    if (!p) return;
    const isNew = !p.id;
    const states = ["registered", "in_transit", "out_for_delivery", "at_pickup_point", "problem", "returning", "delivered"];
    this.open(`${this.head(this.t(isNew ? "addParcel" : "editParcel"))}<form>
      ${isNew ? `<label>📋 ${this.t("paste")}<textarea name="paste" rows="3" maxlength="2000"></textarea></label><small>${this.t("pasteHint")}</small>` : ""}
      ${this.field("name", p.name, 'maxlength="80"')}
      <div class="two">${this.field("carrier", p.carrier, 'maxlength="40" list="carriers"')}${this.field("number", p.number, 'maxlength="60" autocapitalize="characters" autocomplete="off"')}</div><datalist id="carriers">${CARRIER_NAMES.map((n) => `<option value="${esc(n)}"></option>`).join("")}</datalist>
      ${p.auto ? "" : `<label>${this.t("status")}<select name="status">${this.options(states.map((s) => [s, say(this.lang, `s_${s}`)]), p.status || "registered")}</select></label>`}
      <div class="two">${this.field("place", p.place, 'maxlength="120"')}${this.field("code", p.code, 'maxlength="40" autocomplete="off"')}</div>
      <div class="two">${this.field("day", p.day, 'type="date"')}${this.field("lastDay", p.until, 'type="date"')}</div>
      ${this.personSelect("who", p.who ?? this.me())}
      <input type="hidden" name="url" value="${esc(p.url)}"><div id="follow"></div>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    const f = form.elements;
    if (f.paste) {
      f.paste.addEventListener("input", () => {
        clearTimeout(this.reading);
        this.reading = setTimeout(async () => {
          const text = f.paste.value;
          const found = text.trim() && (await this.do("read", { text }));
          if (!found || !form.isConnected || f.paste.value !== text) return;
          for (const [key, value] of Object.entries(found)) if (value) f[key].value = value;
        }, 300);
      });
    }
    this.onSave = async (data) => {
      const get = (k) => data.get(k) || "";
      const parcel = { id: p.own || "", name: get("name"), carrier: get("carrier"), number: get("number"), status: get("status") || p.status, place: get("place"), code: get("code"), day: get("day"), until: get("lastDay"), url: get("url"), who: get("who") };
      const answer = await this.do("parcel", { parcel, follow: get("follow") });
      if (!answer) return;
      this.dialog.close();
      if (answer.refused) this.toast(say(this.lang, "e_follow"));
    };
    if (!isNew) return;
    const answer = await this.do("trackers");
    const place = form.querySelector("#follow");
    const rows = (answer && answer.trackers) || [];
    if (form.isConnected && rows.length) place.innerHTML = `<label>${this.t("follow")}<select name="follow">${this.options([["", say(this.lang, "none")], ...rows.map((r) => [r, r.replaceAll("_", " ")])], "")}</select></label>`;
  }

  /** Også en, fragtfirmaet selv har fundet, kan man have i hånden, før firmaet siger det. */
  got(p) {
    if (!p) return Promise.resolve(null);
    if (p.own) return this.do("got_parcel", { id: p.own });
    return this.do("parcel", { parcel: { name: p.name, carrier: p.carrier, number: p.number, who: p.who, status: "delivered" } });
  }

  noteForm(vote = false) {
    this.open(`${this.head(this.t(vote ? "newVote" : "addNote"))}<form><label>${this.t("note")}<textarea name="text" rows="3" maxlength="300" required></textarea></label>${this.people().length ? `<h3>📱 ${this.t("tellWho")}</h3><div class="pails">${this.people().map(([id, name]) => `<label><input type="checkbox" name="to" value="${esc(id)}" ${vote ? "checked" : ""}>${esc(name)}</label>`).join("")}</div>
      <div id="how" ${vote ? "" : "hidden"}><h3>💬 ${this.t("wantReply")}</h3><div class="pails">${["yes", "text", "own", "vote", "no"].map((x) => `<label><input type="radio" name="how" value="${x}" ${x === (vote ? "vote" : "yes") ? "checked" : ""}>${this.t(`h_${x}`)}</label>`).join("")}</div><div id="own" hidden>${this.field("choices", "", 'maxlength="95"')}</div><div id="options" ${vote ? "" : "hidden"}><label>${this.t("voteOptions")}<textarea name="options" rows="4" maxlength="260" placeholder="${this.t("voteOptionsEx")}"></textarea></label><small>${this.t("voteHint")}</small></div><small id="nophone"></small></div>` : ""}${this.field("noteUntil", "", `type="date" min="${esc(this.data.today)}"`)}<small>${this.t("noteHint")}</small><h3>${this.t("paperColor")}</h3><div class="pails papers">${["", "yellow", "pink", "blue", "green", "orange", "white"].map((c) => `<label class="p-${c || "auto"}"><input type="radio" name="color" value="${c}" ${c ? "" : "checked"} aria-label="${this.t(`c_${c || "auto"}`)}">${c ? "" : this.t("c_auto")}</label>`).join("")}</div>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    form.addEventListener("input", () => {
      if (!form.querySelector("#how")) return;
      const data = new FormData(form);
      const to = data.getAll("to");
      form.querySelector("#how").hidden = !to.length;
      form.querySelector("#own").hidden = data.get("how") !== "own";
      form.querySelector("#options").hidden = data.get("how") !== "vote";
      const without = to.filter((x) => !this.data.own_phones[x]).map((x) => this.who(x));
      form.querySelector("#nophone").textContent = without.length ? say(this.lang, "noOwnPhone", { who: without.join(", ") }) : "";
    });
    this.onSave = async (data) => {
      const how = data.get("how");
      const choices = how === "yes" ? [say(this.lang, "yes"), say(this.lang, "no")] : how === "own" || how === "vote" ? String(data.get(how === "own" ? "choices" : "options")).split(how === "own" ? "," : "\n").map((x) => x.trim()).filter(Boolean) : [];
      const more = { to: data.getAll("to"), ask: how !== "no", choices, vote: how === "vote" && (vote || data.getAll("to").length > 0) };
      if (await this.do("note", { ...more, text: data.get("text"), until: data.get("noteUntil"), color: data.get("color") })) this.dialog.close();
    };
  }

  // --- tryk ---

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    const parcel = () => this.data.parcels.find((p) => p.id === id);
    if (act === "menu") this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    else if (act === "hall") {
      this.keep(true);
      this.enter();
    } else if (act === "leave") this.hall.close();
    else if (act === "view" || act === "pick") {
      if (act === "view") this.lane = id;
      else this.picked = id;
      this.draw();
      this.main.querySelector(`[data-act=${act}][aria-pressed=true]`).focus();
    }
    else if (act === "settings") this.settings();
    else if (act === "look") this.looks();
    else if (act === "planner") openPlanner(this);
    else if (act === "hub") openHub(this._hass);
    else if (act === "parcel") this.showParcel(parcel());
    else if (act === "new-parcel") this.parcelForm({});
    else if (act === "edit-parcel") this.parcelForm(parcel());
    else if (act === "got") this.got(parcel()).then((ok) => ok && this.dialog.close());
    else if (act === "new-note") this.noteForm();
    else if (act === "new-vote") this.noteForm(true);
    else if (act === "remove_note" && this.armed(el)) this.do(act, { id });
    else if (act === "remove_parcel" && this.armed(el)) this.do(act, { id }).then((ok) => ok && this.dialog.close());
    else if (act === "trash") this.trash(el);
    else if (act === "trash-list") this.trashList();
    else if (act === "ways") this.trashWays();
    else if (act === "by-address") this.byAddress();
    else if (act === "by-calendar") this.byCalendar();
    else if (act === "plan") this.planForm(id === undefined ? -1 : Number(id));
    else if (act === "address") this.addPlace(this.places[Number(id)]);
    else if (act === "use-found") this.keepTrash({ waste: [...this.data.settings.waste, ...this.found.auto.ids] });
    else if (act === "drop-address" && this.armed(el)) this.keepTrash({ addresses: this.data.settings.addresses.filter((_, i) => i !== Number(id)) });
    else if (act === "drop-source" && this.armed(el)) this.keepTrash({ waste: this.data.settings.waste.filter((x) => x !== id) });
    else if (act === "drop-plan" && this.armed(el)) this.keepTrash({ plans: this.data.settings.plans.filter((_, i) => i !== Number(id)) });
    else if (act === "test") this.test(el);
    else if (act === "backup") this.backup();
    else if (act === "export") this.download("/api/postmate/backup");
    else if (act === "import" && (id === "add" || this.armed(el))) this.useBackup(id, el);
    return true;
  }

  // --- backup og filer ---

  /** Et link med underskrift, der kun virker kort, så filen kan hentes uden at logge ind igen. */
  async download(path) {
    try {
      const signed = await this._hass.callWS({ type: "auth/sign_path", path, expires: 60 });
      const link = document.createElement("a");
      link.href = this._hass.hassUrl ? this._hass.hassUrl(signed.path) : signed.path;
      link.download = "";
      link.rel = "noopener";
      document.body.append(link);
      link.click();
      link.remove();
    } catch (err) {
      this.toast(this.problem(err));
    }
  }

  backup() {
    this.open(`${this.head(`💾 ${this.t("backup")}`)}<p>${this.t("backupHint")}</p>
      <div class="acts"><button class="btn go" data-act="export">⬇️ ${this.t("export")}</button><label class="btn file" style="margin:0">⬆️ ${this.t("import")}<input type="file" accept=".json,application/json"></label></div>
      <p class="err" role="status"></p>`);
    this.dialog.querySelector("input[type=file]").addEventListener("change", async (e) => {
      const input = e.target;
      const box = input.closest(".box");
      input.disabled = true;
      this.note("loading");
      let answer = null;
      let found = {};
      try {
        answer = await this._hass.fetchWithAuth("/api/postmate/backup", { method: "POST", body: input.files[0] });
        found = await answer.json().catch(() => ({}));
      } catch {
        // siges herunder
      }
      if (!box.isConnected) return;
      input.disabled = false;
      input.value = "";
      if (!answer || !answer.ok) return this.note(TEXT[`e_${found.message}`] ? `e_${found.message}` : "e_failed");
      return this.chooseBackup(found);
    });
  }

  chooseBackup(found) {
    const day = new Date(found.made).toLocaleString(this._hass.language || "en", { dateStyle: "medium", timeStyle: "short", ...this.zone() });
    this.open(`${this.head(`💾 ${this.t("backup")}`)}<div class="best"><b>${this.t("backupFrom", { day })}</b><br>${this.t("backupHas", { parcels: found.parcels, notes: found.notes })}</div>
      <div class="acts"><button class="btn go" data-act="import" data-id="add">${this.t("importAdd")}</button><button class="btn bad" data-act="import" data-id="replace">${this.t("importReplace")}</button></div>
      <small>${this.t("importHint")}</small><p class="err" role="status"></p>`);
  }

  async useBackup(how, el) {
    el.disabled = true;
    if (await this.do("import", { how })) {
      this.dialog.close();
      this.toast(say(this.lang, "imported"));
    } else el.disabled = false;
  }

  field(name, value, extra = "") {
    return `<label>${this.t(name)}<input name="${name}" value="${esc(value)}" ${extra}></label>`;
  }

  // --- indstillinger ---

  async settings() {
    this.open(`${this.head(this.t("settings"))}<p>${this.t("loading")}</p><p class="err"></p>`);
    const box = this.dialog.querySelector(".box");
    const found = await this.do("suggest");
    if (!found || !box.isConnected || !this.dialog.open) return;
    const s = this.data.settings;
    const fresh = !this.hasWaste(s) && !s.calendars.length;
    const mine = new Map(s.calendars.map((c) => [c.id, c.color]));
    const lost = (ids, rows) => ids.filter((id) => !rows.some((r) => r.id === id)).map((id) => ({ id, name: id }));
    const cals = [...found.calendars, ...lost(s.calendars.map((c) => c.id), found.calendars)];
    const check = (name, r, on) => `<label class="check"><input type="checkbox" name="${name}" value="${esc(r.id)}" ${on ? "checked" : ""}><span>${esc(r.name)}</span></label>`;
    const phones = Object.keys((this._hass.services || {}).notify || {}).filter((n) => n.startsWith("mobile_app_"));
    for (const p of s.phones) if (!phones.includes(p)) phones.push(p);
    for (const p of s.people) if (!phones.includes(p.phone)) phones.push(p.phone);
    const nice = (p) => p.replace("mobile_app_", "").replaceAll("_", " ");
    const zones = Object.values(this._hass.states).filter((x) => x.entity_id.startsWith("zone.") && x.entity_id !== "zone.home").map((x) => ({ id: x.entity_id, name: x.attributes.friendly_name || x.entity_id }));
    zones.push(...lost(s.shops, zones));
    const mails = [...found.mails, ...lost(s.mails.map((m) => m.id), found.mails)];
    const hours = [["", say(this.lang, "never")], ...Array.from({ length: 24 }, (_, h) => [String(h), `${String(h).padStart(2, "0")}:00`])];
    const sky = Object.values(this._hass.states).filter((x) => x.entity_id.startsWith("weather.")).map((x) => [x.entity_id, x.attributes.friendly_name || x.entity_id]);
    if (s.weather && !sky.some(([id]) => id === s.weather)) sky.push([s.weather, s.weather]);
    this.open(`${this.head(this.t("settings"))}<form>
      <h3>🗑️ ${this.t("trash")}</h3><div class="post"><span>${this.hasWaste(s) ? `✓ ${this.t("trashOn")}` : this.t("trashOff")}</span><button class="btn ${this.hasWaste(s) ? "" : "go"}" type="button" data-act="trash">${this.t(this.hasWaste(s) ? "trashSee" : "trashSet")}</button></div>
      <h3>📅 ${this.t("calendars")}</h3>${cals.length ? `<div class="pick">${cals.map((r, i) => `<div class="cal">${check("calendar", r, mine.has(r.id))}<input type="color" data-color="${esc(r.id)}" value="${esc(mine.get(r.id) || COLORS[i % COLORS.length])}" aria-label="${esc(r.name)}"></div>`).join("")}</div>` : `<p class="sub">${this.t("noCalendars")}</p>`}
      <div class="two"><label>${this.t("days")}<input name="days" type="number" min="1" max="31" value="${s.days}" required></label><label>${this.t("weather")}<select name="weather">${this.options([["", say(this.lang, "none")], ...sky], s.weather || (fresh && sky.length ? sky[0][0] : ""))}</select></label></div>
      <label class="check"><input type="checkbox" name="hide" ${s.hide ? "checked" : ""}>${this.t("hide")}</label><small>${this.t("hideHint")}</small>
      <h3>📦 ${this.t("parcels")}</h3><label class="check"><input type="checkbox" name="track" ${s.track ? "checked" : ""}>${this.t("trackSelf")}</label><small>${this.t("trackHint")}</small>
      <details ${s.mails.length ? "open" : ""}><summary>${this.t("mails")}</summary><small>${this.t("mailsHint")}</small>${mails.map((m) => `<div class="mail">${check("mail", m, s.mails.some((x) => x.id === m.id))}${this.personSelect(`who-${m.id}`, (s.mails.find((x) => x.id === m.id) || {}).who)}</div>`).join("") || `<p class="sub">${this.t("noMails")}</p>`}</details>
      <h3>🔔 ${this.t("phones")}</h3>${phones.map((p) => `<label class="check"><input type="checkbox" name="phone" value="${esc(p)}" ${s.phones.includes(p) ? "checked" : ""}>${esc(nice(p))}</label>`).join("") || `<p class="sub">${this.t("noPhones")}</p>`}
      <div class="two"><label>${this.t("wasteHour")}<select name="waste_hour">${this.options(hours, String(s.waste_hour ?? ""))}</select></label><label>${this.t("morning")}<select name="morning">${this.options(hours, String(s.morning ?? ""))}</select></label></div>
      <label class="check"><input type="checkbox" name="parcels" ${s.parcels ? "checked" : ""}>${this.t("tellParcels")}</label>
      <label class="check"><input type="checkbox" name="tasks" ${s.tasks ? "checked" : ""}>☑️ ${this.t("useTasks")}</label><label>${this.t("taskHour")}<select name="task_hour">${this.options(hours, String(s.task_hour ?? ""))}</select></label>
      <label>🎒 ${this.t("schoolHour")}<select name="school_hour">${this.options(hours, String(s.school_hour ?? ""))}</select></label>
      ${this.amount("ride_early", "rideEarly", s.ride_early, 120)}
      <label class="check"><input type="checkbox" name="returns" ${s.returns ? "checked" : ""}>↩️ ${this.t("useReturns")}</label>
      ${this.people().length ? `<details ${s.players.length ? "open" : ""}><summary>🏆 ${this.t("gameSet")}</summary><small>${this.t("whoPlays")} ${this.t("kidHint")}</small>${this.roles(s)}<h3>${this.t("newTasks")}</h3><div class="two">${this.amount("std_points", "points", s.std_points, 1000)}${this.amount("std_xp", "xp", s.std_xp, 500)}</div>
        <label class="check"><input type="checkbox" name="star_check" ${s.star_check ? "checked" : ""}>${this.t("starCheck")}</label><label>${this.t("ownerCheck")}<select name="owner_check">${this.options([["photo", say(this.lang, "ownerPhoto")], ["yes", say(this.lang, "ownerYes")], ["", say(this.lang, "ownerNo")]], s.owner_check)}</select></label>${this.field("starValue", s.star_value || "", 'inputmode="decimal"')}${this.amount("dare_points", "darePoints", s.dare_points, 1000)}${this.amount("team_points", "teamPoints", s.team_points, 1000)}<div class="two">${this.amount("goal_xp", "goalXp", s.goal_xp, 100000)}<label>${this.t("goalText")}<input name="goal_text" maxlength="120" value="${esc(s.goal_text)}" placeholder="${this.t("goalFor")}"></label></div></details>` : ""}
      ${this.amount("birthday_days", "birthdayDays", s.birthday_days, 60)}
      ${zones.length ? `<details ${s.shops.length ? "open" : ""}><summary>📍 ${this.t("shops")}</summary><small>${this.t("shopsHint")}</small>${zones.map((r) => check("shop", r, s.shops.includes(r.id))).join("")}</details>` : `<small>📍 ${this.t("noZones")}</small>`}
      <label class="check"><input type="checkbox" name="voice" ${s.voice ? "checked" : ""}>🎙️ ${this.t("voice")}</label><small>${this.t("voiceHint")}</small>
      ${Object.keys(this.data.mates).length ? `<input type="hidden" name="has_mates" value="1"><label class="check"><input type="checkbox" name="overview" ${s.overview ? "checked" : ""}>${this.t("overview")}</label><small>${this.t("overviewHint")}</small>` : ""}
      ${this.data.can_dinner ? `<h3>🍽️ ${this.t("dinner")}</h3><input type="hidden" name="has_dinner" value="1"><label class="check"><input type="checkbox" name="dinner" ${s.dinner ? "checked" : ""}>${this.t("useDinner")}</label><small>${this.t("useDinnerHint")}</small><label class="check"><input type="checkbox" name="dinner_own" ${s.dinner_own ? "checked" : ""}>${this.t("dinnerOwn")}</label>` : ""}
      ${phones.length && this.people().length ? `<details open><summary>📱 ${this.t("ownPhones")}</summary><small>${this.t("ownPhonesHint")}</small>${this.people().map(([id, name]) => `<label>👤 ${esc(name)}<select data-person="${esc(id)}">${this.options([["", this.data.own_phones[id] && !s.people.some((x) => x.id === id) ? say(this.lang, "autoPhone", { phone: nice(this.data.own_phones[id]) }) : say(this.lang, "none")], ...phones.map((p) => [p, nice(p)])], (s.people.find((x) => x.id === id) || {}).phone || "")}</select></label>`).join("")}</details>` : ""}
      ${this.bosses(s)}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="test">${this.t("test")}</button></div></form>
      <h3>${this.t("backup")}</h3><button class="btn" data-act="backup">💾 ${this.t("backupOpen")}</button>`);
    this.onSave = async (data, form) => {
      if (await this.saveSettings(data, form)) this.dialog.close();
    };
  }

  // --- skraldespande: ét vindue, der gemmer med det samme ---

  async trash(el) {
    // Kommer man fra indstillingerne, bliver det, man har ændret dér, gemt først
    const form = el.closest("form");
    if (form && !(await this.saveSettings(new FormData(form), form))) return;
    this.open(`${this.head(`🗑️ ${this.t("trash")}`)}<p>${this.t("loading")}</p><p class="err"></p>`);
    const box = this.dialog.querySelector(".box");
    const found = await this.do("suggest");
    if (!found || !box.isConnected) return;
    this.found = found;
    if (this.hasWaste(this.data.settings)) this.trashList();
    else this.trashWays();
  }

  async keepTrash(settings) {
    if (!(await this.do("settings", { settings }))) return false;
    this.trashList();
    return true;
  }

  /** Hvad der er sat op, og hvad det giver af tømmedage. */
  trashList() {
    const { settings: s, waste } = this.data;
    const next = new Map();
    for (const row of waste) for (const what of row.what) if (!next.has(what)) next.set(what, row.day);
    const row = (icon, name, sub, act, id, edit = "") => `<div class="post"><span>${icon} ${esc(name)}${sub ? `<br><small>${esc(sub)}</small>` : ""}</span>${edit}<button class="btn bad" type="button" data-act="${act}" data-id="${esc(id)}">${this.t("remove")}</button></div>`;
    const phones = Object.keys((this._hass.services || {}).notify || {}).filter((n) => n.startsWith("mobile_app_"));
    const hours = [["", say(this.lang, "never")], ...Array.from({ length: 24 }, (_, h) => [String(h), `${String(h).padStart(2, "0")}:00`])];
    this.open(`${this.head(`🗑️ ${this.t("trash")}`)}<div id="trash">
      <h3>${this.t("trashNext")}</h3>${[...next].map(([what, day]) => `<div class="post"><span>${wasteIcon(what)} ${esc(what)}</span><b>${esc(this.dayName(day))}</b></div>`).join("") || `<p class="sub">${this.t(this.hasWaste(s) ? "trashNone" : "trashOff")}</p>`}
      ${this.hasWaste(s) ? `<h3>${this.t("trashFrom")}</h3>` : ""}${s.addresses.map((a, i) => row("🏛️", a.name, a.town, "drop-address", i)).join("")}
      ${s.waste.map((id) => row("📅", ((this._hass.states[id] || {}).attributes || {}).friendly_name || id, "", "drop-source", id)).join("")}
      ${s.plans.map((p, i) => row(wasteIcon(p.name), p.name, this.often(p), "drop-plan", i, `<button class="btn" type="button" data-act="plan" data-id="${i}">${this.t("edit")}</button>`)).join("")}
      <div class="acts"><button class="btn" type="button" data-act="ways">＋ ${this.t("trashMore")}</button></div>
      <h3>🔔 ${this.t("wasteHour")}</h3><select data-now="waste_hour" aria-label="${this.t("wasteHour")}">${this.options(hours, String(s.waste_hour ?? ""))}</select>
      ${phones.map((p) => `<label class="check"><input type="checkbox" data-now="phones" value="${esc(p)}" ${s.phones.includes(p) ? "checked" : ""}>${esc(p.replace("mobile_app_", "").replaceAll("_", " "))}</label>`).join("") || `<p class="sub">${this.t("noPhones")}</p>`}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go" type="button" data-act="close">${this.t("finished")}</button></div></div>`);
    this.dialog.querySelector("#trash").addEventListener("change", (e) => {
      const now = e.target.dataset.now;
      if (now === "waste_hour") this.do("settings", { settings: { waste_hour: e.target.value } });
      if (now === "phones") this.do("settings", { settings: { phones: [...s.phones.filter((p) => !phones.includes(p)), ...[...this.dialog.querySelectorAll("[data-now=phones]:checked")].map((x) => x.value)] } });
    });
  }

  /** "Hver 2. uge om fredagen", så man kan se, om det er rigtigt. */
  often({ start, weeks }) {
    if (!weeks) return `${this.t("once")}: ${this.dayName(start)}`;
    const day = new Date(`${start}T12:00:00`).toLocaleDateString(this._hass.language || "en", { weekday: "long" });
    return `${weeks > 1 ? this.t("everyWeeks", { n: weeks }) : this.t("everyWeek")} · ${day}`;
  }

  /** Vejene til tømmedagene. Det, der allerede er i Home Assistant, står først. */
  trashWays() {
    const s = this.data.settings;
    const auto = this.found.auto;
    const fresh = auto.ids.length && !auto.ids.some((id) => s.waste.includes(id));
    const way = (act, icon, name, sub) => `<button type="button" data-act="${act}"><i aria-hidden="true">${icon}</i><span>${name}</span><small>${sub}</small></button>`;
    this.open(`${this.head(`🗑️ ${this.t("trash")}`)}${fresh ? `<div class="best"><b>✨ ${this.t("trashFound")}</b><br>${auto.days.length ? auto.days.map(([day, what]) => `${wasteIcon(what)} ${esc(what)}: ${esc(this.dayName(day))}`).join("<br>") : auto.ids.map((id) => esc(((this._hass.states[id] || {}).attributes || {}).friendly_name || id)).join("<br>")}
      <div class="acts"><button class="btn go" type="button" data-act="use-found">${this.t("trashUse")}</button></div></div><p>${this.t("trashOr")}</p>` : `<p>${this.t("trashHow")}</p>`}
      <div class="ways">${s.addresses.length >= 5 ? "" : way("by-address", "🏛️", this.t("fromTown"), this.t("fromTownSub"))}${way("plan", "✍️", this.t("ownPlan"), this.t("ownPlanSub"))}${way("by-calendar", "📅", this.t("fromCalendar"), this.t("fromCalendarSub"))}</div>
      <p class="err" role="alert"></p>${this.hasWaste(s) ? this.backTo("trash-list") : ""}`);
  }

  addPlace(place) {
    return this.keepTrash({ addresses: [...this.data.settings.addresses, place] });
  }

  backTo(act) {
    return `<div class="acts"><button class="btn" type="button" data-act="${act}">‹ ${this.t("back")}</button></div>`;
  }

  byAddress() {
    this.open(`${this.head(`🏛️ ${this.t("fromTown")}`)}<form><p>🗑️ ${this.t("binPlace")}</p><label>${this.t("town")}<select name="town" required>${this.options([["", ""], ...this.found.towns.map((x) => [x, x])], "")}</select></label><small>${this.t("townHint")}</small>
      <div class="two"><label>${this.t("street")}<input name="street" maxlength="80" required autocomplete="off"></label><label>${this.t("houseNumber")}<input name="number" maxlength="10" autocomplete="off"></label></div>
      <label>${this.t("post")}<input name="post" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" required autocomplete="off"></label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">🔍 ${this.t("find")}</button><button class="btn" type="button" data-act="ways">‹ ${this.t("back")}</button></div><div class="ways" id="found" role="status"></div></form>`);
    this.onSave = async (data, form) => {
      const where = Object.fromEntries(["town", "street", "number", "post"].map((k) => [k, data.get(k).trim()]));
      const out = form.querySelector("#found");
      const go = form.querySelector(".btn.go");
      out.textContent = say(this.lang, "loading");
      this.note("");
      go.disabled = true;
      const answer = await this.do("address", where);
      if (!out.isConnected) return;
      go.disabled = false;
      out.textContent = answer && !answer.found.length ? say(this.lang, "noAddress") : "";
      if (!answer || !answer.found.length) return;
      this.places = answer.found.map((x) => ({ town: where.town, ...x }));
      if (this.places.length === 1) return void this.addPlace(this.places[0]);
      out.innerHTML = `<b>${this.t("pickAddress")}</b>${this.places.map((x, i) => `<button type="button" data-act="address" data-id="${i}"><i aria-hidden="true">🏠</i><span>${esc(x.name)}</span><small></small></button>`).join("")}`;
      out.scrollIntoView({ block: "nearest" });
    };
  }

  byCalendar() {
    const { waste } = this.data.settings;
    const rows = [...this.found.calendars, ...this.found.waste].sort((a, b) => !!b.waste - !!a.waste);
    this.open(`${this.head(`📅 ${this.t("fromCalendar")}`)}<form>${rows.length ? `<p>${this.t("calendarPick")}</p>${rows.map((x) => `<label class="check"><input type="checkbox" name="waste" value="${esc(x.id)}" ${waste.includes(x.id) ? "checked" : ""}><span>${esc(x.name)}</span></label>`).join("")}` : `<p class="sub">${this.t("noCalendars")}</p>`}<small>${this.t("wasteHint")}</small>
      <p class="err" role="alert"></p><div class="acts">${rows.length ? `<button class="btn go">${this.t("save")}</button>` : ""}<button class="btn" type="button" data-act="ways">‹ ${this.t("back")}</button></div></form>`);
    this.onSave = (data) => {
      const chosen = data.getAll("waste");
      const kept = waste.filter((id) => !rows.some((x) => x.id === id)); // væk lige nu, men ikke fravalgt
      if (!chosen.length && !kept.length) return this.note("e_choose");
      return this.keepTrash({ waste: [...kept, ...chosen] });
    };
  }

  /** Én spand ad gangen: hvilken, hvornår og hvor tit. */
  planForm(index) {
    const { plans } = this.data.settings;
    const p = plans[index] || { name: "", start: "", weeks: 2 };
    const names = this.t("kinds").split(", ");
    const known = names.includes(p.name);
    const pail = (name, value, text, on) => `<label><input type="radio" name="${name}" value="${esc(value)}" ${on ? "checked" : ""} required><span>${text}</span></label>`;
    const often = [1, 2, 3, 4, 6, 8, 0];
    if (!often.includes(p.weeks)) often.splice(-1, 0, p.weeks);
    this.open(`${this.head(`✍️ ${this.t("ownPlan")}`)}<form>
      <h3>${this.t("planWhat")}</h3><div class="pails">${names.map((n) => pail("kind", n, `${wasteIcon(n)} ${esc(n)}`, n === p.name)).join("")}${pail("kind", "-", `✏️ ${this.t("other")}`, p.name && !known)}</div>
      <label id="other" ${p.name && !known ? "" : "hidden"}>${this.t("name")}<input name="other" maxlength="80" value="${esc(known ? "" : p.name)}"></label>
      <h3>${this.t("firstTime")}</h3><input type="date" name="start" value="${esc(p.start)}" aria-label="${this.t("firstTime")}" required>
      <h3>${this.t("often")}</h3><div class="pails">${often.map((n) => pail("weeks", n, n > 1 ? this.t("everyWeeks", { n }) : this.t(n ? "everyWeek" : "once"), n === p.weeks)).join("")}</div>
      <p class="sub" id="says" role="status"></p><small>${this.t("ownPlanHint")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button>${plans[index] ? "" : `<button class="btn" name="more" value="1">${this.t("saveMore")}</button>`}<button class="btn" type="button" data-act="${plans[index] ? "trash-list" : "ways"}">‹ ${this.t("back")}</button></div></form>`);
    const form = this.dialog.querySelector("form");
    const read = (data) => ({ name: data.get("kind") === "-" ? data.get("other").trim() : data.get("kind") || "", start: data.get("start"), weeks: Number(data.get("weeks")) });
    let more = false;
    form.addEventListener("click", (e) => {
      const button = e.target.closest("button");
      if (button) more = button.name === "more";
    });
    form.addEventListener("input", () => {
      const now = read(new FormData(form));
      form.querySelector("#other").hidden = new FormData(form).get("kind") !== "-";
      form.querySelector("#says").textContent = now.name && now.start ? `✓ ${now.name}: ${this.often(now)}` : "";
    });
    this.onSave = async (data) => {
      const plan = read(data);
      if (!plan.name) return this.note("e_plan");
      const saved = plans[index] ? plans.map((x, i) => (i === index ? plan : x)) : [...plans, plan];
      if ((await this.keepTrash({ plans: saved })) && more) this.planForm(-1);
      return undefined;
    };
  }

  /** Hvem der er administrator i PostMate. Kun dem, der selv kan logge ind. */
  bosses(s) {
    const user = (id) => ((this._hass.states[id] || {}).attributes || {}).user_id;
    const rows = this.people().filter(([id]) => (user(id) || s.admins.includes(id)) && !s.kids.includes(id));
    return `<details ${s.admins.length ? "open" : ""}><summary>🔐 ${this.t("bosses")}</summary><small>${this.t("bossesHint")}</small><input type="hidden" name="has_admins" value="1">${rows.map(([id, name]) => `<label class="check"><input type="checkbox" name="admin" value="${esc(id)}" ${s.admins.includes(id) ? "checked" : ""}>${esc(name)}</label>`).join("") || `<p class="sub">${this.t("noBosses")}</p>`}<label class="check"><input type="checkbox" name="admin_points" ${s.admin_points ? "checked" : ""}>${this.t("bossPoints")}</label></details>`;
  }

  saveSettings(data, form) {
    const color = (id) => [...form.querySelectorAll("[data-color]")].find((x) => x.dataset.color === id).value;
    return this.do("settings", {
      settings: {
        calendars: data.getAll("calendar").map((id) => ({ id, color: color(id) })), weather: data.get("weather"), days: data.get("days"),
        waste_hour: data.get("waste_hour"), morning: data.get("morning"), task_hour: data.get("task_hour"), school_hour: data.get("school_hour"), ride_early: data.get("ride_early"), tasks: data.has("tasks"), phones: data.getAll("phone"), parcels: data.has("parcels"), hide: data.has("hide"), voice: data.has("voice"), shops: data.getAll("shop"), returns: data.has("returns"), birthday_days: data.get("birthday_days"), ...(data.has("std_points") && { ...this.readRoles(form), std_points: data.get("std_points"), std_xp: data.get("std_xp"), goal_xp: data.get("goal_xp"), dare_points: data.get("dare_points"), team_points: data.get("team_points"), goal_text: data.get("goal_text"), star_value: data.get("starValue") || 0, star_check: data.has("star_check"), owner_check: data.get("owner_check") }), track: data.has("track"), ...(data.has("has_mates") && { overview: data.has("overview") }), ...(data.has("has_dinner") && { dinner: data.has("dinner"), dinner_own: data.has("dinner_own") }),
        ...(data.has("has_admins") && { admins: data.getAll("admin"), admin_points: data.has("admin_points") }),
        mails: data.getAll("mail").map((id) => ({ id, who: data.get(`who-${id}`) || "" })),
        people: [...form.querySelectorAll("[data-person]")].map((x) => ({ id: x.dataset.person, phone: x.value })).filter((x) => x.phone),
      },
    });
  }

  /** Testen gemmer først, så den går til de telefoner, der er sat hak ved. */
  async test(el) {
    const form = el.closest("form");
    if (!(await this.saveSettings(new FormData(form), form))) return;
    const answer = await this.do("test");
    const place = this.dialog.querySelector(".err");
    if (answer && place) place.textContent = say(this.lang, "sent", { n: answer.sent });
  }
}

class PostMateCard extends Base {
  setConfig(config) {
    this.config = config || {};
    if (this._hass) this.draw();
  }

  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const lang = ((document.querySelector("home-assistant") || {}).hass || {}).language || "en";
    return { schema: [{ name: "title", selector: { text: {} } }], computeLabel: () => TEXT.cardTitle[lang.startsWith("da") ? 0 : 1] };
  }

  getCardSize() {
    return 5;
  }

  draw() {
    if (!this._hass) return;
    let body = this.t(this.failed ? "off" : "loading");
    if (this.data) {
      const { today, events, parcels } = this.data;
      const rows = events.filter((e) => e.day === today);
      body = `${this.tonight()}${rows.map((e) => this.event(e)).join("") || `<p class="sub">${this.t("free")}</p>`}${parcels.slice(0, 4).map((p) => this.parcel(p)).join("")}${this.sickCard()}${this.pillCard()}${this.petCard()}${this.dinnerCard()}${this.rideCard()}${this.schoolCard()}${this.caseCard()}${this.listCard(3)}${this.homeCard()}`;
      if (this.only) body = this.taskCard(Number((this.config || {}).max) || 10);
    }
    this.main.innerHTML = `<ha-card><h2 style="margin:0 0 6px"><button class="link" data-act="page">📬 ${esc((this.config || {}).title || "PostMate")}</button></h2>${body}</ha-card>`;
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    if (act === "page" || act === "parcel") this.go(act === "page" ? "/postmate" : `/postmate?parcel=${encodeURIComponent(data.id)}`);
    return true;
  }
}

/** Kun opgaverne, fx på en iPad i køkkenet. */
class PostMateTasks extends PostMateCard {
  get only() {
    return true;
  }
}

const register = () => {
  if (customElements.get("postmate-panel")) return;
  customElements.define("postmate-panel", PostMatePanel);
  customElements.define("postmate-card", PostMateCard);
  customElements.define("postmate-tasks-card", PostMateTasks);
};
// Home Assistant skifter sin liste over elementer ud, mens siden starter. Et kort, der melder sig
// før det, er væk igen ("Konfigurationsfejl"), så vi venter, til siden er klar.
const ready = (left) => {
  if (!customElements.get("home-assistant") && left > 0) setTimeout(ready, 40, left - 1);
  else register();
};
ready(250);
window.customCards = window.customCards || [];
window.customCards.push({ type: "postmate-card", name: "PostMate", description: "Pakker, affald og dagens aftaler / Parcels, waste and today's events", preview: true });
window.customCards.push({ type: "postmate-tasks-card", name: "PostMate opgaver / tasks", description: "Husets opgaver, hvem der har dem, og et tryk, når de er lavet / Household tasks", preview: true });
