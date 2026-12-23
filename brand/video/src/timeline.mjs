// Sting timeline in seconds. Shared by the scene (src/Sting.tsx) and the audio
// generator (scripts/music.mjs) so picture and sound stay locked.
export const FPS = 30;
export const DURATION = 27;

export const T = {
  // 1. black soil, one spore dot
  dotIn: [0.3, 2.3],
  // 2. the line types on beside the dot
  dotDock: [2.3, 3.2],
  typeStart: 3.25,
  typeCps: 28,
  scribble: 4.55,
  scribbleCps: 34,
  pulse: 5.5,
  textOut: [6.7, 7.1],
  // 3. hyphae grow, cells pop (edge: [draw start, draw end]; pop = end of leaf edge)
  edges: {
    trunk: [6.95, 7.6],
    P: [7.5, 8.15],
    J2: [7.05, 7.75],
    C: [7.7, 8.6],
    Pr: [8.15, 9.15],
    J3: [8.2, 8.95],
    Ra: [8.9, 9.9],
    S: [9.2, 10.5],
  },
  pops: { P: 8.15, C: 8.6, Pr: 9.15, Ra: 9.9, S: 10.5 },
  push: [6.0, 11.0], // camera 1.00 -> 1.04, then drifts to 1.055 by 19
  // 4. split, human gate, red line
  split: [11.0, 12.7],
  splitLabels: 12.45,
  ring: [12.9, 13.7],
  ringLabel: 13.1,
  ringLabelOut: [14.9, 15.25],
  procOut: [13.25, 13.6],
  chili: [13.95, 14.95],
  chiliLabel: 14.3,
  chiliLabelOut: [16.15, 16.5],
  // 5. shared memory
  mist: [15.2, 16.4],
  mistArrive: 16.4,
  captionIn: 15.45,
  captionOut: [18.6, 19.0],
  counterIn: [15.85, 16.35],
  counterTick: [16.65, 18.35],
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
