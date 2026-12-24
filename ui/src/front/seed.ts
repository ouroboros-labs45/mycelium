// Values shown on the very first paint (and baked into index.html at build time), taken from the
// demo data the live site serves. The page quietly replaces them with live numbers as they arrive.
// If the demo data is regenerated, update these to match (front-qa fails if the first-paint values differ from the live data).
import type { FrontData } from "./frontData";

export const SEED: FrontData = {
  shop: "Dum & Co. Biryani",
  area: "Tolichowki",
  dateLong: "18 December",
  items: [
    { name: "Mirchi ka salan", qty: 1 },
    { name: "Veg dum biryani", qty: 1 },
    { name: "Double ka meetha", qty: 2 },
  ],
  should: 461.24,
  got: 431.44,
  gap: 29.8,
  disputeId: "",
  disputeStatus: "pending",
  appOrders: 5528,
  wrongOrders: 14,
  reminders: 10,
  meatDrafts: 29,
  staplesDrafts: 24,
};
