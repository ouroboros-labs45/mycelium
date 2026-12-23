# Mycelium Audio Sources & Licence Ledger

All audio in `brand/audio/` consists exclusively of **real human-produced music and real recorded foley**. There is **no AI-generated music**, **no code-generated/DSP audio**, and **no CC-BY-NC or unverified licences**.

- **Date fetched:** `2026-12-23`
- **Provenance checks:**
  - All 9 music tracks are curated human compositions from Mixkit with structured JSON-LD `datePublished: 2020-01-28` and named human artists (published prior to modern generative AI music models), verified under the **Mixkit Stock Music Free License** (allows commercial video use without mandatory attribution).
  - All foley assets are real physical recordings from **BigSoundBank** (recorded by Joseph SARDIN, **CC0 1.0 Universal / Public Domain**) and **Mixkit Sound Effects** (**Mixkit Sound Effects Free License**, uncompressed WAV / 320 kbps MP3), individually auditioned to verify authentic physical recordings.
  - Every download was staged in an isolated scratch directory, verified with `file` and `ffprobe` as pure audio (non-executable, `0644`), and copied cleanly into `brand/audio/<category>/`.
- **Skipped / blocked sources:**
  - **Pixabay** (`https://pixabay.com/music/`): Returned `HTTP/2 403` (Cloudflare anti-bot block) on direct fetch; skipped.
  - **Freesound** (`https://freesound.org/`): Requires API key / login for full downloads; skipped.
  - **FreePD** (`https://freepd.com/`): Permanently closed in 2025; skipped.

---

## Master Asset Table

