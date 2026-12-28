import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import "../tokens.css";
import "./onboard.css";
import { api, type CustomCatalogHelper, type CustomCreateResponse } from "../api";
import {
  clearCustom,
  encodeSpecHash,
  loadLastCustom,
  saveCustom,
  type BusinessKind,
  type OnboardBlueprint,
  type RegionCode,
  type StoredCustom,
} from "../customStore";

const KIND_INFO: { id: BusinessKind; title: string; sub: string; sampleCity: string }[] = [
  {
    id: "restaurant",
    title: "Restaurant / Food group",
    sub: "Delivery-app payouts, supplier buying, customer credit, reviews, optional UAE VAT.",
    sampleCity: "Hyderabad, Pune",
  },
  {
    id: "travel",
    title: "Travel / Umrah & group tours",
    sub: "Visa paper checks, Makkah & Madinah hotel blocks, seasonal package sales.",
    sampleCity: "Lucknow, Hyderabad",
  },
  {
    id: "shop",
    title: "Shop / Wholesale / B2B",
    sub: "Customer credit (udhaar), supplier quotes, customer reviews, optional UAE VAT.",
    sampleCity: "Jaipur, Surat",
  },
];

const SAMPLES: { label: string; kind: BusinessKind; text: string }[] = [
  {
    label: "Paste sample invoices & reviews",
    kind: "restaurant",
    text: [
      "invoice, Metro Catering Hub, 54000, 2026-11-10",
      "invoice, Salim Uncle, 18000, 2026-11-01, family",
      "invoice, Jubilee Office Canteen, 29500, 2026-11-24",
      "review, 2, Order arrived very late and cold",
      "review, 1, Delivery was delayed over an hour and packaging leaked",
      "We serve lunch and dinner across two kitchens.",
    ].join("\n"),
  },
  {
    label: "Paste sample supplier quotes",
    kind: "shop",
    text: [
      "quote, Deccan Mills, cotton_rolls, 148, 80, standard",
      "quote, Charminar Wholesale, cotton_rolls, 165, 100, standard",
      "invoice, Anwar Uniforms, 42000, 2026-11-08",
      "invoice, Hamid Uncle, 16000, 2026-11-02, family",
      "Most bulk buyers pay on 30-day credit.",
    ].join("\n"),
  },
  {
    label: "Paste sample travel visas & hotels",
    kind: "travel",
    text: [
      "visa, Family Group A, 6",
      "visa, Group B, 4, missing meningitis_vaccination",
      "hotel, Aziziyah Comfort Hotel, makkah, B, 380, 10, 5",
      "hotel, Nabawi Court Hotel, madinah, A, 610, 10, 5",
      "We arrange Ramadan and post-Eid family trips with Makkah support.",
    ].join("\n"),
  },
];

const HONESTY_ROWS: { fitted: string; template: string }[] = [
  {
    fitted: "Your company name, city branches, and India / UAE / Saudi Arabia data-residency boundaries.",
    template: "Fixed catalog of built-in helper runtimes (no custom Python code is generated for arbitrary industries).",
  },
  {
    fitted: "Your owner guardrails (approval rupee limit, never-chase-family rule, human-only filing locks) enforced by PolicyGuard.",
    template: "Starter example workload when no structured rows are pasted (clearly tagged as starter examples).",
  },
  {
    fitted: "Which helpers grow: the engine starts from 1 Coordinator and spawns each helper only when its work arrives (grow.v1); unselected ones stay dormant.",
    template: "Draft replies and counter-offers use deterministic templates (zero live LLM calls and zero API keys on Vercel).",
  },
  {
    fitted: "Real arithmetic, risk scoring, theme clustering, and memory traces on any invoices, quotes, reviews, visas, or notes you paste.",
    template: "Kitchen Forecast check and Menu Pricing reviews are specific to the built-in food demo and stay hidden here.",
  },
  {
    fitted: "Live owner controls: approve/reject with reasons (remembered in Hivemind), autonomy dials, team-change records, and split undo.",
    template: "Demo only · ₹0 · No real sign-up, accounts, emails, payments, or external messages are ever sent.",
  },
];

