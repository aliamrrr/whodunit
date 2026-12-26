# Whodunit

**Des agents IA qui trouvent quelle couche d'un ordinateur ment, puis la réparent.**

![Vue d'ensemble](docs/images/overview.svg)

Un test échoue sur un petit ordinateur RISC-V. La panne est dans la puce, le firmware, la datasheet ou le test lui-même. Whodunit fabrique ces cas en simulation, avec du vrai SystemVerilog et du vrai C. Trois agents Mistral enquêtent ensuite comme des ingénieurs : ils lisent le code, lancent des expériences, accusent une couche, puis écrivent un correctif qui est compilé et testé.

## Résultats

| Cas | Code de la puce | Bonne couche | Trouvée et réparée |
|---|---|---|---|
| 50 cas de démonstration, un par panne, cette version, 25 décembre 2026 | lisible | **100 %** | **98 %** |
| 36 cas scellés sur 18 pannes, première version, 24 décembre 2026 | lisible | **97 %** | 89 % |
| Les mêmes 36 cas scellés | caché | **97 %** | 67 % |

Les cas de démonstration ont servi à améliorer les outils : les lignes « scellés » sont donc la mesure honnête. Une puce fermée ne se corrige pas, d'où les 67 %.

Un cas prend environ 30 secondes et coûte moins d'un demi-centime.

## Démarrer

Ubuntu 24.04, deux cœurs, pas de carte graphique, moins de 500 Mo.

```sh
sudo apt-get install verilator clang lld llvm make git ccache python3-venv
make setup
make install
make serve
```

Ouvre http://127.0.0.1:8000 et décris un problème avec tes mots. Une carte 3D montre où se passe chaque expérience, pendant que le raisonnement s'affiche à côté.

Sans clé, la page rejoue 50 enquêtes enregistrées. Pour des enquêtes en direct, mets ta clé Mistral dans `.env`, le seul endroit où elle est nécessaire.

## Architecture

![Architecture hexagonale](docs/images/hexagon.svg)

Les règles sont au centre et ne connaissent aucun outil. Verilator, Clang, Mistral et LangGraph sont des adaptateurs branchés sur des ports. Un test échoue si un import franchit une frontière.

## Documentation

| Document | Pour |
|---|---|
| [Usage](docs/usage.md) | Installer, lancer, changer un réglage |
| [Architecture](docs/architecture.md) | Comprendre le code et remplacer une pièce |
| [Agents](docs/agents.md) | Voir comment les agents raisonnent et comment ils ont été mesurés |
| [Matériel](docs/hardware.md) | Explorer la puce, les registres et les 50 pannes |
| [Revue de sécurité](docs/security-review.md) | Lire les failles trouvées et leurs corrections |

La documentation détaillée est en anglais.
