import { roundedRectangle } from './toolkit.js';
import { BOARD, QUARTER_TURN } from './stage.js';
import {
  CHIP,
  FLASH,
  HEADER,
  HEADER_PITCH,
  HOLES,
  LINES,
  MEMORY,
  PASSIVE_NAMES,
  PASSIVE_PADS,
  PIN_PITCH,
  POWER_LINES,
  range,
  scatterVias,
} from './layout.js';

const { THREE } = window;
const RESOLUTION = 230;
const TEST_POINTS = [
  { x: -1.6, z: -2.1 },
  { x: 3.05, z: -2.75, name: '3V3' },
  { x: 3.55, z: -2.75, name: 'GND' },
  { x: 4.05, z: -2.75, name: 'CLK' },
];
const LABELS = [
  ['U1', CHIP.x + 1.5, CHIP.z - 1.8, 0.17],
  ['U2', MEMORY.x - 1, MEMORY.z + 1.34, 0.17],
  ['U3', FLASH.x - 0.6, FLASH.z - 0.76, 0.17],
  ['J2  UART / TEST', HEADER.x, 1.63, 0.13],
  ['J1', -4.2, 1.35, 0.15],
  ['Y1', CHIP.x + 0.95, -2.95, 0.15],
  ['SW1', 3.35, 3.16, 0.14],
  ['ERR', 1.75, 3.14, 0.12],
  ['RUN', 2.2, 3.14, 0.12],
  ['PWR', 2.65, 3.14, 0.12],
];

const INKS = {
  color: (color) => color,
  finish: (_, [roughness, metalness]) => `rgb(0,${roughness},${metalness})`,
  height: (_color, _finish, height) => `rgb(${height},${height},${height})`,
};

function createPen(ink) {
  const canvas = document.createElement('canvas');
  canvas.width = BOARD.width * RESOLUTION;
  canvas.height = BOARD.depth * RESOLUTION;
  const context = canvas.getContext('2d');
  context.scale(RESOLUTION, RESOLUTION);
  context.translate(BOARD.width / 2, BOARD.depth / 2);
  context.lineCap = context.lineJoin = 'round';
  const inks = {
    pour: ink('#084a2f', [70, 0], 120),
    gap: ink('#03301d', [96, 0], 70),
    trace: ink('#0d653f', [62, 0], 160),
    gold: ink('#f0c977', [70, 255], 176),
    silk: ink('#eef3ee', [165, 0], 184),
    hole: ink('#0a0f0c', [230, 0], 0),
    mask: ink('#063f27', [92, 0], 96),
    viaHole: ink('#0a5030', [120, 0], 60),
  };
  return {
    canvas,
    inks,
    fill(margin, style) {
      context.fillStyle = style;
      context.fillRect(
        -BOARD.width / 2 + margin,
        -BOARD.depth / 2 + margin,
        BOARD.width - 2 * margin,
        BOARD.depth - 2 * margin,
      );
    },
    line(points, width, style) {
      context.strokeStyle = style;
      context.lineWidth = width;
      context.beginPath();
      points.forEach(([x, z], i) => (i ? context.lineTo(x, z) : context.moveTo(x, z)));
      context.stroke();
    },
    dot(x, z, radius, style) {
      context.fillStyle = style;
      context.beginPath();
      context.arc(x, z, radius, 0, 7);
      context.fill();
    },
    pad(x, z, width, depth, rotation = 0, style = inks.gold) {
      context.save();
      context.translate(x, z);
      context.rotate(-rotation);
      context.fillStyle = style;
      context.fillRect(-width / 2, -depth / 2, width, depth);
      context.restore();
    },
    frame(x, z, width, depth) {
      context.strokeStyle = inks.silk;
      context.lineWidth = 0.028;
      context.strokeRect(x - width / 2, z - depth / 2, width, depth);
    },
    write(text, x, z, size, weight = 500) {
      context.fillStyle = inks.silk;
      context.font = `${weight} ${size}px Arial, sans-serif`;
      context.textAlign = 'center';
      context.textBaseline = 'middle';
      context.fillText(text, x, z);
    },
  };
}

function drawCopper(pen, vias) {
  const { inks } = pen;
  const signals = Object.values(LINES).flat();
  pen.fill(0, inks.mask);
  pen.fill(0.16, inks.pour);
  POWER_LINES.forEach((line) => pen.line(line, 0.44, inks.gap));
  signals.forEach((line) => pen.line(line, 0.135, inks.gap));
  PASSIVE_PADS.forEach(([x, z, w, d, rotation]) => pen.pad(x, z, w + 0.09, d + 0.09, rotation, inks.gap));
  vias.forEach(([x, z]) => pen.dot(x, z, 0.085, inks.gap));
  POWER_LINES.forEach((line) => pen.line(line, 0.34, inks.trace));
  signals.forEach((line) => pen.line(line, 0.062, inks.trace));
  vias.forEach(([x, z]) => {
    pen.dot(x, z, 0.058, inks.trace);
    pen.dot(x, z, 0.03, inks.viaHole);
  });
}

