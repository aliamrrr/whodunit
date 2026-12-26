export const BLOCK_ICONS = ['dma', 'uart', 'spi'];
export const BLOCK_NAMES = ['Copie mémoire DMA', 'Liaison UART', 'Lecture flash SPI'];

const LAYERS = { chip: 'la puce', firmware: 'le firmware', datasheet: 'la datasheet', test: 'le test' };

const EXPERIMENTS = {
  second_checker: 'Vérifie les données avec un autre outil',
  register_trace: 'Trace chaque accès aux registres',
  datasheet_probe: 'Compare la puce à sa datasheet',
  simple_input: 'Essaie le cas le plus simple',
  slow_motion: 'Ralentit le firmware',
  signal_count: 'Compte les signaux dans la puce',
  other_data: 'Essaie trois autres entrées',
  feed_checker: 'Donne une réponse parfaite au test',
};

const PARITIES = { none: 'sans parité', even: 'parité paire', odd: 'parité impaire' };

const SETTINGS = {
  length: (value) => `${value} octets`,
  source_offset: (value) => `source décalée de ${value}`,
  destination_offset: (value) => `destination décalée de ${value}`,
  interrupt: (value) => (value ? 'interruption' : 'polling'),
  two_copies: (value) => (value ? 'deux copies' : 'une seule copie'),
  clocks_per_bit: (value) => `${value} cycles par bit`,
  parity: (value) => PARITIES[value] || value,
  clock_divider: (value) => `diviseur ${value}`,
  flash_address: (value) => `adresse ${value}`,
  slow_firmware: () => 'firmware ralenti',
};

const percent = (value) => `${Math.round(value * 100)} %`;
const quoted = (name) => `\`${name}\``;

export const layerName = (layer) => LAYERS[layer] || layer;

function readingTitle(files) {
  const names = files.map(quoted);
  if (names.length === 1) return `Lit ${names[0]}`;
  return `Lit ${names.slice(0, -1).join(', ')} et ${names.at(-1)}`;
}

function testTitle(settings) {
  const described = Object.entries(settings || {}).map(([key, value]) =>
    SETTINGS[key] ? SETTINGS[key](value) : `${key} ${value}`,
  );
  return described.length ? `Lance son propre essai : ${described.join(', ')}` : 'Lance son propre essai';
}

const TITLES = {
  read: (step) => readingTitle(step.t),
  exp: (step) => EXPERIMENTS[step.e],
  test: (step) => testTitle(step.a),
  object: () => 'Un second agent doute',
  accuse: (step) => `Accuse ${layerName(step.l)}, sûr à ${percent(step.c)}`,
  patch: (step) => `Corrige ${quoted(step.f)}`,
};

const SHORT_TITLES = {
  exp: (step) => EXPERIMENTS[step.e],
  test: () => 'Son propre essai',
  object: () => 'Pas encore convaincu',
  accuse: (step) => `Accusé : ${layerName(step.l)}`,
  patch: (step) => `Correction de ${step.f}`,
};

const ICONS = { exp: (step) => step.e, test: () => 'own' };

export const stepTitle = (step) => TITLES[step.k](step);
export const shortTitle = (step) => (SHORT_TITLES[step.k] ? SHORT_TITLES[step.k](step) : '');
export const stepIcon = (step) => (ICONS[step.k] ? ICONS[step.k](step) : step.k);

export const RESULT = {
  headline: (result) => (result.right ? `C'est ${layerName(result.said)}` : `Mistral accuse ${layerName(result.said)}`),
  certainty: (result) => `Sûr à ${percent(result.sure)}`,
  verdict: (result) =>
    result.right
      ? `Vérifié : la panne était bien dans ${layerName(result.layer)}.`
      : `Raté : la vraie panne était dans ${layerName(result.layer)}.`,
  repair(result) {
    if (!result.fixed) return 'Pas réparé : aucune de ses corrections ne passe le test.';
    if (result.right) return 'Réparé : le test passe, et les autres essais aussi.';
    return 'Sa correction fait passer le test, mais elle modifie la mauvaise pièce.';
  },
  origin: (result, model) =>
    result.live
      ? `Enquête en direct avec ${model}, ${result.sec} secondes.`
      : `Vraie enquête de mistral-5-nano sur ce problème, enregistrée le 24 décembre 2026. Il lui a fallu ${result.sec} secondes.`,
};

export const TEXTS = {
  reproducing: 'Reproduit le problème sur la carte',
  thinking: 'Mistral réfléchit',
  stopped: 'Enquête arrêtée.',
  severalMatches: 'Plusieurs problèmes ressemblent à ça. Lequel est le tien ?',
  noMatch:
    'Je ne reconnais pas ce problème. Je sais enquêter sur les copies DMA, la liaison UART et la flash SPI, par exemple :',
  recognized: (text) => `Problème reconnu : ${text}`,
  notLoaded: "Les enquêtes n'ont pas pu être chargées. Recharge la page.",
  start: "Lancer l'enquête",
  stop: "Arrêter l'enquête",
};

export const SUGGESTIONS = [
  { problem: 14, text: 'La copie DMA se bloque parfois' },
  { problem: 36, text: "L'UART n'envoie rien" },
  { problem: 37, text: 'La flash rapide répond faux' },
];
