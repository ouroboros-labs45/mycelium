// KitBreeze 90-second LinkedIn pitch template (4:5 1080x1350 and 9:16 1080x1920).
// Drop optional recordings into public/face/<beat>.mp4 and public/voice/<beat>.wav,
// then run `npm run assets` and re-render. Without drop-ins, [FACE] beats show a
// dashed saffron placeholder plate with the exact line to say and [VOICE] beats play
// the demo screen recording with burned-in captions >=200px above the bottom.
import React from "react";
import { AbsoluteFill, Html5Audio, OffthreadVideo, Sequence, staticFile, useCurrentFrame } from "remotion";
import { useBrandFonts } from "./Sting";
import { COL, Callout, Camera, CaptionPlate, DoodleCallout, MONO, SANS, SERIF, Screen, SyntheticChip, camAt } from "./ui";
import { easeGrow, prog } from "./anim";
import { KALAM, RPath, Swipe } from "./rough";
import { FPS } from "./timeline.mjs";
import { WORDMARK_CELL, WORDMARK_D } from "./generated/wordmark";
import assets from "./generated/assets.json";
import kbData from "./edits/kitbreeze-90.json";

type SubCap = { at: number; to: number; text: string };
type KBBeat = {
  id: string;
  kind: "FACE" | "VOICE";
  start: number;
  end: number;
  line: string;
  hook?: string;
  note?: string;
  cta?: string;
  src?: string;
  srcFrom?: number;
  camera?: Camera;
  callout?: Callout;
  captions: SubCap[];
};

const KB = kbData as { title: string; duration: number; bed: string; beats: KBBeat[] };
const HAVE_FACE = new Set<string>(assets.face ?? []);
const HAVE_VOICE = new Set<string>(assets.voice ?? []);
const DUCK = Math.pow(10, -12 / 20);

export const KB_FORMATS = {
  "4x5": { w: 1080, h: 1350, capBottom: 220, topBand: 136, headerTop: 26, voiceTop: 82 },
  "9x16": { w: 1080, h: 1920, capBottom: 370, topBand: 180, headerTop: 62, voiceTop: 120 },
} as const;

export const KB_DURATION = KB.duration;

function fmtTime(sec: number) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export const KitBreeze: React.FC<{ format: keyof typeof KB_FORMATS }> = ({ format }) => {
  useBrandFonts();
  const F = KB_FORMATS[format];
  const frame = useCurrentFrame();
  const t = frame / FPS;

  const volume = (f: number) => {
    const tt = f / FPS;
    const base = 0.42 * easeGrow(prog(tt, 0, 1.5)) * (1 - easeGrow(prog(tt, KB.duration - 2.5, KB.duration - 0.1)));
    // duck bed whenever a drop-in face video or voice wav is active
    let duck = 0;
    for (const b of KB.beats) {
      const hasSpeech = (b.kind === "FACE" && HAVE_FACE.has(b.id)) || (b.kind === "VOICE" && HAVE_VOICE.has(b.id));
      if (!hasSpeech) continue;
      duck = Math.max(duck, prog(tt, b.start - 0.2, b.start + 0.2) * (1 - prog(tt, b.end - 0.2, b.end + 0.2)));
    }
    return base * (1 - duck * (1 - DUCK));
  };

  const curBeat = KB.beats.find((b) => t >= b.start && t < b.end);
  const showVoiceTag = curBeat && curBeat.kind === "VOICE" && !HAVE_VOICE.has(curBeat.id);

  return (
    <AbsoluteFill style={{ background: COL.soil, overflow: "hidden" }}>
      <Html5Audio src={staticFile(`audio/${KB.bed}.wav`)} volume={volume} />

      {KB.beats.map((b, idx) => {
        const len = b.end - b.start;
        return (
          <Sequence key={b.id} from={Math.round(b.start * FPS)} durationInFrames={Math.round(len * FPS)} layout="none">
            <BeatScene beat={b} idx={idx} len={len} format={format} />
          </Sequence>
        );
      })}

      {/* reserved top band: solid soil #0A0B09 plate + soft 40px fade so header never collides with UI */}
      <div style={{ position: "absolute", left: 0, top: 0, width: F.w, height: F.topBand, background: "#0A0B09", pointerEvents: "none" }} />
      <div style={{
        position: "absolute", left: 0, top: F.topBand, width: F.w, height: 40,
        background: "linear-gradient(to bottom, #0A0B09, rgba(10,11,9,0))", pointerEvents: "none",
      }} />

      {/* persistent mini wordmark top-left inside reserved top band */}
      <div style={{
        position: "absolute", top: F.headerTop, left: 44, display: "flex", alignItems: "center",
        background: "rgba(17,19,16,0.92)", border: "1px solid rgba(236,232,223,0.12)", borderRadius: 999,
        padding: "7px 18px 8px",
      }}>
        <svg width={118} height={32} viewBox="-40 -760 3400 1060">
          <path d={WORDMARK_D} fill={COL.bone} />
          <circle cx={WORDMARK_CELL.cx} cy={WORDMARK_CELL.cy} r={WORDMARK_CELL.r} fill={COL.spore} />
        </svg>
      </div>

      {/* synthetic data honesty badge top-right inside reserved top band */}
      <SyntheticChip top={F.headerTop + 4} right={48} size={15} opacity={t >= 7 ? 1 : 0.82} />

      {/* subtle draft voice-slot badge tucked cleanly inside the reserved top band */}
      {showVoiceTag && curBeat && (
        <div style={{
          position: "absolute", top: F.voiceTop, left: 46,
          fontFamily: MONO, fontSize: 14, letterSpacing: "0.12em", textTransform: "uppercase",
          color: COL.saffron, background: "rgba(17,19,16,0.92)", border: `1px dashed ${COL.saffron}99`,
          borderRadius: 10, padding: "5px 14px",
        }}>
          [VOICE] public/voice/{curBeat.id}.wav · {curBeat.end - curBeat.start}s
        </div>
      )}
    </AbsoluteFill>
  );
};

