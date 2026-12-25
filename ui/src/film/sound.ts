// Optional sound, off by default. Only the hook is built: put short files in ./sounds named
// stamp, whoosh, coin, thread (mp3) and they are played; with none there, nothing happens.
const files = import.meta.glob("./sounds/*.mp3", { eager: true, query: "?url", import: "default" }) as Record<string, string>;
export const sound = {
  on: false,
  play(name: "stamp" | "whoosh" | "coin" | "thread") {
    const u = files[`./sounds/${name}.mp3`];
    if (!this.on || !u) return;
    const a = new Audio(u); a.volume = 0.6; void a.play().catch(() => {});
  },
};
