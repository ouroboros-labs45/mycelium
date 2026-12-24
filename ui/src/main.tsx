import { StrictMode, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";

// The front page is the default. The glass-box dashboard (and the older story mode) load
// only when asked for, so the front page never pulls in the dashboard's CSS or fonts.
const q = new URLSearchParams(location.search);
const wantsApp = ["details", "hood", "story"].includes(q.get("view") ?? "") ||
  ["tab", "mock", "replay"].some((k) => q.has(k));

const Root = q.get("view") === "grow"
  ? lazy(() => import("./grow/Grow").then((m) => ({ default: m.Grow })))
  : wantsApp
  ? lazy(async () => {
      await Promise.all([import("./tokens.css"), import("./styles.css"), import("./story/story.css")]);
      return import("./App");
    })
  : lazy(() => import("./front/FrontPage").then((m) => ({ default: m.FrontPage })));

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Suspense fallback={null}>
      <Root />
    </Suspense>
  </StrictMode>,
);
