import { BOARD, COLORS, linearColor, vector } from './stage.js';
import { CHIP, FLASH, HEADER, MEMORY } from './layout.js';
import { PLACES } from './effects.js';
import { RESTING_LOOK } from './engine.js';
import { INSTRUMENT, worstByte } from './instrument.js';
import { PAPER } from './paper.js';

const MOST_ITEMS = 26;
const LONGEST_FLOW = 12000;
const SCREEN = { good: '#30d158', bad: '#ff453a', idle: '#9ba1ab' };
const BLOCKS = ['dma', 'uart', 'spi'];
const DESTINATIONS = ['firmware', 'header', 'chip'];
const OWNERS = {
  'driver.c': 'firmware',
  'regs_gen.h': 'firmware',
  'board.h': 'firmware',
  'datasheet.json': 'datasheet',
  'test.c': 'test',
  'test_setup.json': 'test',
};
const PROBE_TARGETS = {
  chip: [CHIP.x - 0.9, 0.05, CHIP.z + 1.42],
  firmware: [MEMORY.x + 0.95, 0.05, MEMORY.z + 0.3],
  flash: [FLASH.x + 0.55, 0.05, FLASH.z + 0.38],
  header: [HEADER.x - 0.127, 0.84, -0.762],
  datasheet: [PAPER.x + 0.6, BOARD.floor + 0.06, PAPER.z + 0.4],
  test: [INSTRUMENT.x, 0.05, INSTRUMENT.z],
};

const ownerOf = (file) => OWNERS[file] || 'chip';
const bytesOf = (length, correct) => 'o'.repeat(Math.max(0, correct)) + 'x'.repeat(Math.max(0, length - correct));

