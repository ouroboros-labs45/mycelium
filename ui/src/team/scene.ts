// The 3D film set: one fixed orthographic canvas, 1 world unit = 1 page pixel (y flipped).
// Everything the eye reads as text lives in the DOM; this file only draws felt, thread and light.
import * as THREE from "three";
import type { Layout, Pt } from "./layout";
import { PUPPET_DOWN } from "./layout";

const INK = 0x2a0a1f, CREAM = 0xfff8e3, SKIN = 0xe9b07a;
const V = (p: Pt, z = 0) => new THREE.Vector3(p.x, -p.y, z);
const ease = (t: number) => t * t * (3 - 2 * t);

function feltTexture(): THREE.CanvasTexture {
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d")!; g.fillStyle = "#808080"; g.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 2600; i++) { const v = 90 + Math.random() * 90; g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(Math.random() * 128, Math.random() * 128, 1.6, 1.6); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 3); return t;
}

type Puppet = { g: THREE.Group; bar: Pt; color: string; amp: number; phase: number; mats: THREE.Material[]; branch: THREE.Mesh; join: Pt; budded: number };

export class Scene {
  private r: THREE.WebGLRenderer;
  private sc = new THREE.Scene();
  private cam = new THREE.OrthographicCamera(-1, 1, 1, -1, -2000, 2000);
  private felt = feltTexture();
  private puppets: Puppet[] = [];
  private cellMesh!: THREE.Mesh;
  private thread!: THREE.Mesh;
  private threadCount = 0;
  private threadPts: THREE.Vector3[] = [];
  private note: THREE.Mesh;
  private noteT = -1; private noteFrom = 0; private noteDone?: () => void;
  private L!: Layout;
  private scrollY = 0;
  private focusIdx = -1;
  private fz = 0;                       // 0 overview .. 1 focused (eased)
  private fzTarget = 0;
  private cx = 0; private cy = 0; private zoom = 1;   // live camera (page px / scale)
  private pulseT = 0;
  private raf = 0; private still: boolean;
  private last = 0; private t0 = performance.now();
  private grown = 0;                    // 0..1 thread growth for the arrival
  private growTarget = 0;
  onFrame?: () => void;

  constructor(canvas: HTMLCanvasElement, still: boolean) {
    this.still = still;
    this.r = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
    this.r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.r.setClearColor(0x000000, 0);
    this.r.toneMapping = THREE.ACESFilmicToneMapping; this.r.toneMappingExposure = 1.05;
    this.r.outputColorSpace = THREE.SRGBColorSpace;
    this.sc.add(new THREE.HemisphereLight(0xfff0dd, 0x5a1a30, 1.15));
    const key = new THREE.DirectionalLight(0xfff4e2, 2.5); key.position.set(-300, 500, 700); this.sc.add(key);
    const rim = new THREE.DirectionalLight(0xff7a3c, 1.1); rim.position.set(500, 100, -300); this.sc.add(rim);
    this.note = new THREE.Mesh(new THREE.PlaneGeometry(46, 32), new THREE.MeshBasicMaterial({ color: CREAM }));
    this.note.visible = false; this.note.position.z = 30; this.sc.add(this.note);
  }

  // ---------- building
  private mat(color: number | string, rough = 0.95, extra: Partial<THREE.MeshStandardMaterialParameters> = {}) {
    const m = new THREE.MeshStandardMaterial({ color, roughness: rough, bumpMap: this.felt, bumpScale: 2.2, transparent: true, ...extra });
    return m;
  }

