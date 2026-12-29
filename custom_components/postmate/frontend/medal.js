// Tegner medaljerne til trofæerne og mærket med ens niveau. Formen følger det, trofæet er for, og
// metallet og pynten, hvor svært det er: bronze, sølv, guld, smaragd, safir og til sidst regnbuen.

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
// Lyst, mellem og mørkt i kanten
const METALS = [
  ["#ffd9b0", "#c77b3b", "#6d3613"], ["#ffffff", "#aab4c0", "#5c6773"], ["#fff6b8", "#eeb422", "#8f5a04"],
  ["#c9ffe2", "#27b376", "#07593a"], ["#d3ecff", "#3d8ff0", "#123b8a"], ["#ffe3f6", "#b85cf0", "#3d1a86"],
];
// En fin baggrund, så to medaljer af samme slags heller ikke ligner hinanden
const PATTERNS = [
  () => "",
  () => [18, 26, 34].map((r) => `<circle cx="60" cy="56" r="${r}" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="2"/>`).join(""),
  () => `<path d="${[...Array(12).keys()].map((i) => `M${i * 12 - 24} 110L${i * 12 + 60} 0h5L${i * 12 - 19} 110Z`).join("")}" fill="#fff" opacity=".13"/>`,
  () => [...Array(25).keys()].map((i) => `<circle cx="${28 + (i % 5) * 16}" cy="${24 + Math.floor(i / 5) * 16}" r="2.4" fill="#fff" opacity=".2"/>`).join(""),
  () => `<path d="${[...Array(12).keys()].map((i) => {
    const a = (n) => ((i * 30 + n) * Math.PI) / 180;
    return `M60 56L${60 + Math.cos(a(0)) * 60} ${56 + Math.sin(a(0)) * 60}L${60 + Math.cos(a(15)) * 60} ${56 + Math.sin(a(15)) * 60}Z`;
  }).join("")}" fill="#fff" opacity=".14"/>`,
  () => `<path d="M24 56H96V92H24ZM60 20H96V56H60Z" fill="#fff" opacity=".12"/>`,
  () => `<path d="${[0, 1, 2, 3].map((i) => `M20 ${36 + i * 14}q10 -9 20 0t20 0t20 0t20 0`).join("")}" fill="none" stroke="#fff" stroke-width="2.4" opacity=".2"/>`,
];
const FEAST = ["#ffe0d6", "#e8505b", "#7d1230"];
// Farven bag billedet: [ydre, indre] som nuancer
const HUES = { xp: 145, level: 265, done: 205, active: 90, streak: 14, most: 330, high: 0, big: 28, ontime: 190, early: 42, late: 235, weekend: 170, help: 345, goals: 120, bonus: 300, earned: 48, saved: 75, bought: 285, cups: 220 };

