import { byId, element, richText } from './dom.js';
import { createIcon } from './icons.js';
import { RESULT, stepIcon, stepTitle, TEXTS } from '../domain/wording.js';

const MOST_CELLS = 40;
const WORD_DELAY = 34;
const CELL_CLASSES = { x: 'wrong', '-': 'missing', o: '' };

const trimmed = (text) => text.replace(/^\n+|\s+$/g, '');

function outcome(isGood, text) {
  return element(
    'div',
    { class: `outcome ${isGood ? 'good' : 'bad'}` },
    createIcon(isGood ? 'ok' : 'bad'),
    element('span', {}, richText(text)),
  );
}

function byteCells(bytes) {
  const count = Math.min(bytes.length, MOST_CELLS);
  const cells = Array.from({ length: count }, (_, i) => {
    const from = Math.floor((i * bytes.length) / count);
    const group = bytes.slice(from, Math.floor(((i + 1) * bytes.length) / count));
    const worst = ['x', '-'].find((byte) => group.includes(byte)) || 'o';
    return element('i', { class: CELL_CLASSES[worst] });
  });
  const correct = [...bytes].filter((byte) => byte === 'o').length;
  const label = `${correct} octets corrects sur ${bytes.length}`;
  return element('div', { class: 'cells', role: 'img', 'aria-label': label }, cells);
}

function difference({ old, new: replacement }) {
  const removed = trimmed(old).split('\n');
  const added = replacement.trim() ? trimmed(replacement).split('\n') : [];
  return element(
    'pre',
    {},
    removed.map((line) => element('del', {}, `- ${line}`)),
    added.map((line) => element('ins', {}, `+ ${line}`)),
  );
}

function evidenceOf(step, problem) {
  if (step.k === 'exp') {
    const cells = step.e === 'second_checker' ? byteCells(problem.bytes) : null;
    return [cells, outcome(!step.bad, step.t)];
  }
  if (step.k === 'test') {
    const [correct, length] = step.n || [0, 0];
    const cells = step.n ? byteCells('o'.repeat(correct) + '-'.repeat(Math.max(0, length - correct))) : null;
    return [cells, outcome(!step.bad, step.t)];
  }
  if (step.k === 'patch') return [step.ok ? null : difference(step), outcome(step.ok, step.t)];
  return [];
}

export function createThread(reduceMotion) {
  const thread = byId('thread');
  const behavior = reduceMotion ? 'auto' : 'smooth';
  let followsEnd = true;

  thread.addEventListener('scroll', () => {
    followsEnd = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 90;
  });

  function scrollDown() {
    if (followsEnd) thread.scrollTo({ top: thread.scrollHeight, behavior });
  }

  function put(node) {
    thread.append(node);
    scrollDown();
    return node;
  }

  const waiting = element('div', { class: 'waiting' }, element('div', { class: 'orb' }, element('i')), element('span'));

  return {
    open(text) {
      thread.replaceChildren();
      followsEnd = true;
      put(element('div', { class: 'question' }, text));
    },
    addNote: (text) => put(element('p', { class: 'recognized' }, text)),
    addFooter: (text) => put(element('p', { class: 'footer' }, text)),
    addError: (text) => put(outcome(false, text)),
    addChoices: (text, choices) => {
      put(element('div', {}, element('p', { class: 'hint' }, text), element('div', { class: 'choices' }, choices)));
    },
    showWaiting(text) {
      waiting.lastElementChild.textContent = text;
      put(waiting);
    },
    hideWaiting: () => waiting.remove(),
    addStep(step) {
      const heading = element('h2', {}, richText(stepTitle(step)));
      const thought = element('p');
      const body = element('div', {}, heading, thought);
      const row = put(
        element('div', { class: 'step now' }, element('div', { class: 'tile' }, createIcon(stepIcon(step))), body),
      );
      return {
        async write(text, pause, isCurrent) {
          const words = text.split(/(\s+)/);
          for (let i = 1; i <= words.length && !reduceMotion && isCurrent(); i += 2) {
            thought.replaceChildren(...richText(words.slice(0, i).join('')));
            if (i % 12 === 1) scrollDown();
            await pause(WORD_DELAY);
          }
          thought.replaceChildren(...richText(text));
          scrollDown();
        },
        refreshTitle: (latest) => heading.replaceChildren(...richText(stepTitle(latest))),
        conclude(problem) {
          body.append(...evidenceOf(step, problem).filter(Boolean));
          row.classList.remove('now');
          scrollDown();
        },
      };
    },
    addResult(result, steps, model) {
      const accusation = steps.findLast((step) => step.k === 'accuse');
      const repair = steps.findLast((step) => step.k === 'patch' && step.ok);
      followsEnd = true;
      const title = element(
        'div',
        {},
        element('h2', {}, RESULT.headline(result)),
        element('small', {}, RESULT.certainty(result)),
      );
      const card = put(
        element(
          'section',
          { class: 'result' },
          element('div', { class: 'top' }, element('div', { class: 'big' }, createIcon(result.said)), title),
          element('p', {}, richText(accusation ? accusation.w : '')),
          repair ? difference(repair) : null,
          outcome(result.right, RESULT.verdict(result)),
          outcome(result.fixed && result.right, RESULT.repair(result)),
        ),
      );
      put(element('p', { class: 'footer' }, RESULT.origin(result, model)));
      requestAnimationFrame(() => thread.scrollTo({ top: card.offsetTop - 26, behavior }));
    },
    interrupt() {
      waiting.remove();
      thread.querySelectorAll('.now').forEach((node) => node.classList.remove('now'));
      put(element('p', { class: 'footer' }, TEXTS.stopped));
    },
  };
}
