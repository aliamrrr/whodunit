import argparse
import json
import logging
import threading
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import replace

from whodunit.adapters.inbound.http_server import Site, create_server, list_assets
from whodunit.adapters.inbound.step_presenter import present_result, present_steps
from whodunit.adapters.outbound.json_store import JsonLinesReports, write_private_text
from whodunit.application.board_check import check_healthy_board
from whodunit.application.evaluating import EvaluationStopped, ModelSummary
from whodunit.composition import STAND_IN, Application
from whodunit.domain.errors import WhodunitError
from whodunit.domain.investigation import CaseReport
from whodunit.ports.inbound import Story
from whodunit.settings import load_settings

FRENCH_REPORTS = "recorded/version-1-french.jsonl"
SHOWN_MISTAKES = 20


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="whodunit", description="Find which layer of a small computer is lying.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("board", help="compile the simulated board")
    commands.add_parser("check", help="the healthy board must pass every test")
    cases = commands.add_parser("cases", help="plant the 50 faults and record every experiment")
    cases.add_argument("--attempts", type=int, default=60)
    case = commands.add_parser("case", help="solve one case and tell the story")
    case.add_argument("number", type=int, nargs="?", default=1)
    evaluate = commands.add_parser("eval", help="solve the first cases, resuming where it stopped")
    evaluate.add_argument("count", type=int, nargs="?", default=50)
    evaluate.add_argument("--with-symptoms", action="store_true", help="also give the engineer's description")
    climb = commands.add_parser("climb", help="improve the prompts by hill climbing")
    climb.add_argument("rounds", type=int, nargs="?", default=10)
    climb.add_argument("dollars", type=float, nargs="?", default=2.0)
    final = commands.add_parser("final", help="score the prompts once on the sealed faults")
    final.add_argument("--again", action="store_true")
    commands.add_parser("stats", help="accuracy, cost and tool use of the recorded runs")
    commands.add_parser("serve", help="serve the page on this computer")
    commands.add_parser("export", help="write the recorded investigations that the page replays")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    options = build_parser().parse_args(arguments)
    try:
        return COMMANDS[options.command](Application(load_settings()), options)
    except (WhodunitError, EvaluationStopped) as error:
        print(error)
        return 1
    except KeyboardInterrupt:
        return 130


def new_session() -> str:
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]


def build_board(app: Application, options: argparse.Namespace) -> int:
    print(f"The board is ready: {app.workshop.chips.switchable_chip().executable}")
    return 0


def check_board(app: Application, options: argparse.Namespace) -> int:
    health = check_healthy_board(app.workshop)
    print(f"{health.runs} runs on the healthy board, {len(health.problems)} problems")
    print("\n".join(health.problems[:10]))
    return int(bool(health.problems))


def produce_cases(app: Application, options: argparse.Namespace) -> int:
    production = app.case_factory().produce(options.attempts, print)
    print(
        f"{production.candidates} candidates, {production.kept.total()} kept, "
        f"{production.without_symptom} showed no symptom, {len(production.rejected)} rejected"
    )
    return 0


def solve_case(app: Application, options: argparse.Namespace) -> int:
    app.model.check_access()
    print("Traces go to:", ", ".join(app.tracer.destinations))
    report = app.investigations().investigate(options.number, new_session(), on_progress=StoryTeller())
    app.reports.add(report)
    outcome = "Correct." if report.right else f"Wrong, it was the {report.truth}."
    print(f"\nCase {options.number}: the agent accuses the {report.said} ({report.confidence:.0%} sure). {outcome}")
    print(f"Repair: {report.proof}")
    return 0


class StoryTeller:
    def __init__(self) -> None:
        self._told = 0

    def __call__(self, story: Story) -> None:
        for entry in story[self._told :]:
            if "say" in entry:
                print(f"  {entry['who']}: {entry['say']}")
            elif "got" in entry:
                print(f"   > {entry['call']} {json.dumps(entry['args'], ensure_ascii=False)[:300]}")
                print(f"     {entry['got'][:220]!r}")
            else:
                return
            self._told += 1


def evaluate_cases(app: Application, options: argparse.Namespace) -> int:
    app.model.check_access()
    print("Traces go to:", ", ".join(app.tracer.destinations))
    numbers = range(1, options.count + 1)
    notes = {n: app.shelf.get(n).fault.symptom for n in numbers} if options.with_symptoms else {}
    app.evaluation().resume(numbers, app.model.name, new_session(), notes, _print_result)
    return print_statistics(app, options)


