import Papa from "papaparse";

// Keep all arithmetic in integer paise. One check covers one contract and period.
function parseAmount(raw: string) {
  const text = raw.trim().replace(/^(?:₹|INR)\s*/i, "");
  if (!/^(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d\d)+,\d{3})(?:\.\d{1,2})?$/.test(text)) {
    throw new Error("Use a non-negative amount with at most two decimal places. Quote amounts containing commas.");
  }
  const [whole, fraction = ""] = text.replaceAll(",", "").split(".");
  if (whole.length > 10) throw new Error("Amount exceeds this checker’s limit.");
  return BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
}

function rows(text: string, column: string) {
  if (text.length > 1_000_000) throw new Error("Split files larger than 1 MB by settlement period.");
  const csv = Papa.parse<string[]>(text.trim(), {delimiter: ",", skipEmptyLines: "greedy"});
  if (csv.errors.length) throw new Error("Malformed CSV. Check the quotes and commas.");
  const [header, ...body] = csv.data;
  if (header?.length !== 2 || header[0].trim() !== "order_id" || header[1].trim() !== column || !body.length) {
    throw new Error("Expected order_id," + column + " followed by at least one record.");
  }
  const records = new Map<string, bigint>();
  body.forEach((fields, i) => {
    const id = fields[0].trim();
    if (fields.length !== 2 || !id || records.has(id)) throw new Error(column + " row " + (i + 2) + ": check the column count and provide a unique order ID.");
    try { records.set(id, parseAmount(fields[1])); }
    catch (error) { throw new Error(column + " row " + (i + 2) + ": " + (error as Error).message); }
  });
  return records;
}

export const rupees = (p: bigint) => (p / 100n).toLocaleString("en-IN") + "." + (p % 100n).toString().padStart(2, "0");

export function compareFees(orders: string, fees: string, percent: string) {
  if (!/^\d{1,3}(?:\.\d{1,2})?$/.test(percent.trim())) throw new Error("Enter the contract rate as a percentage, for example 20.");
  const rate = parseAmount(percent);
  if (rate > 10000n) throw new Error("The rate must be between 0 and 100%.");
  const pos = rows(orders, "fee_base_inr"), paid = rows(fees, "commission_inr");
  let adverse = 0n, favourable = 0n, unmatched = 0;
  const records = Array.from(new Set([...pos.keys(), ...paid.keys()]), id => {
    const base = pos.get(id), actual = paid.get(id);
    const expected = base === undefined ? undefined : (base * rate + 5000n) / 10000n;
    const diff = actual === undefined || expected === undefined ? undefined : actual - expected;
    if (diff === undefined) unmatched++;
    else if (diff > 0n) adverse += diff;
    else favourable -= diff;
    return {id, base, actual, expected, diff, status: diff === undefined ? (base === undefined ? "No POS row" : "No payout row")
      : diff > 0n ? "Review overcharge" : diff < 0n ? "Lower fee" : "Matched"};
  });
  records.sort((a,b) => Number(b.diff === undefined) - Number(a.diff === undefined) || Number((b.diff ?? 0n) - (a.diff ?? 0n)));
  return {adverse, favourable, unmatched, records};
}
