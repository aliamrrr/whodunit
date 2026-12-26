import { vector } from './stage.js';

const LONGEST_STEP = 0.2;
const SMALLEST_CHANGE = 0.0006;
const SLOW_FRAME = 0.042;
const LOWEST_RATIO = 0.8;
const WARM_UP = 3000;
const FADE_DISTANCE = 0.9;
const HIGHEST_VIEW = 1.45;
const LOWEST_VIEW = 0.25;
export const RESTING_LOOK = { x: 0.6, y: -0.2, z: -0.1 };

export function createEngine({ stage, tag, reduceMotion, parts }) {
  const { renderer, scene, camera } = stage;
  const { silicon, halos, ribbons, probe, lights, screen } = parts;
  const view = {
    turn: -0.27,
    turnTarget: -0.27,
    tilt: 0.86,
    tiltTarget: 0.86,
    zoom: 1,
    zoomTarget: 1,
    look: vector(RESTING_LOOK.x, RESTING_LOOK.y, RESTING_LOOK.z),
    lookTarget: vector(RESTING_LOOK.x, RESTING_LOOK.y, RESTING_LOOK.z),
    frame: null,
    frameTarget: null,
    transparency: 0,
    transparencyTarget: 0,
  };
  const position = vector();
  const projected = vector();
  let size = [0, 0];
  let speed = 1;
  let flows = [];
  let zoneIsActive = false;
  let tagPosition = null;
  let screenSeconds = 0;
  let screenPhase = 0;
  let framesToDraw = 3;
  let request = 0;
  let lastTime = 0;
  let averageStep = 0.016;
  let pixelRatio = Math.min(window.devicePixelRatio, 2);
  let shadowsAreStale = true;

  function wake(frames = 3) {
    framesToDraw = Math.max(framesToDraw, frames);
    if (request) return;
    lastTime = performance.now();
    request = requestAnimationFrame(tick);
  }

  function createGlide(seconds, onChange) {
    return (object, key, target, rate) => {
      const value = object[key];
      const close = reduceMotion || Math.abs(target - value) < SMALLEST_CHANGE;
      const next = close ? target : value + (target - value) * (1 - Math.exp(-seconds * rate));
      if (next === value) return false;
      object[key] = next;
      onChange();
      return true;
    };
  }

  function moveCamera(glide) {
    glide(view, 'turn', view.turnTarget, 5);
    glide(view, 'tilt', view.tiltTarget, 5);
    glide(view, 'zoom', view.zoomTarget, 3);
    ['x', 'y', 'z'].forEach((axis) => glide(view.look, axis, view.lookTarget[axis], 3));
    if (!view.frameTarget) return;
    view.frame = view.frame || { ...view.frameTarget };
    ['x', 'y', 'w', 'h'].forEach((key) => glide(view.frame, key, view.frameTarget[key], 4.5));
  }

  function moveFlow(flow, seconds, used) {
    flow.time += seconds;
    let alive = false;
    flow.items.forEach((item, i) => {
      const distance = (flow.time - i * flow.gap) * flow.speed;
      const end = item.stop ? item.road.length * item.stop : item.road.length;
      if (distance > end + (item.stop ? FADE_DISTANCE : 0)) return;
      alive = true;
      if (distance < 0 || used.count >= lights.count) return;
      item.road.place(Math.min(distance, end), position);
      const fadeOut = item.stop ? (end + FADE_DISTANCE - distance) * 1.4 : (end - distance) * 2.2 + 0.1;
      lights.show(used.count++, position, item.color, Math.min(1, distance * 2.2, fadeOut));
    });
    if (!alive) flow.finish();
    return alive;
  }

  function placeCamera() {
    const [width, height] = size;
    const frame = view.frame || { x: 0, y: 0, w: width, h: height };
    const tangent = Math.tan((camera.fov * Math.PI) / 360);
    const isSmall = frame.w < 600;
    const forWidth = ((isSmall ? 15.5 : 19.8) * height) / (2 * tangent * frame.w);
    const forHeight = ((isSmall ? 9 : 10.6) * height) / (2 * tangent * frame.h);
    const distance = Math.max(forWidth, forHeight) / view.zoom;
    const across = distance * Math.cos(view.tilt);
    camera.position.set(
      view.look.x + across * Math.sin(view.turn),
      view.look.y + distance * Math.sin(view.tilt),
      view.look.z + across * Math.cos(view.turn),
    );
    camera.lookAt(view.look);
    const shiftX = width / 2 - (frame.x + frame.w / 2);
    const shiftY = height / 2 - (frame.y + frame.h / 2);
    camera.setViewOffset(width, height, shiftX, shiftY, width, height);
  }

  function placeTag() {
    if (!tagPosition) return;
    projected.copy(tagPosition).project(camera);
    const x = ((projected.x + 1) / 2) * size[0];
    const y = ((1 - projected.y) / 2) * size[1];
    const frame = view.frame || { x: 0, w: size[0] };
    const half = tag.offsetWidth / 2 + 8;
    const kept = Math.max(frame.x + half, Math.min(frame.x + frame.w - half, x));
    tag.style.transform = `translate(${kept}px,${Math.max(58, y)}px)`;
    tag.style.setProperty('--dx', `${x - kept}px`);
  }

  function lowerQualityOnSlowComputers(step, now) {
    if (step >= 1) return;
    averageStep = averageStep * 0.9 + step * 0.1;
    if (averageStep <= SLOW_FRAME || pixelRatio <= LOWEST_RATIO || now <= WARM_UP) return;
    pixelRatio = Math.max(LOWEST_RATIO, pixelRatio * 0.75);
    averageStep = 0.016;
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(...size, false);
    framesToDraw = 2;
  }

  function draw(step, now) {
    framesToDraw--;
    placeCamera();
    if (shadowsAreStale) {
      renderer.shadowMap.needsUpdate = true;
      shadowsAreStale = false;
    }
    renderer.render(scene, camera);
    placeTag();
    lowerQualityOnSlowComputers(step, now);
    wake(0);
  }

  function tick(now) {
    request = 0;
    const step = (now - lastTime) / 1000;
    const seconds = Math.min(LONGEST_STEP, step);
    const storySeconds = seconds * speed;
    lastTime = now;
    let busy = false;
    const keepGoing = () => (busy = true);
    const glide = createGlide(seconds, keepGoing);
    moveCamera(glide);
    if (glide(view, 'transparency', view.transparencyTarget, 4)) {
      silicon.setTransparency(view.transparency);
      shadowsAreStale = true;
    }
    silicon.setActivity(zoneIsActive ? 0.5 + 0.22 * Math.sin(now / 170) : 0);
    if (zoneIsActive) keepGoing();
    Object.values(halos).forEach((halo) => halo.move(glide, storySeconds) && keepGoing());
    ribbons.forEach((ribbon) => ribbon.move(glide));
    if (probe.move(glide)) shadowsAreStale = true;
    const used = { count: 0 };
    flows = flows.filter((flow) => moveFlow(flow, storySeconds, used));
    if (flows.length) keepGoing();
    lights.hideFrom(used.count);
    if (screenSeconds > 0) {
      screenSeconds -= storySeconds;
      screenPhase += storySeconds * 14;
      screen.draw(screenPhase);
      keepGoing();
    }
    if (busy || framesToDraw > 0) draw(step, now);
  }

  return {
    wake,
    setSpeed: (value) => (speed = value),
    getSpeed: () => speed,
    lookAt(target, zoom) {
      view.lookTarget.set(target.x, target.y, target.z);
      view.zoomTarget = zoom;
      wake();
    },
    rotate(turn, tilt) {
      view.turnTarget += turn;
      view.tiltTarget = Math.max(LOWEST_VIEW, Math.min(HIGHEST_VIEW, view.tiltTarget + tilt));
      wake();
    },
    showSilicon(transparency, zone = null) {
      view.transparencyTarget = transparency;
      zoneIsActive = Boolean(zone);
      if (zone) silicon.selectZone(zone);
      wake();
    },
    startFlow(flow, screenTime) {
      screenSeconds = Math.max(screenSeconds, screenTime);
      flows.push({ time: 0, ...flow });
      wake();
    },
    stopFlows() {
      flows.forEach((flow) => flow.finish());
      flows = [];
    },
    drawScreen() {
      screen.draw(screenPhase);
      wake();
    },
    pinTag(place) {
      tagPosition = place;
      wake();
    },
    setFrame(frame) {
      view.frameTarget = frame;
      wake();
    },
    resize(width, height) {
      if (!width || !height || (width === size[0] && height === size[1])) return;
      size = [width, height];
      renderer.setPixelRatio(pixelRatio);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      view.frame = null;
      wake();
    },
  };
}
