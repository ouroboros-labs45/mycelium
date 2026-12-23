# Diagram palette (Excalidraw / rough.js), for docs/architecture.md

Paper background, ink lines. Colour carries meaning; don't decorate with it.

| Constant | Hex | Use |
|---|---|---|
| `bg` | `#F5F2EA` | canvas (paper) |
| `ink` | `#111310` | all strokes, cell outlines, arrows, text |
| `ink2` | `#5A5F52` | secondary labels, grouping frames |
| `fillCell` | `#E8F5C8` | hachure fill on cells (light lime tint) |
| `ai` | `#4E6B12` | stroke/fill when the AI acted on its own (auto). Highlighter swipe: `#C6F25E` |
| `human` | `#8A5A06` (ring/stroke), `#F2B544` (fill) | human gates, approvals, "owner approves" |
| `redline` | `#A3301C` | hard red lines (PolicyGuard deny, udhaar family), dashed |
| `memory` | `#2C6576` | Hivemind reads/writes, dotted lines |
| `muted` | `#6D675A` | hibernated / shadow-mode things (World Engine, Referee not in loop), dashed |

Fonts: labels in **Kalam** (hand, brand/fonts/Kalam-Regular.ttf, OFL) or Excalidraw's own hand font; component names in mono (**Geist Mono**) caps if the exporter allows. No more than one lime highlight per diagram.

Rules: roughness ~1.2, stroke 1.5–2px, hachure fills at ~0.35 opacity, residency partitions IN / UAE / GLOBAL as three labelled lanes with the border as a dashed `redline`.
