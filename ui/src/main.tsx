import { StrictMode, lazy, Suspense } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";

// The front page is the default. The glass-box dashboard (and the older story mode) load
// only when asked for, so the front page never pulls in the dashboard's CSS or fonts.
const q = new URLSearchParams(location.search);
const wantsApp = ["details", "hood", "story"].includes(q.get("view") ?? "") ||
  ["tab", "mock", "replay"].some((k) => q.has(k));

const el = document.getElementById("root")!;

if (q.get("view") === "team") {
  void import("./team/Team").then(({ Team }) => createRoot(el).render(<StrictMode><Team /></StrictMode>));
} else if (q.get("view") === "grow") {
  // The grow screen: its own small chunk (front CSS + grow CSS), no dashboard code.
  void import("./grow/Grow").then(({ Grow }) => createRoot(el).render(<StrictMode><Grow /></StrictMode>));
} else if (wantsApp) {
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
} else {
  // The front page is already on screen from the prerendered HTML; React takes it over in place.
  void import("./front/FrontPage").then(({ FrontPage }) => {
    const page = <StrictMode><FrontPage /></StrictMode>;
    if (el.firstElementChild) hydrateRoot(el, page); else createRoot(el).render(page);
  });
}
