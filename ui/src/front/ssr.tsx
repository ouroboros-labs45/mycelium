// Build-time only: renders the front page with its seeded values into dist/index.html (scripts/prerender.mjs),
// so the whole first screen paints from the HTML before any JavaScript or data arrives.
import { StrictMode } from "react";
import { renderToString } from "react-dom/server";
import { FrontPage } from "./FrontPage";

export const render = () => renderToString(<StrictMode><FrontPage /></StrictMode>);
