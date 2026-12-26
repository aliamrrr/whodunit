import { QUARTER_TURN } from './stage.js';

export const CHIP = { x: 0.5, z: -0.2 };
export const MEMORY = { x: -3.9, z: -0.75 };
export const FLASH = { x: -2, z: 2.35 };
export const HEADER = { x: 4.65, z: 0 };
export const PIN_PITCH = 0.15;
export const HEADER_PITCH = 0.254;
export const HOLES = [
  [-5.05, -3.05],
  [5.05, -3.05],
  [-5.05, 3.05],
  [5.05, 3.05],
];
export const CAPACITOR_CANS = [-4.02, -1.75];

export const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i);

const memoryBus = range(-5, 5).map((k) => {
  const from = MEMORY.z + k * PIN_PITCH;
  const to = CHIP.z + k * PIN_PITCH;
  const bend = -1.95 - k * 0.055;
  return [
    [MEMORY.x + 1.02, from],
    [bend, from],
    [bend + (to - from), to],
    [CHIP.x - 1.52, to],
  ];
});

const serialLines = range(-3, 3).map((k) => {
  const from = CHIP.z + k * PIN_PITCH;
  const to = k * HEADER_PITCH;
  const bend = 3 - Math.abs(k) * 0.1;
  return [
    [CHIP.x + 1.52, from],
    [bend, from],
    [bend + Math.abs(to - from), to],
    [HEADER.x - 0.127, to],
  ];
});

const flashLines = range(0, 3).map((k) => {
  const x = CHIP.x - (7 - k) * PIN_PITCH;
  const z = FLASH.z + (k - 1.5) * HEADER_PITCH;
  return [
    [x, CHIP.z + 1.52],
    [x, z - 0.35],
    [x - 0.35, z],
    [FLASH.x + 0.62, z],
  ];
});

const otherLines = [
  [
    [CHIP.x - 0.15, CHIP.z - 1.52],
    [CHIP.x - 0.15, -2.15],
    [CHIP.x - 0.3, -2.3],
    [CHIP.x - 0.3, -2.6],
  ],
  [
    [CHIP.x + 0.15, CHIP.z - 1.52],
    [CHIP.x + 0.15, -2.15],
    [CHIP.x + 0.3, -2.3],
    [CHIP.x + 0.3, -2.6],
  ],
  [
    [CHIP.x + 0.9, CHIP.z + 1.52],
    [CHIP.x + 0.9, 1.9],
    [1.75, 2.25],
    [1.75, 2.75],
  ],
  [
    [CHIP.x + 0.75, CHIP.z + 1.52],
    [CHIP.x + 0.75, 2.1],
    [2.05, 2.55],
    [2.2, 2.75],
  ],
  [
    [CHIP.x + 1.05, CHIP.z + 1.52],
    [CHIP.x + 1.05, 1.7],
    [2.4, 2.45],
    [3.2, 2.45],
  ],
  [
    [-4.9, 2.06],
    [-3.7, 2.06],
    [-3.3, 1.66],
    [-1.6, 1.66],
    [-1.25, 1.31],
    [CHIP.x - 1.52, 0.85],
  ],
  [
    [-4.9, 1.9],
    [-3.76, 1.9],
    [-3.36, 1.5],
    [-1.66, 1.5],
    [-1.0, 0.84],
    [CHIP.x - 1.52, 0.7],
  ],
];

export const POWER_LINES = [
  [
    [-4.9, 1.45],
    [-4.75, 0.95],
    [-4.95, 0.7],
    [-4.95, -2.4],
    [-4.5, -2.75],
  ],
  [
    [-3.55, -2.75],
    [-2.5, -2.75],
  ],
  [
    [-1.0, -2.75],
    [-0.4, -2.75],
  ],
  [
    [2.2, -2.5],
    [2.6, -2.1],
    [2.6, -1.5],
    [2.35, -1.25],
    [2.05, -1.25],
  ],
];

export const LINES = { memoryBus, serialLines, flashLines, otherLines };

const CAPACITORS = [
  { x: -0.75, z: -2.05, upright: true, name: 'C4' },
  { x: -0.35, z: -2.05, upright: true, name: 'C5' },
  { x: 1.35, z: -2.05, upright: true, name: 'C6' },
  { x: 1.75, z: -2.05, upright: true, name: 'C7' },
  { x: 2.45, z: 0.95, name: 'C9' },
  { x: 2.45, z: 1.25, name: 'C10' },
  { x: -1.35, z: 1.95, name: 'C11' },
  { x: -1.35, z: 2.95, name: 'C12' },
  { x: -2.95, z: 2.95, name: 'C13' },
  { x: -4.6, z: -2.05, upright: true },
  { x: -4.2, z: -2.05, upright: true },
  { x: -3.8, z: -2.05, upright: true },
  { x: -3.4, z: -2.05, upright: true },
  { x: -0.3, z: -2.72, upright: true },
  { x: 1.3, z: -2.72, upright: true },
];

const RESISTORS = [
  { x: 3.6, z: -1.35 },
  { x: 3.6, z: -1.62 },
  { x: 3.6, z: -1.89, name: 'R13' },
  { x: 3.6, z: 1.3 },
  { x: 3.6, z: 1.57, name: 'R15' },
  { x: 1.75, z: 2.35, upright: true },
  { x: 2.2, z: 2.35, upright: true },
  { x: 2.65, z: 2.35, upright: true },
  { x: 0, z: 1.95, upright: true },
  { x: 0.35, z: 1.95, upright: true },
];

const place = ({ x, z, upright }) => [x, 0, z, upright ? QUARTER_TURN : 0];

export const PASSIVES = { capacitors: CAPACITORS.map(place), resistors: RESISTORS.map(place) };

export const PASSIVE_PADS = [...CAPACITORS, ...RESISTORS].flatMap(({ x, z, upright }) => {
  const rotation = upright ? QUARTER_TURN : 0;
  const cosine = Math.cos(rotation);
  const sine = Math.sin(rotation);
  return [
    [x - 0.13 * cosine, z + 0.13 * sine, 0.13, 0.16, rotation],
    [x + 0.13 * cosine, z - 0.13 * sine, 0.13, 0.16, rotation],
  ];
});

export const PASSIVE_NAMES = [...CAPACITORS, ...RESISTORS]
  .filter(({ name }) => name)
  .map(({ x, z, upright, name }) => [x, z + (upright ? 0.3 : 0.2), name]);

export function scatterVias(random) {
  const candidates = Array.from({ length: 90 }, () => [(random() - 0.5) * 10.2, (random() - 0.5) * 6.2]);
  return candidates.filter(([x, z]) => Math.hypot(Math.abs(x) - 5.05, Math.abs(z) - 3.05) > 0.5);
}
