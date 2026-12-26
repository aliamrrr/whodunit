import { glow, print, roundedRectangle } from './toolkit.js';
import { BOARD, COLORS, linearColor, QUARTER_TURN, vector } from './stage.js';
import { CHIP, FLASH, HEADER, LINES, MEMORY } from './layout.js';
import { INSTRUMENT } from './instrument.js';
import { PAPER } from './paper.js';

const { THREE } = window;
const MOST_LIGHTS = 60;
const SCAN_SECONDS = 1.15;

export const PLACES = {
  chip: { x: CHIP.x, y: 0.012, z: CHIP.z, width: 3.2, depth: 3.2, rotation: 0, height: 0.4 },
  firmware: { x: MEMORY.x, y: 0.012, z: MEMORY.z, width: 2.3, depth: 2.45, rotation: 0, height: 0.34 },
  flash: { x: FLASH.x, y: 0.012, z: FLASH.z, width: 1.5, depth: 1.35, rotation: 0, height: 0.34 },
  test: {
    x: INSTRUMENT.x,
    y: BOARD.floor + 0.02,
    z: INSTRUMENT.z,
    width: 3,
    depth: 3.8,
    rotation: INSTRUMENT.rotation,
    height: 0.95,
  },
  datasheet: {
    x: PAPER.x,
    y: BOARD.floor + 0.1,
    z: PAPER.z,
    width: 3.6,
    depth: 4.9,
    rotation: PAPER.rotation,
    height: 0.15,
  },
  header: { x: HEADER.x, y: 0.012, z: 0, width: 0.9, depth: 3.1, rotation: 0, height: 0.9 },
};

const flatPlane = (width, depth) => new THREE.PlaneGeometry(width, depth).rotateX(-QUARTER_TURN);

export function addGround({ add, scene }) {
  const shadow = new THREE.ShadowMaterial({ opacity: 0.2 });
  add(flatPlane(60, 60), shadow, 0, BOARD.floor, 0, scene, false).renderOrder = -2;
  const addSoftShadow = (width, depth, x, z, rotation, opacity) => {
    const texture = print(4, 4, 64, (context) => {
      context.filter = 'blur(15px)';
      context.fillStyle = '#000';
      context.fillRect(1, 1, 2, 2);
    });
    const material = new THREE.MeshBasicMaterial({ map: texture, transparent: true, opacity, depthWrite: false });
    const mesh = new THREE.Mesh(flatPlane(width / 0.5, depth / 0.5), material);
    mesh.position.set(x, BOARD.floor + 0.004, z);
    mesh.rotation.y = rotation;
    mesh.renderOrder = -1;
    scene.add(mesh);
  };
  addSoftShadow(BOARD.width, BOARD.depth, 0, 0, 0, 0.3);
  addSoftShadow(2.8, 3.6, INSTRUMENT.x, INSTRUMENT.z, INSTRUMENT.rotation, 0.34);
}

function createHalo(scene, { x, y, z, width, depth, rotation, height }) {
  const group = new THREE.Group();
  group.position.set(x, y, z);
  group.rotation.y = rotation;
  group.visible = false;
  scene.add(group);
  const outer = roundedRectangle(width, depth, 0.22);
  const inner = roundedRectangle(width - 0.13, depth - 0.13, 0.16);
  outer.holes.push(new THREE.Path(inner.getPoints(10).reverse()));
  const line = new THREE.Mesh(new THREE.ShapeGeometry(outer, 10).rotateX(-QUARTER_TURN), glow(COLORS.blue, 0));
  const fog = new THREE.Mesh(flatPlane(width * 1.48, depth * 1.48), glow(COLORS.blue, 0));
  fog.material.map = print(2, 2, 96, (context) => {
    context.filter = 'blur(11px)';
    context.lineWidth = 0.16;
    context.strokeStyle = '#fff';
    context.strokeRect(0.34, 0.34, 1.32, 1.32);
  });
  const bar = new THREE.Mesh(flatPlane(width, 0.5), glow(COLORS.blue, 0));
  bar.material.map = print(1, 1, 64, (context) => {
    const gradient = context.createLinearGradient(0, 0, 0, 1);
    gradient.addColorStop(0, 'rgba(255,255,255,0)');
    gradient.addColorStop(0.92, 'rgba(255,255,255,.65)');
    gradient.addColorStop(0.95, '#fff');
    gradient.addColorStop(1, 'rgba(255,255,255,0)');
    context.fillStyle = gradient;
    context.fillRect(0, 0, 1, 1);
  });
  bar.position.y = height + 0.02;
  bar.material.depthTest = false;
  bar.renderOrder = 6;
  group.add(line, fog, bar);
  const state = { strength: 0, target: 0, scan: 0 };

  return {
    light(color) {
      state.target = 1;
      [line, fog, bar].forEach((mesh) => mesh.material.color.copy(linearColor(color)));
    },
    dim() {
      state.target = 0;
    },
    startScan() {
      state.scan = 1;
    },
    move(glide, seconds) {
      glide(state, 'strength', state.target, 6);
      group.visible = state.strength > 0.01;
      line.material.opacity = state.strength * 0.95;
      fog.material.opacity = state.strength * 0.75;
      if (state.scan <= 0) {
        bar.material.opacity = 0;
        return false;
      }
      state.scan = Math.max(0, state.scan - seconds / SCAN_SECONDS);
      const progress = 1 - state.scan;
      bar.position.z = -depth / 2 + 0.1 + progress * (depth - 0.3);
      bar.material.opacity = Math.sin(Math.PI * progress) * 0.85;
      return true;
    },
  };
}

