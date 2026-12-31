import {useState} from "react";
import Papa from "papaparse";
import {compareFees, rupees} from "./commissionMath";
import "./front/front.css";
import "./fees.css";

const amount = (n?: bigint) => n === undefined ? "—" : "₹" + rupees(n);
export function Fees() {
  const [orders, setOrders] = useState(""), [fees, setFees] = useState(""), [rate, setRate] = useState("");
  const [result, setResult] = useState<ReturnType<typeof compareFees>>();
  const [error, setError] = useState("");
  const clear = () => { setResult(undefined); setError(""); };
  const download = () => {
    if (!result) return;
    const csv = Papa.unparse(result.records.map(r => ({order_id:r.id, rate_percent:rate,
      fee_base_inr:r.base === undefined ? "" : rupees(r.base), expected_inr:r.expected === undefined ? "" : rupees(r.expected),
      actual_inr:r.actual === undefined ? "" : rupees(r.actual), status:r.status,
      difference_inr:r.diff === undefined ? "" : r.diff < 0n ? "-" + rupees(-r.diff) : rupees(r.diff)})), {escapeFormulae:true});
    const url = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
    const link = document.createElement("a"); link.href=url; link.download="commission-review.csv"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return <main className="fees">
    <nav>{location.protocol === "file:" ? <strong>mycelium · Offline checker</strong> : <><a href="./">← mycelium</a><a href="?view=onboard">Company demo →</a></>}</nav>
    <h1>Check your commission</h1>
    <p>Compare two CSVs for one settlement period and one contract rate. This check runs in your browser. No upload or account required.</p>
    <form onSubmit={e => { e.preventDefault(); clear(); try { setResult(compareFees(orders, fees, rate)); } catch (err) {setError((err as Error).message);} }}>
      <div className="fee-tools"><label>Contract rate (%) <input required inputMode="decimal" placeholder="20" value={rate} onChange={e=>{clear();setRate(e.target.value);}} /></label>
      <button type="button" onClick={()=>{clear();setRate("20");setOrders("order_id,fee_base_inr\nA,100\nB,100\nC,120\nD,200");setFees("order_id,commission_inr\nA,25\nB,15\nC,24");}}>Load example</button></div>
      <div className="fee-inputs">{[orders,fees].map((value,i)=>{
        const change = i ? setFees : setOrders;
        const title = i ? "Payout commissions" : "POS fee bases";
        return <div key={title}><label>{title}<textarea required spellCheck={false} value={value} placeholder={i ? "order_id,commission_inr" : "order_id,fee_base_inr"} onChange={e=>{clear();change(e.target.value);}} /></label>
          <input type="file" aria-label={title+" CSV"} accept=".csv,text/csv" onChange={async e=>{
            const file = e.target.files?.[0]; e.target.value=""; if (!file) return; clear(); change("");
            if(file.size>1000000){setError("Use files up to 1 MB each.");return;}
            try{change(await file.text());}catch{setError("Cannot read this file.");}
          }}/></div>})}</div>
      <p>Use the amount your agreement applies commission to. Exclude tax on the fee, refunds and credits. Expected fees round to the nearest paise per order.</p>
      <button className="yes">Compare fees</button> <button type="button" onClick={()=>{clear();setOrders("");setFees("");setRate("");}}>Clear</button>
      {error && <p role="alert">{error}</p>}
    </form>
    {result && <section aria-live="polite"><h2>{amount(result.adverse)} to review</h2>
      <p>{result.records.length} orders · {result.unmatched} unmatched · {amount(result.favourable)} in lower fees</p>
      <p>Unmatched rows are excluded. Check adjustments and contract terms before disputing anything. No claim was sent.</p>
      <button onClick={download}>Download all rows (CSV)</button>
      <div className="fee-scroll"><table><thead><tr>{["Order","Fee base","Expected","Charged","Result"].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{result.records.slice(0,100).map(r=><tr key={r.id}><td>{r.id}</td><td>{amount(r.base)}</td><td>{amount(r.expected)}</td><td>{amount(r.actual)}</td><td>{r.status}</td></tr>)}</tbody></table></div>
      {result.records.length>100 && <p>First 100 rows shown. The download contains all rows.</p>}
    </section>}
  </main>;
}
