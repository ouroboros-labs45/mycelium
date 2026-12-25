import { type Shot, type Fit, fit, isLoop, posterUrl, videoUrl } from "./manifest";

type Lay = { el: HTMLDivElement; img: HTMLImageElement; v: HTMLVideoElement; shot?: Shot; mode: "vid" | "img" };
const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
const raf = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

/**
 * Two stacked layers. The next shot is loaded and its first frame shown by the browser in the layer
 * underneath; only then is it raised, so there is never a black or white frame at a swap.
 * Without video (reduced motion, data saver, autoplay refused) the same layers show the pictures.
 */
export class Player {
  private L: Lay[] = []; private cur = -1; W = 0; H = 0; still: boolean; failed = false;
  constructor(readonly root: HTMLElement, still: boolean) {
    this.still = still;
    for (let i = 0; i < 2; i++) {
      const el = document.createElement("div"); el.className = "fl-lay";
      const img = document.createElement("img"); img.alt = ""; img.decoding = "async";
      const v = document.createElement("video"); v.muted = true; v.playsInline = true; v.preload = "auto"; v.setAttribute("muted", ""); v.setAttribute("playsinline", ""); v.disablePictureInPicture = true;
      el.append(img, v); root.append(el); this.L.push({ el, img, v, mode: "vid" });
    }
  }
  get shot() { return this.cur < 0 ? undefined : this.L[this.cur].shot; }
  get fit(): Fit | undefined { const s = this.shot; return s ? fit(s.fmt, this.W, this.H, s.fx ?? 0.5) : undefined; }
  resize(W: number, H: number) { this.W = W; this.H = H; this.L.forEach((l) => this.place(l)); }
  private place(l: Lay) {
    if (!l.shot) return; const f = fit(l.shot.fmt, this.W, this.H, l.shot.fx ?? 0.5);
    for (const e of [l.img, l.v]) Object.assign(e.style, { left: f.l + "px", top: f.t + "px", width: f.w + "px", height: f.h + "px" });
  }
  /** get a shot ready in the layer that is not on show */
  async prepare(shot: Shot): Promise<Lay> {
    const l = this.L[this.cur < 0 ? 0 : 1 - this.cur];
    l.shot = shot; this.place(l);
    l.img.src = posterUrl(shot, false) ?? ""; const dec = l.img.decode().catch(() => {});
    const url = videoUrl(shot);
    if (this.still || this.failed || !url) { l.mode = "img"; l.v.style.display = "none"; l.v.removeAttribute("src"); await dec; return l; }
    l.mode = "vid"; l.v.style.display = ""; l.v.loop = isLoop(shot.clip);
    if (!l.v.src.endsWith(url.replace(/^\./, "")) && l.v.getAttribute("src") !== url) { l.v.src = url; l.v.load(); }
    await Promise.race([new Promise<void>((r) => { if (l.v.readyState >= 2) r(); else l.v.addEventListener("loadeddata", () => r(), { once: true }); }), sleep(6000)]);
    if (l.v.readyState < 2) l.mode = "img";
    await dec; return l;
  }
  /** raise a prepared layer once the browser has put its first frame on screen */
  async present(l: Lay) {
    if (l.mode === "vid") {
      try {
        if (l.v.currentTime > 0.01) l.v.currentTime = 0;
        await l.v.play();
        await Promise.race([new Promise<void>((r) => ("requestVideoFrameCallback" in l.v ? (l.v as any).requestVideoFrameCallback(() => r()) : r())), sleep(500)]);
      } catch { l.mode = "img"; this.failed = true; l.v.style.display = "none"; }   // autoplay refused: pictures from here on
    }
    if (l.mode === "img" && l.shot && !isLoop(l.shot.clip)) { l.img.src = posterUrl(l.shot, true) ?? l.img.src; await l.img.decode().catch(() => {}); }
    const old = this.cur >= 0 ? this.L[this.cur] : undefined;
    l.el.style.zIndex = "2"; l.el.style.opacity = "1"; if (old) old.el.style.zIndex = "1";
    this.cur = this.L.indexOf(l); await raf(); await raf();
    if (old) { old.el.style.opacity = "0"; old.v.pause(); }
  }
  async cut(shot: Shot) { await this.present(await this.prepare(shot)); }
  /** a clip that plays once; resolves as it ends */
  private ends(l: Lay): Promise<void> {
    if (l.mode !== "vid") return sleep(900);
    return new Promise((r) => {
      const t0 = performance.now(); const tick = () => {
        const d = l.v.duration || 0;
        if (l.v.ended || (d > 0 && l.v.currentTime >= d - 0.045) || performance.now() - t0 > (d || 6) * 1000 + 2500) r(); else requestAnimationFrame(tick);
      }; tick();
    });
  }
  /** play a once-clip, then hand over to its loop on the matching frame */
  async playThen(once: Shot, loop: Shot, onStart?: () => void) {
    const t = await this.prepare(once); await this.present(t); onStart?.();
    const n = await this.prepare(loop);
    await this.ends(t); await this.present(n);
  }
}