function drawPads(pen) {
  const { inks } = pen;
  PASSIVE_PADS.forEach((pad) => pen.pad(...pad));
  range(-7, 7).forEach((k) => {
    pen.pad(CHIP.x + k * PIN_PITCH, CHIP.z - 1.42, 0.085, 0.3);
    pen.pad(CHIP.x + k * PIN_PITCH, CHIP.z + 1.42, 0.085, 0.3);
    pen.pad(CHIP.x - 1.42, CHIP.z + k * PIN_PITCH, 0.3, 0.085);
    pen.pad(CHIP.x + 1.42, CHIP.z + k * PIN_PITCH, 0.3, 0.085);
  });
  range(-6, 6).forEach((k) => {
    pen.pad(MEMORY.x - 0.95, MEMORY.z + k * PIN_PITCH, 0.3, 0.085);
    pen.pad(MEMORY.x + 0.95, MEMORY.z + k * PIN_PITCH, 0.3, 0.085);
  });
  range(0, 3).forEach((k) => {
    pen.pad(FLASH.x - 0.55, FLASH.z + (k - 1.5) * HEADER_PITCH, 0.26, 0.13);
    pen.pad(FLASH.x + 0.55, FLASH.z + (k - 1.5) * HEADER_PITCH, 0.26, 0.13);
  });
  range(-5, 5).forEach((k) => {
    pen.dot(HEADER.x - 0.127, k * HEADER_PITCH, 0.1, inks.gold);
    pen.dot(HEADER.x + 0.127, k * HEADER_PITCH, 0.1, inks.gold);
  });
  HOLES.forEach(([x, z]) => {
    pen.dot(x, z, 0.36, inks.gap);
    pen.dot(x, z, 0.32, inks.gold);
    pen.dot(x, z, 0.17, inks.hole);
  });
}

function drawSilkscreen(pen) {
  const { inks } = pen;
  TEST_POINTS.forEach(({ x, z, name }) => {
    pen.dot(x, z, 0.14, inks.gap);
    pen.dot(x, z, 0.1, inks.gold);
    if (name) pen.write(name, x, z + 0.22, 0.14);
  });
  pen.frame(CHIP.x, CHIP.z, 3.3, 3.3);
  pen.frame(MEMORY.x, MEMORY.z, 2.4, 2.4);
  pen.frame(FLASH.x, FLASH.z, 1.5, 1.24);
  pen.frame(HEADER.x, 0, 0.62, 2.92);
  pen.dot(CHIP.x - 1.78, CHIP.z - 1.5, 0.05, inks.silk);
  pen.dot(FLASH.x - 0.85, FLASH.z - 0.5, 0.045, inks.silk);
  LABELS.forEach((label) => pen.write(...label));
  PASSIVE_NAMES.forEach(([x, z, name]) => pen.write(name, x, z, 0.11));
  pen.write('WHODUNIT', 0.1, 2.72, 0.3, 700);
  pen.write('rev C   RV32', 0.1, 2.98, 0.14);
}

function boardTexture(renderer, vias, kind) {
  const pen = createPen(INKS[kind]);
  drawCopper(pen, vias);
  drawPads(pen);
  drawSilkscreen(pen);
  const texture = new THREE.CanvasTexture(pen.canvas);
  texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  if (kind === 'color') texture.encoding = THREE.sRGBEncoding;
  texture.repeat.set(1 / BOARD.width, 1 / BOARD.depth);
  texture.offset.set(0.5, 0.5);
  return texture;
}

function boardGeometry() {
  const outline = roundedRectangle(BOARD.width - 0.02, BOARD.depth - 0.02, 0.3);
  HOLES.forEach(([x, z]) => {
    const hole = new THREE.Path();
    hole.absarc(x, -z, 0.165, 0, Math.PI * 2, true);
    outline.holes.push(hole);
  });
  const geometry = new THREE.ExtrudeGeometry(outline, {
    depth: 0.15,
    bevelEnabled: true,
    bevelThickness: 0.012,
    bevelSize: 0.01,
    bevelSegments: 1,
    curveSegments: 16,
  });
  geometry.translate(0, 0, -0.162);
  geometry.rotateX(-QUARTER_TURN);
  return geometry;
}

export function addCircuit(toolkit, renderer) {
  const vias = scatterVias(toolkit.random);
  const [color, finish, height] = ['color', 'finish', 'height'].map((kind) => boardTexture(renderer, vias, kind));
  const surface = new THREE.MeshPhysicalMaterial({
    map: color,
    roughnessMap: finish,
    metalnessMap: finish,
    roughness: 1,
    metalness: 1,
    bumpMap: height,
    bumpScale: 0.012,
    clearcoat: 0.25,
    clearcoatRoughness: 0.25,
  });
  toolkit.add(boardGeometry(), [surface, toolkit.materials.fiberglass]);
}