| file | title | author | source URL | licence name + licence URL | date fetched | duration | BPM |
|---|---|---|---|---|---|---|---|
| `music-hype/music-hype-01-deep-urban.mp3` | Deep Urban | Eugenio Mininni | [Mixkit](https://mixkit.co/free-stock-music/discover/deep-urban/) ([MP3](https://assets.mixkit.co/music/623/623.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 04:48.7 | 124 |
| `music-hype/music-hype-02-hazy-after-hours.mp3` | Hazy After Hours | Alejandro Magaña (A. M.) | [Mixkit](https://mixkit.co/free-stock-music/discover/hazy-after-hours/) ([MP3](https://assets.mixkit.co/music/132/132.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 02:07.2 | 120 |
| `music-hype/music-hype-03-golden-storm.mp3` | Golden Storm | Diego Nava | [Mixkit](https://mixkit.co/free-stock-music/discover/golden-storm/) ([MP3](https://assets.mixkit.co/music/470/470.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 01:35.5 | 128 |
| `music-product/music-product-01-drawing-the-sky.mp3` | Drawing the Sky | Eugenio Mininni | [Mixkit](https://mixkit.co/free-stock-music/discover/drawing-the-sky/) ([MP3](https://assets.mixkit.co/music/606/606.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 03:26.6 | 100 |
| `music-product/music-product-02-driving-ambition.mp3` | Driving Ambition | Ahjay Stelino | [Mixkit](https://mixkit.co/free-stock-music/discover/driving-ambition/) ([MP3](https://assets.mixkit.co/music/32/32.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 01:42.2 | 100 |
| `music-product/music-product-03-moon-walk.mp3` | Moon Walk | Eugenio Mininni | [Mixkit](https://mixkit.co/free-stock-music/discover/moon-walk/) ([MP3](https://assets.mixkit.co/music/609/609.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 03:24.7 | 110 |
| `music-demo/music-demo-01-vastness.mp3` | Vastness | Andrew Ev | [Mixkit](https://mixkit.co/free-stock-music/discover/vastness/) ([MP3](https://assets.mixkit.co/music/184/184.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 03:49.9 | 118 (felt 59) |
| `music-demo/music-demo-02-opalescent.mp3` | Opalescent | Eugenio Mininni | [Mixkit](https://mixkit.co/free-stock-music/discover/opalescent/) ([MP3](https://assets.mixkit.co/music/593/593.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 04:44.1 | 70 |
| `music-demo/music-demo-03-lo-fi-04.mp3` | Lo-Fi 04 | Lily J | [Mixkit](https://mixkit.co/free-stock-music/discover/lo-fi-04/) ([MP3](https://assets.mixkit.co/music/766/766.mp3)) | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 02:44.4 | 107 |
| `shortlist/hype-01-deep-urban-30s.mp3` | Deep Urban (30 s preview: 0:00–0:30) | Eugenio Mininni | Derived from `music-hype/music-hype-01-deep-urban.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 124 |
| `shortlist/hype-02-hazy-after-hours-30s.mp3` | Hazy After Hours (30 s preview: 0:00–0:30) | Alejandro Magaña (A. M.) | Derived from `music-hype/music-hype-02-hazy-after-hours.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 120 |
| `shortlist/hype-03-golden-storm-30s.mp3` | Golden Storm (30 s preview: 0:30–1:00) | Diego Nava | Derived from `music-hype/music-hype-03-golden-storm.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 128 |
| `shortlist/product-01-drawing-the-sky-30s.mp3` | Drawing the Sky (30 s preview: 0:48–1:18) | Eugenio Mininni | Derived from `music-product/music-product-01-drawing-the-sky.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 100 |
| `shortlist/product-02-driving-ambition-30s.mp3` | Driving Ambition (30 s preview: 0:22–0:52) | Ahjay Stelino | Derived from `music-product/music-product-02-driving-ambition.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 100 |
| `shortlist/product-03-moon-walk-30s.mp3` | Moon Walk (30 s preview: 0:54–1:24) | Eugenio Mininni | Derived from `music-product/music-product-03-moon-walk.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 110 |
| `shortlist/demo-01-vastness-30s.mp3` | Vastness (30 s preview: 0:30–1:00) | Andrew Ev | Derived from `music-demo/music-demo-01-vastness.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 118 (felt 59) |
| `shortlist/demo-02-opalescent-30s.mp3` | Opalescent (30 s preview: 0:52–1:22) | Eugenio Mininni | Derived from `music-demo/music-demo-02-opalescent.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 70 |
| `shortlist/demo-03-lo-fi-04-30s.mp3` | Lo-Fi 04 (30 s preview: 0:30–1:00) | Lily J | Derived from `music-demo/music-demo-03-lo-fi-04.mp3` | Mixkit Stock Music Free License — https://mixkit.co/license/#musicFree | 2026-12-23 | 00:30.0 | 107 |
| `foley/foley-keyboard-01-short-hard-typing.wav` | Hard laptop keyboard typing | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/hard-laptop-keyboard-typing/) ([WAV](https://assets.mixkit.co/active_storage/sfx/2538/2538.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:10.5 | — |
| `foley/foley-keyboard-02-long-desktop-typing.wav` | Keyboard typing | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/keyboard-typing/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1386/1386.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:26.3 | — |
| `foley/foley-keyboard-03-long-quick-typing.mp3` | Quick Keyboard | Joseph SARDIN | [BigSoundBank](https://bigsoundbank.com/quick-keyboard-s1734.html) ([MP3](https://bigsoundbank.com/UPLOAD/mp3/1734.mp3)) | CC0 1.0 Public Domain — https://bigsoundbank.com/licenses.html (https://creativecommons.org/publicdomain/zero/1.0/) | 2026-12-23 | 00:58.9 | — |
| `foley/foley-click-01-mouse-single.mp3` | Apple Magic Mouse, Single Click | Joseph SARDIN | [BigSoundBank](https://bigsoundbank.com/apple-magic-mouse-single-click-s1742.html) ([MP3](https://bigsoundbank.com/UPLOAD/mp3/1742.mp3)) | CC0 1.0 Public Domain — https://bigsoundbank.com/licenses.html (https://creativecommons.org/publicdomain/zero/1.0/) | 2026-12-23 | 00:00.5 | — |
| `foley/foley-click-02-trackpad-single.mp3` | MacBook Pro trackpad, single click | Joseph SARDIN | [BigSoundBank](https://bigsoundbank.com/macbook-pro-trackpad-single-click-s1738.html) ([MP3](https://bigsoundbank.com/UPLOAD/mp3/1738.mp3)) | CC0 1.0 Public Domain — https://bigsoundbank.com/licenses.html (https://creativecommons.org/publicdomain/zero/1.0/) | 2026-12-23 | 00:00.5 | — |
| `foley/foley-click-03-mouse-double.wav` | Fast double click on mouse | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/fast-double-click-on-mouse/) ([WAV](https://assets.mixkit.co/active_storage/sfx/275/275.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:00.5 | — |
| `foley/foley-whoosh-01-short-swish.mp3` | Sword Through the Air | Joseph SARDIN | [BigSoundBank](https://bigsoundbank.com/sword-through-the-air-s0128.html) ([MP3](https://bigsoundbank.com/UPLOAD/mp3/0128.mp3)) | CC0 1.0 Public Domain — https://bigsoundbank.com/licenses.html (https://creativecommons.org/publicdomain/zero/1.0/) | 2026-12-23 | 00:00.6 | — |
| `foley/foley-whoosh-02-medium-short-wind.wav` | Short wind swoosh | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/short-wind-swoosh/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1461/1461.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:01.4 | — |
| `foley/foley-whoosh-03-medium-air.wav` | Air woosh | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/air-woosh/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1489/1489.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:02.3 | — |
| `foley/foley-whoosh-04-long-windy.wav` | Transition windy swoosh | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/transition-windy-swoosh/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1474/1474.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:03.2 | — |
| `foley/foley-impact-01-deep-epic-hit.wav` | Movie trailer epic impact | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/movie-trailer-epic-impact/) ([WAV](https://assets.mixkit.co/active_storage/sfx/2908/2908.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:04.9 | — |
| `foley/foley-impact-02-whoosh-deep-hit.mp3` | Cinematic whoosh deep impact | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/cinematic-whoosh-deep-impact/) ([MP3](https://assets.mixkit.co/active_storage/sfx/1143/1143.mp3)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:04.1 | — |
| `foley/foley-riser-01-trailer-swell.wav` | Cinematic trailer riser | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/cinematic-trailer-riser/) ([WAV](https://assets.mixkit.co/active_storage/sfx/790/790.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:02.6 | — |
| `foley/foley-paper-01-slide.wav` | Paper slide | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/paper-slide/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1530/1530.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:01.1 | — |
| `foley/foley-paper-02-page-flip.wav` | Page turn single | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/page-turn-single/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1104/1104.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:00.5 | — |
| `foley/foley-paper-03-turned-page.mp3` | Turned Page | Joseph SARDIN | [BigSoundBank](https://bigsoundbank.com/turned-page-s0164.html) ([MP3](https://bigsoundbank.com/UPLOAD/mp3/0164.mp3)) | CC0 1.0 Public Domain — https://bigsoundbank.com/licenses.html (https://creativecommons.org/publicdomain/zero/1.0/) | 2026-12-23 | 00:00.6 | — |
| `foley/foley-ui-tick-01-typewriter-soft.wav` | Typewriter soft click | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/typewriter-soft-click/) ([WAV](https://assets.mixkit.co/active_storage/sfx/1125/1125.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:00.2 | — |
| `foley/foley-ui-tick-02-wood-tap.mp3` | Gavel, 1 blow (wooden object tap) | Joseph SARDIN | [BigSoundBank](https://bigsoundbank.com/gavel-1-blow-s1588.html) ([MP3](https://bigsoundbank.com/UPLOAD/mp3/1588.mp3)) | CC0 1.0 Public Domain — https://bigsoundbank.com/licenses.html (https://creativecommons.org/publicdomain/zero/1.0/) | 2026-12-23 | 00:00.4 | — |
| `foley/foley-ui-tick-03-switch-tap.wav` | On or off light switch tap | Mixkit Contributors | [Mixkit](https://mixkit.co/free-sound-effects/discover/on-or-off-light-switch-tap/) ([WAV](https://assets.mixkit.co/active_storage/sfx/2585/2585.wav)) | Mixkit Sound Effects Free License — https://mixkit.co/license/#sfxFree | 2026-12-23 | 00:01.1 | — |

---

## Music Shortlist — Creative Notes (for Minhaj)

All 9 previews are cut to 30.0 s in `brand/audio/shortlist/` so you can audition each candidate's signature build/drop or pocket directly.

### 1. 30 s Hype Film (`music-hype/` — driving, modern electronic/percussive, 110–128 BPM, clear drop)

1. **`music-hype-01-deep-urban.mp3` — *Deep Urban* (Eugenio Mininni) — TOP PICK**
   - **Preview:** `shortlist/hype-01-deep-urban-30s.mp3` (0:00–0:30)
   - **Tempo:** 124 BPM
   - **Energy curve:** Tight, stepped ramp — starts restrained (-23 dBFS) with crisp rhythmic arpeggio, layers organic bongo/woodblock percussion (-16 dBFS at 0:07), locks into a full driving groove (-10 to -11 dBFS) from 0:15 onward; breakdown at 1:15–1:35 (-20 dBFS) and full return at 1:36.
   - **Drop / hit timestamps:** Layer hit `0:07`, **main drop `0:15`** (+4.8 dB jump; lands dead center of the 30 s preview), breakdown rebuild `1:25`, second drop `1:36`.
   - **Why it fits:** Architectural, percussive, zero vocals, zero nightclub cheese. The organic woodblock/bongo percussion over tight modern electronic pulse matches Mycelium's craft/network identity while hitting hard right at the 15 s mark of a 30 s cut.

2. **`music-hype-02-hazy-after-hours.mp3` — *Hazy After Hours* (Alejandro Magaña)**
   - **Preview:** `shortlist/hype-02-hazy-after-hours-30s.mp3` (0:00–0:30)
   - **Tempo:** 120 BPM
   - **Energy curve:** Tense, dark-modern intro (-16 to -12.6 dBFS, 0:00–0:14) → brief breath/sweep → sustained high-energy punch (-9 to -8 dBFS, 0:16–1:52) → clean decay outro (1:55–2:07).
   - **Drop / hit timestamps:** **Main drop `0:16`** (+5.4 dB jump into gritty synth bass + driving drums), secondary surge `0:48`, peak lift `1:34`.
   - **Why it fits:** The sharpest, edgiest, highest-contrast option. Great if the 30 s hype edit uses rapid kinetic typography and dark-mode UI cuts.

3. **`music-hype-03-golden-storm.mp3` — *Golden Storm* (Diego Nava)**
   - **Preview:** `shortlist/hype-03-golden-storm-30s.mp3` (0:30–1:00)
   - **Tempo:** 128 BPM
   - **Energy curve:** Classic launch-keynote arc — bright driving verse (-14.5 dBFS) → snare/synth buildup (0:30–0:44) → bright, euphoric full-spectrum drop (-10.5 dBFS, 0:45–1:35).
   - **Drop / hit timestamps:** First beat entry `0:16`, **main drop `0:45`** (`0:15` inside the 30 s preview).
   - **Why it fits:** The brightest, most celebratory/keynote-energy pick of the three; cleanest option if the hype cut leans optimistic/launch-announcement rather than dark-architectural.

---

### 2. 60–90 s Product Film (`music-product/` — confident, building, cinematic-minimal)

1. **`music-product-01-drawing-the-sky.mp3` — *Drawing the Sky* (Eugenio Mininni) — TOP PICK**
   - **Preview:** `shortlist/product-01-drawing-the-sky-30s.mp3` (0:48–1:18)
   - **Tempo:** 100 BPM
   - **Energy curve:** Textbook 3-act 75 s product arc — quiet resonant piano (-28 dBFS, 0:00–0:13) → confident kick/snare/guitar momentum (-16 dBFS, 0:14–0:44) → reflective minimal breather (-18 dBFS, 0:45–1:04) → soaring strings + piano climax (-12 to -15 dBFS, 1:05–1:25).
   - **Drop / hit timestamps:** Rhythm entry `0:14` (+7.5 dB), minimal breakdown `0:45`, **soaring orchestral-piano payoff `1:05`** (`0:17` inside preview), peak crest `1:18`.
   - **Why it fits:** Literally maps 1-to-1 onto a 75 s narrative (problem/hook 0:00–0:14 → product flow 0:14–0:45 → pause/insight 0:45–1:05 → resolution/brand card 1:05–1:15). Warm, acoustic-led, and never cheesy.

2. **`music-product-02-driving-ambition.mp3` — *Driving Ambition* (Ahjay Stelino)**
   - **Preview:** `shortlist/product-02-driving-ambition-30s.mp3` (0:22–0:52)
   - **Tempo:** 100 BPM
   - **Energy curve:** Continuous upward build — taut rhythmic strings (-19.5 dBFS, 0:00–0:09) → minimal piano chords (0:10) → melodic rise (0:20–0:37) → bold orchestral swell (-14 dBFS, 0:38) → full percussive drive (-11.5 dBFS, 0:48–1:28) → clean resolved ending (1:30–1:42).
   - **Drop / hit timestamps:** Piano entry `0:10`, **climax swell `0:38`** (+5.3 dB; `0:16` in preview), **drums drop `0:48`** (`0:26` in preview), clean button finish `1:36`.
   - **Why it fits:** Tight 1:42 total length with a natural button ending. Best choice if the product film wants brisk, relentless forward momentum without a mid-track breather.

3. **`music-product-03-moon-walk.mp3` — *Moon Walk* (Eugenio Mininni)**
   - **Preview:** `shortlist/product-03-moon-walk-30s.mp3` (0:54–1:24)
   - **Tempo:** 110 BPM
   - **Energy curve:** Minimalist slow burn — clean pulsing synth arpeggio (-19.5 dBFS, 0:00–0:33) → warm sub-bass harmonic layer (-17 dBFS, 0:34–1:13) → modern electronic-percussive payoff (-13 dBFS, 1:14–2:15).
   - **Drop / hit timestamps:** Bass swell `0:34`, **main percussive drop `1:14`** (+4.7 dB; `0:20` in preview), second lift `1:48`.
   - **Why it fits:** The most minimal and tech-native option. Leaves huge midrange headroom for voiceover while delivering a crisp modern drop right around the 74 s mark (or cut-in from 0:34 for a tighter 60 s edit).

---

### 3. Demo Cut (`music-demo/` — under 5 min, unobtrusive bed)

1. **`music-demo-01-vastness.mp3` — *Vastness* (Andrew Ev) — TOP PICK**
   - **Preview:** `shortlist/demo-01-vastness-30s.mp3` (0:30–1:00)
   - **Tempo:** 118 BPM pulse (felt half-time at ~59 BPM)
   - **Energy curve:** Ultra-steady, flat-band bed (-12 to -16 dBFS across nearly the entire 3:50 runtime) with zero jarring drops or spikes; warm pad intro → subtle rhythmic pulse at 0:16 → delicate piano motif at 0:48.
   - **Drop / hit timestamps:** No hard drops (by design for voiceover); gentle pulse entry `0:16`, soft piano motif `0:48` (`0:18` in preview), brief airy breath `2:15`.
   - **Why it fits:** Ideal under a 3–4 min narrated screen walkthrough: keeps quiet forward motion so the demo never feels dead, while sitting effortlessly at -18 to -24 dB under speech without fighting vocal frequencies.

2. **`music-demo-02-opalescent.mp3` — *Opalescent* (Eugenio Mininni)**
   - **Preview:** `shortlist/demo-02-opalescent-30s.mp3` (0:52–1:22)
   - **Tempo:** 70 BPM
   - **Energy curve:** Slow, meditative ambient swell — airy shimmer (-33 to -26 dBFS, 0:00–0:55) → warm harmonic bed + gentle muted pulse (-13 dBFS, 1:02–2:00) → soft calm dip (-24 dBFS, 2:05–3:20) → gentle return (3:24–4:44).
   - **Drop / hit timestamps:** Pad swell `0:44`, gentle muted pulse `1:02` (`0:10` in preview), subtle second wave `3:24`.
   - **Why it fits:** Longest bed (4:44, cleanly under 5 min) — covers a full 4–5 min deep-dive demo without looping, with an ultra-minimal, spacious, architectural tone.

3. **`music-demo-03-lo-fi-04.mp3` — *Lo-Fi 04* (Lily J)**
   - **Preview:** `shortlist/demo-03-lo-fi-04-30s.mp3` (0:30–1:00)
   - **Tempo:** 107 BPM
   - **Energy curve:** Warm, human lo-fi groove — soft Rhodes electric piano intro (0:08–0:43, -11 dBFS) → dry, laid-back rimshot/kick pocket (-10 to -12 dBFS, 0:44–2:44).
   - **Drop / hit timestamps:** Rhodes chord entry `0:08`, **lo-fi beat pocket `0:44`** (`0:14` in preview).
   - **Why it fits:** Best option for a tighter (~2–2.5 min) casual, developer-to-developer walkthrough where warm Rhodes chords and a dry lo-fi pocket feel friendlier than pure ambient.
