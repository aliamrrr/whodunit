import { byId, element } from './dom.js';
import { createIcon } from './icons.js';
import { BLOCK_ICONS, BLOCK_NAMES, SUGGESTIONS, TEXTS } from '../domain/wording.js';

const TALLEST_INPUT = 140;
const SHORTEST_INPUT = 44;

export function problemButton(problem, text = problem.text) {
  return element(
    'button',
    { type: 'button', 'data-problem': problem.n },
    createIcon(BLOCK_ICONS[problem.per]),
    element('span', {}, text),
  );
}

export function createBar({ onAsk, onChoose, onStop, onPace }) {
  const [form, input, send, more, list, pace, paces] = ['bar', 'question', 'send', 'more', 'list', 'pace', 'paces'].map(
    byId,
  );
  let busy = false;

  more.append(createIcon('plus'));
  send.append(createIcon('up'));
  pace.append(createIcon('down'));
  paces.querySelectorAll('button').forEach((button) => button.append(createIcon('ok')));

  function resizeInput() {
    input.style.height = `${SHORTEST_INPUT}px`;
    input.style.height = `${Math.min(TALLEST_INPUT, input.scrollHeight)}px`;
    send.disabled = !busy && !input.value.trim();
  }

  function closeMenus() {
    list.hidden = paces.hidden = true;
    more.setAttribute('aria-expanded', 'false');
    pace.setAttribute('aria-expanded', 'false');
  }

  function toggleMenu(menu, button) {
    const opens = menu.hidden;
    closeMenus();
    menu.hidden = !opens;
    button.setAttribute('aria-expanded', String(opens));
    if (opens) menu.querySelector('button')?.focus({ preventScroll: true });
  }

  function choosePace(event) {
    const chosen = event.target.closest('button');
    if (!chosen) return;
    paces.querySelectorAll('button').forEach((button) => {
      button.setAttribute('aria-checked', String(button === chosen));
    });
    pace.firstElementChild.textContent = chosen.dataset.name;
    closeMenus();
    pace.focus();
    onPace(Number(chosen.dataset.pace));
  }

  more.addEventListener('click', () => toggleMenu(list, more));
  pace.addEventListener('click', () => toggleMenu(paces, pace));
  paces.addEventListener('click', choosePace);
  input.addEventListener('input', resizeInput);
  input.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    if (!busy) onAsk(input.value);
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (busy) onStop();
    else onAsk(input.value);
  });
  document.addEventListener('click', (event) => {
    const chosen = event.target.closest('[data-problem]');
    if (chosen) onChoose(Number(chosen.dataset.problem));
    else if (!event.target.closest('.menu,#more,#pace')) closeMenus();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeMenus();
  });

  return {
    clear() {
      closeMenus();
      input.value = '';
      resizeInput();
      if (window.matchMedia('(pointer:coarse)').matches) input.blur();
    },
    setBusy(value) {
      busy = value;
      document.body.classList.toggle('busy', busy);
      send.replaceChildren(createIcon(busy ? 'stop' : 'up'));
      send.setAttribute('aria-label', busy ? TEXTS.stop : TEXTS.start);
      resizeInput();
    },
    showProblems(problems) {
      const sections = BLOCK_NAMES.flatMap((name, block) => [
        element('h3', {}, name),
        ...problems.filter(({ per }) => per === block).map((problem) => problemButton(problem)),
      ]);
      list.replaceChildren(...sections);
      const suggestions = SUGGESTIONS.map(({ problem, text }) => problemButton(problems[problem - 1], text));
      byId('suggestions').replaceChildren(...suggestions);
    },
    showLoadingError() {
      byId('suggestions').textContent = TEXTS.notLoaded;
    },
  };
}