const round = (n) => n.toFixed(1);
/** En kant med n takker eller hjørner. inner er 1 for en lige kant. */
const burst = (points, r, inner = 1, turn = -90) => {
  const steps = inner === 1 ? points : points * 2;
  const at = [...Array(steps).keys()].map((i) => {
    const angle = ((turn + (360 / steps) * i) * Math.PI) / 180;
    const far = i % 2 && inner !== 1 ? r * inner : r;
    return `${round(60 + Math.cos(angle) * far)} ${round(56 + Math.sin(angle) * far)}`;
  });
  return `M${at.join("L")}Z`;
};
const disc = (r) => `M${60 - r} 56a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;
const shield = (r) => {
  const x = (n) => round(60 + n * r);
  const y = (n) => round(56 + n * r);
  return `M${x(0)} ${y(-1.05)}C${x(0.4)} ${y(-0.8)} ${x(0.7)} ${y(-0.75)} ${x(0.95)} ${y(-0.75)}C${x(1)} ${y(0.2)} ${x(0.7)} ${y(0.8)} ${x(0)} ${y(1.12)}C${x(-0.7)} ${y(0.8)} ${x(-1)} ${y(0.2)} ${x(-0.95)} ${y(-0.75)}C${x(-0.7)} ${y(-0.75)} ${x(-0.4)} ${y(-0.8)} ${x(0)} ${y(-1.05)}Z`;
};
const flower = (petals, r) => {
  const at = (i, far) => {
    const angle = ((-90 + (360 / petals) * i) * Math.PI) / 180;
    return `${round(60 + Math.cos(angle) * far)} ${round(56 + Math.sin(angle) * far)}`;
  };
  return `M${at(-0.5, r * 0.9)}${[...Array(petals).keys()].map((i) => `Q${at(i, r * 1.2)} ${at(i + 0.5, r * 0.9)}`).join("")}Z`;
};
const SHAPES = {
  xp: (r) => burst(24, r + 2, 0.9), level: shield, done: disc, active: (r) => burst(8, r + 2, 1, -67.5), streak: (r) => burst(12, r + 4, 0.82), most: (r) => burst(16, r + 3, 0.86),
  high: shield, big: (r) => burst(6, r + 4, 1), ontime: (r) => burst(12, r + 2, 1), early: (r) => burst(18, r + 4, 0.84), late: (r) => flower(8, r), weekend: (r) => flower(6, r),
  help: (r) => flower(5, r), goals: (r) => burst(5, r + 6, 1), bonus: (r) => flower(10, r), earned: disc, saved: (r) => burst(8, r + 3, 1, -90), bought: (r) => flower(12, r), cups: (r) => burst(32, r + 2, 0.93),
};
const KINDS = Object.values(SHAPES);
/** Et tal, der altid er det samme for det samme ord. */
const pick = (word) => [...word].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 9973, 7);
const star = (x, y, r, fill) => `<path transform="translate(${x - 60} ${y - 56})" d="${burst(5, r, 0.45)}" fill="${fill}"/>`;

/** En gren med blade i den ene side. Den anden er den samme, spejlet. */
const branch = (fill) => {
  const leaves = [...Array(8).keys()].map((i) => {
    const angle = 100 + i * 17;
    const rad = (angle * Math.PI) / 180;
    return `<ellipse cx="${round(60 + Math.cos(rad) * 51)}" cy="${round(56 + Math.sin(rad) * 51)}" rx="8" ry="3.4" transform="rotate(${angle + 62} ${round(60 + Math.cos(rad) * 51)} ${round(56 + Math.sin(rad) * 51)})"/>`;
  }).join("");
  return `<g fill="${fill}"><g>${leaves}</g><g transform="matrix(-1 0 0 1 120 0)">${leaves}</g></g>`;
};
const wings = (fill) => {
  const one = "M24 62C8 60 1 44 2 26C10 34 18 34 26 34L30 60ZM26 72C14 74 6 68 3 58C12 62 20 60 28 58Z";
  return `<g fill="${fill}"><path d="${one}"/><path d="${one}" transform="matrix(-1 0 0 1 120 0)"/></g>`;
};
const crown = (fill, dark) => `<g fill="${fill}" stroke="${dark}" stroke-width="1.2" stroke-linejoin="round"><path d="M44 15L41 -1L51 6L60 -5L69 6L79 -1L76 15Z"/><circle cx="41" cy="-2" r="2.4"/><circle cx="60" cy="-6" r="2.8"/><circle cx="79" cy="-2" r="2.4"/></g>`;
const rays = (fill) => `<path d="${[...Array(16).keys()].map((i) => {
  const a = (n) => ((i * 22.5 + n) * Math.PI) / 180;
  return `M60 56L${round(60 + Math.cos(a(-5)) * 62)} ${round(56 + Math.sin(a(-5)) * 62)}L${round(60 + Math.cos(a(5)) * 62)} ${round(56 + Math.sin(a(5)) * 62)}Z`;
}).join("")}" fill="${fill}" opacity=".35"/>`;

let count = 0; // hver tegning har sine egne farver, for de samme id'er må ikke stå to gange

