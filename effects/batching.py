from effects.projection import project_effects
from record.actions import SAMPLING, SETTING, ActionRecord
from record.batches import ACTION, ROW, SET, BatchOutcome, BatchRow
from record.repository import RecordRepository
from rehearsal.admission import require_open_rehearsal
from rehearsal.repository import RehearsalRepository
from scene.palette import color_is_allowed
from scene.repository import SceneRepository


class BatchRejected(ValueError):
    def __init__(self, message: str, status: int, row: str | None = None):
        super().__init__(message)
        self.status = status
        self.row = row


def _resolve_colors(
    rows: tuple[BatchRow, ...], by_name: dict[str, BatchRow], known: dict[str, str],
) -> dict[str, str]:
    resolved: dict[str, str] = {}
    visiting: list[str] = []

    def color_of(name: str) -> str:
        if name in resolved:
            return resolved[name]
        row = by_name[name]
        if row.method != ROW:
            resolved[name] = known[name]
            return resolved[name]
        target = str(row.value)
        if target not in by_name:
            raise BatchRejected(f'第 {name} 行引用的来源行 {target} 不在本单中。', 422, name)
        if target in visiting:
            raise BatchRejected(f'第 {name} 行与第 {target} 行相互引用，形成环。', 422, target)
        visiting.append(name)
        color = color_of(target)
        visiting.pop()
        resolved[name] = color
        return color

    for row in rows:
        color_of(row.name)
    return resolved


def _insertion_order(rows: tuple[BatchRow, ...], by_name: dict[str, BatchRow]) -> list[str]:
    """Sources first, so forward references already exist when their samples are inserted."""
    order: list[str] = []
    seen: set[str] = set()

    def visit(name: str) -> None:
        if name in seen:
            return
        seen.add(name)
        row = by_name[name]
        if row.method == ROW:
            visit(str(row.value))
        order.append(name)

    for row in rows:
        visit(row.name)
    return order


def _insert_batch(
    records: RecordRepository, number: str, rows: tuple[BatchRow, ...],
    colors: dict[str, str], order: list[str], start: int, first_id: int,
) -> dict[str, ActionRecord]:
    # Action numbers follow the sheet's own row order; acceptance order does too.
    # The dependency order only controls insertion, so a forward reference's
    # source row already exists when the row that samples it is written.
    positions = {row.name: start + index for index, row in enumerate(rows, 1)}
    numbers = {row.name: first_id + index for index, row in enumerate(rows)}
    by_name = {row.name: row for row in rows}
    inserted: dict[str, ActionRecord] = {}
    for name in order:
        row = by_name[name]
        if row.method == SET:
            kind, source = SETTING, None
        elif row.method == ACTION:
            kind, source = SAMPLING, int(row.value)
        else:
            kind, source = SAMPLING, inserted[str(row.value)].action_id
        inserted[name] = records.insert_action(
            number, positions[name], kind, row.target, colors[name], source, numbers[name],
        )
    return inserted


def submit_batch(
    scenes: SceneRepository, rehearsals: RehearsalRepository, records: RecordRepository,
    number: str, rows: tuple[BatchRow, ...],
) -> tuple[BatchOutcome, ...]:
    rehearsal = require_open_rehearsal(rehearsals, number)
    revision = scenes.get_revision(rehearsal.revision_id)
    actions, withdrawals = records.read_history(number)
    projection = project_effects(revision, actions, withdrawals)
    by_name = {row.name: row for row in rows}

    lamps = {}
    for row in rows:
        lamp = revision.find_lamp(row.target)
        if lamp is None:
            raise BatchRejected(f'第 {row.name} 行的目标灯 {row.target} 未找到。', 422, row.name)
        lamps[row.name] = lamp

    known: dict[str, str] = {}
    for row in rows:
        if row.method == SET:
            known[row.name] = str(row.value)
        elif row.method == ACTION:
            source = records.find_action(number, int(row.value))
            if source is None:
                raise BatchRejected(f'第 {row.name} 行的原号 #{row.value} 在本场未找到。', 404, row.name)
            if not projection.is_effective(source.action_id):
                raise BatchRejected(f'第 {row.name} 行的原号 #{row.value} 已失效。', 409, row.name)
            known[row.name] = source.color

    colors = _resolve_colors(rows, by_name, known)

    for row in rows:
        if not color_is_allowed(revision.palette, lamps[row.name].allowed, colors[row.name]):
            raise BatchRejected(
                f'第 {row.name} 行的目标灯 {row.target} 不允许色样 {colors[row.name]}.', 422, row.name,
            )

    start = actions[-1].sequence if actions else 0
    inserted = _insert_batch(
        records, number, rows, colors, _insertion_order(rows, by_name), start,
        records.next_action_id(),
    )
    return tuple(
        BatchOutcome(row.name, inserted[row.name].action_id, inserted[row.name].lamp,
                     inserted[row.name].color, inserted[row.name].source_action_id)
        for row in rows
    )
