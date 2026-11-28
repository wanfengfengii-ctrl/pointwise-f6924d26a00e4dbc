from dataclasses import dataclass

from workbench.forms import PresentedChoice


@dataclass(frozen=True)
class SubmissionFeedback:
    status: str
    message: str
    receipt_id: int | None = None
    choice: PresentedChoice | None = None
    target: str | None = None


def accepted_feedback(
    message: str, receipt_id: int | None = None,
    choice: PresentedChoice | None = None, target: str | None = None,
) -> SubmissionFeedback:
    return SubmissionFeedback('accepted', message, receipt_id, choice, target)


def rejected_feedback(
    message: str, choice: PresentedChoice | None = None, target: str | None = None,
) -> SubmissionFeedback:
    return SubmissionFeedback('rejected', message, choice=choice, target=target)


@dataclass(frozen=True)
class BatchRowFeedback:
    name: str
    action_id: int | None = None
    problem: str = ''


@dataclass(frozen=True)
class BatchFeedback:
    status: str
    message: str
    rows: tuple[BatchRowFeedback, ...]


def accepted_batch(message: str, rows: tuple[BatchRowFeedback, ...]) -> BatchFeedback:
    return BatchFeedback('accepted', message, rows)


def rejected_batch(message: str, rows: tuple[BatchRowFeedback, ...]) -> BatchFeedback:
    return BatchFeedback('rejected', message, rows)
