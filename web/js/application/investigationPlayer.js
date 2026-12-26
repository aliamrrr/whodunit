import { SUGGESTIONS, TEXTS } from '../domain/wording.js';

const PAUSES = {
  beforeFailure: 500,
  firstStep: 900,
  nextStep: 700,
  afterStep: 650,
  afterObjection: 900,
  noBoard: 1200,
};

export function createPlayer({
  board,
  thread,
  bar,
  match,
  problems,
  startInvestigation,
  model,
  problemButton,
  onOpen,
}) {
  let current = 0;
  let speed = 1;
  let investigation = null;

  const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds / speed));

  function abandon() {
    investigation?.stop();
    investigation = null;
    current += 1;
    return current;
  }

  function askWhichProblem(close) {
    const shown = close.length ? close : SUGGESTIONS.map(({ problem }) => problems[problem - 1]);
    board.reset(null);
    bar.setBusy(false);
    thread.addChoices(
      close.length ? TEXTS.severalMatches : TEXTS.noMatch,
      shown.map((problem) => problemButton(problem)),
    );
  }

  async function playStep(step, problem, isCurrent) {
    const row = thread.addStep(step);
    await Promise.all([row.write(step.w || '', pause, isCurrent), board.play(step)]);
    if (!isCurrent()) return row;
    row.conclude(problem);
    await pause(step.k === 'object' ? PAUSES.afterObjection : PAUSES.afterStep);
    return row;
  }

  async function playSteps(problem, isCurrent) {
    for (let i = 0; ; i++) {
      const delay = model ? 0 : i ? PAUSES.nextStep : PAUSES.firstStep;
      thread.showWaiting(TEXTS.thinking);
      await Promise.all([investigation.waitForStep(i), pause(delay)]);
      if (!isCurrent()) return;
      thread.hideWaiting();
      if (investigation.error || i >= investigation.steps.length) return;
      const row = await playStep(investigation.steps[i], problem, isCurrent);
      if (!isCurrent()) return;
      if (investigation.steps[i].k === 'read') row.refreshTitle(investigation.steps[i]);
    }
  }

  async function investigate(problem, text) {
    const job = abandon();
    const isCurrent = () => job === current;
    bar.clear();
    thread.open(text);
    onOpen();
    const { best, close } = problem ? { best: problem, close: [] } : match(text);
    if (!best) {
      askWhichProblem(close);
      return;
    }
    bar.setBusy(true);
    if (best.text !== text) thread.addNote(TEXTS.recognized(best.text));
    board.reset(best);
    thread.showWaiting(TEXTS.reproducing);
    await pause(PAUSES.beforeFailure);
    await board.reproduce();
    if (!isCurrent()) return;
    investigation = startInvestigation(best, text);
    await playSteps(best, isCurrent);
    if (!isCurrent()) return;
    board.settle();
    if (investigation.error) thread.addError(investigation.error);
    else thread.addResult(investigation.result, investigation.steps, model);
    bar.setBusy(false);
  }

  return {
    ask: (text) => text.trim() && investigate(null, text.trim()),
    choose: (number) => investigate(problems[number - 1], problems[number - 1].text),
    stop() {
      abandon();
      board.settle();
      bar.setBusy(false);
      thread.interrupt();
    },
    setSpeed(value) {
      speed = value;
      board.setSpeed(value);
    },
  };
}
