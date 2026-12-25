import { StrictMode, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";

// The team page (the new site) is the default at the plain address. ?view=details is the inside view,
// ?view=classic the earlier front page, ?view=grow the earlier grow screen. Each loads only when asked for.
const q = new URLSearchParams(location.search);
const wantsApp = ["details", "hood", "story"].includes(q.get("view") ?? "") ||
  ["tab", "mock", "replay"].some((k) => q.has(k));

const el = document.getElementById("root")!;

if (q.get("view") === "classic") {
  // The earlier front page, kept as it was (client-rendered now: the plain address no longer prerenders it).
  void import("./front/FrontPage").then(({ FrontPage }) => createRoot(el).render(<StrictMode><FrontPage /></StrictMode>));
} else if (q.get("view") === "grow") {
  // The earlier grow screen: its own small chunk (front CSS + grow CSS), no dashboard code.
  void import("./grow/Grow").then(({ Grow }) => createRoot(el).render(<StrictMode><Grow /></StrictMode>));
} else if (q.get("view") === "film") {
  // Site v3: the film you can operate (pre-rendered shots, live words). Its own chunk.
  void import("./film/Film").then(({ Film }) => createRoot(el).render(<StrictMode><Film /></StrictMode>));
} else if (!wantsApp) {
  void import("./team/Team").then(({ Team }) => createRoot(el).render(<StrictMode><Team /></StrictMode>));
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
