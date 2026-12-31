/** Plain-English names for capability codes. The exact code stays available as a tooltip. */
const CAP_NAMES: Record<string, string> = {
  "work.review": "Review a request",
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
  "visa.check_documents": "Check visa papers",
  "visa.request_documents": "Ask for missing papers",
  "visa.submit_application": "File visa application",
  "hotels.negotiate_block": "Counter hotel rates",
  "hotels.negotiate_block.makkah": "Counter Makkah hotel rates",
  "hotels.negotiate_block.madinah": "Counter Madinah hotel rates",
  "hotels.rooming_list": "Prepare rooming list",
  "hotels.special_assistance": "Special-assistance notes",
  "sales.send_quote": "Send package quotes",
  "sales.refund": "Process cancellation refunds",
};

export function capName(code: string): string {
  const known = CAP_NAMES[code];
  if (known) return known;
  const tail = code.split(".").slice(1).join(" ") || code;
  const s = tail.replace(/_/g, " ").trim();
  return s ? s[0].toUpperCase() + s.slice(1) : code;
}
