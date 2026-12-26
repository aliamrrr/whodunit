import { STOP_WORDS, SYNONYMS } from './vocabulary.js';

const BLOCK_WORDS = ['dma', 'uart', 'flash'];
const OTHER_BLOCK_PENALTY = 0.35;
const CLOSE = { score: 0.28, weight: 2.4 };
const CERTAIN = { weight: 4, strongWeight: 8, lead: 0.035 };

const withoutPlural = (word) => word.replace(/s$/, '');

function normalize(word) {
  const known = SYNONYMS[word] || SYNONYMS[withoutPlural(word)];
  if (known) return known;
  return /^\d+$/.test(word) ? word : withoutPlural(word).slice(0, 6);
}

function keywords(text) {
  return text
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((word) => word && !STOP_WORDS.has(word))
    .map(normalize);
}

export function createMatcher(problems) {
  const described = problems.map((problem) => ({
    problem,
    words: new Set([...keywords(problem.text), BLOCK_WORDS[problem.per]]),
  }));
  const occurrences = new Map();
  described.forEach(({ words }) => words.forEach((w) => occurrences.set(w, (occurrences.get(w) || 0) + 1)));
  const weightOf = (word) => {
    const count = occurrences.get(word);
    return count ? Math.log(1 + problems.length / count) : 0;
  };
  const totalWeight = (words) => [...words].reduce((sum, word) => sum + weightOf(word), 0);

  function rank(text) {
    const asked = new Set(keywords(text));
    const askedWeight = totalWeight(asked);
    if (!askedWeight) return [];
    const namesABlock = BLOCK_WORDS.some((word) => asked.has(word));
    return described
      .map(({ problem, words }) => {
        const weight = totalWeight([...words].filter((word) => asked.has(word)));
        const otherBlock = namesABlock && !asked.has(BLOCK_WORDS[problem.per]);
        const score = weight / Math.sqrt(askedWeight * totalWeight(words));
        return { problem, weight, score: otherBlock ? score * OTHER_BLOCK_PENALTY : score };
      })
      .sort((a, b) => b.score - a.score);
  }

  return function match(text) {
    const [first, second, ...others] = rank(text);
    if (!first || first.score <= CLOSE.score || first.weight <= CLOSE.weight) return { best: null, close: [] };
    const clearLead = first.score - second.score > CERTAIN.lead;
    const certain = first.weight > CERTAIN.weight && (first.weight > CERTAIN.strongWeight || clearLead);
    const close = [first, second, ...others].slice(0, 4).map(({ problem }) => problem);
    return { best: certain ? first.problem : null, close };
  };
}
