import { metalOrPlastic, print, roundedRectangle, slab } from './toolkit.js';
import { BOARD, COLORS, linearColor, QUARTER_TURN } from './stage.js';
import {
  CAPACITOR_CANS,
  CHIP,
  FLASH,
  HEADER,
  HEADER_PITCH,
  HOLES,
  MEMORY,
  PASSIVES,
  PIN_PITCH,
  range,
} from './layout.js';

const { THREE } = window;
const DEFAULT_INK = 'rgba(214,218,224,.82)';

function gullWingLead() {
  const profile = new THREE.Shape();
  profile.moveTo(0, 0.2);
  profile.lineTo(0.1, 0.2);
  profile.quadraticCurveTo(0.15, 0.2, 0.165, 0.14);
  profile.lineTo(0.185, 0.055);
  profile.quadraticCurveTo(0.195, 0.035, 0.22, 0.035);
  profile.lineTo(0.34, 0.035);
  profile.lineTo(0.34, 0);
  profile.lineTo(0.2, 0);
  profile.quadraticCurveTo(0.165, 0, 0.155, 0.03);
  profile.lineTo(0.13, 0.135);
  profile.quadraticCurveTo(0.125, 0.165, 0.1, 0.165);
  profile.lineTo(0, 0.165);
  const geometry = new THREE.ExtrudeGeometry(profile, { depth: 0.07, bevelEnabled: false });
  geometry.translate(0, 0, -0.035);
  return geometry;
}

function leadPlacements() {
  const chip = range(-7, 7).flatMap((k) => [
    [CHIP.x + 1.2, 0, CHIP.z + k * PIN_PITCH, 0],
    [CHIP.x - 1.2, 0, CHIP.z + k * PIN_PITCH, Math.PI],
    [CHIP.x + k * PIN_PITCH, 0, CHIP.z - 1.2, QUARTER_TURN],
    [CHIP.x + k * PIN_PITCH, 0, CHIP.z + 1.2, -QUARTER_TURN],
  ]);
  const memory = range(-6, 6).flatMap((k) => [
    [MEMORY.x + 0.72, 0, MEMORY.z + k * PIN_PITCH, 0],
    [MEMORY.x - 0.72, 0, MEMORY.z + k * PIN_PITCH, Math.PI],
  ]);
  const flash = range(0, 3).flatMap((k) => [
    [FLASH.x + 0.36, 0, FLASH.z + (k - 1.5) * HEADER_PITCH, 0, 1, 1, 1.6],
    [FLASH.x - 0.36, 0, FLASH.z + (k - 1.5) * HEADER_PITCH, Math.PI, 1, 1, 1.6],
  ]);
  return [...chip, ...memory, ...flash];
}

function centeredText(font, color, lines) {
  return (context) => {
    context.fillStyle = color;
    context.font = font;
    context.textAlign = 'center';
    lines.forEach(([text, x, y]) => context.fillText(text, x, y));
  };
}

function addLaserMarking(toolkit, width, depth, rows, x, y, z) {
  const draw = (context) => {
    context.textBaseline = 'middle';
    rows.forEach(({ text, size, at, color = DEFAULT_INK, weight = 500 }) => {
      context.fillStyle = color;
      context.font = `${weight} ${size}px Arial, sans-serif`;
      context.fillText(text, 0.14, at * depth);
    });
    context.fillStyle = 'rgba(0,0,0,.55)';
    context.beginPath();
    context.arc(0.13, 0.13, 0.055, 0, 7);
    context.fill();
  };
  return toolkit.addDecal(width, depth, print(width, depth, 256, draw), x, y, z);
}

