import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { CauseCheck } from "./CauseCheck";
import { BusinessBrief, selectedRequests, type Plan } from "./BusinessBrief";
import "../tokens.css";
import "./onboard.css";
import { api, type CustomCatalogHelper, type CustomCreateResponse } from "../api";
import {
  appendCustomAction,
  clearCustom,
  encodeSpecHash,
  listCustom,
  loadCustom,
  saveCustom,
  updateCustomMeta,
  type BusinessKind,
  type OnboardBlueprint,
  type RegionCode,
  type StoredCustom,
} from "../customStore";

const EXAMPLES = [
  { title: "Furniture maker", name: "Grain & Form", type: "We make furniture for schools with 32 employees, three warehouses and 18 suppliers. We struggle with delayed deliveries, material wastage and unpaid invoices.", text: "" },
  { title: "Design studio", name: "Paper Kite", type: "Creative services", text: "work, Design, Sign off the launch artwork, 2026-12-23\nwork, Production, Confirm proof delivery\ninvoice, North Studio, 42000, 2026-12-12" },
  { title: "Repair workshop", name: "Axle Works", type: "Equipment repair", text: "work, Repairs, Review the inspection for job 145\nwork, Dispatch, Confirm collection with the customer\nwork, Repairs, Verify replacement parts for job 151" },
  { title: "Training centre", name: "Orbit Learning", type: "Education", text: "work, Admissions, Review the weekend cohort list\nwork, Faculty, Confirm the lab schedule\nreview, 2, Course materials arrived late" },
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
    fitted: "Your company name, city branches, and logical data partitions for India, the UAE and Saudi Arabia. These are not a physical hosting guarantee.",
    template: "You can name any team. Custom teams track and route actions for your approval. Calculations and integrations require a supported tool.",
  },
  {
    fitted: "Your owner guardrails (approval rupee limit, never-chase-family rule, human-only filing locks) enforced by PolicyGuard.",
    template: "Starter example workload when no structured rows are pasted (clearly tagged as starter examples).",
  },
  {
    fitted: "Which helpers grow: the engine starts from 1 Coordinator and spawns each helper only when its work arrives (grow.v1); removed or unselected ones go dormant.",
    template: "Draft replies and counter-offers use deterministic templates (zero live LLM calls and zero API keys on Vercel).",
  },
  {
    fitted: "Real arithmetic, risk scoring, theme clustering, and memory traces on any invoices, quotes, reviews, visas, or notes you paste (now or when editing later).",
    template: "Kitchen Forecast check and Menu Pricing reviews are specific to the built-in food demo and stay hidden here.",
  },
  {
    fitted: "Live owner controls: approve/reject with reasons (remembered in Hivemind), autonomy dials, pause/resume helpers, team-change records, and undo.",
    template: "Demo only · ₹0 · No real sign-up, accounts, emails, payments, or external messages are ever sent.",
  },
];