const BeatScene: React.FC<{ beat: KBBeat; idx: number; len: number; format: keyof typeof KB_FORMATS }> = ({ beat, idx, len, format }) => {
  const F = KB_FORMATS[format];
  const f = useCurrentFrame();
  const lt = f / FPS;
  const k = f / (len * FPS);
  const hasFace = beat.kind === "FACE" && HAVE_FACE.has(beat.id);
  const hasVoice = beat.kind === "VOICE" && HAVE_VOICE.has(beat.id);
  const tall = format === "9x16";
  const stageH = F.h - F.topBand;

  // active burned-in caption for this local timestamp
  const cap = beat.captions.find((c) => lt >= c.at && lt < c.to);
  const capO = cap ? easeGrow(prog(lt, cap.at, cap.at + 0.25)) * (1 - easeGrow(prog(lt, cap.to - 0.25, cap.to))) : 0;

  return (
    <AbsoluteFill>
      {beat.kind === "FACE" ? (
        hasFace ? (
          <OffthreadVideo src={staticFile(`face/${beat.id}.mp4`)} style={{ width: F.w, height: F.h, objectFit: "cover" }} />
        ) : (
          <FacePlaceholder beat={beat} len={len} lt={lt} frame={f} w={F.w} h={F.h} topBand={F.topBand} capBottom={F.capBottom} tall={tall} />
        )
      ) : (
        <>
          {hasVoice && <Html5Audio src={staticFile(`voice/${beat.id}.wav`)} />}
          {/* frame the screen recording + doodle callout cleanly below the reserved top band */}
          {beat.src && beat.camera && (
            <div style={{ position: "absolute", left: 0, top: F.topBand, width: F.w, height: stageH, overflow: "hidden" }}>
              <Screen src={beat.src} startFrom={Math.round((beat.srcFrom ?? 0) * FPS)} w={F.w} h={stageH} cam={camAt(beat.camera, k)} />
              {beat.callout && (
                <DoodleCallout callout={beat.callout} cam={camAt(beat.camera, k)} w={F.w} h={stageH} frame={f} lt={lt} len={len} id={2100 + idx * 97} noteSize={42} />
              )}
            </div>
          )}
        </>
      )}

      {/* hook Kalam callout on beat 01 (first 3s grab) */}
      {beat.hook && (
        <div style={{
          position: "absolute", left: 0, width: F.w, top: F.topBand + (tall ? 54 : 18),
          display: "flex", justifyContent: "center",
          opacity: easeGrow(prog(lt, 0.15, 0.55)) * (1 - easeGrow(prog(lt, len - 0.4, len))),
        }}>
          <div style={{ position: "relative", display: "inline-block", isolation: "isolate", transform: "rotate(-2.4deg)", padding: "0 0.2em", fontFamily: KALAM, fontSize: tall ? 76 : 64, fontWeight: 700, lineHeight: 1.1 }}>
            <Swipe frame={f} p={prog(lt, 0.3, 0.85)} color={COL.spore} id={941} />
            <span style={{ position: "relative", zIndex: 2, color: COL.bone, textShadow: "0 2px 12px rgba(17,19,16,0.9)" }}>
              {beat.hook}
            </span>
          </div>
        </div>
      )}

      {/* CTA badge on close beat (above caption safe zone, never colliding) */}
      {beat.cta && lt >= 11.2 && (
        <div style={{
          position: "absolute", left: 0, width: F.w, bottom: F.capBottom + 132,
          display: "flex", justifyContent: "center",
          opacity: easeGrow(prog(lt, 11.2, 11.7)),
        }}>
          <div style={{
            fontFamily: KALAM, fontSize: 40, fontWeight: 700, color: COL.spore,
            background: "rgba(17,19,16,0.92)", border: `1.5px solid ${COL.spore}88`,
            borderRadius: 14, padding: "10px 26px", transform: "rotate(-1.2deg)",
          }}>
            ↓ {beat.cta}
          </div>
        </div>
      )}

      {/* burned-in captions, always >=200px above the bottom */}
      {cap && capO > 0.002 && (
        <CaptionPlate
          text={cap.text}
          opacity={capO}
          bottom={F.capBottom}
          w={F.w}
          size={tall ? 40 : 36}
          maxW={940}
        />
      )}
    </AbsoluteFill>
  );
};