function addPackages(toolkit) {
  const { add, addMany, materials } = toolkit;
  addMany(gullWingLead(), materials.tin, leadPlacements());
  const lidMaterial = materials.epoxy.clone();
  lidMaterial.transparent = true;
  const lid = add(slab(2.44, 2.44, 0.3, 0.06, 0.05), lidMaterial, CHIP.x, 0.06, CHIP.z);
  add(slab(1.48, 2.14, 0.24, 0.04, 0.04), materials.epoxy, MEMORY.x, 0.06, MEMORY.z);
  add(slab(0.76, 1.02, 0.25, 0.04, 0.04), materials.epoxy, FLASH.x, 0.06, FLASH.z);
  const chipRows = [
    { text: 'WHODUNIT', size: 0.31, at: 0.36, weight: 700 },
    { text: 'RV32 IBEX CORE', size: 0.175, at: 0.53 },
    { text: 'DMA  UART  SPI', size: 0.175, at: 0.64 },
    { text: '2652  A01', size: 0.155, at: 0.84, color: 'rgba(180,184,190,.7)' },
  ];
  const memoryRows = [
    { text: 'SRAM', size: 0.22, at: 0.3, weight: 700 },
    { text: 'FIRMWARE', size: 0.185, at: 0.43 },
    { text: '64K x 32', size: 0.15, at: 0.54 },
    { text: '2648', size: 0.13, at: 0.84 },
  ];
  const flashRows = [
    { text: 'FLASH', size: 0.165, at: 0.4, weight: 700 },
    { text: 'SPI 16M', size: 0.115, at: 0.58 },
  ];
  const marking = addLaserMarking(toolkit, 2.3, 2.3, chipRows, CHIP.x, 0.362, CHIP.z);
  addLaserMarking(toolkit, 1.4, 2.04, memoryRows, MEMORY.x, 0.303, MEMORY.z);
  addLaserMarking(toolkit, 0.7, 0.94, flashRows, FLASH.x, 0.313, FLASH.z);
  return { lid, marking };
}

function addPassives({ addMany, materials }) {
  const { capacitors, resistors } = PASSIVES;
  const raised = ([x, , z, rotation]) => [x, 0.02, z, rotation];
  const ends = (parts, height) =>
    parts.flatMap(([x, , z, rotation]) =>
      [-1, 1].map((side) => [
        x + side * 0.115 * Math.cos(rotation),
        0.012,
        z - side * 0.115 * Math.sin(rotation),
        rotation,
        1,
        height,
      ]),
    );
  addMany(slab(0.17, 0.15, 0.13, 0.02, 0.015), materials.capacitor, capacitors.map(raised));
  addMany(slab(0.19, 0.15, 0.075, 0.01, 0.01), materials.resistor, resistors.map(raised));
  addMany(slab(0.075, 0.165, 0.145, 0.015, 0.015), materials.tin, [...ends(capacitors, 1), ...ends(resistors, 0.62)]);
}

function addPowerParts(toolkit) {
  const { add, addDecal, materials } = toolkit;
  const drawCan = (context) => {
    context.fillStyle = '#141518';
    context.beginPath();
    context.arc(0.37, 0.37, 0.35, 2.5, 3.8);
    context.fill();
    centeredText('600 .12px Arial', '#2a2c30', [
      ['100', 0.43, 0.38],
      ['16V', 0.43, 0.5],
    ])(context);
  };
  CAPACITOR_CANS.forEach((x) => {
    add(slab(0.86, 0.86, 0.1, 0.1, 0.02), materials.black, x, 0.01, -2.72);
    add(new THREE.CylinderGeometry(0.38, 0.38, 0.74, 40), materials.steel, x, 0.48, -2.72);
    add(new THREE.CylinderGeometry(0.355, 0.38, 0.03, 40), materials.steel, x, 0.865, -2.72);
    addDecal(0.74, 0.74, print(0.74, 0.74, 256, drawCan), x, 0.884, -2.72);
  });
  const crystal = roundedRectangle(1.05, 0.42, 0.2);
  const frequency = centeredText('600 .15px Arial', 'rgba(40,44,50,.75)', [['25.000', 0.4, 0.18]]);
  add(slab(0, 0, 0.3, 0, 0.04, crystal), materials.steel, CHIP.x, 0.02, -2.66);
  addDecal(0.8, 0.26, print(0.8, 0.26, 256, frequency), CHIP.x, 0.323, -2.66);
  const inductance = centeredText('700 .24px Arial', 'rgba(225,228,232,.85)', [['4R7', 0.3, 0.38]]);
  add(slab(0.92, 0.92, 0.42, 0.12, 0.06), metalOrPlastic(0x3a3d42, 0.6, 0.1), 2.45, 0.01, -2.55);
  addDecal(0.6, 0.6, print(0.6, 0.6, 200, inductance), 2.45, 0.435, -2.55);
}

