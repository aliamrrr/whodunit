import { linearColor, QUARTER_TURN } from './stage.js';

const { THREE } = window;

export function roundedRectangle(width, depth, radius) {
  const shape = new THREE.Shape();
  const x = width / 2;
  const y = depth / 2;
  shape.moveTo(-x + radius, -y);
  shape.lineTo(x - radius, -y);
  shape.absarc(x - radius, -y + radius, radius, -Math.PI / 2, 0);
  shape.lineTo(x, y - radius);
  shape.absarc(x - radius, y - radius, radius, 0, Math.PI / 2);
  shape.lineTo(-x + radius, y);
  shape.absarc(-x + radius, y - radius, radius, Math.PI / 2, Math.PI);
  shape.lineTo(-x, -y + radius);
  shape.absarc(-x + radius, -y + radius, radius, Math.PI, Math.PI * 1.5);
  return shape;
}

export function slab(width, depth, height, radius = 0.05, bevel = 0.03, shape = null) {
  const outline = shape || roundedRectangle(width - 2 * bevel, depth - 2 * bevel, radius);
  const geometry = new THREE.ExtrudeGeometry(outline, {
    depth: height - 2 * bevel,
    bevelEnabled: bevel > 0,
    bevelThickness: bevel,
    bevelSize: bevel,
    bevelSegments: 3,
    curveSegments: 10,
  });
  geometry.translate(0, 0, bevel);
  geometry.rotateX(-QUARTER_TURN);
  return geometry;
}

export function metalOrPlastic(color, roughness, metalness, options = {}) {
  return new THREE.MeshPhysicalMaterial({ color: linearColor(color), roughness, metalness, ...options });
}

export function glow(color, opacity = 1) {
  return new THREE.MeshBasicMaterial({
    color: linearColor(color),
    transparent: true,
    opacity,
    toneMapped: false,
    depthWrite: false,
  });
}

export function print(width, height, resolution, draw) {
  const canvas = document.createElement('canvas');
  canvas.width = width * resolution;
  canvas.height = height * resolution;
  const context = canvas.getContext('2d');
  context.scale(resolution, resolution);
  draw(context, width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.encoding = THREE.sRGBEncoding;
  texture.anisotropy = 8;
  texture.redraw = (redraw) => {
    context.clearRect(0, 0, width, height);
    redraw(context, width, height);
    texture.needsUpdate = true;
  };
  return texture;
}

function grainTexture(random) {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const context = canvas.getContext('2d');
  const image = context.createImageData(size, size);
  for (let i = 0; i < image.data.length; i += 4) {
    const value = 90 + random() * 80;
    image.data[i] = image.data[i + 1] = image.data[i + 2] = value;
    image.data[i + 3] = 255;
  }
  context.putImageData(image, 0, 0);
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(1.6, 1.6);
  return texture;
}

function createMaterials(random) {
  return {
    epoxy: metalOrPlastic(0x1b1c1f, 0.55, 0, { bumpMap: grainTexture(random), bumpScale: 0.006 }),
    tin: metalOrPlastic(0xd9dbdd, 0.28, 1),
    steel: metalOrPlastic(0xc9ccd0, 0.22, 1),
    gold: metalOrPlastic(0xf0c36a, 0.24, 1),
    brass: metalOrPlastic(0xd2a54c, 0.3, 1),
    black: metalOrPlastic(0x141518, 0.5, 0),
    white: metalOrPlastic(0xfbfbfc, 0.42, 0, { clearcoat: 0.35, clearcoatRoughness: 0.35 }),
    fiberglass: metalOrPlastic(0xb9a66a, 0.75, 0),
    capacitor: metalOrPlastic(0xa98256, 0.5, 0),
    resistor: metalOrPlastic(0x18191c, 0.35, 0),
    darkGlass: metalOrPlastic(0x0c0d10, 0.12, 0, { clearcoat: 1, clearcoatRoughness: 0.06 }),
  };
}

export function createToolkit(scene, random) {
  const materials = createMaterials(random);

  function add(geometry, material, x = 0, y = 0, z = 0, parent = scene, castShadow = true) {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.castShadow = castShadow;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  function addMany(geometry, material, placements, castShadow = true) {
    const mesh = new THREE.InstancedMesh(geometry, material, placements.length);
    const dummy = new THREE.Object3D();
    placements.forEach(([x, y, z, rotation = 0, scaleX = 1, scaleY = 1, scaleZ = 1], i) => {
      dummy.position.set(x, y, z);
      dummy.rotation.set(0, rotation, 0);
      dummy.scale.set(scaleX, scaleY, scaleZ);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    });
    mesh.castShadow = castShadow;
    mesh.receiveShadow = true;
    scene.add(mesh);
    return mesh;
  }

  function addDecal(width, depth, texture, x, y, z, options = {}) {
    const material = new THREE.MeshStandardMaterial({
      map: texture,
      transparent: true,
      roughness: 0.7,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      ...options,
    });
    return add(new THREE.PlaneGeometry(width, depth).rotateX(-QUARTER_TURN), material, x, y, z, scene, false);
  }

  return { scene, random, materials, add, addMany, addDecal };
}
