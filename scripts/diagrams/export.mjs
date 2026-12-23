#!/usr/bin/env node
/**
 * Headless Excalidraw v2 (.excalidraw) -> SVG (.svg) exporter for Mycelium.
 *
 * Implements the Task 15 brand diagram spec (brand/DIAGRAMS.md):
 *   - Paper (#F5F2EA) + Ink (#111310) + semantic colour roles only
 *   - Fonts: Kalam for hand-written labels, Geist Mono CAPS for component names
 *   - Base64-embedded @font-face (from docs/diagrams/fonts/) for browser & GitHub
 *   - Roughness ~1.2, stroke 1.5-2px, hachure fills ~0.35 opacity
 *   - At most ONE lime highlighter swipe (#C6F25E) per diagram
 *
 * Uses `roughjs` directly (pure JS, zero native addons, linux-arm64 safe).
 * Every `.excalidraw` file remains valid Excalidraw v2 JSON.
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
// BRAND / DIAGRAM PALETTE (brand/DIAGRAMS.md — Task 15)
// Paper background, ink lines. Colour carries meaning; don't decorate with it.
// ============================================================================
export const PALETTE = {
  bg: "#F5F2EA",          // canvas (paper)
  cardBg: "#FAF8F2",      // subtly lifted paper for neutral cards
  frameBg: "#EFECE2",     // very subtle paper tint for grouping frames
  ink: "#111310",         // all strokes, cell outlines, arrows, primary text
  ink2: "#5A5F52",        // secondary labels, grouping frames
  fillCell: "#E8F5C8",    // hachure fill on cells (light lime tint)
  ai: "#4E6B12",          // stroke/text when the AI acted on its own (auto)
  highlight: "#C6F25E",   // lime highlighter swipe (at most ONE per diagram)
  human: "#8A5A06",       // ring/stroke for human gates, approvals, "owner approves"
  humanFill: "#F2B544",   // fill for human gates / approvals
  redline: "#A3301C",     // hard red lines (PolicyGuard deny, residency walls), dashed
  memory: "#2C6576",      // Hivemind reads/writes, dotted lines
  muted: "#6D675A",       // hibernated / shadow-mode things, dashed
  // Roughness & fill tuning (DIAGRAMS.md: roughness ~1.2, stroke 1.5–2px, hachure ~0.35)
  defaultRoughness: 1.2,
  defaultStrokeWidth: 1.7,
  hachureOpacity: 0.35,
  // Legacy aliases kept for backwards compatibility if imported
  background: "#F5F2EA",
  stroke: "#111310",
  mutedStroke: "#5A5F52",
  text: "#111310",
  mutedText: "#5A5F52",
};

// Canonical colours authored in docs/diagrams/*.excalidraw -> resolved via PALETTE
const STROKE_MAP = {
  "#111310": PALETTE.ink,
  "#5a5f52": PALETTE.ink2,
  "#4e6b12": PALETTE.ai,
  "#8a5a06": PALETTE.human,
  "#a3301c": PALETTE.redline,
  "#2c6576": PALETTE.memory,
  "#6d675a": PALETTE.muted,
  // Legacy v0 fallbacks
  "#1e1e1e": PALETTE.ink,
  "#5c6773": PALETTE.ink2,
};

const TEXT_MAP = {
  "#111310": PALETTE.ink,
  "#5a5f52": PALETTE.ink2,
  "#4e6b12": PALETTE.ai,
  "#8a5a06": PALETTE.human,
  "#a3301c": PALETTE.redline,
  "#2c6576": PALETTE.memory,
  "#6d675a": PALETTE.muted,
  // Legacy v0 fallbacks
  "#1e1e1e": PALETTE.ink,
  "#4b5563": PALETTE.ink2,
  "#5c6773": PALETTE.ink2,
};

const FILL_MAP = {
  // Neutral paper / cards / frames
  "#f5f2ea": { color: PALETTE.bg, washOpacity: 0.92, hachure: false },
  "#faf8f2": { color: PALETTE.cardBg, washOpacity: 0.92, hachure: false },
  "#efece2": { color: PALETTE.frameBg, washOpacity: 0.42, hachure: false },
  // Cell fill (light lime tint)
  "#e8f5c8": {
    color: PALETTE.fillCell,
    washOpacity: 0.65,
    hachure: true,
    hachureColor: PALETTE.ai,
    hachureOpacity: 0.13,
    hachureGap: 9,
    fillWeight: 1.0,
  },
  // Human / owner approval fill (saffron)
  "#f2b544": {
    color: PALETTE.humanFill,
    washOpacity: 0.16,
    hachure: true,
    hachureColor: PALETTE.humanFill,
    hachureOpacity: PALETTE.hachureOpacity,
    hachureGap: 8,
    fillWeight: 1.35,
  },
  // Memory / Hivemind fill (mist)
  "#2c6576": {
    color: PALETTE.memory,
    washOpacity: 0.08,
    hachure: true,
    hachureColor: PALETTE.memory,
    hachureOpacity: 0.22,
    hachureGap: 9,
    fillWeight: 1.0,
  },
  // Redline / DENY fill (chili)
  "#a3301c": {
    color: PALETTE.redline,
    washOpacity: 0.07,
    hachure: true,
    hachureColor: PALETTE.redline,
    hachureOpacity: 0.20,
    hachureGap: 9,
    fillWeight: 1.0,
  },
  // Muted / shadow / hibernating fill
  "#6d675a": {
    color: PALETTE.muted,
    washOpacity: 0.06,
    hachure: true,
    hachureColor: PALETTE.muted,
    hachureOpacity: 0.14,
    hachureGap: 11,
    fillWeight: 0.85,
  },
  // Legacy v0 fallbacks
  "#f4f6f8": { color: PALETTE.cardBg, washOpacity: 0.92, hachure: false },
  "#58d6a0": {
    color: PALETTE.fillCell,
    washOpacity: 0.65,
    hachure: true,
    hachureColor: PALETTE.ai,
    hachureOpacity: 0.13,
    hachureGap: 9,
    fillWeight: 1.0,
  },
  "#f0b44c": {
    color: PALETTE.humanFill,
    washOpacity: 0.16,
    hachure: true,
    hachureColor: PALETTE.humanFill,
    hachureOpacity: PALETTE.hachureOpacity,
    hachureGap: 8,
    fillWeight: 1.35,
  },
  "#6aa8ff": {
    color: PALETTE.memory,
    washOpacity: 0.08,
    hachure: true,
    hachureColor: PALETTE.memory,
    hachureOpacity: 0.22,
    hachureGap: 9,
    fillWeight: 1.0,
  },
};

const FONT_STACKS = {
  1: "'Kalam', 'Virgil', 'Segoe Print', cursive, sans-serif",
  2: "'Kalam', 'Helvetica Neue', sans-serif",
  3: "'Geist Mono', 'Cascadia Code', ui-monospace, monospace",
};

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..", "..");
const DEFAULT_DIAGRAM_DIR = path.join(REPO_ROOT, "docs", "diagrams");
const FONTS_DIR = path.join(DEFAULT_DIAGRAM_DIR, "fonts");

let cachedEmbeddedFontCss = null;

function buildEmbeddedFontCss() {
  if (cachedEmbeddedFontCss !== null) return cachedEmbeddedFontCss;
  const specs = [
    { file: "Kalam-Regular.ttf", family: "Kalam", weight: "400" },
    { file: "Kalam-Bold.ttf", family: "Kalam", weight: "700" },
    { file: "GeistMono-Variable.ttf", family: "Geist Mono", weight: "100 900" },
  ];
  const rules = [];
  for (const s of specs) {
    const full = path.join(FONTS_DIR, s.file);
    if (!fs.existsSync(full)) {
      throw new Error(`Missing brand font file: ${full}`);
    }
    const b64 = fs.readFileSync(full).toString("base64");
    rules.push(
      `@font-face { font-family: '${s.family}'; font-style: normal; font-weight: ${s.weight}; src: url('data:font/ttf;base64,${b64}') format('truetype'); }`,
    );
  }
  cachedEmbeddedFontCss = rules.join("\n    ");
  return cachedEmbeddedFontCss;
}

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
  if (!hex || hex === "transparent") return PALETTE.ink;
  return TEXT_MAP[hex.toLowerCase()] ?? hex;
}

function mapFill(hex, customData) {
  if (!hex || hex === "transparent") return null;
  if (customData?.frame) {
    return { color: PALETTE.frameBg, washOpacity: 0.36, hachure: false };
  }
  return FILL_MAP[hex.toLowerCase()] ?? {
    color: hex,
    washOpacity: 0.16,
    hachure: true,
    hachureColor: hex,
    hachureOpacity: PALETTE.hachureOpacity,
    hachureGap: 9,
    fillWeight: 1.1,
  };
}

function dashArray(style, strokeWidth) {
  if (style === "dashed") return `${Math.max(8, strokeWidth * 5)} ${Math.max(5.5, strokeWidth * 3.2)}`;
  if (style === "dotted") return `1.6 ${Math.max(5.5, strokeWidth * 3.4)}`;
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

function renderHighlighterSwipe(x, y, width, height, seed) {
  // Hand-drawn lime (#C6F25E) marker swipe behind the single spotlight component title
  const padX = 7;
  const swipeX = x - padX;
  const swipeW = width + padX * 2;
  const swipeH = Math.max(15, height + 3);
  const swipeY = y - swipeH * 0.52;
  const tilt = ((seed % 3) - 1) * 0.45;
  const r = 4;
  return (
    `<g class="highlighter-swipe" transform="rotate(${tilt.toFixed(2)} ${(swipeX + swipeW / 2).toFixed(1)} ${y.toFixed(1)})">\n` +
    `      <rect x="${swipeX.toFixed(1)}" y="${swipeY.toFixed(1)}" width="${swipeW.toFixed(1)}" height="${swipeH.toFixed(1)}" rx="${r}" ry="${r}" fill="${PALETTE.highlight}" fill-opacity="0.72" />\n` +
    `      <rect x="${(swipeX + 2).toFixed(1)}" y="${(swipeY + 1.5).toFixed(1)}" width="${Math.max(10, swipeW - 4).toFixed(1)}" height="${Math.max(10, swipeH - 3).toFixed(1)}" rx="${r}" ry="${r}" fill="${PALETTE.highlight}" fill-opacity="0.38" />\n` +
    `    </g>`
  );
}

function renderShape(el) {
  const stroke = mapStroke(el.strokeColor);
  const fillInfo = mapFill(el.backgroundColor, el.customData);
  const strokeWidth = el.strokeWidth ?? PALETTE.defaultStrokeWidth;
  const roughness = el.roughness ?? PALETTE.defaultRoughness;
  const seed = el.seed ?? 1;
  const dash = dashArray(el.strokeStyle, strokeWidth);
  const opacity = (el.opacity ?? 100) / 100;
  const parts = [];

  const isRounded = el.type === "rectangle" && el.roundness != null;
  const radius = isRounded ? Math.min(12, Math.min(el.width, el.height) * 0.18) : 0;

  // 1) Base paper / translucent wash
  if (fillInfo) {
    if (el.type === "rectangle") {
      parts.push(
        `<rect x="${el.x}" y="${el.y}" width="${el.width}" height="${el.height}"` +
          (radius ? ` rx="${radius}" ry="${radius}"` : "") +
          ` fill="${fillInfo.color}" fill-opacity="${fillInfo.washOpacity}" stroke="none" />`,
      );
    } else if (el.type === "diamond") {
      parts.push(
        `<path d="${diamondPath(el.x, el.y, el.width, el.height)}" fill="${fillInfo.color}" fill-opacity="${fillInfo.washOpacity}" stroke="none" />`,
      );
    } else if (el.type === "ellipse") {
      parts.push(
        `<ellipse cx="${el.x + el.width / 2}" cy="${el.y + el.height / 2}" rx="${el.width / 2}" ry="${el.height / 2}"` +
          ` fill="${fillInfo.color}" fill-opacity="${fillInfo.washOpacity}" stroke="none" />`,
      );
    }

    // 2) Hand-drawn hachure texture on semantic fills
    if (fillInfo.hachure && (el.fillStyle ?? "hachure") === "hachure") {
      const hOpts = {
        roughness,
        seed: seed + 17,
        stroke: "none",
        fill: fillInfo.hachureColor ?? fillInfo.color,
        fillStyle: "hachure",
        hachureAngle: -41,
        hachureGap: fillInfo.hachureGap ?? 9,
        fillWeight: fillInfo.fillWeight ?? 1.1,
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
        parts.push(renderDrawablePaths(hDraw, { strokeOpacity: fillInfo.hachureOpacity ?? PALETTE.hachureOpacity }));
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
      bowing: 0.9,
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

  // 4) Optional miniature highlighter accent for legend swatches
  if (el.customData?.legendHighlight) {
    parts.push(
      `<rect x="${el.x + 2.5}" y="${el.y + el.height * 0.28}" width="${el.width - 5}" height="${(el.height * 0.44).toFixed(1)}" rx="2" fill="${PALETTE.highlight}" fill-opacity="0.85" />`,
    );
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
  const size = Math.max(10, strokeWidth * 5.8);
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
  // Open V-arrow (always solid strokes, never dashed/dotted)
  const l1 = generator.line(p1[0], p1[1], toPt[0], toPt[1], { roughness: 0.6, seed: seed + 31, stroke, strokeWidth });
  const l2 = generator.line(p2[0], p2[1], toPt[0], toPt[1], { roughness: 0.6, seed: seed + 37, stroke, strokeWidth });
  return `${renderDrawablePaths(l1)}\n    ${renderDrawablePaths(l2)}`;
}

function renderLineOrArrow(el) {
  const stroke = mapStroke(el.strokeColor);
  const strokeWidth = el.strokeWidth ?? PALETTE.defaultStrokeWidth;
  const roughness = el.roughness ?? PALETTE.defaultRoughness;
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
    bowing: 0.7,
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

/**
 * Splits a component title line into [COMPONENT NAME, optional trailing suffix]
 * e.g. "PolicyGuard (contracts/policy.py)" -> ["POLICYGUARD", " (contracts/policy.py)"]
 *      "Honest Scope in v0: POST /api/..." -> ["HONEST SCOPE IN V0:", " POST /api/..."]
 */
