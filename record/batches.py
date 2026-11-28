from dataclasses import dataclass

SET = 'set'
ACTION = 'action'
ROW = 'row'


@dataclass(frozen=True)
class BatchRow:
    name: str
    target: str
    method: str
    value: str | int


@dataclass(frozen=True)
class BatchOutcome:
    name: str
    action_id: int
    lamp: str
    color: str
    source_action_id: int | None