function draw({ shape, hue, tier, rank = 0, middle, label }) {
  const id = `m${(count += 1)}`;
  const [light, mid, dark] = tier < 0 ? FEAST : METALS[tier];
  const rim = `url(#${id}r)`;
  const path = SHAPES[shape] || KINDS[pick(shape) % KINDS.length];
  const rainbow = tier === 5;
  const stops = rainbow ? [["0", "#ffd86b"], [".3", "#ff7eb6"], [".6", "#9a7bff"], ["1", "#38d6d0"]] : [["0", light], [".45", mid], [".55", light], ["1", dark]];
  return `<svg class="medal" viewBox="-2 -12 124 136" aria-hidden="true"><defs>
    <linearGradient id="${id}r" x1="0" y1="0" x2="1" y2="1">${stops.map(([at, c]) => `<stop offset="${at}" stop-color="${c}"/>`).join("")}</linearGradient>
    <radialGradient id="${id}f" cx=".5" cy=".35" r=".75"><stop offset="0" stop-color="hsl(${hue} 85% 72%)"/><stop offset=".6" stop-color="hsl(${hue} 65% 45%)"/><stop offset="1" stop-color="hsl(${hue + 15} 70% 24%)"/></radialGradient>
    <linearGradient id="${id}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".65"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <clipPath id="${id}c"><path d="${path(36)}"/></clipPath></defs>
    ${rainbow || tier < 0 ? rays(light) : ""}${tier >= 4 ? wings(rim) : ""}${tier >= 2 && tier < 4 ? branch(mid) : ""}
    <path d="M42 88L34 118L46 112L54 120L58 94ZM78 88L86 118L74 112L66 120L62 94Z" fill="hsl(${hue} 60% 38%)"/>
    <path d="${path(45)}" fill="${dark}" transform="translate(0 2)"/><path d="${path(45)}" fill="${rim}" stroke="${dark}" stroke-width="1"/>
    <path d="${path(36)}" fill="url(#${id}f)" stroke="${dark}" stroke-width="1.5"/>
    <g clip-path="url(#${id}c)">${PATTERNS[rank % PATTERNS.length]()}<ellipse cx="60" cy="26" rx="44" ry="22" fill="url(#${id}g)"/></g>
    ${middle}${tier >= 5 ? crown("#ffd23f", "#8f5a04") : ""}${tier === 1 ? star(60, 9, 6, light) : tier === 3 ? star(48, 10, 5, light) + star(60, 7, 6.5, light) + star(72, 10, 5, light) : ""}
    ${label ? `<path d="M22 88H98L92 97L98 106H22L28 97Z" fill="${rim}" stroke="${dark}" stroke-width="1.2"/><rect x="32" y="90" width="56" height="14" rx="3" fill="${dark}"/><text x="60" y="101" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff" font-family="Roboto, system-ui, sans-serif">${esc(label)}</text>` : ""}</svg>`;
}

/** Medaljen til et trofæ. number er tallet, skrevet som man gør her. */
export const medal = (x, number) => {
  const day = x.metric.startsWith("day");
  const base = day ? Number(x.metric.slice(3)) * 37 : HUES[x.metric] ?? pick(x.metric) * 47;
  const hue = (base + ((x.rank * 2) % 5) * 9) % 360; // den samme slags i lidt forskellige farver
  return draw({ shape: day ? "xp" : x.metric, hue, tier: x.tier, rank: x.rank, middle: `<text x="60" y="58" text-anchor="middle" dominant-baseline="central" font-size="38">${esc(x.icon)}</text>`, label: day ? "" : number });
};

/** Skjoldet med ens niveau. Det bliver finere hen ad vejen. */
export const badge = (level) => draw({
  shape: "level", hue: (200 + level * 11) % 360, tier: level < 3 ? 0 : level < 6 ? 1 : level < 10 ? 2 : level < 16 ? 3 : level < 25 ? 4 : 5, label: "",
  middle: `<text x="60" y="58" text-anchor="middle" dominant-baseline="central" font-size="${level > 99 ? 28 : 38}" font-weight="800" fill="#fff" stroke="#0006" stroke-width="3" paint-order="stroke" font-family="Roboto, system-ui, sans-serif">${level}</text>`,
});
