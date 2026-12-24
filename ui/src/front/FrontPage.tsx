// The approved front page (brand/v3/look-v4-front-page.html), ported 1:1 with live numbers.
// Markup, classes and copy follow the approved file; front.css is generated from it.
import { useEffect, useRef, useState } from "react";
import "./front.css";
import { api, ApiError } from "../api";
import { inr, loadFront, num, openClaimsLeft, type FrontData } from "./frontData";
import { SEED } from "./seed";

type Said = { h: string; p: string; t: string } | null;

const left = (n: number | null) => (n == null || n <= 0 ? "" : `${n} more to look at.`);

async function remaining(exceptId: string): Promise<number | null> {
  try { return openClaimsLeft(await api.decisions(), exceptId); } catch { return null; }
}

/** Plain-voice messages for anything that isn't a clean yes/no. */
function trouble(e: unknown): Said {
  if (e instanceof ApiError && e.status === 429)
    return { h: "One moment.", p: "Lots of people are trying this right now. Wait a few seconds and try again.", t: "" };
  return { h: "Can’t reach the shop right now.", p: "Nothing was sent. Check your connection and try again.", t: "" };
}

export function FrontPage() {
  // First paint uses the seeded values (also baked into index.html); live data replaces them quietly.
  const [data, setData] = useState<FrontData>(SEED);
  const live = useRef<Promise<FrontData | null> | null>(null);
  const [loadErr, setLoadErr] = useState<Said>(null);
  const [said, setSaid] = useState<Said>(null);
  const busy = useRef(false);
  const again = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    document.title = "Mycelium";
    document.documentElement.style.colorScheme = "light";
    document.documentElement.dataset.ready = "1"; // buttons are wired from here on
    let io: IntersectionObserver | null = null;
    live.current = loadFront((count) => {
      const run = () => { io?.disconnect(); void count().then((n) => { if (n != null) setData((d) => ({ ...d, appOrders: n })); }); };
      const jobs = document.getElementById("check");
      if (!jobs || !("IntersectionObserver" in window)) return run();
      io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) run(); }, { rootMargin: "200px" });
      io.observe(jobs);
    })
      .then((d) => {
        setData((cur) => ({ ...d, appOrders: cur.appOrders }));
        // Which seeded values differed from live (front-qa expects none; update seed.ts if the demo data changes).
        const diff = (Object.keys(SEED) as (keyof FrontData)[]).filter((k) => k !== "disputeId" && k !== "disputeStatus" && k !== "appOrders" && JSON.stringify(SEED[k]) !== JSON.stringify(d[k]));
        Object.assign(document.documentElement.dataset, { live: "1", seedDiff: diff.join(",") });
        return d;
      })
      .catch((e) => { setLoadErr(trouble(e)); return null; });
    return () => io?.disconnect();
  }, []);

  useEffect(() => { if (said) again.current?.focus(); }, [said]);

  // Canvas art + the jobs thread (verbatim port of the approved page script, numbers live).
  useEffect(() => {
    if (!data) return;
    const $ = (i: string) => document.getElementById(i)!;
    const rnd = (s: number) => () => (s = Math.imul(s ^ s >>> 15, 2246822507) + 0x9e3779b9 | 0, ((s ^ s >>> 13) >>> 0) / 4294967296);
    const fit = (c: HTMLCanvasElement): [CanvasRenderingContext2D, number, number] => {
      const d = Math.min(devicePixelRatio || 1, 2), w = c.clientWidth, h = c.clientHeight;
      c.width = w * d; c.height = h * d; const x = c.getContext("2d")!; x.scale(d, d); return [x, w, h];
    };
    const dots = () => {
      const c = document.getElementById("c") as HTMLCanvasElement | null; if (!c || !data.appOrders) return;
      const [x, w, h] = fit(c), N = data.appOrders, cols = Math.ceil(Math.sqrt(N * w / h)), rows = Math.ceil(N / cols), sx = w / cols, sy = (h - 34) / rows, q = Math.min(sx, sy) * .27;
      x.fillStyle = "#8B6A80";
      for (let i = 0; i < N; i++) { x.beginPath(); x.arc((i % cols + .5) * sx, ((i / cols | 0) + .5) * sy, q, 0, 7); x.fill(); }
      const F = [[.06, .12], [.2, .12], [.2, .4], [.09, .4], [.09, .78], [.31, .78], [.31, .26], [.46, .26], [.46, .62], [.62, .62], [.62, .14], [.78, .14], [.78, .74], [.93, .74]];
      const f = F.slice(0, Math.max(2, Math.min(F.length, data.wrongOrders)));
      const p = f.map(([a, b]) => [(Math.round(a * cols) + .5) * sx, (Math.round(b * rows) + .5) * sy]), R = Math.min(w * .04, 44), L = w < 700 ? 9 : 17;
      x.strokeStyle = "#F7B50C"; x.lineWidth = L; x.lineCap = "round"; x.beginPath(); const s0 = p[0]; x.moveTo(-30, s0[1]);
      p.forEach((a, i) => { const n = p[i + 1]; if (n) x.arcTo(a[0], a[1], n[0], n[1], R); else x.lineTo(a[0], a[1]); }); x.stroke();
      p.forEach((a, i) => {
        const pr = p[i - 1] || [-30, s0[1]], m = i == p.length - 1 ? a : [(pr[0] + a[0]) / 2, (pr[1] + a[1]) / 2];
        x.beginPath(); x.arc(m[0], m[1], L * .98, 0, 7); x.fillStyle = "#F7B50C"; x.fill(); x.beginPath(); x.arc(m[0], m[1], L * .62, 0, 7); x.fillStyle = "#D9290F"; x.fill();
      });
    };
    const rice = () => {
      const [x, w] = fit($("r") as HTMLCanvasElement), R = w / 2, k = rnd(7); x.translate(R, R);
      const ring = (r: number, a: string, b: string) => { const g = x.createLinearGradient(-r, -r, r, r); g.addColorStop(0, a); g.addColorStop(1, b); x.fillStyle = g; x.beginPath(); x.arc(0, 0, r, 0, 7); x.fill(); };
      ring(R * .99, "#F2C08A", "#7A3410"); ring(R * .93, "#6B2A0C", "#B8682F"); ring(R * .88, "#C98A2B", "#A9660F");
      const n = w < 520 ? 5200 : 9000, l = R * .052;
      for (let i = 0; i < n; i++) {
        const a = k() * 6.283, d = Math.sqrt(k()) * R * .84, X = Math.cos(a) * d, Y = Math.sin(a) * d, s = Math.sin(X / R * 5 + 1) + Math.cos(Y / R * 6 - X / R * 3), lit = i / n;
        const c = s > .75 ? [238, 138, 20] : s > .1 ? [249, 190, 46] : [255, 246, 226]; const m = .62 + .38 * lit;
        x.strokeStyle = `rgb(${c.map((v) => v * m | 0)})`; x.lineWidth = l * .27; x.lineCap = "round";
        const t = k() * 3.142, u = Math.cos(t) * l / 2, v = Math.sin(t) * l / 2;
        x.beginPath(); x.moveTo(X - u, Y - v); x.quadraticCurveTo(X + v * .3, Y - u * .3, X + u, Y + v); x.stroke();
      }
    };
    const link = () => {
      const u = $("jb"), R = u.getBoundingClientRect();
      const L = [...u.querySelectorAll("li")].map((e) => { const q = e.getBoundingClientRect(); return [q.left - R.left + q.width / 2, q.top - R.top + q.height / 2]; });
      const rows: number[][][] = []; L.forEach((p) => { const k = rows.find((a) => Math.abs(a[0][1] - p[1]) < 20); if (k) k.push(p); else rows.push([p]); });
      const out = innerWidth < 920 ? 11 : 38, W = R.width; let d = `M${-R.left - 40} ${rows[0][0][1]}`;
      rows.forEach((a, i) => {
        const y = a[0][1], n = rows[i + 1] && rows[i + 1][0][1], r = i % 2 === 0, o = r ? W + out : -out;
        if (!n) { d += `H${r ? innerWidth : -R.left - 40}`; return; }
        const q = Math.min(out + 16, (n - y) / 2), s = r ? 1 : 0;
        d += `H${o - (r ? q : -q)}A${q} ${q} 0 0 ${s} ${o} ${y + q}V${n - q}A${q} ${q} 0 0 ${s} ${o - (r ? q : -q)} ${n}`;
      });
      $("jp").setAttribute("d", d);
    };
    let alive = true;
    document.fonts.ready.then(() => { if (alive) link(); });
    const draw = () => { link(); dots(); rice(); };
    let z: number | undefined;
    const onResize = () => { clearTimeout(z); z = window.setTimeout(draw, 120); };
    addEventListener("resize", onResize); draw();
    return () => { alive = false; removeEventListener("resize", onResize); clearTimeout(z); };
  }, [data]);

  const reset = () => { document.getElementById("b")?.classList.remove("done"); setSaid(null); busy.current = false; };

  /** Buttons work from the first paint: a click waits for the live claim if it hasn't arrived yet. */
  const liveData = async (): Promise<FrontData | null> => (data.disputeId ? data : (await live.current) ?? null);

  const yes = async () => {
    if (busy.current) return; busy.current = true;
    const data = await liveData();
    if (!data) { busy.current = false; setSaid(loadErr ?? trouble(null)); return; }
    try {
      await api.approve(data.disputeId);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const st = await api.decision(data.disputeId).then((d) => d.decision.approval_status).catch(() => "");
        const n = await remaining(data.disputeId);
        setSaid(st === "rejected"
          ? { h: "You already let this one go.", p: "Nothing was sent for this claim.", t: left(n) }
          : { h: "Already asked.", p: "This one went out earlier. Nothing new was sent.", t: left(n) });
      } else setSaid(trouble(e));
      return;
    }
    const b = document.getElementById("b")!, st = document.getElementById("st")!, bit = document.getElementById("bit")!;
    const calm = matchMedia("(prefers-reduced-motion:reduce)").matches, T = "rotate(-4.5deg) translate(9px,2px)";
    const n = remaining(data.disputeId);
    if (!calm) await bit.animate([{ transform: T }, { transform: "rotate(-10deg) translate(-4px,22px)", offset: .24, easing: "cubic-bezier(.6,0,.9,.4)" }, { transform: "rotate(18deg) translate(760px,-520px)" }], { duration: 640 }).finished;
    b.classList.add("done");
    if (!calm) {
      st.animate([{ transform: "rotate(-7deg) scale(2)", opacity: 0 }, { transform: "rotate(-7deg) scale(1)", opacity: 1 }], { duration: 150, easing: "cubic-bezier(.7,0,1,.6)" });
      b.animate([{ transform: "rotate(3deg)" }, { transform: "rotate(1.8deg) translateY(8px)" }, { transform: "rotate(3deg)" }], { duration: 230, delay: 140 });
    }
    setSaid({ h: "Done. We asked for it.", p: "The message went out with the order, the bill and the cut you agreed on. This is an example, so it went to a practice inbox, not the real app.", t: left(await n) });
  };

  const no = async () => {
    if (busy.current) return; busy.current = true;
    const data = await liveData();
    if (!data) { busy.current = false; setSaid(loadErr ?? trouble(null)); return; }
    try {
      await api.reject(data.disputeId, "Owner chose to let it go (front page)");
      setSaid({ h: "Okay. Leaving it.", p: "No message was sent. You can come back to it any time.", t: "" });
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const st = await api.decision(data.disputeId).then((d) => d.decision.approval_status).catch(() => "");
        setSaid(st === "rejected"
          ? { h: "Okay. Leaving it.", p: "You’d already let this one go. No message sent.", t: "" }
          : { h: "This one was already asked for.", p: "It went out earlier, so there’s nothing to stop now.", t: "" });
      } else setSaid(trouble(e));
    }
  };

  const H = "A full back office, without hiring one.";
  const P = `Mycelium is a team of AI helpers that runs your shop’s office work: payments, buying, complaints, tax. Right now it’s caught a delivery app paying you ${inr(data.gap)} less.`;

  const nav = (
    <nav><a className="logo" href="#"><svg width="34" height="34" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 21L6 21A3 3 0 0 0 9 18A3 3 0 0 0 6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3A3 3 0 0 1 9 6A3 3 0 0 0 12 9A3 3 0 0 0 15 6A3 3 0 0 1 18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15A3 3 0 0 0 15 18A3 3 0 0 0 18 21L21 21" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /><circle cx="3" cy="21" r="3" fill="#D9290F" /></svg><span>mycelium</span></a><a className="l" href="#jobs">What it does</a><a className="l" href="#who">Who decides</a><a className="go" href="#try">Try it</a></nav>
  );

    return (
    <>
      <header className="hero"><div className="w">{nav}
        <div className="st" id="try"><div><h1 id="h">{said ? said.h : H}</h1><p className="lead" id="p">{said ? said.p : P}</p>
          <div className="act">
            <button className="yes" id="y" hidden={!!said} onClick={yes}>Ask for it back</button>
            <button className="no" id="n" hidden={!!said} onClick={no}>Let it go</button>
            <div className="said" id="s" aria-live="polite" hidden={!said}>{said?.t && <span className="left">{said.t}</span>}{said && <><a className="yes nx" href={data.disputeId ? `?view=details&open=${encodeURIComponent(data.disputeId)}` : "?view=details"}>See why it flagged this order</a><button id="ag" ref={again} onClick={reset}>Start again</button></>}</div>
          </div></div>
          <div className="bw"><svg className="thr" viewBox="0 0 1000 1120" aria-hidden="true"><path d="M1100 95H640A70 70 0 0 0 570 165V170A70 70 0 0 0 640 240H650A70 70 0 0 1 720 310V340A70 70 0 0 1 650 410H115A70 70 0 0 0 45 480V545A70 70 0 0 0 115 615H545A72 72 0 0 1 617 687V720A72 72 0 0 1 545 792H400A70 70 0 0 0 330 862V1300" /></svg>
            <div className="bill" id="b"><div className="sh"><div className="pp"><div className="big">{data.shop}</div><small>{data.area}, {data.dateLong}</small>
              {data.items.map((it, i) => <div className="ln" key={i}>{it.name}<span>{it.qty}</span></div>)}
              <hr /><div className="sum">You should get<b>{inr(data.should)}</b></div><div className="sum">You got<b>{inr(data.got)}</b></div></div></div>
              <div className="bit sh" id="bit"><div className="in">Missing<b>{inr(data.gap)}</b></div></div><div className="stamp" id="st">Asked.</div></div></div>
        </div></div></header>
      <main><section className="jobs" id="jobs"><div className="w"><div className="top"><h2>Eight office jobs.<br />One team.</h2><p>They share one memory. When one helper learns something, the others in that country can use it.</p></div>
        <ul className="jb" id="jb"><svg aria-hidden="true"><path id="jp" /></svg>
          <li><b>Payments</b>{data.appOrders ? `Checked ${num(data.appOrders)} orders. ` : ""}Found {num(data.wrongOrders)} mistakes.</li>
          <li><b>Kitchen</b>Suggests how much to cook tomorrow.</li>
          <li><b>Complaints</b>Finds out what really went wrong.</li>
          <li><b>Prices</b>Suggests a change. You decide.</li>
          <li><b>Credit</b>Wrote {num(data.reminders)} reminders. You send them.</li>
          <li><b>Tax</b>Got the Dubai shop’s tax return ready.</li>
          <li><b>Meat</b>Drafted replies to {num(data.meatDrafts)} supplier quotes.</li>
          <li><b>Rice &amp; dal</b>Drafted {num(data.staplesDrafts)} more.</li></ul></div></section>
        {data.appOrders != null && (
          <section className="cnt" id="check"><div className="w"><div className="top"><h2>{num(data.appOrders)} orders.<br />{num(data.wrongOrders)} were wrong.</h2><p>Every dot is one order from last week. Checking them all by hand isn’t realistic. Your helpers check every one.</p></div></div><canvas id="c" role="img" aria-label={`${num(data.appOrders)} dots, one for each order, with a thread joining the ${num(data.wrongOrders)} wrong ones`} /></section>
        )}
        <section className="duo"><div className="cook"><h3>How much to cook tomorrow</h3><p>It’s still learning your shop, so it suggests and you decide.</p><canvas id="r" aria-hidden="true" /></div>
          <div className="hag"><h3>Better prices from suppliers</h3><p>One helper for meat, one for rice and dal. They draft the message. You send it.</p><div className="q">“Can you match last month’s price?”</div><small>The kind of message it drafts for you.</small></div></section>
        <section className="who w" id="who"><h2>You stay in charge.</h2><div className="row">Checking your money<b>Does it alone</b></div><div className="row">Asking for money back<b>Asks you first</b></div><div className="row n">Changing your menu prices<b>Only you</b></div><div className="row n">Reminding family clients to pay<b>Only you</b></div></section></main>
      <footer className="w"><span>Example shop with made-up orders. Nothing is really sent.</span><a className="fx" href="?view=details">See how it works inside</a></footer>
    </>
  );
}
