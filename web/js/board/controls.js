const KEYS = {
  ArrowLeft: [-0.15, 0],
  ArrowRight: [0.15, 0],
  ArrowUp: [0, 0.1],
  ArrowDown: [0, -0.1],
};

export function addControls(canvas, engine) {
  let last = null;
  canvas.addEventListener('pointerdown', (event) => {
    last = [event.clientX, event.clientY];
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener('pointermove', (event) => {
    if (!last) return;
    engine.rotate(-(event.clientX - last[0]) * 0.006, (event.clientY - last[1]) * 0.005);
    last = [event.clientX, event.clientY];
  });
  ['pointerup', 'pointercancel'].forEach((name) => canvas.addEventListener(name, () => (last = null)));
  canvas.addEventListener('keydown', (event) => {
    const rotation = KEYS[event.key];
    if (!rotation) return;
    event.preventDefault();
    engine.rotate(...rotation);
  });
}