function addUsbSocket({ add, materials }) {
  const shell = roundedRectangle(1.02, 0.4, 0.19);
  const opening = roundedRectangle(0.92, 0.3, 0.145);
  shell.holes.push(new THREE.Path(opening.getPoints(12).reverse()));
  const geometry = new THREE.ExtrudeGeometry(shell, {
    depth: 0.95,
    bevelEnabled: true,
    bevelThickness: 0.012,
    bevelSize: 0.012,
    bevelSegments: 2,
    curveSegments: 10,
  });
  add(geometry, materials.steel, -5.72, 0.22, 1.8).rotation.y = QUARTER_TURN;
  add(new THREE.BoxGeometry(0.75, 0.07, 0.66), materials.black, -5.2, 0.22, 1.8);
  add(new THREE.BoxGeometry(0.05, 0.3, 0.9), materials.black, -4.8, 0.22, 1.8);
}

function addLeds({ add }) {
  const [error, activity, power] = [COLORS.red, COLORS.blue, COLORS.green].map((color, i) => {
    const material = new THREE.MeshStandardMaterial({
      color: linearColor(0xf2f3f0),
      roughness: 0.3,
      emissive: linearColor(color),
      emissiveIntensity: 0,
    });
    add(slab(0.2, 0.14, 0.1, 0.02, 0.015), material, 1.75 + i * 0.45, 0.02, 2.85);
    return material;
  });
  power.emissiveIntensity = 1.6;
  power.color.set(0x0c4a1c);
  return { error, activity };
}

function addConnectors({ add, addMany, materials }) {
  add(slab(0.62, 0.62, 0.2, 0.05, 0.02), materials.steel, 3.35, 0.01, 2.62);
  add(new THREE.CylinderGeometry(0.17, 0.17, 0.14, 28), materials.black, 3.35, 0.27, 2.62);
  const rows = range(-5, 5).map((k) => k * HEADER_PITCH);
  const pins = rows.flatMap((z) => [
    [HEADER.x - 0.127, 0.42, z],
    [HEADER.x + 0.127, 0.42, z],
  ]);
  addMany(
    slab(0.5, 0.25, 0.26, 0.05, 0.02),
    materials.black,
    rows.map((z) => [HEADER.x, 0.02, z]),
  );
  addMany(new THREE.BoxGeometry(0.062, 0.84, 0.062), materials.gold, pins);
}

function addScrews({ addMany, materials }) {
  addMany(
    new THREE.CylinderGeometry(0.27, 0.27, 0.55, 6),
    materials.brass,
    HOLES.map(([x, z]) => [x, BOARD.floor + 0.275, z, 0.3]),
  );
  addMany(
    new THREE.CylinderGeometry(0.25, 0.29, 0.1, 32),
    materials.steel,
    HOLES.map(([x, z]) => [x, 0.06, z]),
  );
  const slots = HOLES.flatMap(([x, z], i) => [
    [x, 0.106, z, i * 0.7],
    [x, 0.106, z, i * 0.7 + QUARTER_TURN],
  ]);
  addMany(new THREE.BoxGeometry(0.3, 0.02, 0.055), materials.black, slots, false);
}

export function addParts(toolkit) {
  const { lid, marking } = addPackages(toolkit);
  addPassives(toolkit);
  addPowerParts(toolkit);
  addConnectors(toolkit);
  addUsbSocket(toolkit);
  const leds = addLeds(toolkit);
  addScrews(toolkit);
  return { lid, marking, leds };
}
