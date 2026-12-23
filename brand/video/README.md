# Mycelium motion (Remotion 4.0.548)

Run everything from `brand/video/`. Heavy CPU: one render at a time, `--concurrency=2` (set in `remotion.config.ts`).

```bash
npm install                 # once
npm run assets              # copy fonts, generate wordmark + drop-in assets.json
npm run audio               # generate public/audio/sting.wav (deterministic)
npm run studio              # preview (binds localhost)
```

## Compositions
| id | size | fps | length |
|---|---|---|---|
| `Sting` | 1920×1080 | 30 | 27 s |
| `Sting-1x1` | 1080×1080 | 30 | 27 s |
| `Sting-9x16` | 1080×1920 | 30 | 27 s |
| `DemoEdit-demo-3min` | 1920×1080 | 30 | ~187 s |
| `DemoEdit-demo-5min` | 1920×1080 | 30 | ~307 s |
| `KitBreeze-4x5` | 1080×1350 | 30 | 90 s |
| `KitBreeze-9x16` | 1080×1920 | 30 | 90 s |

## Render
```bash
# Brand stings
npx remotion render src/index.ts Sting              ../../out/brand/video/sting-16x9.mp4 --audio-codec=aac --concurrency=2
npx remotion render src/index.ts Sting-1x1          ../../out/brand/video/sting-1x1.mp4  --audio-codec=aac --concurrency=2
npx remotion render src/index.ts Sting-9x16         ../../out/brand/video/sting-9x16.mp4 --audio-codec=aac --concurrency=2

# Demo edits
npx remotion render src/index.ts DemoEdit-demo-3min ../../out/brand/video/demo-3min-edit.mp4 --audio-codec=aac --concurrency=2
npx remotion render src/index.ts DemoEdit-demo-5min ../../out/brand/video/demo-5min-edit.mp4 --audio-codec=aac --concurrency=2

# KitBreeze 90 s drafts (or final once face/voice files are dropped in)
npx remotion render src/index.ts KitBreeze-4x5      ../../out/brand/video/kitbreeze-90-4x5.draft.mp4  --audio-codec=aac --concurrency=2
npx remotion render src/index.ts KitBreeze-9x16     ../../out/brand/video/kitbreeze-90-9x16.draft.mp4 --audio-codec=aac --concurrency=2
```

## Dropping in face and voice files (KitBreeze 90 s)
`KitBreeze-4x5` and `KitBreeze-9x16` default to dashed saffron `[FACE]` placeholder plates and silent `[VOICE]` slots so the edit can be reviewed before recording. To turn a draft into the final cut:

1. Drop Minhaj's talking-head clips (`.mp4`, matching the slot duration) into `brand/video/public/face/`:
   - `public/face/01-hook.mp4` (0:00–0:07, 7 s)
   - `public/face/02-intro.mp4` (0:07–0:20, 13 s)
   - `public/face/06-close.mp4` (1:12–1:30, 18 s)
2. Drop voice-over audio tracks (`.wav`, 44.1 kHz or 48 kHz) into `brand/video/public/voice/`:
   - `public/voice/03-ledger.wav` (0:20–0:40, 20 s)
   - `public/voice/04-split.wav` (0:40–0:58, 18 s)
   - `public/voice/05-dials.wav` (0:58–1:12, 14 s)
3. Sync the asset manifest so Remotion picks up the new files:
   ```bash
   npm run assets
   ```
   This updates `src/generated/assets.json`. Any beat whose file is present automatically swaps out the placeholder (or plays the voice track) and ducks the ambient bed (`public/audio/bed-kb.wav`) by −12 dB during that beat. Any missing beat keeps its draft placeholder so partial recordings can be previewed immediately.
4. Re-render without the `.draft` suffix:
   ```bash
   npx remotion render src/index.ts KitBreeze-4x5  ../../out/brand/video/kitbreeze-90-4x5.mp4  --audio-codec=aac --concurrency=2
   npx remotion render src/index.ts KitBreeze-9x16 ../../out/brand/video/kitbreeze-90-9x16.mp4 --audio-codec=aac --concurrency=2
   ```

## Stills
```bash
npx remotion still src/index.ts Sting ../../out/brand/video/stills/f300.png --frame=300 --concurrency=2
```

## Files
- `src/timeline.mjs`: Sting timestamps, shared by picture and audio. Change timing here only.
- `src/layouts.ts`: per-aspect node positions, label offsets, text blocks for Sting.
- `src/Sting.tsx`: the 27 s brand sting. `src/rough.tsx`: boiling rough.js doodles, arrows, notes, highlighter swipe.
- `src/Demo.tsx` + `src/edits/demo-{3,5}min.json`: demo edits with Kalam chapter cards and camera-locked doodle callouts.
- `src/KitBreeze.tsx` + `src/edits/kitbreeze-90.json`: 90 s LinkedIn vertical/4:5 pitch template.
- `src/ui.tsx`: shared screen-recording camera, doodle callouts, caption plates, synthetic chip, ident.
- `scripts/music.mjs`, `scripts/bed.mjs`: deterministic procedural audio. `scripts/sync-assets.mjs`: fonts, wordmark, drop-in manifest.
- Generated and ignored by git: `public/fonts`, `public/audio`, `src/generated`.