  private buildPuppet(color: string, S: number): { g: THREE.Group; mats: THREE.MeshStandardMaterial[] } {
    const g = new THREE.Group(); const mats: THREE.MeshStandardMaterial[] = [];
    const add = (geo: THREE.BufferGeometry, m: THREE.MeshStandardMaterial, x = 0, y = 0, z = 0) => {
      const me = new THREE.Mesh(geo, m); me.position.set(x * S, -y * S, z * S); g.add(me); mats.push(m); return me;
    };
    const body = this.mat(color), skin = this.mat(SKIN, 0.8), dark = this.mat(INK, 0.5, { bumpMap: null }), wood = this.mat(0x8a5a2b, 0.7);
    // body: felt cone, shoulders at y=.74 down to the hem at 1.63
    const prof = [[0.0, 1.63], [0.43, 1.63], [0.4, 1.5], [0.3, 1.1], [0.2, 0.8], [0.14, 0.72], [0, 0.72]].map(([r, y]) => new THREE.Vector2(r * S, -y * S));
    const b = new THREE.Mesh(new THREE.LatheGeometry(prof, 36), body); g.add(b); mats.push(body);
    add(new THREE.SphereGeometry(0.2 * S, 28, 20), skin, 0, 0.56, 0);                     // head
    const cap = new THREE.Mesh(new THREE.SphereGeometry(0.215 * S, 28, 14, 0, Math.PI * 2, 0, Math.PI * 0.46), body); cap.position.set(0, -0.58 * S, 0); cap.rotation.x = -0.12; g.add(cap); mats.push(body);
    add(new THREE.SphereGeometry(0.03 * S, 10, 8), dark, -0.075, 0.57, 0.185); add(new THREE.SphereGeometry(0.03 * S, 10, 8), dark, 0.075, 0.57, 0.185);
    // arms: capsules from shoulders to the hands, hands meet where the paper will be held
    for (const sx of [-1, 1]) {
      const arm = new THREE.Mesh(new THREE.CapsuleGeometry(0.052 * S, 0.62 * S, 6, 12), body);
      arm.position.set(sx * 0.27 * S, -1.12 * S, 0.08 * S); arm.rotation.z = sx * 0.12; g.add(arm); mats.push(body);
      add(new THREE.SphereGeometry(0.062 * S, 14, 10), skin, sx * 0.2, 1.5, 0.1);
    }
    // cross-bar and three strings (thin meshes, so they stay visible on a phone)
    const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.022 * S, 0.022 * S, 0.62 * S, 10), wood); bar.rotation.z = Math.PI / 2; g.add(bar); mats.push(wood);
    const strings = this.mat(CREAM, 0.6, { bumpMap: null, emissive: 0x6b5a45 });
    for (const [x0, x1, y1] of [[0, 0, 0.36], [-0.27, -0.27, 0.9], [0.27, 0.27, 0.9]]) {
      const len = y1; const s = new THREE.Mesh(new THREE.CylinderGeometry(0.0065 * S, 0.0065 * S, len * S, 5), strings);
      s.position.set(((x0 + x1) / 2) * S, -(len / 2) * S, 0); g.add(s); mats.push(strings);
    }
    return { g, mats };
  }

  private tube(pts: THREE.Vector3[], radius: number, seg: number) {
    const curve = new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.5);
    const geo = new THREE.TubeGeometry(curve, seg, radius, 6, false);
    const m = new THREE.MeshStandardMaterial({ color: CREAM, roughness: 0.6, emissive: 0x8a6f52, transparent: true });
    return { mesh: new THREE.Mesh(geo, m), curve, total: geo.index!.count };
  }

  build(L: Layout, colors: string[]) {
    this.L = L;
    for (const p of this.puppets) { this.sc.remove(p.g, p.branch); }
    if (this.thread) this.sc.remove(this.thread);
    if (this.cellMesh) this.sc.remove(this.cellMesh);
    this.puppets = [];
    const rad = L.mode === "phone" ? 3.2 : 3.4;
    const tp = this.tube(L.thread.map((p) => V(p)), rad, 220);
    this.thread = tp.mesh; this.threadCount = tp.total; this.threadPts = tp.curve.getPoints(260); this.sc.add(this.thread);
    // the cell: a glossy chilli sphere
    const cm = new THREE.MeshPhysicalMaterial({ color: 0xd9290f, roughness: 0.28, clearcoat: 0.9, clearcoatRoughness: 0.25, emissive: 0x3a0600, transparent: true });
    this.cellMesh = new THREE.Mesh(new THREE.SphereGeometry(L.cell.r, 48, 32), cm); this.cellMesh.position.copy(V(L.cell)); this.cellMesh.position.z = 20; this.sc.add(this.cellMesh);
    L.slots.forEach((s, i) => {
      const { g, mats } = this.buildPuppet(colors[i], L.S);
      g.position.copy(V(s.bar)); this.sc.add(g);
      const mid = new THREE.Vector3((s.join.x + s.bar.x) / 2, -((s.join.y + s.bar.y) / 2), 0);
      const bend = L.mode === "phone" ? new THREE.Vector3(s.side * -4, 0, 0) : new THREE.Vector3(0, 0, 0);
      const bp = this.tube([V(s.join), mid.add(bend), V({ x: s.bar.x, y: s.bar.y - 2 })], 2.4, 32);
      this.sc.add(bp.mesh); bp.mesh.geometry.setDrawRange(0, 0);
      this.puppets.push({ g, bar: s.bar, color: colors[i], amp: 0.035 + (i % 3) * 0.008, phase: i * 1.7, mats, branch: bp.mesh, join: s.join, budded: 0 });
    });
    this.resize(L);
  }

  resize(L: Layout) {
    this.L = L; this.r.setSize(L.vw, L.vh, false);
    (this.r.domElement.style as CSSStyleDeclaration).width = L.vw + "px"; this.r.domElement.style.height = L.vh + "px";
    this.snap();
  }

  // ---------- state
  setScroll(y: number) { this.scrollY = y; if (this.still) this.frame(0); }
  focus(i: number) { this.focusIdx = i; this.fzTarget = i >= 0 ? 1 : 0; if (this.still) { this.fz = this.fzTarget; this.frame(0); } }
  grow(to = 1) { this.growTarget = to; if (this.still) { this.grown = to; this.frame(0); } }
  pulse() { this.pulseT = 1; }
  /** a cream note rides the thread from helper i up to the cell */
  sendNote(i: number, done: () => void) {
    const s = this.L.slots[i].join;
    let best = 0, bd = 1e9; this.threadPts.forEach((p, k) => { const d = Math.hypot(p.x - s.x, -p.y - s.y); if (d < bd) { bd = d; best = k; } });
    this.noteFrom = best; this.noteT = 0; this.noteDone = done; this.note.visible = true;
    if (this.still) { this.noteT = 1; this.finishNote(); }
  }
  private finishNote() { this.note.visible = false; this.noteT = -1; this.pulseT = 1; const d = this.noteDone; this.noteDone = undefined; d?.(); if (this.still) this.frame(0); }
  /** instant jump to the target state (still mode, resize) */
  private snap() { this.fz = this.fzTarget; this.grown = this.growTarget; this.cam_update(0, true); if (this.still) this.frame(0); }
  hasNote() { return this.noteT >= 0; }

  private cam_update(dt: number, instant = false) {
    const L = this.L; const f = ease(this.fz);
    const ov = { x: L.vw / 2, y: this.scrollY + L.vh / 2, z: 1 };
    let tg = ov;
    if (this.focusIdx >= 0) {
      const bar = L.slots[this.focusIdx].bar, Z = L.focus.zoom;
      tg = { x: bar.x + (L.vw / 2 - L.focus.bar.x) / Z, y: bar.y + (L.vh / 2 - L.focus.bar.y) / Z, z: Z };
    }
    const ovLive = ov;
    const a = instant ? 1 : 1 - Math.exp(-dt * 7);
    // camera follows a blend of overview and focus targets
    const want = { x: ovLive.x + (tg.x - ovLive.x) * f, y: ovLive.y + (tg.y - ovLive.y) * f, z: 1 + (tg.z - 1) * f };
    this.cx += (want.x - this.cx) * (this.focusIdx >= 0 || this.fz > 0.01 ? a : 1);
    this.cy += (want.y - this.cy) * (this.focusIdx >= 0 || this.fz > 0.01 ? a : 1);
    this.zoom += (want.z - this.zoom) * a;
    if (this.fz <= 0.001 && this.focusIdx < 0) { this.cx = want.x; this.cy = want.y; this.zoom = 1; }
    const hw = L.vw / 2 / this.zoom, hh = L.vh / 2 / this.zoom;
    this.cam.left = this.cx - hw; this.cam.right = this.cx + hw; this.cam.top = -(this.cy - hh); this.cam.bottom = -(this.cy + hh);
    this.cam.updateProjectionMatrix();
  }

  /** screen rect of a puppet (viewport px) from the live camera, for hit areas and checks */
  screenRect(i: number) {
    const L = this.L, s = L.slots[i].bar, z = this.zoom;
    const x = (s.x - this.cx) * z + L.vw / 2, y = (s.y - this.cy) * z + L.vh / 2;
    return { x: x - 0.46 * L.S * z, y: y - 0.1 * L.S * z, w: 0.92 * L.S * z, h: (PUPPET_DOWN + 0.1) * L.S * z };
  }

  private frame(dt: number) {
    const now = (performance.now() - this.t0) / 1000;
    const k = 1 - Math.exp(-dt * 6);
    this.fz += (this.fzTarget - this.fz) * (dt === 0 ? 1 : k);
    if (Math.abs(this.fzTarget - this.fz) < 0.002) this.fz = this.fzTarget;
    this.grown += (this.growTarget - this.grown) * (dt === 0 ? 1 : 1 - Math.exp(-dt * 1.6));
    if (Math.abs(this.growTarget - this.grown) < 0.001) this.grown = this.growTarget;
    this.cam_update(dt, dt === 0);
    // thread grows down the page as the arrival plays, and a little ahead of the scroll on a phone
    const reach = this.L.mode === "phone" ? this.scrollY + this.L.vh * 1.15 : 1e9;
    const lastY = this.L.thread[this.L.thread.length - 1].y, firstY = this.L.thread[0].y;
    const visFrac = this.L.mode === "wide" ? 1 : Math.min(1, Math.max(0, (reach - firstY) / (lastY - firstY)));
    const frac = Math.min(this.grown, Math.max(visFrac, 0.02 * this.grown));
    this.thread.geometry.setDrawRange(0, Math.floor((this.threadCount * frac) / 6) * 6);
    // puppets bud when their join is reached
    const f = ease(this.fz);
    this.puppets.forEach((p, i) => {
      const reached = this.grown > 0.55 && (this.L.mode === "wide" || p.join.y < reach - 40);
      p.budded += ((reached ? 1 : 0) - p.budded) * (dt === 0 ? 1 : 1 - Math.exp(-dt * 3));
      if (dt === 0 && reached) p.budded = 1;
      const b = ease(Math.min(1, p.budded));
      p.branch.geometry.setDrawRange(0, Math.floor((p.branch.geometry.index!.count * b) / 6) * 6);
      const focused = i === this.focusIdx;
      const fade = focused ? 1 : 1 - 0.82 * f;      // the others fall away
      const sway = this.still ? 0 : Math.sin(now * 1.15 + p.phase) * p.amp * (focused ? 0.5 : 1);
      p.g.rotation.z = sway; p.g.rotation.y = this.still ? 0 : Math.sin(now * 0.7 + p.phase) * 0.12;
      const sc = (0.001 + 0.999 * b);
      p.g.scale.setScalar(sc); p.g.visible = b > 0.01;
      p.g.position.y = -p.bar.y + (this.still ? 0 : Math.sin(now * 1.6 + p.phase) * 1.8);
      for (const m of p.mats) m.opacity = fade;
      (p.branch.material as THREE.Material).opacity = fade;
    });
    (this.thread.material as THREE.Material).opacity = 1 - 0.7 * f;
    // the cell breathes, and pulses when a note arrives
    this.pulseT = Math.max(0, this.pulseT - dt * 1.4);
    const br = this.still ? 1 : 1 + Math.sin(now * 1.3) * 0.025;
    this.cellMesh.scale.setScalar(br + Math.sin(this.pulseT * Math.PI) * 0.22);
    (this.cellMesh.material as THREE.Material).opacity = 1 - 0.75 * f;
    // the note
    if (this.noteT >= 0) {
      this.noteT = Math.min(1, this.noteT + dt / 1.5);
      const n = this.threadPts, idx = Math.round(this.noteFrom * (1 - ease(this.noteT)));
      const p = n[Math.max(0, idx)]; this.note.position.set(p.x, p.y + 4, 30); this.note.rotation.z = Math.sin(this.noteT * 9) * 0.12;
      this.note.scale.setScalar(1 - 0.35 * ease(this.noteT));
      if (this.noteT >= 1) this.finishNote();
    }
    this.r.render(this.sc, this.cam);
    this.onFrame?.();
  }

  start() {
    if (this.still) { this.grown = this.growTarget; this.frame(0); return; }
    const loop = (t: number) => {
      this.raf = requestAnimationFrame(loop);
      const dt = Math.min(0.12, (t - (this.last || t)) / 1000); this.last = t;
      this.frame(dt);
    };
    this.raf = requestAnimationFrame(loop);
  }
  dispose() { cancelAnimationFrame(this.raf); this.r.dispose(); }
}