def _print_result(number: int, result: CaseReport | Exception) -> None:
    if isinstance(result, Exception):
        print(f"case {number}: stopped, {type(result).__name__}: {str(result)[:200]}", flush=True)
        return
    right, repaired = "right" if result.right else "WRONG", "repaired" if result.repaired else "not repaired"
    print(
        f"case {number:2}: {result.said:9} {right}  {repaired:12} {result.steps:2} calls {result.seconds:5.0f} s",
        flush=True,
    )


def climb_prompts(app: Application, options: argparse.Namespace) -> int:
    app.model.check_access()
    app.prompt_tuning(print).climb(options.rounds, options.dollars, new_session())
    return 0


def score_sealed_faults(app: Application, options: argparse.Namespace) -> int:
    app.model.check_access()
    app.prompt_tuning(print).final(new_session(), options.again)
    return 0


def print_statistics(app: Application, options: argparse.Namespace) -> int:
    summaries = app.evaluation().summarize()
    print("\n".join(_describe_summary(summary) for summary in summaries) or "No runs yet. Try: make case N=1")
    return 0


def _describe_summary(summary: ModelSummary) -> str:
    warning = "  (stand-in, not a real model)" if summary.model == STAND_IN else ""
    lines = [
        f"\n{summary.model}: {summary.cases} cases{warning}",
        f"  right layer        {summary.right:.0%}",
        f"  right and repaired {summary.solved:.0%}",
        f"  confidence error   {summary.confidence_error:.3f}  (0 is perfect, 0.25 is guessing)",
        f"  per case           {summary.steps:.1f} calls, {summary.cycles:,.0f} clock cycles, "
        f"{summary.seconds:.0f} s, {summary.tokens:,.0f} tokens",
        f"  total cost         about ${summary.dollars:.3f}",
    ]
    mistakes = [f"case {r.case} ({r.said}, was {r.truth})" for r in summary.wrong[:SHOWN_MISTAKES]]
    return "\n".join([*lines, *([f"  wrong: {', '.join(mistakes)}"] if mistakes else [])])


def serve_page(app: Application, options: argparse.Namespace) -> int:
    settings = app.settings
    live = bool(settings.mistral_key)
    if live and not settings.language:
        app = Application(replace(settings, language="French"))
    site = Site(
        port=settings.port,
        assets=list_assets(settings.folder / "web"),
        cases=len(app.shelf.featured),
        model=settings.model,
        live=live,
        investigations=app.investigations,
        busy=threading.Lock(),
    )
    source = "live Mistral" if live else "recorded investigations only, no key in .env"
    print(f"Open http://127.0.0.1:{settings.port}  ({source})")
    create_server(site).serve_forever()
    return 0


def export_recordings(app: Application, options: argparse.Namespace) -> int:
    reports = JsonLinesReports(app.settings.folder / "data" / FRENCH_REPORTS).all()
    recorded = {report.case: report for report in reports if report.model != STAND_IN}
    documents = [_recording(number, app, recorded[number]) for number in range(1, len(app.shelf.featured) + 1)]
    lines = [json.dumps(document, ensure_ascii=False, separators=(",", ":")) for document in documents]
    target = app.settings.folder / "web" / "recordings.json"
    write_private_text(target, "[\n" + ",\n".join(lines) + "\n]\n")
    print(f"{len(documents)} investigations written to {target.relative_to(app.settings.folder)}")
    return 0


def _recording(number: int, app: Application, report: CaseReport) -> dict[str, object]:
    case = app.shelf.get(number)
    return {
        "n": number,
        "text": case.fault.symptom,
        "per": int(case.scenario.peripheral),
        "len": case.scenario.length,
        "kind": case.outcome.value,
        "bytes": case.arrival,
        **present_result(report),
        "steps": present_steps(report.story),
    }


Command = Callable[[Application, argparse.Namespace], int]
COMMANDS: dict[str, Command] = {
    "board": build_board,
    "check": check_board,
    "cases": produce_cases,
    "case": solve_case,
    "eval": evaluate_cases,
    "climb": climb_prompts,
    "final": score_sealed_faults,
    "stats": print_statistics,
    "serve": serve_page,
    "export": export_recordings,
}
