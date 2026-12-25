// The 3D film set: one fixed orthographic canvas, 1 world unit = 1 page pixel (y flipped).
// Everything the eye reads as text lives in the DOM; this file draws felt puppets, the red living thread and the cell.
// Ported (and slimmed) from the film engine: shared geometry per quality, one material per type, no post effects.
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Layout, Pt } from "./layout";
import { PUPPET_DOWN } from "./layout";

const V = (p: Pt, z = 0) => new THREE.Vector3(p.x, -p.y, z);
const ease = (t: number) => t * t * (3 - 2 * t);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const clamp01 = (t: number) => Math.max(0, Math.min(1, t));
const A = 0.33, B = 0.31;          // arm bones (film units: hem 0, bar 1.63)
const BAR_Y = PUPPET_DOWN;
const SHOULDER = (s: number) => new THREE.Vector3(s * 0.175, 0.62, 0.01);

function tex(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void, rep = 0) {
  const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d")!);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  if (rep) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); }
  return t;
}
const feltBump = () => { const t = tex(128, 128, (g) => { g.fillStyle = "#808080"; g.fillRect(0, 0, 128, 128); for (let i = 0; i < 2600; i++) { const v = 90 + Math.random() * 90; g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(Math.random() * 128, Math.random() * 128, 1.6, 1.6); } }, 3); t.colorSpace = THREE.NoColorSpace; return t; };
const paperTex = () => tex(128, 96, (g) => { g.fillStyle = "#fff8e3"; g.fillRect(0, 0, 128, 96); g.fillStyle = "#b9a98c"; for (let y = 14; y < 70; y += 9) g.fillRect(10, y, y % 18 ? 96 : 70, 2.4); g.fillStyle = "#d9290f"; g.fillRect(10, 76, 34, 8); });

// ---------- shared geometry, one set per quality (0 phone, 1 desktop)
type Geo = ReturnType<typeof makeGeo>;
const geoCache: (Geo | undefined)[] = [];
function makeGeo(q: number) {
  const s = q ? 1 : 0.6;
  const prof = [[0.1, 0], [0.2, 0.092], [0.3, 0.11], [0.318, 0.15], [0.29, 0.24], [0.235, 0.38], [0.195, 0.52], [0.165, 0.63], [0.115, 0.71], [0.06, 0.745], [0, 0.75]]
    .map(([y, r]) => new THREE.Vector2(r, y));
  prof[0] = new THREE.Vector2(0, 0.1);
  const unit = (rt: number, rb: number, seg: number) => new THREE.CylinderGeometry(rt, rb, 1, seg);
  return {
    torso: new THREE.LatheGeometry([new THREE.Vector2(0, 0.1), ...[[0.2, 0.092], [0.3, 0.11], [0.318, 0.15], [0.29, 0.24], [0.235, 0.38], [0.195, 0.52], [0.165, 0.63], [0.115, 0.71], [0.06, 0.745], [0, 0.75]].map(([r, y]) => new THREE.Vector2(r, y))], Math.round(36 * s)),
    head: new THREE.SphereGeometry(0.245, Math.round(32 * s), Math.round(22 * s)),
    cap: new THREE.SphereGeometry(0.258, Math.round(32 * s), Math.round(12 * s), 0, Math.PI * 2, 0, 1.22),
    brim: new THREE.TorusGeometry(0.236, 0.024, 6, Math.round(32 * s)),
    ball: new THREE.SphereGeometry(1, Math.round(14 * s) + 4, Math.round(10 * s) + 3),
    sleeve: unit(0.058, 0.09, 8), string: unit(0.0075, 0.0075, 4), post: unit(1, 1, 8),
    smile: new THREE.TorusGeometry(0.062, 0.009, 5, 14, Math.PI),
    cuff: new THREE.TorusGeometry(0.066, 0.016, 5, 10),
    box: new THREE.BoxGeometry(1, 1, 1), plane: new THREE.PlaneGeometry(1, 1),
    cellSphere: new THREE.SphereGeometry(1, q ? 48 : 30, q ? 32 : 20),
  };
}
const geo = (q: number) => (geoCache[q] ??= makeGeo(q));

