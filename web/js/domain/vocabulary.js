const GROUPS = {
  dma: 'copie copier copies copy copying memoire memory transfert transfer memcpy',
  uart: 'serie serial tx message messages trame frame baud',
  flash: 'spi lecture read reading eeprom',
  bloque: 'bloquer hang hangs stuck freeze freezes fige plante attend infini jamais never forever',
  octet: 'octets byte bytes',
  dernier: 'derniers last fin end',
  premier: 'first debut start',
  interruption: 'interrupt irq interrupts',
  polling: 'poll scrutation',
  parite: 'parity',
  impaire: 'odd',
  paire: 'even',
  aligne: 'alignee alignees aligned unaligned decale misaligned offset adresse adresses address',
  perd: 'manque manquant missing lost loses disparait drops tronque tronquees truncated incomplete',
  faux: 'fausse fausses fausse wrong corrompu corrompus corrupted illisible garbage melanges',
  lent: 'lente slow ralentis ralenti basse faible',
  rapide: 'fast grande high',
  envoie: 'envoi envoyer emet emis emettre sort send sends sent sending',
  recoit: 'recu recus recepteur receiver received receive arrive arrivent arrives',
  rejete: 'rejette rejetes rejected rejects refuse refusee',
  delai: 'timeout abandonne',
  fini: 'finie finit termine terminer terminee ended finishes done',
  plante: 'crash crashes',
  deux: 'two second deuxieme suite twice',
  zero: 'zeros',
  vide: 'empty rien nothing',
  test: 'tests checker',
  'memoire correcte': 'bonne parfaite juste correct perfect fine',
};

export const SYNONYMS = Object.fromEntries(
  Object.entries(GROUPS).flatMap(([word, others]) => others.split(' ').map((other) => [other, word])),
);

const IGNORED = [
  'le la les un une des de du et ou mais je ma mon mes ton ta que qui ne pas plus est sont a au',
  'aux en dans sur sous par pour avec sans ca il elle on ce cette ces se sa son ses meme tout',
  'toute tous des quand alors si the a an of in on my is are it and or but to with when only not',
  'does do i after vitesse speed marche marchent fonctionne works work veux faire comment pourquoi',
  'probleme problem mais',
];

export const STOP_WORDS = new Set(IGNORED.join(' ').split(' '));