function splitComponentLine(line, splitAtColon = false) {
  if (splitAtColon) {
    const idx = line.indexOf(":");
    if (idx > 0 && idx < 42) {
      return [line.slice(0, idx + 1).toUpperCase(), line.slice(idx + 1)];
    }
  }
  const parenIdx = line.indexOf(" (");
  const bracketIdx = line.indexOf("  [");
  const dashIdx = line.indexOf(" — ");
  const cuts = [parenIdx, bracketIdx, dashIdx].filter((i) => i > 0);
  if (cuts.length > 0) {
    const cut = Math.min(...cuts);
    return [line.slice(0, cut).toUpperCase(), line.slice(cut)];
  }
  return [line.toUpperCase(), ""];
}

function estimateMonoWidth(str, fontSize, letterSpacingEm = 0.03) {
  return str.length * fontSize * (0.605 + letterSpacingEm);
}

function renderText(el, byId) {
  const color = mapText(el.strokeColor);
  const baseFontSize = el.fontSize ?? 14;
  const container = el.containerId ? byId.get(el.containerId) : null;
  const lines = String(el.text ?? "").split("\n");

  // Zone headers: Geist Mono CAPS prefix + Kalam subtitle
  const isZoneHeader = Boolean(el.customData?.zoneHeader) || el.id.startsWith("ztxt_");
  // Component boxes: Line 1 (or titleLines) in Geist Mono CAPS, body lines in Kalam
  const isComponentBox = Boolean(container && container.type !== "arrow" && container.type !== "line" && el.customData?.componentTitle !== false);
  const titleLinesCount = isComponentBox ? (el.customData?.titleLines ?? 1) : 0;
  const splitAtColon = Boolean(el.customData?.titleSplitColon);

  // Kalam has slightly compact x-height compared to Virgil; +0.8px keeps body crisp
  const bodyFontSize = (el.fontFamily ?? 1) === 1 ? +(baseFontSize + 0.7).toFixed(1) : baseFontSize;
  const titleMonoSize = +Math.max(9.2, baseFontSize - 1.3).toFixed(1);
  const suffixMonoSize = +Math.max(8.6, baseFontSize - 2.0).toFixed(1);
  const lineHeight = (el.lineHeight ?? 1.24) * bodyFontSize;

  const align = el.textAlign ?? (container ? "center" : "left");
  const anchor = align === "center" ? "middle" : align === "right" ? "end" : "start";

  let tx;
  let firstY;
  if (container && container.type !== "arrow" && container.type !== "line") {
    tx = align === "center"
      ? container.x + container.width / 2
      : align === "right"
        ? container.x + container.width - 14
        : container.x + 16;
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

  // Paper halo on small standalone annotations keeps text crisp over lines/walls
  const halo = !container && el.customData?.halo !== false && baseFontSize <= 16
    ? ` paint-order="stroke" stroke="${PALETTE.bg}" stroke-width="5" stroke-linejoin="round"`
    : "";

  // Optional single lime highlighter swipe (#C6F25E) behind this container's title line(s)
  let swipeSvg = "";
  if (container?.customData?.highlight && titleLinesCount > 0) {
    const swipes = [];
    for (let ti = 0; ti < Math.min(titleLinesCount, lines.length); ti++) {
      const [head] = splitComponentLine(lines[ti], splitAtColon);
      const estW = Math.min(
        container.width - 28,
        Math.max(54, estimateMonoWidth(head, titleMonoSize, 0.03)),
      );
      const swipeStartX = align === "center"
        ? tx - estW / 2
        : align === "right"
          ? tx - estW
          : tx;
      swipes.push(renderHighlighterSwipe(swipeStartX, firstY + ti * lineHeight, estW, titleMonoSize + 3, (container.seed ?? 7) + ti));
    }
    swipeSvg = swipes.join("\n  ") + "\n  ";
  }

  // Zone header rendering (Geist Mono CAPS + Kalam parenthetical)
  if (isZoneHeader) {
    const [head, tail] = splitComponentLine(lines[0], false);
    const zSize = +Math.max(9.8, baseFontSize - 1.5).toFixed(1);
    const tailPart = tail
      ? `<tspan font-family="${escapeXml(FONT_STACKS[1])}" font-size="${(baseFontSize + 0.3).toFixed(1)}" font-weight="400" letter-spacing="0" fill="${PALETTE.ink2}">${escapeXml(tail)}</tspan>`
      : "";
    return (
      `<text data-id="${escapeXml(el.id)}" x="${tx.toFixed(1)}" y="${firstY.toFixed(1)}"` +
      ` text-anchor="${anchor}" dominant-baseline="central"${halo}>` +
      `<tspan font-family="${escapeXml(FONT_STACKS[3])}" font-size="${zSize}" font-weight="650" letter-spacing="0.04em" fill="${color}">${escapeXml(head)}</tspan>` +
      tailPart +
      `</text>`
    );
  }

  // Component box rendering (Line 1..titleLinesCount in Geist Mono CAPS, body in Kalam)
  if (isComponentBox) {
    const titleColor = container.customData?.titleColor
      ? mapText(container.customData.titleColor)
      : color;
    const maxLineW = (container.type === "diamond" ? container.width * 0.70 : container.width - 28);

    const textElems = lines.map((line, i) => {
      const y = (firstY + i * lineHeight).toFixed(1);
      if (i < titleLinesCount) {
        const [head, tail] = splitComponentLine(line, splitAtColon);
        // Scale down slightly if line would be tight inside container width
        let hSize = titleMonoSize;
        let tSize = suffixMonoSize;
        const rawW = estimateMonoWidth(head, hSize, 0.03) + (tail ? estimateMonoWidth(tail, tSize, 0) : 0);
        if (rawW > maxLineW && rawW > 0) {
          const factor = Math.max(0.76, maxLineW / rawW);
          hSize = +(hSize * factor).toFixed(1);
          tSize = +(tSize * factor).toFixed(1);
        }
        const tailSpan = tail
          ? (splitAtColon
              ? `<tspan font-family="${escapeXml(FONT_STACKS[1])}" font-size="${bodyFontSize}" font-weight="400" letter-spacing="0" fill="${color}">${escapeXml(tail)}</tspan>`
              : `<tspan font-family="${escapeXml(FONT_STACKS[3])}" font-size="${tSize}" font-weight="400" letter-spacing="0" fill="${PALETTE.ink2}">${escapeXml(tail)}</tspan>`)
          : "";
        return (
          `<text data-id="${escapeXml(el.id)}-l${i}" x="${tx.toFixed(1)}" y="${y}"` +
          ` text-anchor="${anchor}" dominant-baseline="central">` +
          `<tspan font-family="${escapeXml(FONT_STACKS[3])}" font-size="${hSize}" font-weight="650" letter-spacing="0.03em" fill="${titleColor}">${escapeXml(head)}</tspan>` +
          tailSpan +
          `</text>`
        );
      }
      // Body lines in Kalam
      if (line.trim() === "") return "";
      const bodyWeight = el.customData?.bold ? ` font-weight="700"` : "";
      return (
        `<text data-id="${escapeXml(el.id)}-l${i}" x="${tx.toFixed(1)}" y="${y}"` +
        ` font-family="${escapeXml(FONT_STACKS[1])}" font-size="${bodyFontSize}"` +
        ` fill="${color}" text-anchor="${anchor}" dominant-baseline="central"${bodyWeight}>${escapeXml(line)}</text>`
      );
    }).filter(Boolean);

    return `${swipeSvg}<g data-id="${escapeXml(el.id)}">\n    ${textElems.join("\n    ")}\n  </g>`;
  }

  // Standalone text (diagram title, subtitle, edge labels, legend labels)
  const fontFamily = FONT_STACKS[el.fontFamily ?? 1] ?? FONT_STACKS[1];
  const isMono = (el.fontFamily ?? 1) === 3;
  const effSize = isMono ? +Math.max(9.5, baseFontSize - 1.2).toFixed(1) : bodyFontSize;
  const weight = el.customData?.bold ? ` font-weight="700"` : "";
  const spacing = isMono ? ` letter-spacing="0.03em"` : "";
  const tspans = lines
    .map((line, i) => {
      const y = (firstY + i * lineHeight).toFixed(1);
      const out = isMono && el.customData?.caps ? line.toUpperCase() : line;
      return `<tspan x="${tx.toFixed(1)}" y="${y}">${escapeXml(out)}</tspan>`;
    })
    .join("");

  return (
    `<text data-id="${escapeXml(el.id)}" font-family="${escapeXml(fontFamily)}" font-size="${effSize}"` +
    ` fill="${color}" text-anchor="${anchor}" dominant-baseline="central"${weight}${spacing}${halo}>${tspans}</text>`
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

export function exportExcalidrawToSvg(doc, { embedFonts = true } = {}) {
  if (!doc || doc.type !== "excalidraw" || doc.version !== 2 || !Array.isArray(doc.elements)) {
    throw new Error("Invalid Excalidraw v2 JSON (expected type='excalidraw', version=2, elements=[])");
  }
  const elements = doc.elements.filter((e) => !e.isDeleted);
  const highlightCount = elements.filter((e) => e.customData?.highlight === true).length;
  if (highlightCount > 1) {
    throw new Error(`Brand rule violation: at most ONE lime highlight per diagram (found ${highlightCount})`);
  }

  const byId = new Map(elements.map((e) => [e.id, e]));
  const box = computeBounds(elements);

  // 3-pass layer ordering: 1) shapes (frames & boxes), 2) lines & arrows, 3) highlighter swipes & text
  // Ensures arrowheads sit cleanly on box edges and lines never cut across text labels.
  const shapeLayer = [];
  const edgeLayer = [];
  const textLayer = [];
  for (const el of elements) {
    if (el.type === "rectangle" || el.type === "diamond" || el.type === "ellipse") {
      shapeLayer.push(renderShape(el));
    } else if (el.type === "arrow" || el.type === "line") {
      edgeLayer.push(renderLineOrArrow(el));
    } else if (el.type === "text") {
      textLayer.push(renderText(el, byId));
    }
  }
  const rendered = [...shapeLayer, ...edgeLayer, ...textLayer];

  const fontCss = embedFonts ? buildEmbeddedFontCss() : "";
  const defsBlock = fontCss
    ? `  <defs>\n    <style>\n    ${fontCss}\n    </style>\n  </defs>`
    : "";

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${box.x} ${box.y} ${box.width} ${box.height}" width="${box.width}" height="${box.height}" role="img">`,
    defsBlock,
    `  <rect x="${box.x}" y="${box.y}" width="${box.width}" height="${box.height}" fill="${PALETTE.bg}" />`,
    `  ${rendered.join("\n  ")}`,
    `</svg>`,
    "",
  ]
    .filter((line) => line !== "")
    .join("\n") + "\n";
}

// ============================================================================
// CLI entrypoint
// ============================================================================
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
    const kb = (Buffer.byteLength(svg, "utf8") / 1024).toFixed(0);
    console.log(`exported ${path.relative(REPO_ROOT, dst)} (${kb} KB)`);
  }
}
