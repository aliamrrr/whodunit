import { metalOrPlastic } from './toolkit.js';
import { vector } from './stage.js';

const { THREE } = window;
const HIDDEN_HEIGHT = 7.5;
const PARKED_HEIGHT = 9;

export function addProbe({ add, materials, scene }, socket) {
  const probe = new THREE.Group();
  const pen = new THREE.Group();
  probe.visible = false;
  scene.add(probe);
  pen.rotation.set(-0.32, 0, -0.42);
  probe.add(pen);
  const blue = metalOrPlastic(0x0a78ea, 0.34, 0, { clearcoat: 0.7, clearcoatRoughness: 0.2 });
  add(new THREE.CylinderGeometry(0.045, 0.006, 0.5, 16), materials.steel, 0, 0.25, 0, pen);
  add(new THREE.CylinderGeometry(0.13, 0.06, 0.3, 28), materials.black, 0, 0.64, 0, pen);
  add(new THREE.CylinderGeometry(0.17, 0.13, 1.7, 32), blue, 0, 1.62, 0, pen);
  add(new THREE.CylinderGeometry(0.19, 0.19, 0.1, 32), materials.black, 0, 0.85, 0, pen);
  add(new THREE.CylinderGeometry(0.06, 0.15, 0.32, 24), materials.black, 0, 2.62, 0, pen);
  const wire = add(new THREE.BufferGeometry(), materials.black);
  wire.visible = false;
  let target = null;

  function bendWire() {
    pen.updateWorldMatrix(true, false);
    const tail = pen.localToWorld(vector(0, 2.75, 0));
    const above = pen.localToWorld(vector(0, 3.3, 0));
    const curve = new THREE.CatmullRomCurve3([
      tail,
      above,
      vector((tail.x + socket.x) / 2, 2.1, Math.min(tail.z, socket.z) - 1.2),
      vector(socket.x - 0.3, 0.4, socket.z - 0.8),
      socket,
    ]);
    wire.geometry.dispose();
    wire.geometry = new THREE.TubeGeometry(curve, 40, 0.05, 8);
  }

  function approach(glide) {
    const { position } = probe;
    const movedX = glide(position, 'x', target.x, 5);
    const movedZ = glide(position, 'z', target.z, 5);
    const far = Math.hypot(target.x - position.x, target.z - position.z) > 0.5;
    const movedY = glide(position, 'y', far ? target.y + 1.1 : target.y, far ? 6 : 7);
    return movedX || movedZ || movedY;
  }

  function leave(glide) {
    const moved = glide(probe.position, 'y', PARKED_HEIGHT, 3);
    if (probe.position.y > HIDDEN_HEIGHT) probe.visible = wire.visible = false;
    return moved;
  }

  return {
    pointAt(x, y, z) {
      if (!probe.visible) {
        probe.position.set(x + 1.2, 6, z - 1.5);
        probe.visible = wire.visible = true;
      }
      target = vector(x, y, z);
    },
    lift() {
      target = null;
    },
    move(glide) {
      if (!probe.visible) return false;
      const moved = target ? approach(glide) : leave(glide);
      if (moved) bendWire();
      return moved;
    },
  };
}
