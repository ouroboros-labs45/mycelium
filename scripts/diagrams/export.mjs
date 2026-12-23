#!/usr/bin/env node
/**
 * Headless Excalidraw v2 (.excalidraw) -> SVG (.svg) exporter for Mycelium.
 *
 * Uses `roughjs` directly (pure JS, zero native addons, linux-arm64 safe) because
 * `@excalidraw/utils` depends on browser DOM/Canvas APIs (`window`, `Path2D`,
 * `browser-fs-access`). Every `.excalidraw` file remains valid Excalidraw v2 JSON
 * (roughness: 1, fontFamily: 1 Virgil) that opens cleanly in Excalidraw.
 *
 * Usage:
 *   node scripts/diagrams/export.mjs                      # export all docs/diagrams/*.excalidraw
 *   node scripts/diagrams/export.mjs path/to/a.excalidraw # export specific file(s)
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import rough from "roughjs";

// ============================================================================
// SINGLE BRAND / COLOUR CONSTANT (Task 15: edit here to re-skin all diagrams)
// Neutral ink (#1e1e1e) + 3 semantic fills from ui/src/styles.css:
//   --accent / --green (#58d6a0), --blue (#6aa8ff), --amber (#f0b44c)
// ============================================================================
export const PALETTE = {
  background: "#ffffff",
  stroke: "#1e1e1e",
  mutedStroke: "#5c6773",
  text: "#1e1e1e",
  mutedText: "#4b5563",
  fills: {
    neutral: "#f4f6f8",
    accent: "#58d6a0", // ui/src/styles.css --accent (--green)
    blue: "#6aa8ff",   // ui/src/styles.css --blue
    amber: "#f0b44c",  // ui/src/styles.css --amber
  },
  // Translucent wash + subtle hand-drawn hachure keeps #1e1e1e text high-contrast
  tintedFillOpacity: 0.18,
  hachureOpacity: 0.34,
};

// Canonical colours authored in docs/diagrams/*.excalidraw -> resolved via PALETTE
const STROKE_MAP = {
  "#1e1e1e": PALETTE.stroke,
  "#5c6773": PALETTE.mutedStroke,
};
const TEXT_MAP = {
  "#1e1e1e": PALETTE.text,
  "#4b5563": PALETTE.mutedText,
  "#5c6773": PALETTE.mutedText,
};
const FILL_MAP = {
  "#f4f6f8": { color: PALETTE.fills.neutral, tinted: false },
  "#58d6a0": { color: PALETTE.fills.accent, tinted: true },
  "#6aa8ff": { color: PALETTE.fills.blue, tinted: true },
  "#f0b44c": { color: PALETTE.fills.amber, tinted: true },
};

const FONT_STACKS = {
  1: "'Virgil', 'Segoe Print', 'Bradley Hand', 'Chalkboard SE', 'DejaVu Sans', sans-serif",
  2: "'Helvetica Neue', 'Inter', 'DejaVu Sans', sans-serif",
  3: "'Cascadia Code', 'DejaVu Sans Mono', ui-monospace, monospace",
};

const generator = rough.generator();

function escapeXml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function mapStroke(hex) {
  if (!hex || hex === "transparent") return "none";
  return STROKE_MAP[hex.toLowerCase()] ?? hex;
}

function mapText(hex) {
  if (!hex || hex === "transparent") return PALETTE.text;
  return TEXT_MAP[hex.toLowerCase()] ?? hex;
}

function mapFill(hex) {
  if (!hex || hex === "transparent") return null;
  return FILL_MAP[hex.toLowerCase()] ?? { color: hex, tinted: true };
}

function dashArray(style, strokeWidth) {
  if (style === "dashed") return `${Math.max(7, strokeWidth * 4.5)} ${Math.max(5, strokeWidth * 3)}`;
  if (style === "dotted") return `${Math.max(2, strokeWidth * 1.2)} ${Math.max(4, strokeWidth * 2.5)}`;
  return null;
}

function roundedRectPath(x, y, w, h, r) {
  const rr = Math.min(r, w / 2, h / 2);
  return [
    `M ${x + rr} ${y}`,
    `L ${x + w - rr} ${y}`,
    `Q ${x + w} ${y} ${x + w} ${y + rr}`,
    `L ${x + w} ${y + h - rr}`,
    `Q ${x + w} ${y + h} ${x + w - rr} ${y + h}`,
    `L ${x + rr} ${y + h}`,
    `Q ${x} ${y + h} ${x} ${y + h - rr}`,
    `L ${x} ${y + rr}`,
    `Q ${x} ${y} ${x + rr} ${y}`,
    "Z",
  ].join(" ");
}

function diamondPath(x, y, w, h) {
  const cx = x + w / 2;
  const cy = y + h / 2;
  return `M ${cx} ${y} L ${x + w} ${cy} L ${cx} ${y + h} L ${x} ${cy} Z`;
}

function renderDrawablePaths(drawable, { dash = null, strokeOpacity = 1, fillOpacity = 1 } = {}) {
  const paths = generator.toPaths(drawable);
  return paths
    .map((p) => {
      const isFill = p.stroke === "none";
      const attrs = [`d="${p.d}"`];
      if (isFill) {
        attrs.push(`fill="${p.fill}"`, `stroke="none"`);
        if (fillOpacity < 1) attrs.push(`fill-opacity="${fillOpacity}"`);
      } else {
        attrs.push(
          `fill="none"`,
          `stroke="${p.stroke}"`,
          `stroke-width="${p.strokeWidth}"`,
          `stroke-linecap="round"`,
          `stroke-linejoin="round"`,
        );
        if (dash) attrs.push(`stroke-dasharray="${dash}"`);
        if (strokeOpacity < 1) attrs.push(`stroke-opacity="${strokeOpacity}"`);
      }
      return `<path ${attrs.join(" ")} />`;
    })
    .join("\n    ");
}

function renderShape(el) {
  const stroke = mapStroke(el.strokeColor);
  const fillInfo = mapFill(el.backgroundColor);
  const strokeWidth = el.strokeWidth ?? 1.5;
  const roughness = el.roughness ?? 1;
  const seed = el.seed ?? 1;
  const dash = dashArray(el.strokeStyle, strokeWidth);
  const opacity = (el.opacity ?? 100) / 100;
  const parts = [];

  const isRounded = el.type === "rectangle" && el.roundness != null;
  const radius = isRounded ? Math.min(14, Math.min(el.width, el.height) * 0.2) : 0;

  // 1) Clean translucent wash behind tinted shapes (or solid fill for neutral cards)
  if (fillInfo) {
    const washOpacity = fillInfo.tinted ? PALETTE.tintedFillOpacity : 0.92;
    if (el.type === "rectangle") {
      parts.push(
        `<rect x="${el.x}" y="${el.y}" width="${el.width}" height="${el.height}"` +
          (radius ? ` rx="${radius}" ry="${radius}"` : "") +
          ` fill="${fillInfo.color}" fill-opacity="${washOpacity}" stroke="none" />`,
      );
    } else if (el.type === "diamond") {
      parts.push(
        `<path d="${diamondPath(el.x, el.y, el.width, el.height)}" fill="${fillInfo.color}" fill-opacity="${washOpacity}" stroke="none" />`,
      );
    } else if (el.type === "ellipse") {
      parts.push(
        `<ellipse cx="${el.x + el.width / 2}" cy="${el.y + el.height / 2}" rx="${el.width / 2}" ry="${el.height / 2}"` +
          ` fill="${fillInfo.color}" fill-opacity="${washOpacity}" stroke="none" />`,
      );
    }

    // 2) Optional hand-drawn hachure lines for Excalidraw texture on tinted fills
    if (fillInfo.tinted && (el.fillStyle ?? "hachure") === "hachure") {
      const hOpts = {
        roughness,
        seed: seed + 17,
        stroke: "none",
        fill: fillInfo.color,
        fillStyle: "hachure",
        hachureAngle: -41,
        hachureGap: 10,
        fillWeight: 0.9,
      };
      let hDraw;
      if (el.type === "rectangle") {
        hDraw = isRounded
          ? generator.path(roundedRectPath(el.x, el.y, el.width, el.height, radius), hOpts)
          : generator.rectangle(el.x, el.y, el.width, el.height, hOpts);
      } else if (el.type === "diamond") {
        hDraw = generator.path(diamondPath(el.x, el.y, el.width, el.height), hOpts);
      } else if (el.type === "ellipse") {
        hDraw = generator.ellipse(el.x + el.width / 2, el.y + el.height / 2, el.width, el.height, hOpts);
      }
      if (hDraw) {
        parts.push(renderDrawablePaths(hDraw, { strokeOpacity: PALETTE.hachureOpacity }));
      }
    }
  }

  // 3) Hand-drawn outer border via roughjs
  if (stroke !== "none") {
    const sOpts = {
      roughness,
      seed,
      stroke,
      strokeWidth,
      bowing: 0.8,
      disableMultiStroke: el.strokeStyle === "dashed" || el.strokeStyle === "dotted",
    };
    let sDraw;
    if (el.type === "rectangle") {
      sDraw = isRounded
        ? generator.path(roundedRectPath(el.x, el.y, el.width, el.height, radius), sOpts)
        : generator.rectangle(el.x, el.y, el.width, el.height, sOpts);
    } else if (el.type === "diamond") {
      sDraw = generator.path(diamondPath(el.x, el.y, el.width, el.height), sOpts);
    } else if (el.type === "ellipse") {
      sDraw = generator.ellipse(el.x + el.width / 2, el.y + el.height / 2, el.width, el.height, sOpts);
    }
    if (sDraw) {
      parts.push(renderDrawablePaths(sDraw, { dash }));
    }
  }

  const gAttr = opacity < 1 ? ` opacity="${opacity}"` : "";
  return `<g data-id="${escapeXml(el.id)}"${gAttr}>\n    ${parts.join("\n    ")}\n  </g>`;
}

function renderArrowhead(fromPt, toPt, headType, stroke, strokeWidth, seed) {
  if (!headType) return "";
  const dx = toPt[0] - fromPt[0];
  const dy = toPt[1] - fromPt[1];
  const len = Math.hypot(dx, dy);
  if (len < 1e-3) return "";
  const ux = dx / len;
  const uy = dy / len;
  const size = Math.max(10, strokeWidth * 6);
  const spread = 0.42; // ~24 deg
  const cos = Math.cos(spread);
  const sin = Math.sin(spread);

  const p1 = [toPt[0] - size * (ux * cos - uy * sin), toPt[1] - size * (ux * sin + uy * cos)];
  const p2 = [toPt[0] - size * (ux * cos + uy * sin), toPt[1] - size * (-ux * sin + uy * cos)];

  if (headType === "dot") {
    return `<circle cx="${toPt[0]}" cy="${toPt[1]}" r="${Math.max(3, strokeWidth * 2)}" fill="${stroke}" />`;
  }
  if (headType === "triangle") {
    const poly = generator.polygon([toPt, p1, p2], {
      roughness: 0.6,
      seed: seed + 31,
      stroke,
      strokeWidth,
      fill: stroke,
      fillStyle: "solid",
    });
    return renderDrawablePaths(poly);
  }
  // Default Excalidraw open V-arrow
  const l1 = generator.line(p1[0], p1[1], toPt[0], toPt[1], { roughness: 0.6, seed: seed + 31, stroke, strokeWidth });
  const l2 = generator.line(p2[0], p2[1], toPt[0], toPt[1], { roughness: 0.6, seed: seed + 37, stroke, strokeWidth });
  return `${renderDrawablePaths(l1)}\n    ${renderDrawablePaths(l2)}`;
}

function renderLineOrArrow(el) {
  const stroke = mapStroke(el.strokeColor);
  const strokeWidth = el.strokeWidth ?? 1.5;
  const roughness = el.roughness ?? 1;
  const seed = el.seed ?? 1;
  const dash = dashArray(el.strokeStyle, strokeWidth);
  const opacity = (el.opacity ?? 100) / 100;
  const pts = (el.points ?? [[0, 0]]).map(([px, py]) => [el.x + px, el.y + py]);
  if (pts.length < 2) return "";

  const lOpts = {
    roughness,
    seed,
    stroke,
    strokeWidth,
    bowing: 0.6,
    disableMultiStroke: el.strokeStyle === "dashed" || el.strokeStyle === "dotted",
  };
  const draw = el.roundness != null && pts.length > 2
    ? generator.curve(pts, lOpts)
    : generator.linearPath(pts, lOpts);

  const parts = [renderDrawablePaths(draw, { dash })];
  if (el.type === "arrow") {
    if (el.endArrowhead !== null) {
      parts.push(renderArrowhead(pts[pts.length - 2], pts[pts.length - 1], el.endArrowhead ?? "arrow", stroke, strokeWidth, seed));
    }
    if (el.startArrowhead) {
      parts.push(renderArrowhead(pts[1], pts[0], el.startArrowhead, stroke, strokeWidth, seed + 53));
    }
  }
  const gAttr = opacity < 1 ? ` opacity="${opacity}"` : "";
  return `<g data-id="${escapeXml(el.id)}"${gAttr}>\n    ${parts.filter(Boolean).join("\n    ")}\n  </g>`;
}

function renderText(el, byId) {
  const color = mapText(el.strokeColor);
  const fontSize = el.fontSize ?? 15;
  const fontFamily = FONT_STACKS[el.fontFamily ?? 1] ?? FONT_STACKS[1];
  const lineHeight = (el.lineHeight ?? 1.25) * fontSize;
  const lines = String(el.text ?? "").split("\n");
  const container = el.containerId ? byId.get(el.containerId) : null;

  const align = el.textAlign ?? (container ? "center" : "left");
  const anchor = align === "center" ? "middle" : align === "right" ? "end" : "start";

  let tx;
  let firstY;
  if (container && container.type !== "arrow" && container.type !== "line") {
    tx = align === "center"
      ? container.x + container.width / 2
      : align === "right"
        ? container.x + container.width - 10
        : container.x + 12;
    const totalH = lines.length * lineHeight;
    const vAlign = el.verticalAlign ?? "middle";
    const startY = vAlign === "top"
      ? container.y + 10
      : container.y + (container.height - totalH) / 2;
    firstY = startY + lineHeight * 0.5;
  } else {
    tx = align === "center"
      ? el.x + (el.width ?? 0) / 2
      : align === "right"
        ? el.x + (el.width ?? 0)
        : el.x;
    firstY = el.y + lineHeight * 0.5;
  }

  // Subtle white halo on small standalone annotations (e.g. arrow labels) keeps text legible over lines
  const halo = !container && el.customData?.halo !== false && fontSize <= 14
    ? ` paint-order="stroke" stroke="${PALETTE.background}" stroke-width="3.5" stroke-linejoin="round"`
    : "";
  const weight = el.customData?.bold ? ` font-weight="700"` : "";
  const tspans = lines
    .map((line, i) => {
      const y = (firstY + i * lineHeight).toFixed(1);
      return `<tspan x="${tx.toFixed(1)}" y="${y}">${escapeXml(line)}</tspan>`;
    })
    .join("");

  return (
    `<text data-id="${escapeXml(el.id)}" font-family="${escapeXml(fontFamily)}" font-size="${fontSize}"` +
    ` fill="${color}" text-anchor="${anchor}" dominant-baseline="central"${weight}${halo}>${tspans}</text>`
  );
}

function computeBounds(elements) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;

  const expand = (x, y) => {
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  };

  for (const el of elements) {
    if (el.isDeleted) continue;
    if (el.type === "arrow" || el.type === "line") {
      for (const [px, py] of el.points ?? [[0, 0]]) {
        expand(el.x + px, el.y + py);
      }
    } else {
      expand(el.x, el.y);
      expand(el.x + (el.width ?? 0), el.y + (el.height ?? 0));
    }
  }
  if (!Number.isFinite(minX)) return { x: 0, y: 0, width: 800, height: 600 };
  const pad = 28;
  return {
    x: Math.floor(minX - pad),
    y: Math.floor(minY - pad),
    width: Math.ceil(maxX - minX + pad * 2),
    height: Math.ceil(maxY - minY + pad * 2),
  };
}

export function exportExcalidrawToSvg(doc) {
  if (!doc || doc.type !== "excalidraw" || doc.version !== 2 || !Array.isArray(doc.elements)) {
    throw new Error("Invalid Excalidraw v2 JSON (expected type='excalidraw', version=2, elements=[])");
  }
  const elements = doc.elements.filter((e) => !e.isDeleted);
  const byId = new Map(elements.map((e) => [e.id, e]));
  const box = computeBounds(elements);

  const rendered = [];
  for (const el of elements) {
    if (el.type === "rectangle" || el.type === "diamond" || el.type === "ellipse") {
      rendered.push(renderShape(el));
    } else if (el.type === "arrow" || el.type === "line") {
      rendered.push(renderLineOrArrow(el));
    } else if (el.type === "text") {
      rendered.push(renderText(el, byId));
    }
  }

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${box.x} ${box.y} ${box.width} ${box.height}" width="${box.width}" height="${box.height}" role="img">`,
    `  <rect x="${box.x}" y="${box.y}" width="${box.width}" height="${box.height}" fill="${PALETTE.background}" />`,
    `  ${rendered.join("\n  ")}`,
    `</svg>`,
    "",
  ].join("\n");
}

// ============================================================================
// CLI entrypoint
// ============================================================================
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..", "..");
const DEFAULT_DIAGRAM_DIR = path.join(REPO_ROOT, "docs", "diagrams");

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  const args = process.argv.slice(2);
  let files = [];
  if (args.length === 0) {
    if (!fs.existsSync(DEFAULT_DIAGRAM_DIR)) {
      console.error(`Directory not found: ${DEFAULT_DIAGRAM_DIR}`);
      process.exit(1);
    }
    files = fs
      .readdirSync(DEFAULT_DIAGRAM_DIR)
      .filter((f) => f.endsWith(".excalidraw"))
      .sort()
      .map((f) => path.join(DEFAULT_DIAGRAM_DIR, f));
  } else {
    for (const arg of args) {
      const full = path.resolve(arg);
      if (fs.statSync(full).isDirectory()) {
        for (const f of fs.readdirSync(full).filter((x) => x.endsWith(".excalidraw")).sort()) {
          files.push(path.join(full, f));
        }
      } else {
        files.push(full);
      }
    }
  }

  if (files.length === 0) {
    console.error("No .excalidraw files found to export.");
    process.exit(1);
  }

  for (const src of files) {
    const doc = JSON.parse(fs.readFileSync(src, "utf8"));
    const svg = exportExcalidrawToSvg(doc);
    const dst = src.replace(/\.excalidraw$/, ".svg");
    fs.writeFileSync(dst, svg, "utf8");
    console.log(`exported ${path.relative(REPO_ROOT, dst)}`);
  }
}