const FacePlaceholder: React.FC<{
  beat: KBBeat; len: number; lt: number; frame: number; w: number; h: number; topBand: number; capBottom: number; tall: boolean;
}> = ({ beat, len, lt, frame, w, h, topBand, capBottom, tall }) => {
  const padX = 56;
  const boxTop = topBand + (beat.hook ? (tall ? 175 : 112) : (tall ? 85 : 32));
  const boxBot = h - capBottom - (beat.cta ? 225 : 155);
  const boxH = Math.max(320, boxBot - boxTop);
  const boxW = w - padX * 2;
  const uW = 260;
  const uPath = `M 4 10 Q ${uW * 0.4} 3, ${uW * 0.7} 11 T ${uW - 4} 7`;
  const progress = Math.min(1, lt / len);

  return (
    <div style={{ position: "absolute", inset: 0, background: COL.soil }}>
      {/* subtle dashed saffron placeholder plate */}
      <div style={{
        position: "absolute", left: padX, top: boxTop, width: boxW, height: boxH,
        borderRadius: 24, border: `3px dashed ${COL.saffron}`, background: "rgba(242,181,68,0.06)",
        display: "flex", flexDirection: "column", justifyContent: "space-between",
        padding: tall ? "42px 46px" : "34px 42px", boxSizing: "border-box",
      }}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16 }}>
            <span style={{
              fontFamily: MONO, fontSize: 17, letterSpacing: "0.14em", textTransform: "uppercase",
              color: COL.soil, background: COL.saffron, borderRadius: 8, padding: "6px 14px", fontWeight: 700,
            }}>
              [FACE] · MINHAJ ON CAMERA
            </span>
            <span style={{ fontFamily: MONO, fontSize: 17, letterSpacing: "0.12em", color: COL.saffron }}>
              {fmtTime(beat.start)}–{fmtTime(beat.end)} ({len}s)
            </span>
          </div>
          <div style={{ fontFamily: MONO, fontSize: 15, letterSpacing: "0.10em", color: COL.bone3, marginTop: 14 }}>
            DROP IN: public/face/{beat.id}.mp4
          </div>
        </div>

        <div style={{ margin: "auto 0", padding: "18px 0" }}>
          <div style={{
            fontFamily: SERIF, fontSize: tall ? 58 : 48, lineHeight: 1.15, color: COL.bone,
            letterSpacing: "-0.01em",
          }}>
            “{beat.line}”
          </div>
          {beat.note && (
            <div style={{ marginTop: 22 }}>
              <div style={{ fontFamily: KALAM, fontSize: 38, color: COL.spore, transform: "rotate(-1.5deg)", display: "inline-block" }}>
                ✎ {beat.note}
              </div>
              <svg width={uW} height={16} viewBox={`0 0 ${uW} 16`} style={{ display: "block", marginTop: 2 }}>
                <RPath d={uPath} frame={frame} id={960 + beat.start} color={COL.spore} sw={2.8} p={easeGrow(prog(lt, 0.4, 1.1))} roughness={1.5} />
              </svg>
            </div>
          )}
        </div>

        {/* beat duration progress bar */}
        <div>
          <div style={{ height: 5, width: "100%", background: "rgba(242,181,68,0.18)", borderRadius: 99, overflow: "hidden" }}>
            <div style={{ height: "100%", width: `${progress * 100}%`, background: COL.saffron }} />
          </div>
        </div>
      </div>
    </div>
  );
};
