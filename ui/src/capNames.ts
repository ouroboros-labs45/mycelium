/** Plain-English names for capability codes. The exact code stays available as a tooltip. */
const CAP_NAMES: Record<string, string> = {
  "compliance.fix_issue": "Fix compliance issues",
  "compliance.vat_return": "File tax returns",
  "payout.raise_dispute": "Ask for money back",
  "payout.reconcile": "Check payouts",
  "prep.set_quantities": "Suggest cooking amounts",
  "pricing.change_price": "Change menu prices",
  "procurement.counter_offer": "Counter supplier quotes",
  "procurement.counter_offer.meat": "Counter meat quotes",
  "procurement.counter_offer.staples": "Counter staples quotes",
  "ratings.reply": "Reply to reviews",
  "ratings.report": "Report fake reviews",
  "udhaar.hold_credit": "Pause credit",
  "udhaar.send_reminder": "Send credit reminders",
  "udhaar.summary": "Summarise credit owed",
};

export function capName(code: string): string {
  const known = CAP_NAMES[code];
  if (known) return known;
  const tail = code.split(".").slice(1).join(" ") || code;
  const s = tail.replace(/_/g, " ").trim();
  return s ? s[0].toUpperCase() + s.slice(1) : code;
}
