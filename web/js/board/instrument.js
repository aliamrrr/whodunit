import { metalOrPlastic, print, slab } from './toolkit.js';
import { BOARD, QUARTER_TURN, vector } from './stage.js';
import { HEADER, HEADER_PITCH } from './layout.js';

const { THREE } = window;
export const INSTRUMENT = { x: 7.75, z: -1.2, rotation: -0.3 };
const CABLE_COLORS = [0x1c1d20, 0xd63a32, 0xe8b923, 0x2f9e58, 0x2b6fd6, 0xe8e9eb];
const TRACE_COLORS = ['#0a84ff', '#5ac8fa', '#34c759', '#ff9f0a'];
const BYTE_COLORS = { o: '#34c759', x: '#ff453a', '-': '#4a4e57' };
const TRACE_STEPS = 26;
const MOST_BARS = 32;

export function worstByte(bytes) {
  if (bytes.includes('x')) return 'x';
  return bytes.includes('-') ? '-' : 'o';
}

function createScreen() {
  const shown = { text: '', color: '#8e8e93', bytes: '' };
  const texture = print(2.2, 1.65, 220, () => {});

  function drawTraces(context, width, phase) {
    TRACE_COLORS.forEach((color, row) => {
      const y = 0.62 + row * 0.22;
      let previous = y;
      context.strokeStyle = color;
      context.globalAlpha = 0.95;
      context.lineWidth = 0.018;
      context.beginPath();
      for (let i = 0; i <= TRACE_STEPS; i++) {
        const k = i + Math.floor(phase);
        const high = row === 0 ? k % 2 : (k * 7919 + row * 104729) % 13 > 6;
        const x = 0.14 + ((width - 0.28) * i) / TRACE_STEPS;
        const level = y - (high ? 0.13 : 0);
        if (i) context.lineTo(x, previous);
        if (i) context.lineTo(x, level);
        else context.moveTo(x, level);
        previous = level;
      }
      context.stroke();
      context.globalAlpha = 1;
    });
  }

  function drawBytes(context, width) {
    const { bytes } = shown;
    const count = Math.min(bytes.length, MOST_BARS);
    for (let i = 0; i < count; i++) {
      const from = Math.floor((i * bytes.length) / count);
      const to = Math.floor(((i + 1) * bytes.length) / count);
      context.fillStyle = BYTE_COLORS[worstByte(bytes.slice(from, to))];
      context.fillRect(0.14 + ((width - 0.28) * i) / count, 1.44, (width - 0.28) / count - 0.015, 0.1);
    }
  }

  return {
    texture,
    show(text, color, bytes = '') {
      Object.assign(shown, { text, color, bytes });
    },
    draw(phase = 0) {
      texture.redraw((context, width) => {
        context.font = '600 .15px Inter, Arial';
        context.fillStyle = '#9ba1ab';
        context.fillText('TEST', 0.14, 0.27);
        context.textAlign = 'right';
        context.fillStyle = shown.color;
        context.fillText(shown.text, width - 0.14, 0.27);
        context.textAlign = 'left';
        drawTraces(context, width, phase);
        drawBytes(context, width);
      });
    },
  };
}

function addCables({ add, materials, scene }, body) {
  return CABLE_COLORS.map((color, i) => {
    const z = (i - 2.5) * HEADER_PITCH + 0.127 - HEADER_PITCH;
    const start = vector(HEADER.x + 0.127, 0.62, z);
    const end = body.localToWorld(vector(-0.95 + i * 0.24, 0.95, 1.2));
    const middle = (start.x + end.x) / 2;
    const curve = new THREE.CatmullRomCurve3([
      start,
      vector(start.x + 0.02, 1.25, z),
      vector(middle - 0.2, 1.5 + i * 0.05, (start.z + end.z) / 2 + 0.75 + i * 0.1),
      vector(end.x - 0.05, 0.95, end.z + 0.32),
      end,
    ]);
    add(new THREE.TubeGeometry(curve, 60, 0.062, 10), metalOrPlastic(color, 0.5, 0), 0, 0, 0, scene, false);
    add(new THREE.BoxGeometry(0.2, 0.5, 0.2), materials.black, start.x, 0.62, z);
    add(new THREE.BoxGeometry(0.16, 0.3, 0.16), materials.black, end.x, end.y - 0.04, end.z);
    return curve;
  });
}

export function addInstrument(toolkit) {
  const { add, addMany, materials, scene } = toolkit;
  const body = new THREE.Group();
  body.position.set(INSTRUMENT.x, BOARD.floor, INSTRUMENT.z);
  body.rotation.y = INSTRUMENT.rotation;
  scene.add(body);
  add(slab(2.7, 3.5, 0.8, 0.3, 0.09), materials.white, 0, 0.03, 0, body);
  const feet = [-1, 1].flatMap((x) => [-1.4, 1.4].map((z) => [INSTRUMENT.x + x, BOARD.floor + 0.02, INSTRUMENT.z + z]));
  addMany(new THREE.CylinderGeometry(0.15, 0.15, 0.06, 20), materials.black, feet, false);
  add(slab(2.3, 1.75, 0.02, 0.14, 0.005), materials.darkGlass, 0, 0.825, -0.62, body, false);
  const screen = createScreen();
  const display = new THREE.Mesh(
    new THREE.PlaneGeometry(2.2, 1.65).rotateX(-QUARTER_TURN),
    new THREE.MeshBasicMaterial({ map: screen.texture, transparent: true, toneMapped: false }),
  );
  display.position.set(0, 0.853, -0.62);
  body.add(display);
  add(slab(1.5, 0.4, 0.1, 0.05, 0.02), materials.black, -0.35, 0.8, 1.2, body, false);
  add(new THREE.CylinderGeometry(0.24, 0.26, 0.22, 40), materials.steel, 0.85, 0.93, 1.05, body);
  body.updateMatrixWorld();
  const cables = addCables(toolkit, body);
  return { screen, cables, probeSocket: body.localToWorld(vector(-1.1, 0.55, -1.75)) };
}
