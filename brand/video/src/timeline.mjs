// Sting timeline in seconds. Shared by the scene (src/Sting.tsx) and the audio
// generator (scripts/music.mjs) so picture and sound stay locked.
export const FPS = 30;
export const DURATION = 27;

export const T = {
  // 1. black soil, one spore dot
  dotIn: [0.3, 2.3],
  // 2. the line types on beside the dot
  dotDock: [2.3, 3.3],
  typeStart: 3.45,
  typeCps: 26,
  scribble: 4.9,
  scribbleCps: 30,
  pulse: 5.85,
  textOut: [6.2, 6.7],
  // 3. hyphae grow, cells pop (edge: [draw start, draw end]; pop = end of leaf edge)
  edges: {
    trunk: [6.2, 7.0],
    P: [6.9, 7.65],
    J2: [6.4, 7.2],
    C: [7.2, 8.3],
    Pr: [7.75, 8.95],
    J3: [7.85, 8.7],
    Ra: [8.7, 9.85],
    S: [9.0, 10.5],
  },
  pops: { P: 7.65, C: 8.3, Pr: 8.95, Ra: 9.85, S: 10.5 },
  push: [6.0, 11.0], // camera 1.00 -> 1.04, then drifts to 1.055 by 19
  // 4. split, human gate, red line
  split: [11.0, 12.7],
  splitLabels: 12.45,
  ring: [12.9, 13.7],
  ringLabel: 13.2,
  ringLabelOut: [13.9, 14.2],
  procOut: [12.75, 13.05],
  chili: [13.95, 14.95],
  chiliLabel: 14.5,
  chiliLabelOut: [15.05, 15.35],
  // 5. shared memory
  mist: [15.2, 16.4],
  mistArrive: 16.4,
  captionIn: 15.5,
  captionOut: [16.35, 16.65],
  counterIn: [16.75, 17.25],
  counterTick: [17.3, 18.8],
  extrasOut: [19.0, 19.5],
  // 6. contract and redraw as the m
  retract: [19.3, 20.4],
  morph: [19.5, 21.55],
  hit: 21.55,
  wordIn: [21.8, 22.8],
  // 7. tagline and sign-off
  lift: [23.0, 24.0],
  tagline: 23.55,
  swipe: 24.35,
  signoff: 25.45,
};

// Sound events (seconds). Pops are the five cell pops.
export const SOUND = {
  pops: [T.pops.P, T.pops.C, T.pops.Pr, T.pops.Ra, T.pops.S],
  pulse: T.pulse,
  split: T.split[0] + 0.1,
  ring: T.ring[0] + 0.2,
  chili: T.chili[0] + 0.15,
  mist: T.mist[0],
  counterTicks: T.counterTick,
  retract: T.retract[0],
  hit: T.hit,
  word: T.wordIn[0],
};
