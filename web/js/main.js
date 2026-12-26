import { findLiveModel, startLiveInvestigation } from './adapters/liveInvestigation.js';
import { loadProblems, replayInvestigation } from './adapters/recordedInvestigation.js';
import { createPlayer } from './application/investigationPlayer.js';
import { createBoard } from './board/index.js';
import { createMatcher } from './domain/matching.js';
import { createBar, problemButton } from './ui/bar.js';
import { byId } from './ui/dom.js';
import { createIcon } from './ui/icons.js';
import { createThread } from './ui/thread.js';
import { fitBoard } from './ui/viewport.js';
import { shortTitle, stepIcon } from './domain/wording.js';

const reduceMotion = window.matchMedia('(prefers-reduced-motion:reduce)').matches;
const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

function createFallbackBoard() {
  byId('board').hidden = true;
  const nothing = () => {};
  const names = ['reset', 'settle', 'setSpeed', 'setFrame', 'resize'];
  return {
    ...Object.fromEntries(names.map((name) => [name, nothing])),
    reproduce: () => pause(300),
    play: () => pause(1200),
  };
}

function createBoardOrFallback() {
  try {
    return createBoard({
      canvas: byId('board'),
      tag: byId('tag'),
      reduceMotion,
      readIcon: () => createIcon('read'),
    });
  } catch (error) {
    console.warn('3D view unavailable', error);
    return createFallbackBoard();
  }
}

const scene = createBoardOrFallback();
const board = {
  ...scene,
  play: (step) => scene.play(step, () => [createIcon(stepIcon(step)), shortTitle(step)]),
};
const thread = createThread(reduceMotion);
let player = null;
const bar = createBar({
  onAsk: (text) => player?.ask(text),
  onChoose: (number) => player?.choose(number),
  onStop: () => player?.stop(),
  onPace: (speed) => player?.setSpeed(speed),
});
const fit = () => fitBoard(board);

window.addEventListener('resize', fit);
fit();

try {
  const [problems, model] = await Promise.all([loadProblems(), findLiveModel()]);
  bar.showProblems(problems);
  player = createPlayer({
    board,
    thread,
    bar,
    match: createMatcher(problems),
    problems,
    startInvestigation: model ? startLiveInvestigation : replayInvestigation,
    model,
    problemButton,
    onOpen() {
      document.body.classList.add('running');
      fit();
    },
  });
} catch (error) {
  console.error(error);
  bar.showLoadingError();
}
fit();
