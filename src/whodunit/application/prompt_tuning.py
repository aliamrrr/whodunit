import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from random import Random
from statistics import mean
from typing import Any

from whodunit.application.evaluating import Evaluation
from whodunit.application.investigating import FIRST_POOL_NUMBER, CaseShelf, tuning_sets
from whodunit.application.toolbox import REWRITE_PROMPT
from whodunit.domain.errors import WhodunitError
from whodunit.domain.investigation import CaseReport, ChipAccess, Prompts, RecordedCase, Role
from whodunit.domain.scoring import (
    Budget,
    Price,
    checklist_verdict,
    gain_range,
    points,
    share,
    signal_to_noise,
)
from whodunit.ports.outbound import LanguageModel, Message, PromptRepository, TuningRepository

SMALLEST_GAIN = 0.02
CLEARLY_WORSE = -0.1
WORST_CASES = 8
SHOWN_CASES = 4
SHOWN_ATTEMPTS = 8
WRITING_ATTEMPTS = 3
SHORTEST_PROMPT, LONGEST_PROMPT = 200, 4000
REQUIRED_WORDS = {
    Role.INVESTIGATOR.value: ["{block}", "{steps}", "accuse"],
    Role.SKEPTIC.value: ["approve", "send_back"],
    Role.REPAIRER.value: ["propose_patch"],
}
WRITER_INSTRUCTIONS = (
    "You improve the prompts of an agent system that debugs small RISC-V computers. "
    "An investigator collects evidence and accuses one of four layers (chip, firmware, datasheet, test), "
    "a skeptic reviews the accusation, and a repairer writes a patch.\n"
    "You see the current prompts and cases that went badly, with the right answer. "
    "Work out what general habit of reasoning would have avoided these mistakes, "
    "and rewrite ONE prompt to teach it.\n"
    "Rules: write principles that hold for faults you have not seen. "
    "Never describe a specific fault from the examples, "
    "because the prompt will be judged on completely different ones. "
    "Prefer changing or removing text to adding more. Keep it under 3,500 characters. "
    f"Keep these words exactly as they are: {json.dumps(REQUIRED_WORDS)}."
)
UNUSABLE_ANSWER = (
    "\n\nYour last answer was not usable: it must name one role, keep the required words, "
    "and be 200 to 3,500 characters long."
)

Scores = dict[int, CaseReport]


class TuningRefused(WhodunitError):
    pass


@dataclass(frozen=True)
class Rewrite:
    role: str
    prompt: str
    why: str


@dataclass(frozen=True)
class RewriteTrial:
    kept: bool
    verdict: str
    practice_gain: float
    gate_gain: float | None
    practice: Scores
    gate: Scores


