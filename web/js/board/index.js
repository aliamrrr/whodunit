import { createRandom, createStage } from './stage.js';
import { createToolkit } from './toolkit.js';
import { addCircuit } from './circuit.js';
import { addParts } from './parts.js';
import { addSilicon } from './silicon.js';
import { addPaper } from './paper.js';
import { addInstrument } from './instrument.js';
import { addProbe } from './probe.js';
import { addGround, addHalos, addLights, addRibbons, createRoads } from './effects.js';
import { createEngine } from './engine.js';
import { addControls } from './controls.js';
import { createChoreography } from './choreography.js';

export function createBoard({ canvas, tag, reduceMotion, readIcon }) {
  const stage = createStage(canvas);
  const toolkit = createToolkit(stage.scene, createRandom(77));
  addCircuit(toolkit, stage.renderer);
  const { lid, marking, leds } = addParts(toolkit);
  const silicon = addSilicon(toolkit, { lid, marking });
  addPaper(toolkit);
  const { screen, cables, probeSocket } = addInstrument(toolkit);
  const probe = addProbe(toolkit, probeSocket);
  addGround(toolkit);
  const parts = {
    leds,
    silicon,
    screen,
    probe,
    halos: addHalos(stage.scene),
    lights: addLights(stage.scene),
    ribbons: addRibbons(stage.scene),
    roads: createRoads(cables),
  };
  const engine = createEngine({ stage, tag, reduceMotion, parts });
  const choreography = createChoreography({ engine, tag, reduceMotion, parts, readIcon });
  addControls(canvas, engine);
  choreography.reset(null);
  return {
    ...choreography,
    setSpeed: engine.setSpeed,
    setFrame: engine.setFrame,
    resize: () => engine.resize(canvas.clientWidth, canvas.clientHeight),
  };
}
