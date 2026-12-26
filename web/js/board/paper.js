import { print } from './toolkit.js';
import { BOARD, linearColor, QUARTER_TURN } from './stage.js';

const { THREE } = window;
export const PAPER = { x: -6.15, z: -3.35, rotation: 0.24 };
const WIDTH = 3.5;
const HEIGHT = 4.8;
const REGISTERS = [
  'SRC   source address',
  'DST   destination address',
  'LEN   number of bytes',
  'CTRL   START, IRQ_EN',
  'STATUS   BUSY, DONE',
  'BAUDDIV   clocks per bit',
  'TXDATA   byte to send',
  'CMD   24 bit address',
];

function drawFirstPage(random) {
  return (context, width, height) => {
    const inner = width - 0.64;
    context.fillStyle = '#fdfdfb';
    context.fillRect(0, 0, width, height);
    context.fillStyle = '#16181c';
    context.font = '700 .27px Arial';
    context.fillText('WHODUNIT RV32', 0.32, 0.52);
    context.font = '400 .125px Arial';
    context.fillStyle = '#5b6068';
    context.fillText('Datasheet   DMA, UART and SPI registers', 0.32, 0.74);
    context.fillStyle = '#0a84ff';
    context.fillRect(0.32, 0.88, 0.5, 0.035);
    context.strokeStyle = '#c4c8ce';
    context.lineWidth = 0.012;
    context.font = '400 .105px Arial';
    REGISTERS.forEach((text, i) => {
      const y = 1.12 + i * 0.2;
      context.strokeRect(0.32, y, inner, 0.2);
      context.fillStyle = i % 2 ? '#fdfdfb' : '#f1f3f5';
      context.fillRect(0.33, y + 0.01, inner - 0.02, 0.18);
      context.fillStyle = '#24272c';
      context.fillText(text, 0.4, y + 0.135);
    });
    for (let i = 0; i < 13; i++) {
      context.fillStyle = '#b9bec5';
      context.fillRect(0.32, 2.95 + i * 0.11, inner * (i % 5 === 4 ? 0.55 : 0.9 + random() * 0.1), 0.032);
    }
  };
}

function curledSheet(level) {
  const geometry = new THREE.PlaneGeometry(WIDTH, HEIGHT, 14, 14).rotateX(-QUARTER_TURN);
  const positions = geometry.attributes.position;
  for (let i = 0; i < positions.count; i++) {
    const towardsCorner = Math.max(0, (-positions.getX(i) + positions.getZ(i) - 2.6) / 2);
    positions.setY(i, 0.012 + level * 0.012 + towardsCorner ** 2 * 0.4 * (0.4 + level * 0.3));
  }
  geometry.computeVertexNormals();
  return geometry;
}

export function addPaper({ add, random, scene }) {
  const sheets = new THREE.Group();
  sheets.position.set(PAPER.x, BOARD.floor, PAPER.z);
  sheets.rotation.y = PAPER.rotation;
  scene.add(sheets);
  const firstPage = print(WIDTH, HEIGHT, 300, drawFirstPage(random));
  [
    { rotation: 0.05, shift: 0.12 },
    { rotation: 0.026, shift: -0.05 },
    { rotation: 0, shift: 0, texture: firstPage },
  ].forEach(({ rotation, shift, texture = null }, level) => {
    const material = new THREE.MeshStandardMaterial({
      map: texture,
      color: texture ? 0xffffff : linearColor(0xf6f6f3),
      roughness: 0.9,
      side: THREE.DoubleSide,
      envMapIntensity: 0.75,
    });
    add(curledSheet(level), material, shift, 0, 0, sheets).rotation.y = rotation;
  });
}
