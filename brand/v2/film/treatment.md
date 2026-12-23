# Mycelium — Promo Film Treatment (Gate 2 / PM Review)

**Status:** Gate 2 package for PM review — treatment, 16-frame storyboard + contact sheet (`storyboard.png`), 84 s 720p rough timed animatic (`animatic.mp4`), **one finished 7.0 s 1080p final-look hero shot (`hero.mp4`)** with measured render-time benchmark, live API data ledger (`sources.md`), and co-director log (`codirector-log.md`). **Still no full render.**  
**Folder:** `brand/v2/film/`  
**Aspect:** 16:9 container (`1920×1080` master & `hero.mp4` / `1280×720` animatic) framing a **2.39:1 anamorphic aperture** (`1920×804` / `1280×536`) with matte bars for burned-in captions and persistent `Example data.` note.  
**Runtime:** **84.0 s** (`1:24.0`, 24 fps master / hero; 15 fps rough animatic).

---

## 1. ARM64 Render Environment Check & True Render-Time Benchmark

Tested on this box (`linux-arm64`, 4 CPU cores, 24 GB RAM, no GPU, >60 GB free disk, all renders run under `nice -n 19`, single Chromium, `ffmpeg -threads 2`):

| Tool / Path | Status | Measured Result | Verdict |
|---|---|---|---|
| **Blender (`apt` / `pip`)** | Not installed (`apt` candidate `4.0.2+dfsg-1ubuntu8`; no `bpy` wheel on `linux-arm64`) | Heavy CPU-only Cycles/EEVEE setup | **Skip** |
| **Headless Playwright Chromium + Three.js r170 (WebGL 2.0 via ANGLE / Vulkan 1.3 SwiftShader) + Custom GLSL Optical Post-Processing + Projected 2D Hand-Drawn Ink Pass** | **Works out of the box** (`brand/node_modules/playwright-core` + `chromium-1255`) | Final-look `hero.mp4` (7.0 s, 168 frames @ 1080p 24 fps, 7,584 instanced order lights + 12-tap Vogel-disk tilt-shift DoF + anamorphic bloom + 14 projected hand-drawn ink circles): **280.1 s (4m 40s), 1.668 s/frame** | **Selected** |
| **FFmpeg (ARM64)** | **Works** (`/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg`, n7.1) | `libx264` + `aac`, `-threads 2` | **Selected** |

---

## 2. Tone, Visual Grammar & Guardrails

- **A heist treatment of ₹29.80.** Scale, silence, restraint, practical-feeling light, long holds then hard cuts — **with dry wit**. The film knows that giving a ₹29.80 commission discrepancy the full nocturnal macro cinema treatment is funny, sharp, and human. **No slow dread past ~15 s.** Once the receipts-city pull-back finishes, the film shifts into crisp, rhythmic heist precision.
- **Palette (`brand/v2/tokens.css`, Underground):**
  - Ground: `--loam-0` (`#0d0c0a`), `--loam-1` (`#141310`) — dark volcanic soil.
  - Wrong-colour order lights, shutter glow & waiting approvals: `--chanterelle` (`#f2ae4b`).
  - Finding threads & network life: `--foxfire` (`#8ef0a7`).
  - Hard-coded red lines: `--agaric` (`#f0634b`).
  - Evidence & UAE residency borders: `--blewit` (`#b4a4f2`).
  - Bone type & primary button: `--loam-8` (`#ece7dc`) in **Mona Sans** (`wdth 112%` display, `100%` captions) + **Monaspace Neon** for tabular figures.
- **Rules held strictly:**
  - Always say **"the delivery app"** on screen and in captions — never Swiggy/Zomato, no lookalike logos.
  - Owner appears **only** as hands, silhouette, or restrained illustration — no fake customers, no robots, no glowing brains, no stock voiceover.
  - Keep **"The Bargainer"** as the plain-English title (matches story mode).
  - Show **`Example data.`** whenever numbers appear (persistent in upper matte bar).
  - **4 Hyderabad shops** for payouts (Dubai is not payout-reconciled); light chanterelle gaps **only in the 3 shops where errors actually exist** (Tolichowki: 6, Gachibowli: 6, Banjara: 2; Kondapur: 0 clean).
  - After the tap, show the **drafted claim leaving to the outbox** — never money arriving.
  - Network threads light **only when a worker finds something** — never spreading shop-by-shop on their own.
  - Closing mark: **Logo B (`Thread`)** from `brand/v2/logo/marks.py`.

