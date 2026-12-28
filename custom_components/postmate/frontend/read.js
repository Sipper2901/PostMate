// Navne, links og ikoner. Beskeder fra fragtfirmaer bliver læst i message.py
export const CARRIER_NAMES = ["PostNord", "GLS", "DAO", "Danske Fragtmænd", "Bring", "Posten", "DHL", "UPS", "FedEx", "Budbee", "Instabee", "Airmee", "Burd", "Helthjem", "Evri", "DPD", "Royal Mail", "PostNL", "USPS"];

/** 17TRACK kender de fleste fragtfirmaer. Nummeret sendes først, når man trykker på linket. */
export const trackLink = (parcel) => parcel.url || (parcel.number ? `https://t.17track.net/en#nums=${encodeURIComponent(parcel.number)}` : "");

const WASTE = [
  [/plast|karton/i, "🧴"], [/mad|bio|organi|food|kompost|grøn/i, "🥕"], [/glas|metal|dåse|cans|tins/i, "🫙"], [/pap|papir|paper|card/i, "📦"], [/have|garden|yard|gren/i, "🌿"], [/farlig|hazard|batter|kemi/i, "⚠️"], [/stor|bulky|møbel/i, "🛋️"], [/tekstil|textile|tøj/i, "👕"],
];
/** Et ikon til en slags affald. Rest og alt ukendt får spanden. */
export const wasteIcon = (name) => (WASTE.find(([find]) => find.test(name)) || [0, "🗑️"])[1];
