# Mycelium motion (Remotion 4.0.548)

Run everything from `brand/video/`. Heavy CPU: one render at a time, concurrency 2 (set in `remotion.config.ts`).

```bash
npm install                 # once
npm run assets              # copy fonts, generate src/generated/wordmark.ts
npm run audio               # generate public/audio/sting.wav (deterministic)
npm run studio              # preview (binds localhost)
```

## Compositions
| id | size | fps | length |
|---|---|---|---|
| `Sting` | 1920x1080 | 30 | 27 s |
| `Sting-1x1` | 1080x1080 | 30 | 27 s |
| `Sting-9x16` | 1080x1920 | 30 | 27 s |

## Render
```bash
npx remotion render src/index.ts Sting      ../../out/brand/video/sting-16x9.mp4 --audio-codec=aac
npx remotion render src/index.ts Sting-1x1  ../../out/brand/video/sting-1x1.mp4  --audio-codec=aac
npx remotion render src/index.ts Sting-9x16 ../../out/brand/video/sting-9x16.mp4 --audio-codec=aac
```

## Stills
```bash
npx remotion still src/index.ts Sting ../../out/brand/video/stills/f300.png --frame=300
```

## Files
- `src/timeline.mjs`: every timestamp, shared by picture and audio. Change timing here only.
- `src/layouts.ts`: per-aspect node positions, label offsets, text blocks.
- `src/Sting.tsx`: the scene. `src/anim.ts`: easings from tokens, bezier helpers.
- `scripts/music.mjs`: procedural audio. `scripts/sync-assets.mjs`: fonts and wordmark paths.
- Generated and ignored by git: `public/fonts`, `public/audio`, `src/generated`.
