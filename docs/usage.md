# Using Whodunit

## Install

Ubuntu 24.04, two processor cores, no graphics card. The whole folder stays under 500 MB.

```sh
sudo apt-get install verilator clang lld llvm make git ccache python3-venv
make setup
make install
make check
```

`make setup` fetches the Ibex core at a pinned commit and compiles the board. `make install` creates `.venv` from a locked list of packages and creates `.env`. `make check` runs 2,700 tests on the healthy board.

## Add your Mistral key

Open `.env` and put the key after the equals sign. The file is readable by you only. It is ignored by git, and no other file ever needs the key.

```
MISTRAL_API_KEY=
```

Without a key, the page still replays 50 recorded investigations.

## Commands

| Command | What it does |
|---|---|
| `make serve` | Opens the page at http://127.0.0.1:8000 |
| `make case N=7` | Solves one case and prints the story |
| `make eval COUNT=10` | Solves the first ten cases, and resumes where it stopped |
| `make stats` | Accuracy, cost and time of the recorded runs |
| `make climb ROUNDS=10 USD=2` | Improves the prompts, and stops at the budget |
| `make final` | Scores the sealed faults once |
| `make blackbox` | The same tuning, with the chip code hidden |
| `make cases` | Plants the 50 faults again and records every experiment |
| `make demo` | Writes the recordings that the page replays |
| `make phoenix` | Opens the trace viewer at http://127.0.0.1:6006 |
| `make dev`, then `make test` | Runs the tests, no key or network needed |
| `make lint`, `make audit` | Style, types, static security checks, known vulnerabilities |

## Settings

All are optional, in `.env` or in the environment.

| Name | Default | Meaning |
|---|---|---|
| `WHODUNIT_MODEL` | `mistral-5-nano` | Model name |
| `WHODUNIT_REASONING` | `low` | `low`, `high`, `max`, or `default` to leave it out |
| `WHODUNIT_CHIP_ACCESS` | `open` | `blackbox` hides the chip code from the agents |
| `WHODUNIT_LANGUAGE` | empty | Language of the agents' sentences. The page uses French |
| `WHODUNIT_MAX_STEPS` | `14` | Most calls per investigation |
| `WHODUNIT_WORKERS` | `4` | Investigations at the same time |
| `WHODUNIT_PORT` | `8000` | Port of the page |
| `WHODUNIT_REPORTS` | `agent_runs.jsonl` | File in `data` that receives the runs |
| `MISTRAL_BASE_URL` | Mistral's API | Another address, https only |
| `PHOENIX_URL` | `http://127.0.0.1:6006` | Where Phoenix listens |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | empty | Also send traces to Langfuse |

## If something goes wrong

| Message | What to do |
|---|---|
| `verilator is not installed` | Run the `apt-get` line above |
| `the Ibex core is missing` | Run `make setup` |
| `Mistral refused the key` | Check `.env`, or create a new key |
| `Une autre enquête est déjà en cours` | The page runs one live investigation at a time |
