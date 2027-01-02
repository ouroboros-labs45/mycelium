import { StrictMode, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";

// Open the business builder at the plain address. ?view=details is the inside view,
// ?view=classic the earlier front page, ?view=grow the earlier grow screen, ?view=team the earlier team page.
// Each loads only when asked for. ?view=film opens the animated business chooser.
const q = new URLSearchParams(location.search);
const wantsApp = ["details", "hood", "story"].includes(q.get("view") ?? "") ||
  ["tab", "mock", "replay", "c"].some((k) => q.has(k));

const el = document.getElementById("root")!;

// The plain address opens the redesign on the repair shop sample. The earlier app stays at /?view=onboard.
if (location.pathname === "/" && !location.search) history.replaceState(null, "", "/next/past");

if (location.pathname === "/next" || location.pathname.startsWith("/next/") || q.get("view") === "redesign") {
  // The redesign (Past, Today, Ahead, Team) at /next/*. Its own chunk; ?view=next stays the engine's screen.
  void import("./next/NextApp").then(({ NextApp }) => createRoot(el).render(<StrictMode><NextApp /></StrictMode>));
} else if (q.get("view") === "next") {
  // Mycelium next: Rewind, Work, Grow, Dream, Inbox for any business's CSVs. Its own chunk.
  void import("./next/Next").then(({ Next }) => createRoot(el).render(<StrictMode><Next /></StrictMode>));
} else if (q.get("view") === "fees") {
  void import("./Fees").then(({ Fees }) => createRoot(el).render(<Fees />));
} else if (q.get("view") === "onboard" || (!q.has("view") && !wantsApp && !q.has("b"))) {
  // Bring-your-company onboarding flow: its own small chunk.
  void import("./onboard/Onboard").then(({ Onboard }) => createRoot(el).render(<StrictMode><Onboard /></StrictMode>));
} else if (q.get("view") === "classic") {
  // Start with one reviewable decision.
  void import("./front/FrontPage").then(({ FrontPage }) => createRoot(el).render(<StrictMode><FrontPage /></StrictMode>));
} else if (q.get("view") === "grow") {
  // The earlier grow screen: its own small chunk (front CSS + grow CSS), no dashboard code.
  void import("./grow/Grow").then(({ Grow }) => createRoot(el).render(<StrictMode><Grow /></StrictMode>));
} else if (q.get("view") === "team") {
  // The earlier team page (site v2).
  void import("./team/Team").then(({ Team }) => createRoot(el).render(<StrictMode><Team /></StrictMode>));
} else if (!wantsApp) {
  // Site v3: the film you can operate (pre-rendered shots, live words). Its own chunk.
  void import("./film/Film").then(({ Film }) => createRoot(el).render(<StrictMode><Film /></StrictMode>));
} else {
  const App = lazy(async () => {
    await Promise.all([import("./tokens.css"), import("./styles.css"), import("./story/story.css")]);
    return import("./App");
  });
  createRoot(el).render(
    <StrictMode>
      <Suspense fallback={null}>
        <App />
      </Suspense>
    </StrictMode>,
  );
}