function relTime(iso?: string): string {
  if (!iso) return "just now";
  const ms = Date.now() - new Date(iso).getTime();
  if (!Number.isFinite(ms) || ms < 60_000) return "just now";
  const mins = Math.floor(ms / 60_000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

function HonestyTable() {
  return (
    <section className="ob-card" aria-label="What is fitted and what is template">
      <div>
        <h2>What your team can do</h2>
        <p className="ob-sub">Named desks route requests for review. Specialist tools handle supported records.</p>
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
  const [companies, setCompanies] = useState<StoredCustom[]>(() => listCustom());
  const [confirmDelId, setConfirmDelId] = useState<string | null>(null);
  const [editId, setEditId] = useState<string | null>(() => new URLSearchParams(location.search).get("edit"));

  const [companyName, setCompanyName] = useState("");
  const [plan, setPlan] = useState<Plan | null>(null);
  const [generation, setGeneration] = useState(0);
  const resetPlan = () => { setPlan(null); setGeneration(g => g + 1); };
  const [kind, setKind] = useState("");
  const [citiesRaw, setCitiesRaw] = useState("");
  const [useUae, setUseUae] = useState(false);
  const [useSa, setUseSa] = useState(false);
  const [helpers, setHelpers] = useState<string[]>([]);
  const [threshold, setThreshold] = useState(15000);
  const [forbidFamily, setForbidFamily] = useState(true);
  const [humanFiling, setHumanFiling] = useState(true);
  const [docText, setDocText] = useState("");
  const [review, setReview] = useState<{text: string; data: Awaited<ReturnType<typeof api.custom.preview>>} | null>(null);
  const preview = review?.text === docText ? review.data : null;
  const [priorDoc, setPriorDoc] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ mode: "created" | "updated"; res: CustomCreateResponse } | null>(null);
  const [copied, setCopied] = useState(false);

  const loadIntoForm = useCallback((entry: StoredCustom) => {
    const bp = entry.blueprint;
    setQueue(""); setAction(""); setDue(""); setReview(null);
    setEditId(entry.id);
    setResult(null);
    setError(null);
    setCompanyName(bp.company_name);
    resetPlan();
    setKind(bp.business_description ?? (bp.business_kind === "custom" ? "" : bp.business_kind));
    setCitiesRaw(bp.cities.join(", "));
    setUseUae(bp.regions.includes("UAE"));
    setUseSa(bp.regions.includes("SA"));
    setHelpers(bp.helpers.length ? bp.helpers : (defaults[bp.business_kind] ?? []));
    setThreshold(bp.guardrails.approval_threshold_inr);
    setForbidFamily(bp.guardrails.forbid_family_chase);
    setHumanFiling(bp.guardrails.human_only_filing);
    setPriorDoc(bp.document_text || "");
    setDocText("");
    const u = new URL(location.href);
    u.searchParams.set("view", "onboard");
    u.searchParams.set("edit", entry.id);
    history.replaceState(null, "", u.toString());
  }, [defaults]);

  const cancelEdit = () => {
    setQueue(""); setAction(""); setDue(""); setReview(null);
    resetPlan();
    setEditId(null);
    setPriorDoc("");
    setDocText("");
    setError(null);
    const u = new URL(location.href);
    u.searchParams.delete("edit");
    history.replaceState(null, "", u.toString());
  };

  useEffect(() => {
    document.title = editId ? "Edit company · mycelium" : "My companies · Bring your company · mycelium";
  }, [editId]);

  useEffect(() => {
    void api.custom.catalog().then((res) => {
      setCatalog(res.helpers);
      setDefaults(res.defaults);
    }).catch(() => { /* fallback defaults already loaded */ });

    // Load initial ?edit=<cid> if present
    const qEdit = new URLSearchParams(location.search).get("edit");
    if (qEdit) {
      const found = loadCustom(qEdit);
      if (found) loadIntoForm(found);
    }

    // Quietly refresh live stats for saved companies that are still warm on the server
    const saved = listCustom();
    saved.slice(0, 8).forEach((entry) => {
      void api.custom.summary(entry.id).then((s) => {
        if (s.stats) {
          updateCustomMeta(entry.id, { stats: s.stats, canSimulateSplit: s.fitted.can_simulate_split });
          setCompanies(listCustom());
        }
      }).catch(() => { /* cold/expired on server — browser-cached stats stay shown until opened */ });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const [queue, setQueue] = useState("");
  const [action, setAction] = useState("");
  const [due, setDue] = useState("");
  const makeRow = () => ["work", queue.trim(), action.trim(), due].map(v => '"' + v.replaceAll('"', '""') + '"').join(",");
  const addRow = () => {
    if (!queue.trim() || !action.trim()) {setError("Give the team a name and describe the action.");return;}
    setDocText(cur => [cur.trim(), makeRow()].filter(Boolean).join("\n"));
    setQueue(""); setAction(""); setDue(""); setError(null);
  };
  const addReview = (team: string, request: string) => {
    const row = ["work", team, request, ""].map(v => '"' + v.replaceAll('"', '""') + '"').join(",");
    setDocText(cur => cur.includes(row) ? cur : [cur.trim(), row].filter(Boolean).join("\n"));
  };
  const selectExample = (eg: typeof EXAMPLES[number]) => {
    if ((docText || action || companyName || kind) && !window.confirm("Replace the current company form with this example?")) return;
    resetPlan();
    setCompanyName(eg.name); setKind(eg.type); setCitiesRaw(""); setHelpers([]);
    setUseSa(false); setUseUae(false); setDocText(eg.text); setReview(null);
    setQueue(""); setAction(""); setDue(""); setError(null);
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

  const exportDemo = (entry: StoredCustom) => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(entry, null, 2)], {type: "application/json"}));
    link.download = "mycelium-local-records.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };

  const onDeleteCompany = (id: string) => {
    void api.custom.remove(id).catch(() => {});
    clearCustom(id);
    setConfirmDelId(null);
    if (editId === id) cancelEdit();
    setCompanies(listCustom());
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (queue.trim() || action.trim() || due) {addRow(); return;}
    const name = companyName.trim();
    if (name.length < 2) {
      setError("Please enter a company name (at least 2 characters).");
      return;
    }
    const cities = citiesRaw.split(",").map((s) => s.trim()).filter(Boolean);
    const regions: RegionCode[] = ["IN"];
    if (useUae) regions.push("UAE");
    if (useSa) regions.push("SA");
    const chosen = helpers;

    const requests = editId ? loadCustom(editId)?.blueprint.initial_requests ?? [] : selectedRequests(plan);
    if (requests.some(r => !r.queue || !r.action || !r.metric)) {
      setError("Give each selected request a team, action and measure.");
      return;
    }
    const bp: OnboardBlueprint = {
      initial_requests: requests,
      company_name: name,
      business_kind: editId ? loadCustom(editId)?.blueprint.business_kind ?? "custom" : "custom",
      business_description: kind.trim(),
      cities: cities.length ? cities : ["Main office"],
      regions,
      helpers: chosen,
      guardrails: {
        approval_threshold_inr: Math.max(0, Math.round(Number(threshold) || 0)),
        forbid_family_chase: forbidFamily,
        human_only_filing: humanFiling,
      },
      document_text: editId ? priorDoc : docText,
    };

    setBusy(true);
    try {
      if (docText.trim() && !preview) {
        setReview({text: docText, data: await api.custom.preview(docText)});
        return;
      }
      if (preview?.errors.length) return;
      if (editId) {
        const res = await api.custom.update(editId, bp, docText);
        appendCustomAction(editId, { kind: "update", blueprint: res.blueprint, extra_document_text: docText });
        updateCustomMeta(editId, {
          blueprint: res.blueprint,
          stats: res.stats,
          canSimulateSplit: res.fitted.can_simulate_split,
        });
        setCompanies(listCustom());
        setResult({ mode: "updated", res });
        cancelEdit();
      } else {
        const res = await api.custom.create(bp);
        const entry: StoredCustom = {
          id: res.id,
          initialBlueprint: res.blueprint,
          blueprint: res.blueprint,
          actions: [],
          stats: res.stats,
          canSimulateSplit: res.fitted.can_simulate_split,
          savedAt: new Date().toISOString(),
        };
        saveCustom(entry);
        setCompanies(listCustom());
        setResult({ mode: "created", res });
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your demo company. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const visibleHelpers = catalog;
  const routes = new Map<string, {title:string; count:number; description:string}>();
  if (preview) {
    const combined: { queue: string; action: string }[] = [...preview.work];
    for (const r of selectedRequests(plan)) {
      const name = r.queue.replace(/\s+/g, " ");
      if (!combined.some(w => w.queue.toLowerCase() === name.toLowerCase() && w.action === r.action)) {
        combined.push({queue:name, action:r.action});
      }
    }
    for (const w of combined) {
      const key = "work:" + w.queue.toLocaleLowerCase();
      const group = routes.get(key) ?? {title:w.queue, count:0, description:"Owner review"};
      group.count++;
      routes.set(key, group);
    }
    for (const [key, title, count, description] of [
      ["credit", "Receivables", preview.invoices.length, "Check unpaid invoices"],
      ["buying", "Purchasing", preview.counts.quotes, "Compare supplier quotes"],
      ["reviews", "Feedback", preview.counts.reviews, "Review customer feedback"],
      ["hotels", "Hotel booking", preview.counts.hotel_quotes, "Review room blocks"],
      ["visas", "Visa paperwork", preview.counts.visas, "Check documents"],
    ] as const) {
      if (count) routes.set(key, {title, count, description});
    }
  }

  const shareUrl = (entry: { id: string; blueprint: OnboardBlueprint }) => {
    const u = new URL(location.href);
    u.search = "?view=details&c=" + crypto.randomUUID().replaceAll("-", "");
    u.hash = encodeSpecHash(entry.blueprint);
    return u.toString();
  };

  const copyLink = async (entry: { id: string; blueprint: OnboardBlueprint }) => {
    try {
      if (!window.confirm("Copy company name, cities, regions, helper choices and rules into a new demo? Documents and history are excluded.")) return;
      await navigator.clipboard.writeText(shareUrl(entry));
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setError("Clipboard access failed. Please try again.");
    }
  };

  const created = result?.res ?? null;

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
          <nav className="ob-links"><a href="?view=fees">Check fees</a><a href="?view=classic">Receipt</a><a href="?view=film">Explore demos →</a></nav>
        </div>
      </header>

      <div className="ob-notice" role="region" aria-label="Demo data">
        <div className="ob-notice-in">
          <b>Demo · Use fictional records.</b> Requests run in a temporary server workspace and are saved in this browser.
        </div>
      </div>

      <main className="ob-main">
        {!created ? (
          <>
            <div className="ob-head">
              <h1>{editId ? `Edit ${companyName}` : "What work needs doing?"}</h1>
              <p>
                {editId
                  ? "Update your company details, helpers, guardrails, or add more paperwork. Mycelium re-fits the team in place, records every change in the evolution log, and lets you undo pauses or splits."
                  : "Describe your business or add tasks directly. Mycelium builds a team around the work you choose and brings decisions back to you."}
              </p>
            </div>

            {companies.length > 0 && !editId && (
              <section className="ob-card" aria-label="My companies">
                <div>
                  <h2>My companies ({companies.length})</h2>
                  <p className="ob-sub">Saved locally in this browser. Open to monitor and manage, Edit to re-fit or add paperwork, or Delete to erase.</p>
                </div>
                <ul className="ob-co-list">
                  {companies.map((co) => {
                    const st = co.stats;
                    const activeCount = st ? st.helpers_active : co.blueprint.helpers.length;
                    const pausedCount = st ? st.helpers_paused : 0;
                    const pendingCount = st?.pending ?? 0;
                    const dashHref = `?view=details&c=${encodeURIComponent(co.id)}`;
                    return (
                      <li key={co.id} className="ob-co-item">
                        <div className="ob-co-top">
                          <div>
                            <div className="ob-co-title">{co.blueprint.company_name}</div>
                            <div className="ob-co-meta">
                              {co.blueprint.business_description?.slice(0,80) || co.blueprint.business_kind} · {co.blueprint.cities.join(", ")} · Last activity {relTime(co.savedAt)}
                            </div>
                          </div>
                          <div className="ob-co-stats">
                            <span className="ob-chip">
                              {activeCount} helper{activeCount === 1 ? "" : "s"} active
                              {pausedCount > 0 ? ` · ${pausedCount} paused` : ""}
                            </span>
                            <span className={`ob-chip ${pendingCount > 0 ? "ob-chip-wait" : ""}`}>
                              {pendingCount} waiting for you
                            </span>
                          </div>
                        </div>

                        <div className="ob-co-actions">
                          <a className="ob-btn ob-btn-primary ob-btn-sm" href={dashHref}>Open</a>
                          <button type="button" className="ob-btn ob-btn-sm" onClick={() => loadIntoForm(co)}>Edit</button>
                          <button type="button" className="ob-btn ob-btn-sm" onClick={() => exportDemo(co)}>Export local records</button>
                          <button
                            type="button"
                            className="ob-btn ob-btn-danger ob-btn-sm"
                            onClick={() => setConfirmDelId((cur) => (cur === co.id ? null : co.id))}
                          >
                            Delete
                          </button>
                        </div>

                        {confirmDelId === co.id && (
                          <div className="ob-confirm" role="alert">
                            <span>Remove <b>{co.blueprint.company_name}</b> and delete its sandbox data from this browser and server?</span>
                            <div className="ob-co-actions">
                              <button type="button" className="ob-btn ob-btn-chilli ob-btn-sm" onClick={() => onDeleteCompany(co.id)}>
                                Yes, delete company
                              </button>
                              <button type="button" className="ob-btn ob-btn-sm" onClick={() => setConfirmDelId(null)}>
                                Cancel
                              </button>
                            </div>
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </section>
            )}

            <form className="ob-card" onSubmit={onSubmit}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
                <div>
                  <h2>{editId ? "Update settings, helpers & paperwork" : "Create a new company"}</h2>
                  <p className="ob-sub">
                    {editId
                      ? "Adding helpers grows them via grow.v1; unchecking helpers pauses them cleanly in the evolution log."
                      : "Start with a blank team or load a sample. Each company starts with one coordinator."}
                  </p>
                </div>
                {editId && (
                  <button type="button" className="ob-btn ob-btn-sm" onClick={cancelEdit}>
                    Cancel edit
                  </button>
                )}
              </div>

              {!editId && <div className="ob-examples"><b>Try an example</b>{EXAMPLES.map(eg =>
                <button className="ob-btn ob-btn-sm" type="button" key={eg.title} onClick={() => selectExample(eg)}>{eg.title}</button>)}</div>}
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
                    placeholder="Your company name"
                  />
                </div>
                <div className="ob-field">
                  <label htmlFor="ob-cities">Locations (optional)</label>
                  <input
                    id="ob-cities"
                    className="ob-input"
                    value={citiesRaw}
                    maxLength={120}
                    onChange={(e) => setCitiesRaw(e.target.value)}
                    placeholder="Main office"
                  />
                </div>
              </div>

              <BusinessBrief key={generation} description={kind} onChange={setKind} plan={plan}
                setPlan={setPlan}
                editing={!!editId} locked={!!(editId && loadCustom(editId)?.blueprint.initial_requests?.length)} />
              <CauseCheck key={"check" + generation} onAdd={addReview} />
              <div className="ob-work">
                <h2>Add a request</h2>
                <p className="ob-sub">Use any team name. Requests with the same name go to the same desk. Your approval records a decision here. It does not perform the task externally.</p>
                <div className="ob-work-fields">
                  <label>Team<input className="ob-input" placeholder="Quality control" maxLength={60} value={queue} onChange={e=>setQueue(e.target.value)} /></label>
                  <label>Requested action<input className="ob-input" placeholder="Check batch 42 before dispatch" maxLength={500} value={action} onChange={e=>setAction(e.target.value)} /></label>
                  <label>Due (optional)<input className="ob-input" type="date" value={due} onChange={e=>setDue(e.target.value)} /></label>
                  <button className="ob-btn" type="button" onClick={addRow}>+ Add</button>
                </div>
              </div>
              <div className="ob-field">
                <label htmlFor="ob-doc">
                  {editId
                    ? "Add more paperwork, invoices, quotes, reviews, or notes (optional)"
                    : "Optional: paste a few facts, invoices, quotes, reviews, or upload a small .csv / .txt"}
                </label>
                {editId && priorDoc && (
                  <div className="ob-prior-doc" aria-label="Previously added paperwork">
                    <b>Previously added:</b>{"\n"}{priorDoc}
                  </div>
                )}
                <p className="ob-sub">Add requests above or paste CSV rows. For example, <code>work, Dispatch, Check shipment</code> or <code>invoice, Client, 45000, 2026-11-10</code>. Plain notes stay in memory. The demo clock starts on 21 December 2026.</p>
                <div className="ob-samples">
                  {SAMPLES.map(s => <button key={s.label} className="ob-btn ob-btn-sm" type="button" onClick={() => setDocText(v=> [v.trim(),s.text].filter(Boolean).join("\n"))}>{s.label}</button>)}
                  <label className="ob-btn ob-btn-sm" style={{ cursor: "pointer" }}>
                    Upload .csv / .txt
                    <input type="file" accept=".txt,.csv,text/plain,text/csv" style={{ display: "none" }} onChange={onFile} />
                  </label>
                </div>
                <textarea
                  id="ob-doc"
                  className="ob-textarea"
                  value={docText}
                  onChange={(e) => setDocText(e.target.value)}
                  placeholder={editId ? "Paste additional invoices, quotes, reviews, or notes to ingest now..." : "Optional: paste notes or CSV lines here..."}
                />
              </div>

              <details className="ob-options"><summary>Optional specialist demos and approval rules</summary>
              <div className="ob-field">
                <span className="ob-label">Logical data regions</span>
                <div className="ob-regions">
                  <span className="ob-pill on">India (IN) — default</span>
                  {(
                    <label className={`ob-pill ${useUae ? "on" : ""}`}>
                      <input type="checkbox" checked={useUae} onChange={(e) => {
                        setUseUae(e.target.checked);
                        if (e.target.checked && !helpers.includes("tax_uae")) setHelpers((h) => [...h, "tax_uae"]);
                        if (!e.target.checked) setHelpers((h) => h.filter((x) => x !== "tax_uae"));
                      }} />
                      Dubai / UAE (UAE partition)
                    </label>
                  )}
                  {(
                    <label className={`ob-pill ${useSa ? "on" : ""}`}>
                      <input type="checkbox" checked={useSa} onChange={(e) => setUseSa(e.target.checked)} />
                      Makkah Ops (Saudi Arabia SA partition)
                    </label>
                  )}
                </div>
              </div>

              <div className="ob-field">
                <span className="ob-label">Which helpers should be active?</span>
                <p className="ob-sub">Choose extra demonstrations here. If a selected helper lacks records, the demo adds labelled examples.</p>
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
                <span className="ob-label">Owner approval rules</span>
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
                    {(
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

              </details>
              {preview && <section className="ob-import" aria-live="polite">
                <h3>Where the work goes</h3>
                {!!routes.size && <div className="ob-routing" aria-label="Proposed assignment by team">
                  <strong>Coordinator</strong>
                  <ul>{[...routes].map(([key, row]) =>
                    <li key={key}><b>{row.title}</b><span>{row.description}</span><strong>{row.count}</strong></li>)}</ul>
                </div>}
                {preview.work.map((w,i)=><div className="ob-invoice" key={i}><strong>{w.queue}</strong><span>{w.action}</span><span>{w.due || "No deadline"}</span></div>)}
                {preview.errors.length > 0 && <div role="alert" className="ob-err">
                  <strong>Nothing saved. Fix these rows to continue.</strong>
                  {preview.errors.map(msg => <p key={msg}>{msg}</p>)}
                </div>}
                {preview.counts.notes > 0 && <p>{preview.counts.notes} notes saved for context. Notes do not create tasks.</p>}
                {preview.regions.length > 0 && <p>Detected regions: {preview.regions.join(", ")}. Check your region settings before continuing.</p>}
                {preview.invoices.map((inv, i) => <div className="ob-invoice" key={i}>
                  <strong>{inv.client_name}</strong><span>{inv.amount.toLocaleString("en-IN", {style:"currency", currency:"INR"})}</span>
                  <span>Due {inv.due}</span></div>)}
                <small>Check the assignments before saving. Custom requests stay with the owner for a decision.</small>
              </section>}
              {error && <div className="ob-err" role="alert">{error}</div>}

              {plan && <p className="ob-sub" role="status">{selectedRequests(plan).length
                ? "From your description · " + selectedRequests(plan).map(r => r.queue).join(" · ")
                : "No suggested requests selected. Only manual requests, imports and chosen demos will be included."}</p>}
              <div className="ob-actions-bar" id="ob-submit">
                <button type="submit" className="ob-btn ob-btn-primary" disabled={busy || !!preview?.errors.length}>
                  {queue.trim() || action.trim() || due ? "Add request" : docText.trim() && !preview ? (busy ? "Checking rows…" : "Review import") : busy
                    ? (editId ? "Re-fitting your team…" : "Growing your team…")
                    : (editId ? "Save changes & re-fit team" : "Create my team")}
                </button>
                <span className="ob-sub" style={{ margin: 0 }}>
                  Temporary demo. Use fictional or redacted records only.
                </span>
              </div>
            </form>

            <HonestyTable />
          </>
        ) : (
          <>
            <div className="ob-head">
              <h1>
                {created.company.name}: {result?.mode === "updated" ? "team re-fitted" : "team grown"}
              </h1>
              <p>
                {result?.mode === "updated"
                  ? "Your company settings and paperwork were updated in place. Every helper change was recorded in the evolution log (pauses and splits can be undone in the Team tab)."
                  : <>Mycelium started from <b>1 helper (Coordinator)</b> and grew <b>{created.fitted.growth.events.filter((e) => e.kind === "grew").length} fitted helper(s)</b> as work arrived. Open the dashboard to review the work.</>}
              </p>
            </div>

            <div className="ob-actions-bar">
              <a
                className="ob-btn ob-btn-chilli"
                href={`?view=details&c=${encodeURIComponent(created.id)}`}
              >
                Open owner dashboard →
              </a>
              <button type="button" className="ob-btn" onClick={() => void copyLink(created)}>
                {copied ? "Template copied" : "Copy template"}
              </button>
              <button type="button" className="ob-btn" onClick={() => setResult(null)}>
                Back to My companies
              </button>
            </div>

            {result?.mode === "updated" && created.refit && (
              <section className="ob-card" aria-label="What changed during re-fit">
                <h2>What changed during this re-fit</h2>
                <ul className="ob-timeline">
                  {created.refit.grown.length > 0 && (
                    <li className="ob-step"><b>Grew new helper(s) (grow.v1):</b> {created.refit.grown.join(", ")}</li>
                  )}
                  {created.refit.woken.length > 0 && (
                    <li className="ob-step"><b>Woke dormant helper(s):</b> {created.refit.woken.join(", ")}</li>
                  )}
                  {created.refit.paused.length > 0 && (
                    <li className="ob-step"><b>Paused unused helper(s) (can be undone in Team tab):</b> {created.refit.paused.join(", ")}</li>
                  )}
                  {created.refit.config_changed && (
                    <li className="ob-step"><b>Updated settings & PolicyGuard guardrails</b> (recorded in the event timeline).</li>
                  )}
                  {Object.values(created.refit.paperwork_added).some((n) => n > 0) && (
                    <li className="ob-step">
                      <b>Ingested new paperwork:</b>{" "}
                      {Object.entries(created.refit.paperwork_added)
                        .filter(([, n]) => n > 0)
                        .map(([k, n]) => `${n} ${k.replace("_", " ")}`)
                        .join(", ")}
                    </li>
                  )}
                </ul>
              </section>
            )}

            <section className="ob-card" aria-label="How your team grew">
              <div>
                <h2>How your team grew</h2>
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