function HonestyTable() {
  return (
    <section className="ob-card" aria-label="What is fitted and what is template">
      <div>
        <h2>What is truly fitted vs. what is template or example</h2>
        <p className="ob-sub">Plain breakdown so this demo never overclaims.</p>
      </div>
      <table className="ob-honesty">
        <thead>
          <tr>
            <th>Truly fitted to your company</th>
            <th>Template or starter example</th>
          </tr>
        </thead>
        <tbody>
          {HONESTY_ROWS.map((row, idx) => (
            <tr key={idx}>
              <td data-col="Truly fitted to your company">{row.fitted}</td>
              <td data-col="Template or starter example">{row.template}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export function Onboard() {
  const [catalog, setCatalog] = useState<CustomCatalogHelper[]>([]);
  const [defaults, setDefaults] = useState<Record<string, string[]>>({
    restaurant: ["payouts", "buying", "credit", "reviews"],
    travel: ["visas", "hotels", "sales"],
    shop: ["credit", "buying", "reviews"],
  });
  const [lastSaved, setLastSaved] = useState<StoredCustom | null>(() => loadLastCustom());

  const [companyName, setCompanyName] = useState("Deccan Spice Kitchen");
  const [kind, setKind] = useState<BusinessKind>("restaurant");
  const [citiesRaw, setCitiesRaw] = useState("Hyderabad, Pune");
  const [useUae, setUseUae] = useState(false);
  const [useSa, setUseSa] = useState(false);
  const [helpers, setHelpers] = useState<string[]>(["payouts", "buying", "credit", "reviews"]);
  const [threshold, setThreshold] = useState(15000);
  const [forbidFamily, setForbidFamily] = useState(true);
  const [humanFiling, setHumanFiling] = useState(true);
  const [docText, setDocText] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CustomCreateResponse | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    document.title = "Bring your company · mycelium";
    void api.custom.catalog().then((res) => {
      setCatalog(res.helpers);
      setDefaults(res.defaults);
    }).catch(() => { /* fallback defaults already loaded */ });
  }, []);

  const pickKind = (next: BusinessKind) => {
    setKind(next);
    const defs = defaults[next] ?? [];
    setHelpers(defs);
    if (next === "travel") {
      setUseUae(false);
      setUseSa(true);
      if (companyName === "Deccan Spice Kitchen" || companyName === "Kiran Wholesale") setCompanyName("Al-Safa Umrah Services");
    } else if (next === "shop") {
      setUseSa(false);
      if (companyName === "Deccan Spice Kitchen" || companyName === "Al-Safa Umrah Services") setCompanyName("Kiran Wholesale");
    } else {
      setUseSa(false);
      if (companyName === "Al-Safa Umrah Services" || companyName === "Kiran Wholesale") setCompanyName("Deccan Spice Kitchen");
    }
    const info = KIND_INFO.find((k) => k.id === next);
    if (info && (citiesRaw === "Hyderabad, Pune" || citiesRaw === "Lucknow, Hyderabad" || citiesRaw === "Jaipur, Surat")) {
      setCitiesRaw(info.sampleCity);
    }
  };

  const toggleHelper = (key: string) => {
    setHelpers((cur) => {
      const next = cur.includes(key) ? cur.filter((x) => x !== key) : [...cur, key];
      if (key === "tax_uae" && !cur.includes(key)) setUseUae(true);
      return next;
    });
  };

  const onFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 32_000) {
      setError("Please choose a small .txt or .csv file under 32 KB.");
      return;
    }
    const text = await file.text();
    setDocText(text.slice(0, 32_000));
    setError(null);
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const name = companyName.trim();
    if (name.length < 2) {
      setError("Please enter a company name (at least 2 characters).");
      return;
    }
    const cities = citiesRaw.split(",").map((s) => s.trim()).filter(Boolean);
    const regions: RegionCode[] = ["IN"];
    if (useUae && kind !== "travel") regions.push("UAE");
    if (useSa && kind === "travel") regions.push("SA");
    const chosen = helpers.length ? helpers : (defaults[kind] ?? []);

    const bp: OnboardBlueprint = {
      company_name: name,
      business_kind: kind,
      cities: cities.length ? cities : ["Hyderabad"],
      regions,
      helpers: chosen,
      guardrails: {
        approval_threshold_inr: Math.max(0, Math.round(Number(threshold) || 0)),
        forbid_family_chase: forbidFamily,
        human_only_filing: humanFiling,
      },
      document_text: docText,
    };

    setBusy(true);
    try {
      const res = await api.custom.create(bp);
      const entry: StoredCustom = {
        id: res.id,
        blueprint: res.blueprint,
        actions: [],
        canSimulateSplit: res.fitted.can_simulate_split,
        savedAt: new Date().toISOString(),
      };
      saveCustom(entry);
      setLastSaved(entry);
      setCreated(res);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build your demo company. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const visibleHelpers = catalog.filter((h) => h.tracks.includes(kind));

  const shareUrl = (entry: { id: string; blueprint: OnboardBlueprint }) => {
    const u = new URL(location.href);
    u.search = `?view=details&c=${encodeURIComponent(entry.id)}`;
    u.hash = encodeSpecHash(entry.blueprint);
    return u.toString();
  };

  const copyLink = async (entry: { id: string; blueprint: OnboardBlueprint }) => {
    try {
      await navigator.clipboard.writeText(shareUrl(entry));
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      /* fallback ignored */
    }
  };

  return (
    <div className="ob-page">
      <header className="ob-top">
        <div className="ob-top-in">
          <a className="ob-brand" href="./" title="Back to Mycelium demos">
            <svg width="28" height="28" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M3 21L6 21A3 3 0 0 0 9 18A3 3 0 0 0 6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3A3 3 0 0 1 9 6A3 3 0 0 0 12 9A3 3 0 0 0 15 6A3 3 0 0 1 18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15A3 3 0 0 0 15 18A3 3 0 0 0 18 21L21 21" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="3" cy="21" r="3" fill="#D9290F" />
            </svg>
            <span>mycelium</span>
          </a>
          <a className="ob-back" href="./">Back to example demos</a>
        </div>
      </header>

      <div className="ob-notice" role="note">
        <div className="ob-notice-in">
          <b>Demo only · ₹0 · No account, email, or payment.</b> Your company runs in a temporary sandbox and is not kept on our servers (your browser holds a local copy so you can refresh). Clearing browser data erases it, and nothing is sent to real people.
        </div>
      </div>

      <main className="ob-main">
        {!created ? (
          <>
            <div className="ob-head">
              <h1>Bring your company</h1>
              <p>
                Describe your business and optionally paste a few invoices, supplier quotes, reviews, or notes. Mycelium starts from one Coordinator, grows only the helpers your work calls for, and opens the full owner controls.
              </p>
            </div>

            {lastSaved && (
              <div className="ob-resume" role="region" aria-label="Resume previous demo company">
                <div>
                  <b>Resume your last demo company:</b> {lastSaved.blueprint.company_name} ({lastSaved.blueprint.cities.join(", ")})
                </div>
                <div className="ob-resume-actions">
                  <a className="ob-btn ob-btn-primary ob-btn-sm" href={`?view=details&c=${encodeURIComponent(lastSaved.id)}${encodeSpecHash(lastSaved.blueprint)}`}>
                    Open owner dashboard
                  </a>
                  <button
                    type="button"
                    className="ob-btn ob-btn-sm"
                    onClick={() => {
                      void api.custom.remove(lastSaved.id).catch(() => {});
                      clearCustom(lastSaved.id);
                      setLastSaved(null);
                    }}
                  >
                    Discard
                  </button>
                </div>
              </div>
            )}

            <form className="ob-card" onSubmit={onSubmit}>
              <div>
                <h2>1. Tell Mycelium about your company</h2>
                <p className="ob-sub">Takes 30 seconds. No real credentials or integrations required.</p>
              </div>

              <div className="ob-field">
                <span className="ob-label">Kind of business</span>
                <div className="ob-kinds" role="radiogroup" aria-label="Kind of business">
                  {KIND_INFO.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      role="radio"
                      aria-checked={kind === item.id}
                      className={`ob-kind ${kind === item.id ? "on" : ""}`}
                      onClick={() => pickKind(item.id)}
                    >
                      <b>{item.title}</b>
                      <span>{item.sub}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="ob-row">
                <div className="ob-field">
                  <label htmlFor="ob-name">Company name</label>
                  <input
                    id="ob-name"
                    className="ob-input"
                    value={companyName}
                    maxLength={80}
                    required
                    onChange={(e) => setCompanyName(e.target.value)}
                    placeholder="e.g. Deccan Spice Kitchen"
                  />
                </div>
                <div className="ob-field">
                  <label htmlFor="ob-cities">Cities / branches (comma-separated)</label>
                  <input
                    id="ob-cities"
                    className="ob-input"
                    value={citiesRaw}
                    maxLength={120}
                    onChange={(e) => setCitiesRaw(e.target.value)}
                    placeholder="e.g. Hyderabad, Pune"
                  />
                </div>
              </div>

              <div className="ob-field">
                <span className="ob-label">Data residency zones (enforced by the Hivemind)</span>
                <div className="ob-regions">
                  <span className="ob-pill on">India (IN) — default</span>
                  {kind !== "travel" && (
                    <label className={`ob-pill ${useUae ? "on" : ""}`}>
                      <input type="checkbox" checked={useUae} onChange={(e) => {
                        setUseUae(e.target.checked);
                        if (e.target.checked && !helpers.includes("tax_uae")) setHelpers((h) => [...h, "tax_uae"]);
                        if (!e.target.checked) setHelpers((h) => h.filter((x) => x !== "tax_uae"));
                      }} />
                      Dubai / UAE (UAE partition)
                    </label>
                  )}
                  {kind === "travel" && (
                    <label className={`ob-pill ${useSa ? "on" : ""}`}>
                      <input type="checkbox" checked={useSa} onChange={(e) => setUseSa(e.target.checked)} />
                      Makkah Ops (Saudi Arabia SA partition)
                    </label>
                  )}
                </div>
              </div>

              <div className="ob-field">
                <span className="ob-label">Which helpers should be ready to grow?</span>
                <p className="ob-sub">Checked helpers get work and grow from the Coordinator via <code>grow.v1</code>; unchecked ones stay dormant.</p>
                <div className="ob-checks">
                  {visibleHelpers.map((h) => {
                    const checked = helpers.includes(h.key);
                    return (
                      <label key={h.key} className={`ob-check ${checked ? "on" : ""}`}>
                        <input type="checkbox" checked={checked} onChange={() => toggleHelper(h.key)} />
                        <span>
                          <b>
                            {h.label}
                            {h.splittable && <span className="ob-badge">can split</span>}
                            {h.seasonal && <span className="ob-badge">seasonal</span>}
                            {h.requires_region && <span className="ob-badge">{h.requires_region}</span>}
                          </b>
                          <small>{h.description}</small>
                        </span>
                      </label>
                    );
                  })}
                </div>
              </div>

              <div className="ob-field">
                <span className="ob-label">Owner guardrails (enforced by PolicyGuard — hard lines beat autonomy dials)</span>
                <div className="ob-row">
                  <div className="ob-field">
                    <label htmlFor="ob-thresh">Require my yes on amounts from (₹)</label>
                    <input
                      id="ob-thresh"
                      type="number"
                      min={0}
                      max={10000000}
                      step={1000}
                      className="ob-input"
                      value={threshold}
                      onChange={(e) => setThreshold(Number(e.target.value))}
                    />
                  </div>
                  <div className="ob-field" style={{ justifyContent: "center", gap: 10 }}>
                    {kind !== "travel" && (
                      <label className="ob-pill on" style={{ cursor: "pointer" }}>
                        <input type="checkbox" checked={forbidFamily} onChange={(e) => setForbidFamily(e.target.checked)} />
                        Never auto-chase family / regular clients
                      </label>
                    )}
                    <label className="ob-pill on" style={{ cursor: "pointer" }}>
                      <input type="checkbox" checked={humanFiling} onChange={(e) => setHumanFiling(e.target.checked)} />
                      Keep external tax / visa filings human-only
                    </label>
                  </div>
                </div>
              </div>

              <div className="ob-field">
                <label htmlFor="ob-doc">Optional: paste a few facts, invoices, quotes, reviews, or upload a small .csv / .txt</label>
                <p className="ob-sub">
                  Leave blank to use starter example data, or paste lines like <code>invoice, Client, 45000, 2026-11-10, family</code>, <code>quote, Supplier, item, 150, 80</code>, or <code>review, 2, Food arrived cold and late</code>.
                </p>
                <div className="ob-samples">
                  {SAMPLES.map((s) => (
                    <button
                      key={s.label}
                      type="button"
                      className="ob-btn ob-btn-sm"
                      onClick={() => {
                        pickKind(s.kind);
                        setDocText(s.text);
                      }}
                    >
                      {s.label}
                    </button>
                  ))}
                  <label className="ob-btn ob-btn-sm" style={{ cursor: "pointer" }}>
                    Upload .csv / .txt
                    <input type="file" accept=".txt,.csv,text/plain,text/csv" style={{ display: "none" }} onChange={onFile} />
                  </label>
                </div>
                <textarea
                  id="ob-doc"
                  className="ob-textarea"
                  value={docText}
                  maxLength={32000}
                  onChange={(e) => setDocText(e.target.value)}
                  placeholder="Optional: paste notes or CSV lines here..."
                />
              </div>

              {error && <div className="ob-err" role="alert">{error}</div>}

              <div className="ob-actions-bar">
                <button type="submit" className="ob-btn ob-btn-primary" disabled={busy}>
                  {busy ? "Growing your team…" : "Build & grow my team (₹0 demo)"}
                </button>
                <span className="ob-sub" style={{ margin: 0 }}>
                  Runs in a private temporary sandbox. No data is kept on our servers.
                </span>
              </div>
            </form>

            <HonestyTable />
          </>
        ) : (
          <>
            <div className="ob-head">
              <h1>{created.company.name}: team grown</h1>
              <p>
                Mycelium started from <b>1 helper (Coordinator)</b> and grew{" "}
                <b>{created.fitted.growth.events.filter((e) => e.kind === "grew").length} fitted helper(s)</b> as work arrived.
                Your private sandbox is ready to inspect and manage.
              </p>
            </div>

            <div className="ob-actions-bar">
              <a
                className="ob-btn ob-btn-chilli"
                href={`?view=details&c=${encodeURIComponent(created.id)}${encodeSpecHash(created.blueprint)}`}
              >
                Open owner dashboard →
              </a>
              <button type="button" className="ob-btn" onClick={() => void copyLink(created)}>
                {copied ? "Private link copied" : "Copy private link"}
              </button>
              <button type="button" className="ob-btn" onClick={() => setCreated(null)}>
                Edit / start another
              </button>
            </div>

            <section className="ob-card" aria-label="How your team grew">
              <div>
                <h2>How your team grew from one cell (grow.v1)</h2>
                <p className="ob-sub">{created.fitted.growth.note}</p>
              </div>
              <ol className="ob-timeline">
                <li className="ob-step start">
                  <div className="ob-step-h">
                    <b>Start: Coordinator only</b>
                    <span>1 active helper</span>
                  </div>
                  <p>No specialist helpers were running yet. Candidate helpers stayed written down as dormant specs.</p>
                </li>
                {created.fitted.growth.events
                  .filter((ev) => ev.kind === "grew")
                  .map((ev) => (
                    <li key={ev.id} className="ob-step">
                      <div className="ob-step-h">
                        <b>+ {ev.helper} joined</b>
                        <span>Team size: {ev.team_size_before} → {ev.team_size}</span>
                      </div>
                      <p>{ev.explanation}</p>
                    </li>
                  ))}
              </ol>
              {created.fitted.dormant_not_needed.length > 0 && (
                <div className="ob-dormant">
                  <b>Stayed dormant (no work of this kind arrived):</b> {created.fitted.dormant_not_needed.join(", ")}.
                </div>
              )}
            </section>

            <section className="ob-card" aria-label="What was fitted for this run">
              <h2>Fitted to your inputs vs. starter examples in this run</h2>
              <div className="ob-split-grid">
                <div className="ob-box">
                  <h3>Fitted from your inputs</h3>
                  <ul>
                    {created.fitted.fitted_from_user.map((line, i) => <li key={i}>{line}</li>)}
                  </ul>
                </div>
                <div className="ob-box">
                  <h3>Starter example workload</h3>
                  {created.fitted.starter_examples.length > 0 ? (
                    <ul>
                      {created.fitted.starter_examples.map((line, i) => <li key={i}>{line}</li>)}
                    </ul>
                  ) : (
                    <p className="ob-sub">Every active helper ran on records parsed from your pasted text.</p>
                  )}
                </div>
              </div>
            </section>

            <HonestyTable />
          </>
        )}
      </main>
    </div>
  );
}