export function addHalos(scene) {
  return Object.fromEntries(Object.entries(PLACES).map(([name, place]) => [name, createHalo(scene, place)]));
}

function ribbonGeometry(lines) {
  const positions = [];
  const indices = [];
  lines.forEach((points) => {
    points.slice(1).forEach((end, i) => {
      const start = points[i];
      const length = Math.hypot(end[0] - start[0], end[1] - start[1]) || 1;
      const sideX = (-(end[1] - start[1]) / length) * 0.034;
      const sideZ = ((end[0] - start[0]) / length) * 0.034;
      const first = positions.length / 3;
      positions.push(start[0] + sideX, 0.008, start[1] + sideZ, start[0] - sideX, 0.008, start[1] - sideZ);
      positions.push(end[0] + sideX, 0.008, end[1] + sideZ, end[0] - sideX, 0.008, end[1] - sideZ);
      indices.push(first, first + 2, first + 1, first + 1, first + 2, first + 3);
    });
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
}

export function addRibbons(scene) {
  return [LINES.memoryBus, LINES.serialLines, LINES.flashLines].map((lines) => {
    const mesh = new THREE.Mesh(ribbonGeometry(lines), glow(0x6cc4ff, 0));
    mesh.material.side = THREE.DoubleSide;
    mesh.visible = false;
    scene.add(mesh);
    let target = 0;
    return {
      light: (opacity) => (target = opacity),
      move(glide) {
        glide(mesh.material, 'opacity', target, 5);
        mesh.visible = mesh.material.opacity > 0.01;
      },
    };
  });
}

export function addLights(scene) {
  const texture = print(1, 1, 96, (context) => {
    const gradient = context.createRadialGradient(0.5, 0.5, 0, 0.5, 0.5, 0.5);
    gradient.addColorStop(0, '#fff');
    gradient.addColorStop(0.22, 'rgba(255,255,255,.85)');
    gradient.addColorStop(0.5, 'rgba(255,255,255,.22)');
    gradient.addColorStop(1, 'rgba(255,255,255,0)');
    context.fillStyle = gradient;
    context.fillRect(0, 0, 1, 1);
  });
  const createSprite = (scale) => {
    const options = { map: texture, transparent: true, depthWrite: false, toneMapped: false };
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial(options));
    sprite.scale.setScalar(scale);
    sprite.visible = false;
    scene.add(sprite);
    return sprite;
  };
  const lights = Array.from({ length: MOST_LIGHTS }, () => ({ aura: createSprite(0.62), core: createSprite(0.24) }));
  return {
    count: MOST_LIGHTS,
    show(index, position, color, opacity) {
      const { aura, core } = lights[index];
      [aura, core].forEach((sprite) => {
        sprite.position.copy(position);
        sprite.material.opacity = Math.max(0, opacity);
        sprite.visible = true;
      });
      aura.material.color.copy(color);
    },
    hideFrom(index) {
      lights.slice(index).forEach(({ aura, core }) => {
        aura.visible = core.visible = false;
      });
    },
  };
}

export function createRoad(points) {
  const stops = points.map((point) => (point.isVector3 ? point : vector(point[0], 0.07, point[1])));
  const distances = [0];
  stops.slice(1).forEach((stop, i) => distances.push(distances[i] + stop.distanceTo(stops[i])));
  return {
    length: distances[distances.length - 1],
    place(distance, position) {
      let next = 1;
      while (next < distances.length - 1 && distances[next] < distance) next++;
      const progress = (distance - distances[next - 1]) / (distances[next] - distances[next - 1] || 1);
      return position.lerpVectors(stops[next - 1], stops[next], Math.min(1, Math.max(0, progress)));
    },
  };
}

export function createRoads(cables) {
  const { memoryBus, serialLines, flashLines } = LINES;
  const reversed = (points) => [...points].reverse();
  return {
    dma: memoryBus
      .slice(0, 5)
      .map((line, i) => createRoad([...line, [CHIP.x, CHIP.z - 0.3], ...reversed(memoryBus[10 - i])])),
    uart: [createRoad([[CHIP.x, CHIP.z], ...serialLines[3], ...cables[3].getPoints(40)])],
    spi: flashLines.map((line) => createRoad([...reversed(line), [CHIP.x, CHIP.z]])),
    cables: [2, 3, 4].map((i) => createRoad(cables[i].getPoints(40))),
  };
}
