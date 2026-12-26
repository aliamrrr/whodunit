from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from statistics import mean

from whodunit.domain.investigation import CaseReport, Prompts
from whodunit.domain.scoring import Budget, Price, confidence_error, share
from whodunit.ports.inbound import InvestigateCase
from whodunit.ports.outbound import ReportRepository

ATTEMPTS = 2


class EvaluationStopped(Exception):
    pass


@dataclass(frozen=True)
class ModelSummary:
    model: str
    cases: int
    right: float
    solved: float
    confidence_error: float
    steps: float
    cycles: float
    seconds: float
    tokens: float
    dollars: float
    wrong: Sequence[CaseReport]


class Evaluation:
    def __init__(self, investigations: InvestigateCase, reports: ReportRepository, price: Price, workers: int) -> None:
        self._investigations = investigations
        self._reports = reports
        self._price = price
        self._workers = workers

    def resume(
        self,
        numbers: Sequence[int],
        model: str,
        session: str,
        notes: Mapping[int, str],
        on_result: Callable[[int, CaseReport | Exception], None],
    ) -> None:
        done = {report.case for report in self._reports.all() if report.model == model}
        with ThreadPoolExecutor(self._workers) as pool:
            jobs = {
                pool.submit(
                    self._investigations.investigate, number, session, engineer_note=notes.get(number, "")
                ): number
                for number in numbers
                if number not in done
            }
            for job in as_completed(jobs):
                error = job.exception()
                if isinstance(error, Exception):
                    on_result(jobs[job], error)
                    continue
                report = job.result()
                self._reports.add(report)
                on_result(jobs[job], report)

    def score_prompts(
        self, prompts: Prompts, numbers: Sequence[int], session: str, version: str, budget: Budget
    ) -> dict[int, CaseReport]:
        def investigate(number: int) -> CaseReport:
            report = self._investigate_with_retry(prompts, number, session, version)
            budget.add(self._price.cost(report.tokens_in, report.tokens_out))
            return report

        with ThreadPoolExecutor(self._workers) as pool:
            return dict(zip(numbers, pool.map(investigate, numbers), strict=True))

    def _investigate_with_retry(self, prompts: Prompts, number: int, session: str, version: str) -> CaseReport:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return self._investigations.investigate(number, session, prompts=prompts, version=version)
            except Exception as error:
                if attempt == ATTEMPTS:
                    raise EvaluationStopped(f"case {number} could not be run: {error}") from error
        raise EvaluationStopped(f"case {number} could not be run")

    def summarize(self) -> list[ModelSummary]:
        by_model: dict[str, list[CaseReport]] = {}
        for report in self._reports.all():
            by_model.setdefault(report.model, []).append(report)
        return [self._summary(model, reports) for model, reports in sorted(by_model.items())]

    def _summary(self, model: str, reports: Sequence[CaseReport]) -> ModelSummary:
        return ModelSummary(
            model=model,
            cases=len(reports),
            right=share(report.right for report in reports),
            solved=share(report.solved for report in reports),
            confidence_error=mean(confidence_error(report) for report in reports),
            steps=mean(report.steps for report in reports),
            cycles=mean(report.cycles for report in reports),
            seconds=mean(report.seconds for report in reports),
            tokens=mean(report.tokens_in + report.tokens_out for report in reports),
            dollars=sum(self._price.cost(report.tokens_in, report.tokens_out) for report in reports),
            wrong=[report for report in reports if not report.right],
        )
