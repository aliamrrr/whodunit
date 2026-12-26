# Whodunit

**AI agents that find which layer of a computer is lying, then repair it.**

![Overview](docs/images/overview.svg)

A test fails on a small RISC-V computer. The fault is in the chip, the firmware, the datasheet or the test itself. Whodunit builds such cases in simulation, with real SystemVerilog and real C. Three Mistral agents then investigate like engineers: they read the code, run experiments, accuse one layer, and write a patch that is compiled and tested.

*Version française : [README.fr.md](README.fr.md)*

## Results

| Cases | Chip code | Right layer | Right and repaired |
|---|---|---|---|
| 50 demo cases, one per fault, this version, 25 December 2026 | readable | **100%** | **98%** |
| 36 sealed cases on 18 faults, first version, 24 December 2026 | readable | **97%** | 89% |
| The same 36 sealed cases | hidden | **97%** | 67% |

The demo cases were used to improve the tools, so the sealed lines are the fair measure. A closed chip cannot be patched, which explains the 67%.

One case takes about 30 seconds and costs less than half a cent.

## Start

Ubuntu 24.04, two processor cores, no graphics card, under 500 MB.

```sh
sudo apt-get install verilator clang lld llvm make git ccache python3-venv
make setup
make install
make serve
```

Open http://127.0.0.1:8000 and describe a problem in your own words. A 3D board shows where each experiment happens while the reasoning unfolds next to it.

Without a key, the page replays 50 recorded investigations. For live ones, put your Mistral key in `.env`, the only place where it is ever needed.

## Architecture

![Hexagonal architecture](docs/images/hexagon.svg)

The rules sit in the centre and know no tool or framework. Verilator, Clang, Mistral and LangGraph are adapters behind ports, and a test fails if an import crosses a line.

```
src/whodunit
  domain        pure rules: faults, experiments, judgement, patch policy
  ports         interfaces of the core
  application   use cases: investigate, repair, evaluate, tune prompts
  adapters      Verilator, Clang, Mistral, LangGraph, OpenTelemetry, JSON, HTTP
hardware        SystemVerilog, bare metal C, C++ simulator
web             the page and its 3D board
data            the 50 faults, 499 recorded cases, recorded runs
prompts         what the agents are told
tests           unit, integration and security
docs            the documentation
```

## Documentation

| Document | Read it to |
|---|---|
| [Usage](docs/usage.md) | Install, run, change a setting |
| [Architecture](docs/architecture.md) | Understand the code and replace a part |
| [Agents](docs/agents.md) | See how the agents think, and how they were measured |
| [Hardware](docs/hardware.md) | Explore the chip, the registers and the 50 faults |
| [Security review](docs/security-review.md) | Read the flaws that were found and how each was fixed |

## Quality

```sh
make dev
make test
make lint
make audit
```

218 tests run without a key or a network. They compile the 13 faulty chips, replay the 50 demo cases and the attacks of the security review, and solve every case with a stand-in for Mistral.

## Licences

Ibex is Apache 2.0 and is fetched from [lowRISC](https://github.com/lowRISC/ibex). three.js (MIT) and Inter (OFL) are stored in `web/vendor` with their licences.
