# Architecture

![Hexagonal architecture](images/hexagon.svg)

The project is built as a hexagon. The rules of the investigation sit in the centre and know nothing about the outside. Everything that touches a tool, a file or the network is an adapter that can be replaced.

## The four rings

| Ring | Folder | What it holds | May import |
|---|---|---|---|
| Domain | `src/whodunit/domain` | Faults, scenarios, the register procedure, experiments, patch policy, judgement, scores | Itself and pure parts of the standard library |
| Ports | `src/whodunit/ports` | Interfaces written in the words of the core | Domain |
| Application | `src/whodunit/application` | Use cases: investigate, repair, evaluate, tune prompts, produce cases | Domain, ports |
| Adapters | `src/whodunit/adapters` | Verilator, Clang, Mistral, LangGraph, OpenTelemetry, JSON files, HTTP | Domain, ports, settings |

`composition.py` is the only file that knows every class. It builds the adapters and hands them to the use cases. `cli.py` is the entry point.

These rules are not a promise, they are a test. `tests/unit/test_architecture.py` reads every import and fails if a ring reaches outwards. It also fails if a comment or a docstring appears in the code.

## Domain, file by file

| File | Its one job |
|---|---|
| `board.py` | Names of layers and peripherals, memory addresses |
| `scenario.py` | The inputs of one test, and the extra inputs a repair must also pass |
| `faults.py` | What a fault is, and how it is planted in clean source text |
| `casefiles.py` | The files an engineer would receive for a case |
| `datasheet.py` | Checks the datasheet and turns it into a register header |
| `signals.py` | Test patterns, flash contents, the serial line decoder |
| `observation.py` | What the simulator recorded |
| `judgement.py` | Did the test pass, and did the right bytes really arrive |
| `procedure.py` | Compares each register access with the datasheet |
| `experiments.py` | Reads a recording and states a finding |
| `patching.py` | What a patch may contain, and what it takes to accept one |
| `investigation.py` | Cases, verdicts and reports |
| `scoring.py` | Points, budget, statistics |

## Ports and adapters

| Port | Adapter today | Another adapter could be |
|---|---|---|
| `Simulator` | `verilator_simulator.py` | A real board on a test bench |
| `FirmwareCompiler` | `clang_compiler.py` | GCC |
| `ChipBuilder` | `verilator_chips.py` | An FPGA flow |
| `LanguageModel` | `mistral_model.py` | Any model with tool calls |
| `WorkflowEngine` | `langgraph_engine.py` | A plain loop |
| `Tracer` | `telemetry.py`, `silent_tracer.py` | Any OpenTelemetry backend |
| Repositories | `json_store.py` | A database |

The agents are written as plain functions in `application/detective.py`. LangGraph only runs them. That is why the core has no import from LangGraph or LangChain, and why the agents can be tested with a scripted model.

## One request, from the page to the answer

1. `http_server.py` checks the request and calls the `InvestigateCase` port.
2. `investigating.py` takes the case from the shelf and prepares a workbench.
3. `detective.py` describes the workflow, and the engine runs it.
4. Each tool call goes to the workbench, which compiles, simulates and judges.
5. After each step the story so far is sent back, and `step_presenter.py` turns it into lines for the page.
6. The report is graded against the hidden answer, which the agents never saw.

## Where the faults live

The hardware and firmware sources are clean and contain no trace of a fault. The 50 faults are data, in `data/faults.json`. Each one says which text to replace and with what.

- Firmware, datasheet and test faults are planted in the text, then compiled.
- Chip faults are planted twice. The agents read the faulty text. For speed, one simulator holds all 13 chip faults behind a switch, and a test proves that both forms behave the same on every recorded case.

## The page

`web/js` follows the same idea in small modules: `domain` for matching a description to a problem, `application` for playing an investigation, `adapters` for recorded and live investigations, `ui` for the chat and `board` for the 3D scene. It loads nothing from other websites.