const CELL_VS = `varying vec3 vN; varying vec3 vP; uniform float t; void main(){ vP=position; vN=normalize(normalMatrix*normal); vec3 q=position*(1.+.035*sin(t*.9+position.y*3.1)*sin(t*.6+position.x*2.3)); gl_Position=projectionMatrix*modelViewMatrix*vec4(q,1.); }`;
const CELL_FS = `varying vec3 vN; varying vec3 vP; uniform float t; uniform float hot; uniform float uA; uniform float lite;
float h(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
void main(){
  vec3 p=vP; float nz=n3(p*4.+t*.15), nz2=n3(p*8.-t*.1);
  vec3 N=normalize(vN+vec3(nz-.5,nz2-.5,nz-nz2)*mix(.34,.1,lite)); vec3 V=vec3(0.,0.,1.);
  float fr=pow(1.-max(dot(N,V),0.),2.2); vec3 L=normalize(vec3(-.4,.7,.6));
  float dif=max(dot(N,L),0.)*.62+.38;
  vec3 col=mix(vec3(.86,.2,.03),vec3(1.,.52,.08),nz)*dif;
  col+=vec3(1.,.55,.12)*smoothstep(.7,.95,nz2)*.1*(1.-lite);                       // granules
  vec2 q=p.xy-vec2(.14,-.04); float d=length(q)+(nz-.5)*.08;
  col=mix(col,vec3(1.,.66,.2),smoothstep(.7,.1,d)*mix(.4,.6,lite));                  // glow around the nucleus
  col=mix(col,vec3(1.,.9,.62),smoothstep(.3,.2,d)*.85*step(0.,p.z));      // the nucleus
  col=mix(col,vec3(.85,.2,.08),smoothstep(.09,.05,length(q-vec2(.03,.03)))*.8*step(0.,p.z));
  col+=vec3(1.,.45,.1)*fr*.75;
  col+=vec3(1.,.95,.85)*pow(max(dot(reflect(-L,N),V),0.),40.)*.85;        // wet
  col+=vec3(1.,.5,.1)*hot*.45;
  gl_FragColor=vec4(col,uA);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

type Arm = { up: THREE.Mesh; fo: THREE.Mesh; el: THREE.Mesh; hand: THREE.Group; wrist: THREE.Vector3 };
type Puppet = {
  g: THREE.Group; inner: THREE.Group; torso: THREE.Mesh; headG: THREE.Group; eyes: THREE.Group[]; iris: THREE.Mesh[]; legs: THREE.Mesh[];
  arms: Arm[]; strings: THREE.Mesh[]; stamp: THREE.Group; prop: THREE.Group;
  bar: Pt; join: Pt; side: number; amp: number; phase: number; branch: THREE.Mesh; budded: number; lab?: boolean; slide?: number; bornT?: number;
  blinkAt: number; blinkT: number; stampT: number; vis: boolean;
};

const tmp = { d: new THREE.Vector3(), dir: new THREE.Vector3(), perp: new THREE.Vector3(), el: new THREE.Vector3(), hint: new THREE.Vector3(), hand: new THREE.Vector3(), up: new THREE.Vector3(0, 1, 0), q: new THREE.Quaternion(), m: new THREE.Vector3() };

function seg(m: THREE.Mesh, p0: THREE.Vector3, p1: THREE.Vector3) {
  tmp.d.subVectors(p1, p0); const len = tmp.d.length() || 1e-4;
  m.position.addVectors(p0, p1).multiplyScalar(0.5); m.scale.y = len;
  m.quaternion.setFromUnitVectors(tmp.up, tmp.d.multiplyScalar(1 / len));
}

export class Scene {
  private r: THREE.WebGLRenderer;
  private sc = new THREE.Scene();
  private cam = new THREE.OrthographicCamera(-1, 1, 1, -1, -2000, 2000);
  private bump = feltBump();
  private mc = new Map<string, THREE.MeshStandardMaterial>();
  private paper = paperTex();
  private puppets: Puppet[] = [];
  private cellMesh!: THREE.Mesh; private cellMat!: THREE.ShaderMaterial;
  private thread!: THREE.Mesh; private threadMat: THREE.MeshStandardMaterial;
  private shoots?: THREE.Mesh; private shootN = 0;
  private tipMeshes: { m: THREE.Mesh; n: number }[] = []; private tipHot = -1;
  private tiltI = -1;
  private threadCount = 0; private threadRad = 6;
  private threadPts: THREE.Vector3[] = [];
  private tu = { value: 0 };
  private slip: THREE.Group;
  private noteT = -1; private noteDone?: () => void; private noteI = 0;
  private L!: Layout;
  private scrollY = 0; private focusIdx = -1;
  private fz = 0; private fzTarget = 0;
  private cx = 0; private cy = 0; private zoom = 1;
  private pulseT = 0; private hot = 0;
  private film = new URLSearchParams(location.search).has("film"); private filmT = 0;
  private raf = 0; private still: boolean; private phone: boolean;
  private last = 0; private lastDraw = 0; private t0 = performance.now();
  private grown = 0; private growTarget = 0;
  private low = false; private fpsN = 0; private fpsT = 0; private skip = 0;
  private q = 1;
  onFrame?: () => void;

  constructor(canvas: HTMLCanvasElement, still: boolean) {
    this.still = still; this.phone = window.innerWidth < 900;
    this.r = new THREE.WebGLRenderer({ canvas, antialias: !this.phone, alpha: true, powerPreference: "low-power" });
    this.r.setPixelRatio(this.film ? window.devicePixelRatio || 1 : Math.min(window.devicePixelRatio || 1, this.phone ? 1.5 : 2));
    this.r.setClearColor(0x000000, 0);
    this.r.toneMapping = THREE.NeutralToneMapping; this.r.toneMappingExposure = 1;
    this.r.outputColorSpace = THREE.SRGBColorSpace;
    this.sc.add(new THREE.HemisphereLight(0xfff2e6, 0x9a4a28, 1.0));
    const key = new THREE.DirectionalLight(0xfff8ee, 2.3); key.position.set(-300, 500, 700); this.sc.add(key);
    const rim = new THREE.DirectionalLight(0xff6a24, 1.7); rim.position.set(500, 200, -400); this.sc.add(rim);
    this.threadMat = new THREE.MeshStandardMaterial({ color: 0xb4120a, roughness: 0.28, metalness: 0, emissive: 0x3a0602, transparent: true });
    this.threadMat.onBeforeCompile = (s) => {
      s.uniforms.uTime = this.tu;
      s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying float vU;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvU = uv.x;");
      s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float vU; uniform float uTime;")
        .replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\ntotalEmissiveRadiance += vec3(1.,.2,.05) * (.1 + .4*pow(max(0.,sin(vU*46.-uTime*2.2)),8.));");
    };
    this.slip = new THREE.Group();
    const sl = new THREE.Mesh(geo(1).plane, new THREE.MeshBasicMaterial({ map: this.paper, side: THREE.DoubleSide, toneMapped: false }));
    sl.scale.set(1.35, 1, 1); this.slip.add(sl);
    this.slip.visible = false; this.sc.add(this.slip);
  }

  // ---------- materials (one per type / colour, shared by every puppet)
  private mat(key: string, color: number | string, rough = 0.95, felt = true, extra: Partial<THREE.MeshStandardMaterialParameters> = {}) {
    let m = this.mc.get(key);
    if (!m) { m = new THREE.MeshStandardMaterial({ color, roughness: rough, bumpMap: felt ? this.bump : null, bumpScale: 2.0, ...extra }); this.mc.set(key, m); }
    return m;
  }
  private M(c: string) { return this.mat("f" + c, c); }
  private get skin() { return this.mat("skin", "#E8A987", 0.8, true, { emissive: 0x3a1006 }); }
  private get ink() { return this.mat("ink", 0x2a0a1f, 0.5, false); }
  private get white() { return this.mat("white", 0xfff8e3, 0.6, false); }
  private get cream() { return this.mat("cream", 0xfff1d0, 0.9); }
  private get brass() { return this.mat("brass", 0xe8a62c, 0.35, false, { metalness: 0.6 }); }
  private get wood() { return this.mat("wood", 0x6a2036, 0.7, false); }
  private get pink() { return this.mat("pink", 0xe0775a, 0.9, false); }
  private get stringM() { return this.mat("string", 0xffd9a0, 0.6, false, { emissive: 0x5a4020 }); }

  private mesh(g: THREE.BufferGeometry, m: THREE.Material, parent: THREE.Object3D, x = 0, y = 0, z = 0, s: number | [number, number, number] = 1) {
    const me = new THREE.Mesh(g, m); me.position.set(x, y, z);
    if (Array.isArray(s)) me.scale.set(...s); else me.scale.setScalar(s); parent.add(me); return me;
  }

  private buildProp(id: string, G: Geo): THREE.Group {
    const g = new THREE.Group();
    const bx = (w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0) => this.mesh(G.box, m, g, x, y, z, [w, h, d]);
    if (id === "ratings_sleuth") { bx(0.15, 0.26, 0.022, this.ink); bx(0.125, 0.22, 0.004, this.mat("scr", 0xffd9a0, 0.4, false, { emissive: 0xffb060 }), 0, 0, 0.013); bx(0.09, 0.012, 0.004, this.M("#E8701A"), 0, 0.04, 0.017); }
    else if (id === "prep_forecaster") { this.mesh(G.ball, this.mat("sack", 0xc9a064, 1), g, 0, -0.02, 0, [0.15, 0.13, 0.1]); this.mesh(G.ball, this.mat("sack", 0xc9a064, 1), g, 0, 0.1, 0, [0.05, 0.04, 0.04]); }
    else if (id === "procurement_haggler") { for (let i = 0; i < 4; i++) this.mesh(G.post, this.brass, g, 0, -0.07 + i * 0.045, 0, [0.085, 0.036, 0.085]); }
    else if (id === "visa_desk") { bx(0.19, 0.26, 0.026, this.M("#1F3F6B")); this.mesh(G.ball, this.brass, g, 0, 0.03, 0.02, [0.045, 0.045, 0.008]); bx(0.1, 0.014, 0.006, this.brass, 0, -0.06, 0.016); bx(0.07, 0.01, 0.006, this.brass, 0, -0.085, 0.016); }
    else if (id.startsWith("hotels")) { bx(0.22, 0.17, 0.05, this.cream, 0, -0.03, 0); const roof = bx(0.27, 0.07, 0.056, this.M("#A8642B"), 0, 0.08, 0); roof.rotation.z = 0; for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) bx(0.03, 0.036, 0.006, this.ink, -0.06 + i * 0.06, -0.01 - j * 0.07, 0.028); bx(0.034, 0.05, 0.006, this.brass, 0, -0.095, 0.03); }
    else if (id === "seasonal_sales") { bx(0.15, 0.27, 0.022, this.ink); bx(0.125, 0.23, 0.004, this.mat("scr2", 0xe4f1dc, 0.4, false, { emissive: 0x9ac08a }), 0, 0, 0.013); bx(0.07, 0.03, 0.004, this.M("#4F8A5B"), -0.018, 0.06, 0.017); bx(0.07, 0.03, 0.004, this.white, 0.018, 0.0, 0.017); bx(0.06, 0.03, 0.004, this.M("#4F8A5B"), -0.025, -0.06, 0.017); }
    else if (id === "udhaar") { bx(0.3, 0.22, 0.04, this.M("#2E6B6B")); bx(0.27, 0.2, 0.012, this.cream, 0.01, 0, 0.024); }
    else if (id === "council") { bx(0.22, 0.14, 0.02, this.cream); this.mesh(G.ball, this.ink, g, -0.075, 0, 0.012, 0.018); }
    else { const p = bx(0.34, 0.26, 0.012, this.white); (p.material as THREE.Material) && (p.material = new THREE.MeshStandardMaterial({ map: this.paper, roughness: 0.9 })); if (id === "dubai_compliance") this.mesh(G.post, this.mat("pencil", 0xf2b01e, 0.6, false), g, 0.12, 0.02, 0.02, [0.012, 0.22, 0.012]).rotation.z = 0.5; }
    return g;
  }

  private buildPuppet(id: string, color: string, q: number): Puppet {
    const G = geo(q); const g = new THREE.Group(); const inner = new THREE.Group(); inner.position.y = -BAR_Y; g.add(inner);
    const body = this.M(color); const col = new THREE.Color(color); const hatCol = "#" + col.clone().offsetHSL(0, 0, -0.07).getHexString();
    const torso = this.mesh(G.torso, body, inner);
    for (let i = 0; i < 3; i++) this.mesh(G.ball, this.brass, inner, 0, 0.2 + i * 0.12, 0.3 - i * 0.045 - (i > 1 ? 0.03 : 0), 0.016);
    const legs = [-1, 1].map((s) => { const l = this.mesh(G.post, this.ink, inner, s * 0.085, 0.07, 0, [0.04, 0.1, 0.04]); this.mesh(G.ball, this.ink, inner, s * 0.085, 0.02, 0.035, [0.062, 0.035, 0.085]); return l; });
    const headG = new THREE.Group(); headG.position.set(0, 0.93, 0.01); inner.add(headG);
    this.mesh(G.head, this.skin, headG);
    const capG = new THREE.Group(); capG.rotation.x = -0.16; headG.add(capG);
    this.mesh(G.cap, this.M(hatCol), capG); this.mesh(G.brim, this.cream, capG, 0, 0.0895, 0).rotation.x = Math.PI / 2;
    this.mesh(G.ball, this.cream, capG, 0, 0.27, 0, 0.05);
    const eyes: THREE.Group[] = [], iris: THREE.Mesh[] = [];
    for (const s of [-1, 1]) {
      const eg = new THREE.Group(); eg.position.set(s * 0.088, -0.005, 0.212); headG.add(eg); eyes.push(eg);
      this.mesh(G.ball, this.white, eg, 0, 0, 0, [0.064, 0.07, 0.034]);
      iris.push(this.mesh(G.ball, this.ink, eg, 0, -0.008, 0.02, [0.04, 0.046, 0.018]));
      this.mesh(G.ball, this.white, eg, 0.014, 0.016, 0.04, 0.011);
      this.mesh(G.box, this.ink, headG, s * 0.088, 0.078, 0.222, [0.08, 0.013, 0.012]).rotation.z = -s * 0.12;
      this.mesh(G.ball, this.pink, headG, s * 0.14, -0.06, 0.19, [0.04, 0.026, 0.01]);
    }
    this.mesh(G.ball, this.skin, headG, 0, -0.035, 0.245, 0.03);
    const sm = this.mesh(G.smile, this.ink, headG, 0, -0.058, 0.228); sm.rotation.z = Math.PI;
    // arms
    const arms: Arm[] = [-1, 1].map(() => {
      const up = this.mesh(G.sleeve, body, inner), fo = this.mesh(G.sleeve, body, inner), el = this.mesh(G.ball, body, inner, 0, 0, 0, 0.066);
      const hand = new THREE.Group(); inner.add(hand);
      this.mesh(G.ball, this.pink, hand, 0, 0, 0, 0.074); this.mesh(G.ball, this.pink, hand, 0.05, 0.03, 0.02, 0.036);
      this.mesh(G.cuff, this.brass, hand, 0, 0.03, -0.02).rotation.x = Math.PI / 2;
      return { up, fo, el, hand, wrist: new THREE.Vector3() };
    });
    // control bar + three strings (centre to the head, outer two to the wrists)
    const bar = new THREE.Group(); inner.add(bar); bar.position.y = BAR_Y;
    this.mesh(G.post, this.wood, bar, 0, 0, 0, [0.02, 1.1, 0.02]).rotation.z = Math.PI / 2;
    for (const s of [-1, 1]) this.mesh(G.ball, this.brass, bar, s * 0.55, 0, 0, 0.03);
    const strings = [0, 1, 2].map(() => this.mesh(G.string, this.stringM, inner));
    const stamp = new THREE.Group(); stamp.visible = false; inner.add(stamp);
    this.mesh(G.post, this.brass, stamp, 0, 0.07, 0, [0.022, 0.1, 0.022]); this.mesh(G.post, this.M("#D9290F"), stamp, 0, 0, 0, [0.07, 0.03, 0.07]);
    const prop = this.buildProp(id, G); prop.position.set(0, 0.5, 0.275); inner.add(prop);
    const branch = new THREE.Mesh(new THREE.BufferGeometry(), this.threadMat); branch.frustumCulled = false;
    const P: Puppet = { g, inner, torso, headG, eyes, iris, legs, arms, strings, stamp, prop, bar: { x: 0, y: 0 }, join: { x: 0, y: 0 }, side: 1, amp: 0, phase: 0, branch, budded: 0, blinkAt: 1 + Math.random() * 3, blinkT: -1, stampT: -1, vis: true };
    return P;
  }

  private tube(pts: THREE.Vector3[], radius: number, seg: number, rad: number) {
    const curve = new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.5);
    const g = new THREE.TubeGeometry(curve, seg, radius, rad, false);
    return { geo: g, curve, total: g.index!.count };
  }

  build(L: Layout, colors: string[], ids: string[] = []) {
    this.L = L; this.q = L.mode === "phone" ? 0 : 1; const q = this.q;
    for (const p of this.puppets) { this.sc.remove(p.g, p.branch); p.branch.geometry.dispose(); }
    for (const o of [this.thread, this.cellMesh, this.shoots, (this as any).hookM as THREE.Mesh | undefined, ...this.tipMeshes.map((t) => t.m)]) if (o) { this.sc.remove(o); o.geometry.dispose(); }
    this.tipMeshes = [];
    this.puppets = []; this.labels().forEach((e) => e.classList.add("tm-wait"));
    // main thread: a gentle live wobble around the layout path, thick and red
    const base = new THREE.CatmullRomCurve3(L.thread.map((p) => V(p)), false, "catmullrom", 0.5);
    const N = L.mode === "phone" ? 150 : 130; const sp = base.getSpacedPoints(N);
    const pts = sp.map((p, i) => {
      const a = sp[Math.max(0, i - 1)], b = sp[Math.min(N, i + 1)]; const tx = b.x - a.x, ty = b.y - a.y, l = Math.hypot(tx, ty) || 1;
      const off = (Math.sin(i * 0.33 + 0.7) * 2.4 + Math.sin(i * 0.085) * 3.6) * Math.min(1, i / 8);
      return new THREE.Vector3(p.x - (ty / l) * off, p.y + (tx / l) * off, 0);
    });
    this.threadRad = q ? 8 : 6;
    const tp = this.tube(pts, L.mode === "phone" ? 4.6 : 6.4, L.mode === "phone" ? 190 : 170, this.threadRad);
    this.thread = new THREE.Mesh(tp.geo, this.threadMat); this.thread.frustumCulled = false;
    this.threadCount = tp.total; this.threadPts = tp.curve.getPoints(260); this.sc.add(this.thread);
    // small side shoots along the thread (static, drawn in the same order the thread grows)
    const shootGeos: THREE.BufferGeometry[] = []; const M = L.mode === "phone" ? 18 : 24;
    for (let k = 0; k < M; k++) {
      const u = (k + 0.6) / (M + 0.4), p = tp.curve.getPointAt(u), t = tp.curve.getTangentAt(u), s = k % 2 ? 1 : -1, len = 13 + (k * 7 % 9);
      const n = new THREE.Vector3(-t.y, t.x, 0).multiplyScalar(s);
      const c = [p.clone(), p.clone().addScaledVector(n, len * 0.45).addScaledVector(t, 3), p.clone().addScaledVector(n, len).addScaledVector(t, len * 0.5).add(new THREE.Vector3(0, -len * 0.18, 0))];
      shootGeos.push(this.tube(c, 1.7, 5, 5).geo);
    }
    { const e = pts[pts.length - 1]; const h = new THREE.CatmullRomCurve3([e.clone(), e.clone().add(new THREE.Vector3(2, 10, 0)), e.clone().add(new THREE.Vector3(10, 18, 0)), e.clone().add(new THREE.Vector3(16, 11, 0))]); const hk = new THREE.Mesh(new THREE.TubeGeometry(h, 12, 3, 6, false), this.threadMat); hk.frustumCulled = false; (this.sc.add(hk)); (this as any).hookM = hk; }
    this.shootN = M; this.shoots = new THREE.Mesh(mergeGeometries(shootGeos)!, this.threadMat); this.shoots.frustumCulled = false; this.sc.add(this.shoots);
    shootGeos.forEach((g) => g.dispose());
    // the cell: wet orange, with a nucleus
    this.cellMat = new THREE.ShaderMaterial({ vertexShader: CELL_VS, fragmentShader: CELL_FS, transparent: true, uniforms: { t: { value: 0 }, hot: { value: 0 }, uA: { value: 1 }, lite: { value: L.mode === "phone" ? 1 : 0 } } });
    this.cellMesh = new THREE.Mesh(geo(q).cellSphere, this.cellMat); this.cellMesh.scale.setScalar(L.cell.r * 1.18); this.cellMesh.position.copy(V(L.cell)); this.cellMesh.position.z = 20; this.sc.add(this.cellMesh);
    L.slots.forEach((s, i) => {
      const p = this.buildPuppet(ids[i] ?? "", colors[i], q);
      p.g.scale.setScalar(1); p.inner.scale.setScalar(L.S); p.inner.position.y = -BAR_Y * L.S;
      p.g.position.copy(V(s.bar)); this.sc.add(p.g);
      const mid = new THREE.Vector3((s.join.x + s.bar.x) / 2, -((s.join.y + s.bar.y) / 2), 0);
      const bend = L.mode === "phone" ? new THREE.Vector3(s.side * -5, 0, 0) : new THREE.Vector3(0, 0, 0);
      const bp = this.tube([V(s.join), mid.add(bend), V({ x: s.bar.x, y: s.bar.y - 2 })], 2.7, 32, 6);
      p.branch.geometry = bp.geo; p.branch.geometry.setDrawRange(0, 0); this.sc.add(p.branch);
      Object.assign(p, { bar: s.bar, join: s.join, side: s.side, amp: 0.035 + (i % 3) * 0.009, phase: i * 1.7 });
      this.puppets.push(p);
    });
    if (this.born) {
      const { i, x } = this.born; this.born = undefined;
      this.puppets.forEach((p) => { p.budded = 1; });
      for (const k of [i, i + 1]) { const p = this.puppets[k]; if (p) { p.slide = x - p.bar.x; p.bornT = this.still ? 1 : 0; } }
    }
    this.resize(L);
  }

  /** the choosing screen: two thread tips grow from the cell towards the business names */
  addTips(paths: Pt[][]) {
    const row = this.threadRad * 6;
    for (const path of paths) {
      const t = this.tube(path.map((p) => V(p)), this.L.mode === "phone" ? 4.6 : 6.4, 60, this.threadRad);
      const m = new THREE.Mesh(t.geo, this.threadMat); m.frustumCulled = false; this.sc.add(m);
      this.tipMeshes.push({ m, n: Math.floor(t.total / row) * row });
    }
    if (this.still) this.frame(0);
  }
  /** each name and line arrives with its helper: hidden until the branch has reached it */
  private labels() { return Array.from(document.querySelectorAll<HTMLElement>(".tm-lab[data-label]:not(.tm-pick)")); }
  /** the helper stretches, then divides in two: swap() puts the two new helpers in the team, they slide apart from where it stood */
  divide(i: number, swap: () => void) {
    const p = this.puppets[i]; if (!p) { swap(); return; }
    this.born = { i, x: p.bar.x };
    if (this.still) { swap(); return; }
    this.divT = { i, t: 0, swap };
  }
  private divT?: { i: number; t: number; swap: () => void }; private born?: { i: number; x: number };
  resetGrow() { this.grown = 0; this.growTarget = 0; this.tipHot = -1; }
  hotTip(i: number) { this.tipHot = i; this.tipMeshes.forEach((t, k) => (t.m.scale.setScalar(k === this.tipHot ? 1 : 1))); }
  /** the helper tilts its head and listens (the No question) */
  listen(i: number) { this.tiltI = i; }

  resize(L: Layout) {
    this.L = L; this.r.setSize(L.vw, L.vh, false);
    this.r.domElement.style.width = L.vw + "px"; this.r.domElement.style.height = L.vh + "px";
    this.snap();
  }

  // ---------- state
  setScroll(y: number) { this.scrollY = y; if (this.still) this.frame(0); }
  focus(i: number) { if (i < 0) this.tiltI = -1; this.focusIdx = i; this.fzTarget = i >= 0 ? 1 : 0; if (this.still) { this.fz = this.fzTarget; this.frame(0); } }
  grow(to = 1) { this.growTarget = to; if (this.still) { this.grown = to; this.frame(0); } }
  pulse() { this.pulseT = 1; }
  /** the helper stamps the paper (called the moment you say yes) */
  stamp(i: number) { const p = this.puppets[i]; if (p) { p.stampT = 0; if (this.still) this.frame(0); } }
  /** the helper folds the paper, hooks it on the thread; it rides up and the cell swallows it */
  sendNote(i: number, done: () => void) {
    this.noteI = i; this.noteT = 0; this.noteDone = done; this.slip.visible = true;
    if (this.still) { this.noteT = 1; this.finishNote(); }
  }
  private finishNote() { this.slip.visible = false; this.noteT = -1; this.pulseT = 1; const d = this.noteDone; this.noteDone = undefined; d?.(); if (this.still) this.frame(0); }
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
    const a = instant ? 1 : 1 - Math.exp(-dt * 7);
    const want = { x: ov.x + (tg.x - ov.x) * f, y: ov.y + (tg.y - ov.y) * f, z: 1 + (tg.z - 1) * f };
    const live = this.focusIdx >= 0 || this.fz > 0.01;
    this.cx += (want.x - this.cx) * (live ? a : 1); this.cy += (want.y - this.cy) * (live ? a : 1); this.zoom += (want.z - this.zoom) * a;
    if (this.fz <= 0.001 && this.focusIdx < 0) { this.cx = want.x; this.cy = want.y; this.zoom = 1; }
    const hw = L.vw / 2 / this.zoom, hh = L.vh / 2 / this.zoom;
    this.cam.left = this.cx - hw; this.cam.right = this.cx + hw; this.cam.top = -(this.cy - hh); this.cam.bottom = -(this.cy + hh);
    this.cam.updateProjectionMatrix();
  }

  screenRect(i: number) {
    const L = this.L, s = L.slots[i].bar, z = this.zoom;
    const x = (s.x - this.cx) * z + L.vw / 2, y = (s.y - this.cy) * z + L.vh / 2;
    return { x: x - 0.55 * L.S * z, y: y - 0.1 * L.S * z, w: 1.1 * L.S * z, h: (PUPPET_DOWN + 0.1) * L.S * z };
  }

  // ---------- one puppet's pose
  private pose(p: Puppet, now: number, dt: number, focused: boolean) {
    const idle = !this.still && !this.low;
    const w = idle ? now : 0;
    const br = idle ? Math.sin(now * 1.9 + p.phase) : 0;                    // breathing
    p.torso.scale.set(1 + br * 0.012, 1 + br * 0.018, 1 + br * 0.012);
    p.headG.position.y = 0.93 + br * 0.006; p.headG.rotation.x = 0.2; p.headG.rotation.y = idle ? Math.sin(now * 0.6 + p.phase) * 0.12 : 0;
    const tl = focused && this.tiltI >= 0 ? 1 : 0; p.headG.rotation.z = (p.headG.rotation.z) + (tl * -0.3 - p.headG.rotation.z) * (dt === 0 ? 1 : 1 - Math.exp(-dt * 6));
    if (tl) p.headG.rotation.x = 0.1;
    // blinking at different times per helper
    if (idle) { if (now > p.blinkAt) { p.blinkT = now; p.blinkAt = now + 2.2 + Math.random() * 3.8; } }
    const bl = p.blinkT >= 0 ? clamp01(1 - Math.abs((now - p.blinkT) / 0.08 - 1)) : 0; if (now - p.blinkT > 0.2) p.blinkT = -1;
    p.eyes.forEach((e) => (e.scale.y = 1 - 0.93 * bl));
    p.iris.forEach((ir) => { ir.position.x = Math.sin(w * 0.5 + p.phase) * 0.006; ir.position.y = -0.016; });   // eyes rest on the work in their hands
    p.legs.forEach((l, k) => (l.rotation.z = idle ? Math.sin(now * 1.15 + p.phase + k * 0.9) * 0.05 : 0));
    // hands
    const sh = [SHOULDER(-1), SHOULDER(1)];
    const tg = [new THREE.Vector3(-0.2, 0.5 + br * 0.006, 0.29), new THREE.Vector3(0.2, 0.5 + br * 0.006, 0.29)];
    if (focused && this.L.mode === "wide" && this.fz > 0.3) {          // the right hand holds the paper's edge
      const f = this.L.focus, h = f.hands, S = this.L.S, Z = f.zoom;
      tg[1].set((h.x - f.bar.x) / Z / S, PUPPET_DOWN - (h.y - f.bar.y) / Z / S, 0.3);
    }
    let stamping = false;
    if (p.stampT >= 0) {
      p.stampT += dt / 0.8; const t = p.stampT; stamping = t < 1;
      const y = t < 0.4 ? lerp(0.5, 0.8, ease(t / 0.4)) : t < 0.55 ? lerp(0.8, 0.52, ease((t - 0.4) / 0.15)) : t < 0.8 ? 0.52 + 0.1 * Math.sin(((t - 0.55) / 0.25) * Math.PI) : 0.52;
      tg[1].set(0.2, y, 0.3); if (t >= 1) p.stampT = -1;
    }
    p.stamp.visible = stamping;
    for (let k = 0; k < 2; k++) {
      const a = p.arms[k], s = k ? 1 : -1; tmp.hint.set(s * 0.7, -0.8, -0.35);
      tmp.d.subVectors(tg[k], sh[k]); let len = tmp.d.length(); const mx = A + B - 0.01;
      if (len > mx) { tmp.d.multiplyScalar(mx / len); len = mx; }
      tmp.dir.copy(tmp.d).multiplyScalar(1 / (len || 1));
      const x = (len * len + A * A - B * B) / (2 * (len || 1)), h = Math.sqrt(Math.max(0, A * A - x * x));
      tmp.perp.copy(tmp.hint).addScaledVector(tmp.dir, -tmp.hint.dot(tmp.dir)).normalize();
      tmp.el.copy(sh[k]).addScaledVector(tmp.dir, x).addScaledVector(tmp.perp, h);
      tmp.hand.copy(sh[k]).add(tmp.d);
      seg(a.up, sh[k], tmp.el); seg(a.fo, tmp.el, tmp.hand); a.el.position.copy(tmp.el);
      a.hand.position.copy(tmp.hand); a.wrist.copy(tmp.hand);
      a.hand.rotation.set(0, 0, 0); a.hand.scale.x = s;
      if (k === 1 && stamping) p.stamp.position.set(tmp.hand.x, tmp.hand.y - 0.06, tmp.hand.z);
      const pe = p.prop; if (k === 1 && !stamping && focused && this.L.mode === "wide") { /* prop stays in the left hand */ }
      void pe;
    }
    // strings: bar ends to the wrists, centre to the top of the head
    const bar = new THREE.Vector3(-0.55, BAR_Y, 0), bar2 = new THREE.Vector3(0.55, BAR_Y, 0);
    seg(p.strings[0], bar, p.arms[0].wrist); seg(p.strings[1], bar2, p.arms[1].wrist);
    seg(p.strings[2], tmp.m.set(0, BAR_Y, 0), new THREE.Vector3(0, 1.26 + br * 0.006, 0.01));
    // prop follows the left hand a little so it feels held
    p.prop.position.set(0, 0.5 + br * 0.006, 0.275); p.prop.rotation.set(0, 0, 0);
  }

  private frame(dt: number) {
    if (!this.cellMat || !this.L) return;
    const now = this.film ? this.filmT : (performance.now() - this.t0) / 1000;
    this.tu.value = now; this.cellMat.uniforms.t.value = now;
    const k = 1 - Math.exp(-dt * 6);
    this.fz += (this.fzTarget - this.fz) * (dt === 0 ? 1 : k);
    if (Math.abs(this.fzTarget - this.fz) < 0.002) this.fz = this.fzTarget;
    this.grown += (this.growTarget - this.grown) * (dt === 0 ? 1 : 1 - Math.exp(-dt * 1.6));
    if (Math.abs(this.growTarget - this.grown) < 0.001) this.grown = this.growTarget;
    this.cam_update(dt, dt === 0);
    const L = this.L, phone = L.mode === "phone";
    const reach = phone ? this.scrollY + L.vh * 1.15 : 1e9;
    const lastY = L.thread[L.thread.length - 1].y, firstY = L.thread[0].y;
    const visFrac = !phone ? 1 : Math.min(1, Math.max(0, (reach - firstY) / (lastY - firstY)));
    const frac = Math.min(this.grown, Math.max(visFrac, 0.02 * this.grown));
    const row = this.threadRad * 6;
    this.thread.geometry.setDrawRange(0, Math.floor((this.threadCount * frac) / row) * row);
    this.shoots!.geometry.setDrawRange(0, Math.floor(this.shootN * frac) * 150);
    this.tipMeshes.forEach((t) => { const g = ease(Math.min(1, this.grown)); t.m.geometry.setDrawRange(0, Math.floor(t.n * g / this.threadRad / 6) * this.threadRad * 6); });
    const f = ease(this.fz);
    const top = this.scrollY - 60, bot = this.scrollY + L.vh + 60;
    this.puppets.forEach((p, i) => {
      const reached = this.grown > 0.55 && (!phone || p.join.y < reach - 40 || i === this.focusIdx);
      p.budded += ((reached ? 1 : 0) - p.budded) * (dt === 0 ? 1 : 1 - Math.exp(-dt * 3));
      if (dt === 0 && reached) p.budded = 1;
      const b = ease(Math.min(1, p.budded));
      const labOn = (p.budded > 0.55 && (p.bornT === undefined || p.bornT > 0.75)) || this.focusIdx >= 0; if (labOn !== p.lab) { p.lab = labOn; this.labels()[i]?.classList.toggle("tm-wait", !labOn); }
      p.branch.geometry.setDrawRange(0, Math.floor((p.branch.geometry.index!.count * b) / 36) * 36);
      const focused = i === this.focusIdx;
      const onScreen = this.focusIdx >= 0 ? focused : !phone || (p.bar.y + PUPPET_DOWN * L.S > top && p.bar.y < bot);
      const shrink = focused ? 1 : 1 - clamp01(f * 3);
      p.vis = onScreen && b > 0.01 && shrink > 0.01; p.g.visible = p.vis; p.branch.visible = onScreen || this.focusIdx < 0;
      if (!p.vis) return;
      const base = Math.max(0.001, (0.001 + 0.999 * b) * shrink);
      let sx = 1, sy = 1, dx = 0;
      if (this.divT && this.divT.i === i) { const e = ease(Math.min(1, this.divT.t)); sx = 1 + 0.5 * e; sy = 1 - 0.06 * e; }   // the helper widens like dough before it divides
      if (p.bornT !== undefined && p.bornT < 1) { p.bornT = Math.min(1, p.bornT + dt / 1.5); const e = ease(p.bornT); sx = 1 + 0.5 * (1 - e); sy = 1 - 0.06 * (1 - e); dx = (p.slide ?? 0) * (1 - e); p.branch.position.x = dx; }   // both start where the one stood, still wide, and pull apart; each branch slides out of the old one
      p.g.scale.set(base * sx, base * sy, base * sx); p.g.position.x = p.bar.x + dx;
      const sway = this.still || this.low ? 0 : Math.sin(now * 1.15 + p.phase) * p.amp * (focused ? 0.5 : 1);
      p.g.rotation.z = sway; p.g.rotation.y = this.still || this.low ? 0 : Math.sin(now * 0.7 + p.phase) * 0.1;
      p.g.position.y = -p.bar.y + (this.still || this.low ? 0 : Math.sin(now * 1.6 + p.phase) * 1.6);
      this.pose(p, now, dt, focused);
    });
    if (this.divT) { this.divT.t += dt / 1.3; if (this.divT.t >= 1) { const d = this.divT; this.divT = undefined; d.swap(); } }
    this.threadMat.opacity = 1 - 0.65 * f;
    this.cellMat.uniforms.uA.value = 1 - 0.7 * f;
    // when a paper is open the cell and the thread are only a dim backdrop: do not pay for them
    const gone = this.focusIdx >= 0 && f > 0.97 && this.noteT < 0; this.cellMesh.visible = !gone; this.thread.visible = !gone; this.shoots!.visible = !gone;
    // the cell breathes and swells when it swallows a paper
    this.pulseT = Math.max(0, this.pulseT - dt * 0.9);
    this.hot = this.pulseT > 0 ? Math.sin(this.pulseT * Math.PI) : 0; this.cellMat.uniforms.hot.value = this.hot;
    const br = this.still ? 1 : 1 + Math.sin(now * 1.3) * 0.03;
    const sw = 1 + Math.sin(this.pulseT * Math.PI) * 0.3;
    this.cellMesh.scale.set(L.cell.r * 1.18 * br * sw, L.cell.r * 1.18 * (br + (sw - 1) * 0.8 + Math.sin(now * 1.3 + 1) * (this.still ? 0 : 0.02)), L.cell.r * 1.18 * br * sw);
    // the paper: folded by the helper, hooked on the thread, rides up to the cell
    if (this.noteT >= 0) {
      const pu = this.puppets[this.noteI], S = L.S;
      this.noteT = Math.min(1, this.noteT + dt / 3.8); const t = this.noteT;
      const hand = new THREE.Vector3(pu.bar.x, -pu.bar.y - (PUPPET_DOWN - 0.5) * S, 30);
      const join = V(pu.join, 30), pts = this.threadPts;
      let near = 0, bd = 1e9; pts.forEach((q, j) => { const d = Math.hypot(q.x - pu.join.x, -q.y - pu.join.y); if (d < bd) { bd = d; near = j; } });
      const sc = S / 168; let x = hand.x, y = hand.y, rz = 0, sx = 1, sy = 1;
      if (t < 0.18) { const u = t / 0.18; sy = 1 - 0.55 * ease(u); sx = 1 - 0.1 * u; }                                  // fold
      else if (t < 0.38) { const u = ease((t - 0.18) / 0.2); sy = 0.45; sx = 0.9 - 0.25 * u; x = lerp(hand.x, join.x, u); y = lerp(hand.y, join.y, u) + Math.sin(u * Math.PI) * 12 * sc; rz = u * 0.5; }   // up the branch to the hook
      else if (t < 0.92) { const u = ease((t - 0.38) / 0.54); const idx = Math.max(0, Math.round(near * (1 - u))); const q = pts[idx]; x = q.x; y = q.y + 5; sy = 0.45; sx = 0.65 - 0.3 * u; rz = Math.sin(u * 9) * 0.15; }
      else { const u = (t - 0.92) / 0.08; x = pts[0].x; y = pts[0].y; sx = (0.35) * (1 - u); sy = 0.45 * (1 - u); }       // swallowed
      this.slip.position.set(x, y, 30); this.slip.rotation.z = rz; this.slip.scale.set(sx * 46 * sc, sy * 34 * sc, 1);
      if (t > 0.9 && this.pulseT < 0.5) this.pulseT = 1;
      if (this.noteT >= 1) this.finishNote();
    }
    this.r.render(this.sc, this.cam);
    this.onFrame?.();
  }

  start() {
    // film mode: the capture script steps the scene itself, one exact frame at a time
    if (this.film) { (window as any).__filmStep = (dt: number) => { this.filmT += dt; this.frame(dt); }; this.frame(0); return; }
    if (this.still) { this.grown = this.growTarget; this.frame(0); return; }
    const cap = this.phone ? 33 : 0;
    const loop = (t: number) => {
      this.raf = requestAnimationFrame(loop);
      if (document.hidden) { this.last = t; return; }
      const dt = Math.min(0.12, (t - (this.last || t)) / 1000); this.last = t;
      // a phone that cannot hold ~24 fps keeps the thread alive and stops animating the puppets
      this.fpsN++; this.fpsT += dt;
      if (this.fpsT > 2.5) { if (this.phone && !this.low && this.fpsN / this.fpsT < 24) { this.low = true; this.r.setPixelRatio(1); this.resize(this.L); } this.fpsN = 0; this.fpsT = 0; }
      if (this.low) { this.skip = (this.skip + 1) % 4; if (this.skip && this.noteT < 0 && this.focusIdx < 0 && Math.abs(this.fzTarget - this.fz) < 0.01) return; }
      if (cap && t - this.lastDraw < 1000 / cap - 2) return;
      this.lastDraw = t; this.frame(dt);
    };
    this.raf = requestAnimationFrame(loop);
  }
  dispose() { cancelAnimationFrame(this.raf); this.r.dispose(); }
}
