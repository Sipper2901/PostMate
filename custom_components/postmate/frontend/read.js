// Forstå en besked fra et fragtfirma. Teksten bliver læst her på skærmen og ikke sendt nogen steder.
const CARRIERS = [
  [/post\s?nord/i, "PostNord"], [/\bgls\b/i, "GLS"], [/\bdao\b/i, "DAO"], [/\bbring\b/i, "Bring"], [/\bposten\b/i, "Posten"], [/\bdhl\b/i, "DHL"], [/\bups\b/i, "UPS"], [/\bfed\s?ex\b/i, "FedEx"], [/budbee/i, "Budbee"], [/insta(box|bee)/i, "Instabee"], [/airmee/i, "Airmee"], [/\bburd\b/i, "Burd"], [/helthjem/i, "Helthjem"], [/hermes|evri/i, "Evri"], [/\bdpd\b/i, "DPD"], [/royal mail/i, "Royal Mail"], [/postnl/i, "PostNL"], [/\busps\b/i, "USPS"],
];
export const CARRIER_NAMES = CARRIERS.map(([, name]) => name);

const READY = /klar til (?:af)?hent|kan (?:nu )?(?:af)?hentes|ligger klar|ready (?:for|to)|(?:be )?picked up at|waiting for you/i;
const TODAY = /(?:leveres|kommer|ankommer|leverer vi)[^.!\n]*\bi dag\b|i dag mellem|out for delivery|(?:arriv|deliver)[^.!\n]*\btoday\b/i;
const DONE = /(?:er|blevet) (?:nu )?(?:leveret|afleveret)|(?:has been|was|is) delivered/i;
const LABEL = /(?:pakke|forsendelses?|sporings|tracking|track|shipment|parcel|package|stregkode)[\s-]*(?:nummer|number|nr|no|id)?\.?\s*[:#]?\s*((?=[A-Z]*\d)[A-Z0-9]{8,35})\b/i;
const SHAPES = [/\b1Z[0-9A-Z]{16}\b/, /\b[A-Z]{2}\d{9}[A-Z]{2}\b/, /\bJJD\d{10,30}\b/, /(?<![+\d])\d{10,24}(?!\d)/];

export function readText(raw) {
  const url = (raw.match(/https:\/\/[^\s<>"]+/) || [""])[0].replace(/[.,!)]+$/, "");
  const text = raw.replace(/https?:\/\/\S+/g, " ").replace(/[ \t]+/g, " ");
  const found = CARRIERS.find(([find]) => find.test(text)) || CARRIERS.find(([find]) => find.test(url));
  const code = (text.match(/(?:kode|\bpin|\bcode)\w*\s*(?:er|is)?\s*[:=]?\s*((?=[A-Z-]*\d)[A-Z0-9-]{3,10})\b/i) || [])[1] || "";
  const label = (text.match(LABEL) || [])[1];
  const shape = SHAPES.map((s) => (text.match(s) || [])[0]).find((x) => x && x !== code);
  const number = label && label !== code ? label : shape || "";
  const place = (text.match(/hent(?:es|e|et|ning)?\b[^.!\n]{0,25}?\b(?:hos|i|ved|på)\s+(?!dag\b|morgen\b)([A-ZÆØÅ0-9][^,!\n]{2,60}?)(?=\.(?:\s|$)|[,!\n]| med | inden | senest | fra | indtil |$)/) || text.match(/(?:pick(?:ed)?[ -]?up|collect(?:ion|ed)?)\b[^.!\n]{0,20}?\b(?:at|from)\s+([A-Z0-9][^,!\n]{2,60}?)(?=\.(?:\s|$)|[,!\n]| with | before | by | until |$)/) || [])[1] || "";
  const from = (text.match(/(?:pakken?|forsendelsen?|ordren?|parcel|package|order)\b[^.!\n]{0,20}?\b(?:fra|from)\s+([A-ZÆØÅ0-9][^,.!:\n]{1,40}?)(?=[,.!:\n]| er | is | kan | can | bliver | leveres | kommer | has | with | med | will | arrives |$)/) || [])[1] || "";
  return {
    carrier: found ? found[1] : "",
    number,
    code: code.replace(/-$/, ""),
    url,
    place: place.trim(),
    name: CARRIERS.some(([find]) => find.test(from)) ? "" : from.trim(),
    status: DONE.test(text) ? "delivered" : READY.test(text) ? "at_pickup_point" : TODAY.test(text) ? "out_for_delivery" : "registered",
  };
}

/** 17TRACK kender de fleste fragtfirmaer. Nummeret sendes først, når man trykker på linket. */
export const trackLink = (parcel) => parcel.url || (parcel.number ? `https://t.17track.net/en#nums=${encodeURIComponent(parcel.number)}` : "");

const WASTE = [
  [/plast|karton/i, "🧴"], [/mad|bio|organi|food|kompost|grøn/i, "🥕"], [/glas|metal|dåse|cans|tins/i, "🫙"], [/pap|papir|paper|card/i, "📦"], [/have|garden|yard|gren/i, "🌿"], [/farlig|hazard|batter|kemi/i, "⚠️"], [/stor|bulky|møbel/i, "🛋️"], [/tekstil|textile|tøj/i, "👕"],
];
/** Et ikon til en slags affald. Rest og alt ukendt får spanden. */
export const wasteIcon = (name) => (WASTE.find(([find]) => find.test(name)) || [0, "🗑️"])[1];