---

## 3. Music, Silence & Licensed Foley Ledger

Zero generated or synthesized audio. Every sound comes from real licensed recordings in `brand/audio/` (see `brand/audio/SOURCES.md`) plus true digital silence.

| Role | Asset (`brand/audio/`) | Title & Author | Licence | Placement in 84 s Master |
|---|---|---|---|---|
| **Clock I sound (Minute)** | `foley/foley-ui-tick-03-switch-tap.wav` | *On or off light switch tap* — Mixkit Contributors | Mixkit Sound Effects Free License | Plays on every Clock I cut (owner's hand + shutter light, left third) |
| **Clock II sound (Week)** | `foley/foley-paper-01-slide.wav` | *Paper slide* — Mixkit Contributors | Mixkit Sound Effects Free License | Plays on pull-back reveal and every Clock II cut (scrolling paper statement, center) |
| **Clock III sound (Season)** | `foley/foley-ui-tick-01-typewriter-soft.wav` | *Typewriter soft click* — Mixkit Contributors | Mixkit Sound Effects Free License | Plays softly on the 14 hand-drawn circles and every Clock III cut (network finding thread, right third) |
| **Thumb Tap** | `foley/foley-click-02-trackpad-single.mp3` | *MacBook Pro trackpad, single click* — Joseph SARDIN | CC0 1.0 Public Domain | Single isolated tap at **`0:41.60`** after 1.6 s of pure silence |
| **Shutter roll-down** | *(no licensed shutter foley in `brand/audio/foley/`)* | Real silence | — | **Silence holds cleanly** after the tap while the shutter rolls down visually and the drafted claim leaves to the outbox |
| **Score (Enters under the Split)** | `music-hype/music-hype-01-deep-urban.mp3` | *Deep Urban* — Eugenio Mininni (124 BPM, 04:48.7) | Mixkit Stock Music Free License (`https://mixkit.co/license/#musicFree`) | **Enters at `0:49.5`** (`track 0:00.0` crisp arpeggio) directly under **The Bargainer splitting**, layers woodblock at `0:57.0`, hits **main drop at `1:04.5`** (`track 0:15.0`) inside Story Mode, and fades cleanly into final silence by `1:21.5`. |

---

## 4. 84-Second 16:9 Master Cut — Shot-by-Shot Treatment

### Act I — The ₹29.80 Heist Hook & Receipts-City Pull-Back (`0:00.0–0:15.0`)

- **Shot 01 (`0:00.0–0:03.8` · 3.8 s) — Opening Black & Silence**
  - *Audio:* True silence.
  - *Visual:* Warm sodium slit grazing dark loam (`#0d0c0a`). One crisp figure: **`₹29.80`**. Beat. **`It was only ₹29.80.`** Dry, poised, deadpan.
  - *Caption:* `One delivery-app order. Commission billed at 27% instead of 22%.`

- **Shot 02 (`0:03.8–0:10.8` · 7.0 s) — HERO SHOT (`hero.mp4`): Receipts-City Pull-Back**
  - *Audio:* Quiet paper slide (`0:03.8`), then crisp rhythmic soft clicks as the 14 circles draw.
  - *Visual:* **One continuous anamorphic tilt-shift crane pull-back** starting macro on the `₹29.80` receipt and pulling up over a week of thermal receipts laid out like a city at night — **7,584 tiny warm lights** (one per order) grouped across the **4 Hyderabad shops** (Tolichowki 1,786 · Gachibowli 2,130 · Banjara 1,756 · Kondapur 1,912). **Fourteen** lights — sitting in **3 shops only** (Tolichowki 6, Gachibowli 6, Banjara 2; **Kondapur 0 clean**) — are slightly the wrong colour (**chanterelle `#f2ae4b`**). One by one, a **hand-drawn ink circle** snaps around each of the 14 lights.
  - *On-screen:* `It's always only.` → `7,584 orders. 14 wrong.` (`Example data.`)
  - *Caption:* `Four Hyderabad kitchens. 7,584 orders in a week. 14 short payouts across three of them.`

- **Shot 03 (`0:10.8–0:15.0` · 4.2 s) — The Tally Locks In**
  - *Audio:* Final crisp ticks locking the 5 drafted disputes.
  - *Visual:* Tight lateral glide over the 14 circled chanterelle lights as the five weekly amounts lock across the 3 affected districts (Kondapur visibly uncircled and clean): `₹29.80 · ₹758.38 · ₹811.70 · ₹1,115.20 · ₹1,292.20` = **`₹4,007.28`**.
  - *Caption:* `Five drafted claims totalling ₹4,007.28. Zero errors in Kondapur.`

### Act II — Three Clocks: One Object, One Position, One Sound (`0:15.0–0:40.0` · Exact 25.0 s)

Each clock owns **one object**, **one fixed screen third**, and **one recurring licensed sound** that never change:
- **Minute (LEFT THIRD):** Owner's silhouette hand + horizontal shop shutter light bar (`foley-ui-tick-03-switch-tap.wav`).
- **Week (CENTER):** Vertical scrolling paper settlement statement with chanterelle-highlighted row (`foley-paper-01-slide.wav`).
- **Season (RIGHT THIRD):** Finding-triggered network thread lighting up as procurement overrides trigger a split (`foley-ui-tick-01-typewriter-soft.wav`).

- **Shot 04 (`0:15.0–0:18.0` · 3.0 s) — Clock I Intro (0–3 s of Clocks)**
  - *Visual:* Left third lit — owner's hand near the horizontal warm shutter light bar (`23:59`). Center & right stay dark.
  - *Caption:* **`Tonight.`**

- **Shot 05 (`0:18.0–0:21.0` · 3.0 s) — Clock II Intro (3–6 s of Clocks)**
  - *Visual:* Center third lit — paper payout statement scrolling smoothly past a glowing chanterelle discrepancy line (`₹29.80`, `16 receipts`).
  - *Caption:* **`This week.`**

- **Shot 06 (`0:21.0–0:24.0` · 3.0 s) — Clock III Intro (6–9 s of Clocks)**
  - *Visual:* Right third lit — network thread lighting up on real findings (`53 quotes`, `38%` meat overrides, `30` cross-cell reads).
  - *Caption:* **`This season.`**

- **Shot 07 (`0:24.0–0:34.0` · 10.0 s) — Accelerating Cross-Cut (9–19 s of Clocks · NO CAPTIONS)**
  - *Visual & Rhythm:* Hard cuts cycling strictly **Minute → Week → Season** in the same order every pass, never moving screen position, shrinking cleanly across 3 passes:
    - Pass 1: `2.0 s` → `1.8 s` → `1.6 s`
    - Pass 2: `1.2 s` → `1.0 s` → `0.8 s`
    - Pass 3: `0.6 s` → `0.5 s` → `0.5 s`
  - *Caption:* *(none — pure rhythmic visual & foley montage)*

- **Shot 08 (`0:34.0–0:40.0` · 6.0 s) — Horizontal Alignment → Approve Button (19–25 s of Clocks)**
  - *Visual:* All three zones light together. The **shutter light bar** (left), the **highlighted statement row** (center), and the **network thread** (right) slide onto the exact same vertical midline and fuse into **one continuous luminous horizontal line** across the 2.39:1 frame — which then expands cleanly at center into the bone-white **`Approve`** button (`₹29.80 · 16 receipts · delivery app`).
  - *Caption:* `Three clocks align on one button. Only the owner turns the dial up.`

### Act III — Silence, Tap, Outbox & Finding Threads (`0:40.0–0:49.5`)

- **Shot 09 (`0:40.0–0:43.2` · 3.2 s) — 1.6 s Silence → Thumb Tap → Shutter Begins**
  - *Audio:* **TRUE SILENCE starts cleanly on the cut at `0:40.0` (1.6 s before contact).** At **`0:41.6`**, single CC0 trackpad **TAP**. Silence holds cleanly after the tap (no licensed shutter foley in library).
  - *Visual:* Macro silhouette of the owner's thumb descending onto **`Approve`**. At `0:41.6`, contact — button confirms **`Approved`**, and the dark ribbed shop shutter begins rolling down from the top of the aperture.
  - *Caption:* `Tap. Approved.`

- **Shot 10 (`0:43.2–0:46.2` · 3.0 s) — Claim Leaves to Outbox (Never Money Arriving)**
  - *Audio:* Held in quiet stillness (real silence).
  - *Visual:* As the shutter completes its descent, the drafted dispute packet (`₹29.80 · delivery app · 16 receipts · simulated outbox`) detaches cleanly and travels **outward** into the outbox lane (`DISPATCHED → OUTBOX`, explicitly NOT a bank credit or incoming cash).
  - *Caption:* `Drafted claim leaves for the delivery-app outbox. No faked payout.`

- **Shot 11 (`0:46.2–0:49.5` · 3.3 s) — Finding-Triggered Network Threads**
  - *Audio:* Still quiet, building breath before the split.
  - *Visual:* Dark architectural map of the 4 Hyderabad shops. A luminous foxfire thread lights **only when a worker logs a finding** — 6 pulses on Tolichowki, 6 on Gachibowli, 2 on Banjara; **Kondapur stays quietly dark (0 findings)**, showing threads never spread on their own.
  - *Caption:* `Threads light only when a worker finds something. Kondapur stays quiet.`

### Act IV — Music Enters Under The Split & Real Product (`0:49.5–1:14.0`)

- **Shot 12 (`0:49.5–0:57.5` · 8.0 s) — The Bargainer Splits (*Deep Urban* Enters)**
  - *Audio:* ***Deep Urban* enters cleanly at `0:49.5`** (`track 0:00.0` crisp arpeggio, layering woodblock at `0:57.0`).
  - *Visual:* Center-frame organic mitosis in dark soil: **The Bargainer** (`Procurement Haggler`, `53` quotes, `38%` meat overrides) stretches under luminous tension and divides into **Meat (`29` quotes)** and **Staples (`24` quotes)** specialists — both starting at `SUGGEST`.
  - *Caption:* `The Bargainer splits into Meat and Staples specialists. Both start at Suggest.`

- **Shot 13 (`0:57.5–1:03.0` · 5.5 s) — Real Product: Story Mode Tile 1**
  - *Audio:* *Deep Urban* building (`track 0:08.0–0:13.5`).
  - *Visual:* **`SCREEN: story mode tile 1`** — Live Ledger showing the `₹29.80` delivery-app claim, 16 linked receipts, simulated outbox status, and `Export why`.
  - *Caption:* `Real product: every claim links to the exact rows, terms and memory behind it.`

- **Shot 14 (`1:03.0–1:08.5` · 5.5 s) — Real Product: Story Mode Tile 2**
  - *Audio:* *Deep Urban* **MAIN DROP at `1:04.5`** (`track 0:15.0`).
  - *Visual:* **`SCREEN: story mode tile 2`** — Live Org Graph: 10 active cells, The Bargainer split (`Meat` + `Staples`, reversible), and Dubai Karama UAE residency boundary (`2` denials logged).
  - *Caption:* `Ten active cells. Reversible splits. UAE data stays in the UAE.`

- **Shot 15 (`1:08.5–1:14.0` · 5.5 s) — Real Product: Story Mode Tile 3**
  - *Audio:* *Deep Urban* full architectural groove (`track 0:19.0–0:24.5`).
  - *Visual:* **`SCREEN: story mode tile 3`** — Autonomy Dials (`Suggest → Approve → Auto`) + `4` hard-coded family-client red-line blocks.
  - *Caption:* `You hand over trust one job at a time. Hard-coded lines stay human.`

### Act V — End Hold & Logo B (`1:14.0–1:24.0`)

- **Shot 16 (`1:14.0–1:24.0` · 10.0 s) — "It starts small." → "It grows specialists when the work demands it." + Logo B**
  - *Audio:* *Deep Urban* fades smoothly from `1:17.5` to **real silence at `1:21.5–1:24.0`**.
  - *Visual:* `1:14.0–1:17.2`: Quiet dark loam, single foxfire spore dot, **`It starts small.`** Hold. `1:17.2–1:20.4`: **`It grows specialists when the work demands it.`** `1:20.4–1:24.0`: **Logo B (`Thread`)** traces continuously from its spore dot beside **`mycelium`**.
  - *Caption:* `It starts small. It grows specialists when the work demands it.`

---

## 5. 9:16 Vertical Cut Plan (45 s Portrait Master)

Native `1080×1920` re-render from the same Three.js scenes (camera FOV `46°`, `Example data.` pinned in top safe zone at `y=120 px`, captions at `y=1480 px` above platform UI):
- `0:00–0:03`: Silence — `It was only ₹29.80.`
- `0:03–0:10`: Vertical tilt-shift pull-back over the 7,584-order receipts city (4 Hyderabad districts stacked 2×2), `It's always only.` → `7,584 orders. 14 wrong.`, 14 hand-drawn circles snapping on.
- `0:10–0:22`: Vertical Three Clocks (Top / Middle / Bottom stacked thirds instead of Left / Center / Right): `"Tonight."` / `"This week."` / `"This season."` → accelerating cuts (no captions) → vertical line collapsing into the full-width **`Approve`** button.
- `0:22–0:26`: `1.5 s` silence → Tap → shutter rolls down → claim leaves to outbox.
- `0:26–0:32`: *Deep Urban* enters under **The Bargainer** splitting vertically into **Meat (`29`)** and **Staples (`24`)**.
- `0:32–0:40`: Mobile-cropped `SCREEN: story mode tile 1` + `tile 2`.
- `0:40–0:45`: `It starts small.` → `It grows specialists when the work demands it.` + stacked **Logo B** + `mycelium`.

---

## 6. 15-Second Teaser Plan (16:9 & 9:16)

Exact structure locked to the lead brief (`Example data.` shown on every number):

| Window | Dur | Audio | Visual & On-Screen Copy |
|---|---|---|---|
| **`0:00–0:03`** | 3.0 s | True silence | Dark loam + sodium slit: **`It was only ₹29.80.`** (`Example data.`) |
| **`0:03–0:08`** | 5.0 s | Crisp paper slide + soft heist ticks | Continuous pull-back over the 4-shop receipts city (`It's always only.`), caption: **`7,584 orders. 14 wrong.`** (`Example data.`) |
| **`0:08–0:11`** | 3.0 s | Rapid soft ticks → hard cut | 14 hand-drawn chanterelle circles snap on (`0:08–0:09.5`), hard cut to **`SCREEN: story mode tile 1`** (`0:09.5–0:11.0`, `Example data.`) |
| **`0:11–0:13`** | 2.0 s | **Silence (1.1 s) → CC0 Tap (`0:12.1`) → Silence** | Owner's silhouette thumb lands on **`Approve`**, shop shutter rolls down as claim leaves to outbox |
| **`0:13–0:15`** | 2.0 s | Clean stillness (or *Deep Urban* single bar tail) | **`It starts small.`** → **Logo B (`Thread`) + `mycelium`** |

---

## 7. Measured Render Time (`hero.mp4`) & Full 90 s Estimate

Measured directly on this ARM64 VM (`nice -n 19`, single Chromium with ANGLE/Vulkan SwiftShader WebGL 2.0, `ffmpeg -threads 2`, lossless PNG frame pipe, `-crf 16` H.264 + 192 kbps AAC):

- **`brand/v2/film/hero.mp4` (`7.0 s`, `1920×1080`, 2.39:1 aperture, `24 fps`, `168 frames`, `21 MB`):** **`280.1 s` (`4m 40s`)** wall-clock (`1.668 s/frame`).
- **Full 90 s 1080p 24 fps master estimate (`2,160 frames`):**
  - **Worst-case ceiling (every shot at full hero-shot multi-pass GLSL + PNG pipe complexity):** **`~60.0 minutes`** (`2,160 × 1.668 s`).
  - **Realistic mixed-shot master (combining hero 3D shots, SVG clocks, and story-mode captures):** **`~25–45 minutes`** under the same `nice -n 19` / 2-core limits.
- **Disk headroom after render:** `58 GB` free (limit: ≥ `25 GB`).
