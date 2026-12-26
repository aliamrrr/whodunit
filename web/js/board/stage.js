const { THREE } = window;

export const COLORS = { blue: 0x0a84ff, red: 0xff3b30, green: 0x34c759 };
export const BOARD = { width: 11, depth: 7, floor: -0.72 };
export const QUARTER_TURN = Math.PI / 2;

export const vector = (x, y, z) => new THREE.Vector3(x, y, z);
export const linearColor = (hex) => new THREE.Color(hex).convertSRGBToLinear();

export function createRandom(seed) {
  let state = seed;
  return () => {
    state = (state * 16807) % 2147483647;
    return state / 2147483647;
  };
}

function createRenderer(canvas) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    powerPreference: 'high-performance',
  });
  renderer.outputEncoding = THREE.sRGBEncoding;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.98;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  return renderer;
}

function lightLikeAStudio(renderer, scene) {
  const studio = new THREE.Scene();
  const addSoftBox = (width, height, position, intensity, color = 0xffffff) => {
    const material = new THREE.MeshBasicMaterial({
      color: new THREE.Color(color).multiplyScalar(intensity),
      side: THREE.DoubleSide,
    });
    const softBox = new THREE.Mesh(new THREE.PlaneGeometry(width, height), material);
    softBox.position.set(...position);
    softBox.lookAt(0, 0, 0);
    studio.add(softBox);
  };
  const walls = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.2, 0.21, 0.23), side: THREE.BackSide });
  studio.add(new THREE.Mesh(new THREE.SphereGeometry(30, 24, 16), walls));
  addSoftBox(15, 7, [-8, 15, -10], 7.5);
  addSoftBox(5, 16, [17, 9, 2], 6, 0xfff4e8);
  addSoftBox(18, 3, [2, 8, 19], 3.6, 0xeaf2ff);
  addSoftBox(3, 14, [-18, 7, 3], 3);
  addSoftBox(34, 34, [0, -14, 0], 0.75);
  const generator = new THREE.PMREMGenerator(renderer);
  scene.environment = generator.fromScene(studio, 0.03).texture;
  generator.dispose();
}

function addSun(scene) {
  const sun = new THREE.DirectionalLight(0xfffaf2, 1.35);
  sun.position.set(-6, 13, -5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 9;
  sun.shadow.bias = -0.0006;
  sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -11, right: 11, top: 9, bottom: -9, near: 1, far: 32 });
  scene.add(sun);
}

export function createStage(canvas) {
  const renderer = createRenderer(canvas);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1, 1, 120);
  lightLikeAStudio(renderer, scene);
  addSun(scene);
  return { renderer, scene, camera };
}