export function createChoreography({ engine, tag, reduceMotion, parts, readIcon }) {
  const { halos, ribbons, probe, leds, screen, roads } = parts;
  let peripheral = 0;
  let bytes = '';

  const wait = (milliseconds) => new Promise((done) => setTimeout(done, milliseconds / engine.getSpeed()));
  const destination = () => DESTINATIONS[peripheral];
  const block = () => BLOCKS[peripheral];

  function light(place, color) {
    halos[place].light(color);
    engine.wake();
  }

  function dim() {
    Object.values(halos).forEach((halo) => halo.dim());
    ribbons.forEach((ribbon) => ribbon.light(0));
    engine.showSilicon(0);
    engine.lookAt(RESTING_LOOK, 1);
  }

  function look(place, zoom = 1.22, amount = 0.42) {
    const { x, z } = PLACES[place];
    const share = amount * 0.7;
    const target = { x: RESTING_LOOK.x + (x - RESTING_LOOK.x) * share, y: RESTING_LOOK.y, z: z * share };
    engine.lookAt(target, 1 + (zoom - 1) * 0.55);
  }

  function label(place, content, tone = '') {
    const { x, y, z, depth, height } = PLACES[place];
    const back = { test: 0.48, datasheet: 0 }[place] ?? 0.1;
    const bubble = document.createElement('span');
    bubble.append(...[content].flat());
    tag.replaceChildren(bubble);
    tag.className = `tag on ${tone}`;
    engine.pinTag(vector(x, y + height + (place === 'chip' ? 0.15 : 0.1), z - depth * back));
  }

  function hideLabel() {
    engine.pinTag(null);
    tag.className = 'tag';
  }

  function measure(place) {
    probe.pointAt(...PROBE_TARGETS[place]);
    engine.wake();
  }

  function lift() {
    probe.lift();
    engine.wake();
  }

  function show(text, color, shownBytes = '') {
    screen.show(text, color, shownBytes);
    engine.drawScreen();
  }

  const showFailure = () => show('ÉCHEC', SCREEN.bad, bytes);

  function flow(data, { speed = 6, gap = 0.1, along = roads[block()], ribbon = true } = {}) {
    if (reduceMotion || !data) return Promise.resolve();
    const count = Math.min(data.length, MOST_ITEMS);
    const items = Array.from({ length: count }, (_, i) => {
      const from = Math.floor((i * data.length) / count);
      const to = Math.max(from + 1, Math.floor(((i + 1) * data.length) / count));
      const byte = worstByte(data.slice(from, to));
      return {
        road: along[i % along.length],
        color: linearColor(byte === 'o' ? 0x39a9ff : 0xff5247),
        stop: byte === '-' ? 0.5 : 0,
      };
    });
    const lines = ribbons[peripheral];
    if (ribbon) lines.light(0.5);
    const finished = new Promise((done) => {
      const finish = () => {
        if (ribbon) lines.light(0);
        done();
      };
      engine.startFlow({ items, gap, speed, finish }, count * gap + along[0].length / speed);
    });
    return Promise.race([wait(LONGEST_FLOW), finished]);
  }

  function introduce(place, name, zoom) {
    light(place, COLORS.blue);
    look(place, zoom);
    label(place, name());
  }

  const experiments = {
    async second_checker(step, name) {
      introduce(destination(), name);
      measure(destination());
      await wait(700);
      await flow(bytes);
    },
    async register_trace(step, name) {
      introduce('chip', name, 1.3);
      measure('chip');
      engine.showSilicon(1, block());
      await wait(800);
      await flow('o'.repeat(12), { gap: 0.16, along: roads.dma.slice(0, 2), ribbon: false });
    },
    async datasheet_probe(step, name) {
      introduce('datasheet', name, 1.05);
      halos.datasheet.startScan();
      await wait(1100);
      introduce('chip', name, 1.25);
      measure('chip');
      engine.showSilicon(1, block());
      await wait(700);
      const count = Math.min(bytes.length, 8) || 8;
      await flow(bytesOf(count, step.bad ? 0 : count));
    },
    async simple_input(step, name) {
      introduce(destination(), name, 1.15);
      await flow(step.bad ? 'xxxxx' : 'ooooo', { gap: 0.3 });
    },
    async slow_motion(step, name) {
      introduce(destination(), name, 1.15);
      await flow(step.bad ? bytes.slice(0, 7) : 'ooooooo', { speed: 2.6, gap: 0.42 });
    },
    async signal_count(step, name) {
      introduce('chip', name, 1.4);
      engine.showSilicon(1, block());
      measure('chip');
      await wait(700);
      await flow(bytes);
    },
    async other_data(step, name) {
      introduce(destination(), name, 1.15);
      const failures = Number.parseInt(step.t, 10) || 0;
      for (let i = 0; i < 3; i++) {
        label(destination(), `Essai ${i + 1} sur 3`);
        await flow(i < failures ? 'ooxoxx' : 'oooooo', { speed: 9, gap: 0.08 });
      }
    },
    async feed_checker(step, name) {
      introduce('test', name, 1.12);
      await wait(400);
      await flow('o'.repeat(12), { speed: 4, gap: 0.13, along: roads.cables, ribbon: false });
      show(step.bad ? 'REFUSÉ' : 'ACCEPTÉ', step.bad ? SCREEN.bad : SCREEN.good);
    },
  };

  const scenes = {
    async read(step) {
      lift();
      const owners = [...new Set(step.t.map(ownerOf))];
      for (const owner of owners) {
        dim();
        light(owner, COLORS.blue);
        halos[owner].startScan();
        look(owner, 1.18, 0.3);
        label(owner, [readIcon(), step.t.filter((file) => ownerOf(file) === owner).join(', ')]);
        if (owner === 'chip') engine.showSilicon(0.8);
        await wait(1250);
      }
    },
    async exp(step, name) {
      await experiments[step.e]?.(step, name);
    },
    async test(step, name) {
      introduce(destination(), name, 1.15);
      measure(destination());
      await wait(600);
      const [correct, length] = step.n || [0, bytes.length];
      const result = bytesOf(length, correct);
      await flow(result);
      show(step.bad ? 'ÉCHEC' : 'OK', step.bad ? SCREEN.bad : SCREEN.good, result);
    },
    async object(step, name) {
      lift();
      label(destination(), name());
      await wait(700);
    },
    async accuse(step, name) {
      lift();
      if (step.l === 'chip') engine.showSilicon(0.9);
      light(step.l, COLORS.red);
      look(step.l, 1.22, 0.4);
      label(step.l, name(), 'bad');
      await wait(1300);
    },
    async patch(step, name) {
      const owner = ownerOf(step.f);
      lift();
      light(owner, COLORS.blue);
      halos[owner].startScan();
      look(owner, 1.18, 0.3);
      label(owner, name());
      await wait(1200);
      label(destination(), 'Nouvel essai');
      look(destination(), 1.1, 0.25);
      const repaired = 'o'.repeat(bytes.length || 8);
      await flow(step.ok ? repaired : bytes);
      if (!step.ok) {
        showFailure();
        return;
      }
      show('OK', SCREEN.good, repaired);
      leds.error.emissiveIntensity = 0;
      light(owner, COLORS.green);
    },
  };

  return {
    reset(problem) {
      peripheral = problem ? problem.per : 0;
      bytes = problem ? problem.bytes : '';
      engine.stopFlows();
      dim();
      lift();
      hideLabel();
      leds.error.emissiveIntensity = problem ? 2.4 : 0;
      leds.activity.emissiveIntensity = 0;
      if (problem) showFailure();
      else show('PRÊT', SCREEN.idle);
    },
    settle() {
      dim();
      lift();
      hideLabel();
    },
    async reproduce() {
      label(destination(), 'Le problème, reproduit', 'bad');
      look(destination(), 1.1, 0.25);
      await flow(bytes, { speed: 6.5 });
      await wait(300);
    },
    async play(step, name) {
      dim();
      leds.activity.emissiveIntensity = 1.8;
      await scenes[step.k]?.(step, name);
      leds.activity.emissiveIntensity = 0;
      engine.wake();
    },
  };
}