class PromptTuning:
    def __init__(
        self,
        *,
        evaluation: Evaluation,
        model: LanguageModel,
        shelf: CaseShelf,
        prompts: PromptRepository,
        repository: TuningRepository,
        access: ChipAccess,
        max_steps: int,
        price: Price,
        say: Callable[[str], None],
    ) -> None:
        self._evaluation = evaluation
        self._model = model
        self._shelf = shelf
        self._prompts = prompts
        self._repository = repository
        self._access = access
        self._max_steps = max_steps
        self._price = price
        self._say = say
        self._sets = tuning_sets(shelf)

    def climb(self, rounds: int, dollars: float, session: str) -> None:
        state = self._repository.load_state() or {
            "version": 0,
            "prompts": dict(self._prompts.original()),
            "model": self._model.name,
            "history": [],
        }
        self._check_owner(state)
        budget, random = Budget(dollars), Random(session)
        practice_set, gate_set = self._sets["practice"], self._sets["gate"]
        self._say(
            f"Practice {len(practice_set)} cases, gate {len(gate_set)}, "
            f"sealed {len(self._sets['sealed'])} (not used here). Budget ${dollars:.2f}."
        )
        version = f"v{state['version']}"
        practice = self._evaluation.score_prompts(state["prompts"], practice_set, session, version, budget)
        gate = self._evaluation.score_prompts(state["prompts"], gate_set, session, version, budget)
        self._say(f"Start {version}: practice {self._describe(practice)} | gate {self._describe(gate)}")
        for number in range(1, rounds + 1):
            if budget.exhausted:
                self._say(f"Budget used (${budget.spent:.2f}).")
                break
            rewrite = self._write(state["prompts"], practice, state["history"], random, budget)
            if not rewrite:
                self._say(f"Round {number}: no usable rewrite.")
                continue
            candidate = {**state["prompts"], rewrite.role: rewrite.prompt}
            name = f"v{state['version']}+{len(state['history']) + 1}"
            trial = self._try(candidate, practice, gate, session=session, name=name, budget=budget)
            state["history"].append(self._history_entry(len(state["history"]) + 1, rewrite, trial, budget))
            if trial.kept:
                state["prompts"], practice, gate = candidate, trial.practice, trial.gate
                state["version"] += 1
            self._repository.save_state(state)
            decision = f"KEPT as v{state['version']}" if trial.kept else "rejected"
            self._say(
                f"Round {number}: {rewrite.role}: {rewrite.why[:110]}\n"
                f"         {decision}: {trial.verdict}. ${budget.spent:.3f} so far."
            )
        self._say(
            f"Best is v{state['version']}: practice {self._describe(practice)} | gate {self._describe(gate)}\n"
            "These numbers steered the search, so they flatter the result. "
            "Run `whodunit final` once for the honest score."
        )

    def final(self, session: str, look_again: bool) -> None:
        state, previous = self._repository.load_state(), self._repository.load_final()
        if not state:
            raise TuningRefused("Climb first: whodunit climb")
        if previous and not look_again:
            raise TuningRefused(
                "The sealed faults were already used:\n"
                f"{json.dumps(previous, indent=1)}\n"
                "A second look makes the score less honest. Add --again if you accept that."
            )
        self._check_owner(state)
        budget, original = Budget(float("inf")), self._prompts.original()
        sealed = self._sets["sealed"]
        base = self._evaluation.score_prompts(original, sealed, session, "sealed base", budget)
        best = base
        if state["prompts"] != original:
            best = self._evaluation.score_prompts(state["prompts"], sealed, session, "sealed best", budget)
        gains: dict[str, list[float]] = {}
        for number in sealed:
            gains.setdefault(self._case(number).fault.id, []).append(best[number].right - base[number].right)
        low, high = gain_range(gains, Random(0))
        result = {
            "model": self._model.name,
            "version": state["version"],
            "faults": len(gains),
            "cases": len(sealed),
            "looks": (previous["looks"] if previous else 0) + 1,
            "checklist_right": share(checklist_verdict(self._case(n)) is self._case(n).layer for n in sealed),
            "base": self._summary(base),
            "best": self._summary(best),
            "gain_right_95": [low, high],
            "dollars": round(budget.spent, 3),
        }
        self._repository.save_final(result, {"base": list(base.values()), "best": list(best.values())})
        self._say(self._describe_final(result, base, best))

    def _check_owner(self, state: Mapping[str, Any]) -> None:
        if state["model"] != self._model.name:
            raise TuningRefused(f"The saved tuning belongs to {state['model']}. Move it away first.")

    def _case(self, number: int) -> RecordedCase:
        return self._shelf.pool[number - FIRST_POOL_NUMBER]

    def _points(self, report: CaseReport) -> float:
        return points(report, self._access, self._max_steps)

    def _gain(self, new: Scores, old: Scores, numbers: Sequence[int]) -> float:
        return mean(self._points(new[n]) for n in numbers) - mean(self._points(old[n]) for n in numbers)

    def _try(
        self, prompts: Prompts, practice: Scores, gate: Scores, *, session: str, name: str, budget: Budget
    ) -> RewriteTrial:
        practice_set, gate_set = self._sets["practice"], self._sets["gate"]
        first_half, second_half = practice_set[::2], practice_set[1::2]
        new_practice = self._evaluation.score_prompts(prompts, first_half, session, name, budget)
        gain = self._gain(new_practice, practice, first_half)
        if gain < CLEARLY_WORSE:
            verdict = f"clearly worse on half the practice cases ({gain:+.3f})"
            return RewriteTrial(False, verdict, gain, None, new_practice, {})
        new_practice |= self._evaluation.score_prompts(prompts, second_half, session, name, budget)
        gain = self._gain(new_practice, practice, practice_set)
        if gain < SMALLEST_GAIN:
            return RewriteTrial(False, f"no gain in practice ({gain:+.3f})", gain, None, new_practice, {})
        new_gate = self._evaluation.score_prompts(prompts, gate_set, session, name, budget)
        gate_gain = self._gain(new_gate, gate, gate_set)
        gains = [self._points(new_practice[n]) - self._points(practice[n]) for n in practice_set]
        gains += [self._points(new_gate[n]) - self._points(gate[n]) for n in gate_set]
        signal = signal_to_noise(gains)
        verdict = f"practice {gain:+.3f}, gate {gate_gain:+.3f}, signal to noise {signal:.1f}"
        return RewriteTrial(gate_gain >= 0 and signal >= 1, verdict, gain, gate_gain, new_practice, new_gate)

    def _write(
        self,
        prompts: Mapping[str, str],
        practice: Scores,
        history: Sequence[Mapping[str, Any]],
        random: Random,
        budget: Budget,
    ) -> Rewrite | None:
        worst = sorted(practice.values(), key=self._points)[:WORST_CASES]
        shown = random.sample(worst, min(SHOWN_CASES, len(worst)))
        request = self._describe_situation(prompts, shown, history)
        for _ in range(WRITING_ATTEMPTS):
            messages = [Message("system", WRITER_INSTRUCTIONS), Message("user", request)]
            reply = self._model.reply(messages, [REWRITE_PROMPT], reasoning="high")
            budget.add(self._price.cost(reply.tokens_in, reply.tokens_out))
            rewrite = _parse_rewrite(reply, prompts)
            if rewrite:
                return rewrite
            request += UNUSABLE_ANSWER
        return None

    def _describe_situation(
        self, prompts: Mapping[str, str], shown: Sequence[CaseReport], history: Sequence[Mapping[str, Any]]
    ) -> str:
        current = "\n\n".join(f"### {role}\n{prompt}" for role, prompt in prompts.items())
        cases = "\n\n".join(self._digest(report) for report in shown)
        tried = "\n".join(
            f"- {entry['role']}: {entry['why']} -> {'kept' if entry['kept'] else 'rejected, ' + entry['verdict']}"
            for entry in history[-SHOWN_ATTEMPTS:]
        )
        return (
            f"Current prompts:\n{current}\n\nCases that went badly:\n\n{cases}\n\n"
            f"Ideas already tried:\n{tried or '- nothing yet'}\nTry something different from rejected ideas."
        )

    def _digest(self, report: CaseReport) -> str:
        effect = self._case(report.case).fault.effect
        evidence = "\n".join(f"  - {line[:260]}" for line in report.evidence)
        return (
            f"Accused: {report.said} ({report.confidence:.0%} sure). Right answer: {report.truth} ({effect})\n"
            f"Reason given: {report.reason}\nEvidence seen:\n{evidence}\n"
            f"Skeptic: {json.dumps(report.review)[:400]}\nRepair: {report.proof or 'none'}"
        )

    def _describe(self, scores: Scores) -> str:
        summary = self._summary(scores)
        return f"right {summary['right']:.0%}, repaired {summary['repaired']:.0%}, points {summary['points']:.3f}"

    def _summary(self, scores: Scores) -> dict[str, float]:
        reports = scores.values()
        return {
            "right": share(report.right for report in reports),
            "repaired": share(report.solved for report in reports),
            "points": mean(self._points(report) for report in reports),
        }

    def _describe_final(self, result: Mapping[str, Any], base: Scores, best: Scores) -> str:
        low, high = result["gain_right_95"]
        gain = result["best"]["right"] - result["base"]["right"]
        proof = "" if low > 0 or high < 0 else ". The range includes zero, so this is not proof of a real change."
        return (
            f"Sealed faults ({result['faults']} faults, {result['cases']} cases, never used for tuning)\n"
            f"  checklist     right {result['checklist_right']:.0%}\n"
            f"  first prompts {self._describe(base)}\n"
            f"  best prompts  {self._describe(best)}\n"
            f"  change in right layer: {gain:+.0%}, 95% range {low:+.0%} to {high:+.0%}{proof}"
        )

    @staticmethod
    def _history_entry(number: int, rewrite: Rewrite, trial: RewriteTrial, budget: Budget) -> dict[str, Any]:
        return {
            "round": number,
            "role": rewrite.role,
            "why": rewrite.why,
            "kept": trial.kept,
            "verdict": trial.verdict,
            "practice": trial.practice_gain,
            "gate": trial.gate_gain,
            "prompt": rewrite.prompt,
            "time": time.strftime("%Y-%m-%d %H:%M"),
            "spent": round(budget.spent, 4),
        }


def _parse_rewrite(reply: Message, prompts: Mapping[str, str]) -> Rewrite | None:
    arguments = reply.calls[0].arguments if reply.calls else {}
    role, prompt = str(arguments.get("role", "")), str(arguments.get("new_prompt", ""))
    usable = (
        role in REQUIRED_WORDS
        and all(word in prompt for word in REQUIRED_WORDS[role])
        and SHORTEST_PROMPT < len(prompt) <= LONGEST_PROMPT
        and prompt.strip() != prompts[role].strip()
    )
    return Rewrite(role, prompt, str(arguments.get("why", ""))[:300]) if usable else None
