import { glow, metalOrPlastic, print, slab } from './toolkit.js';
import { COLORS, QUARTER_TURN, vector } from './stage.js';
import { CHIP, PIN_PITCH, range } from './layout.js';

const { THREE } = window;
const ZONES = {
  cpu: { x: -0.3, z: -0.28, width: 0.74, depth: 0.78, color: '#5f79a8' },
  dma: { x: 0.42, z: -0.42, width: 0.54, depth: 0.5, color: '#7a6fb0' },
  uart: { x: 0.42, z: 0.16, width: 0.54, depth: 0.44, color: '#4d9297' },
  spi: { x: -0.3, z: 0.42, width: 0.74, depth: 0.4, color: '#a3855a' },
};

function drawZones(random) {
  return (context, size) => {
    context.translate(size / 2, size / 2);
    Object.entries(ZONES).forEach(([name, { x, z, width, depth, color }]) => {
      const left = x - width / 2;
      const top = z - depth / 2;
      context.fillStyle = color;
      context.fillRect(left, top, width, depth);
      context.save();
      context.beginPath();
      context.rect(left, top, width, depth);
      context.clip();
      for (let i = 0; i < 260; i++) {
        context.fillStyle = random() > 0.5 ? 'rgba(255,255,255,.13)' : 'rgba(10,16,40,.2)';
        const corner = [left + random() * width, top + random() * depth];
        context.fillRect(...corner, 0.01 + random() * 0.09, 0.006 + random() * 0.025);
      }
      context.restore();
      context.fillStyle = '#fff';
      context.font = '700 .13px Arial';
      context.textAlign = 'center';
      context.fillText(name.toUpperCase(), x, z + 0.045);
    });
  };
}

function bondWire([startX, startZ], [endX, endZ]) {
  const curve = new THREE.QuadraticBezierCurve3(
    vector(startX, 0.04, startZ),
    vector((startX + endX) / 2, 0.19, (startZ + endZ) / 2),
    vector(endX, 0.05, endZ),
  );
  return new THREE.TubeGeometry(curve, 8, 0.008, 4);
}

function addBondWires({ add, materials }, die) {
  range(-7, 7).forEach((k) => {
    const inside = k * 0.09;
    const outside = k * PIN_PITCH;
    [
      bondWire([inside, 0.68], [outside, 1.18]),
      bondWire([inside, -0.68], [outside, -1.18]),
      bondWire([0.68, inside], [1.18, outside]),
      bondWire([-0.68, inside], [-1.18, outside]),
    ].forEach((wire) => add(wire, materials.gold, 0, 0, 0, die, false));
  });
}

export function addSilicon(toolkit, { lid, marking }) {
  const { add, addDecal, materials, random, scene } = toolkit;
  const die = new THREE.Group();
  die.position.set(CHIP.x, 0.12, CHIP.z);
  die.visible = false;
  scene.add(die);
  add(slab(1.5, 1.5, 0.03, 0.03, 0.005), materials.gold, 0, -0.04, 0, die, false);
  add(slab(1.42, 1.42, 0.05, 0.01, 0.008), metalOrPlastic(0x5a6170, 0.2, 0.85), 0, -0.01, 0, die, false);
  const zones = print(1.4, 1.4, 360, drawZones(random));
  die.add(addDecal(1.4, 1.4, zones, 0, 0.045, 0, { roughness: 0.3, metalness: 0.3 }));
  addBondWires(toolkit, die);

  const activity = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-QUARTER_TURN), glow(COLORS.blue, 0));
  activity.position.y = 0.075;
  activity.renderOrder = 5;
  activity.material.polygonOffset = true;
  activity.material.polygonOffsetFactor = -6;
  die.add(activity);
  marking.material.depthWrite = false;

  return {
    setTransparency(amount) {
      lid.material.opacity = 1 - 0.9 * amount;
      lid.material.depthWrite = amount < 0.5;
      lid.castShadow = amount < 0.5;
      marking.material.opacity = 1 - amount;
      marking.visible = amount < 0.98;
      die.visible = amount > 0.03;
    },
    selectZone(name) {
      const { x, z, width, depth } = ZONES[name];
      activity.position.x = x;
      activity.position.z = z;
      activity.scale.set(width, 1, depth);
    },
    setActivity(opacity) {
      activity.material.opacity = opacity;
    },
  };
}
