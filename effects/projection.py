from dataclasses import dataclass

from record.actions import ActionRecord, WithdrawalFact
from scene.layout import SceneRevision


@dataclass(frozen=True)
class LampEffect:
    lamp: str
    color: str
    action_id: int | None = None
    source_action_id: int | None = None


@dataclass(frozen=True)
class EffectProjection:
    lamps: tuple[LampEffect, ...]
    effective_actions: frozenset[int]
    action_count: int

    def is_effective(self, action_id: int) -> bool:
        return action_id in self.effective_actions


def project_effects(
    revision: SceneRevision,
    actions: tuple[ActionRecord, ...],
    withdrawals: tuple[WithdrawalFact, ...],
) -> EffectProjection:
    """Use one rehearsal's facts and its actions in ascending acceptance order.

    A sampled action stays effective only while its direct source is effective.
    Sources taken from a row written further down the same sheet can therefore
    point at a later action number, so effectiveness is resolved to a fixpoint
    instead of a single forward pass.  Display still follows acceptance order:
    each lamp shows the last effective action accepted for it.
    """
    removed = {fact.action_id for fact in withdrawals}
    effective: set[int] = set()
    changed = True
    while changed:
        changed = False
        for action in actions:
            if action.action_id in removed or action.action_id in effective:
                continue
            if action.source_action_id is not None and action.source_action_id not in effective:
                continue
            effective.add(action.action_id)
            changed = True
    lamps = {lamp.key: LampEffect(lamp.key, lamp.base) for lamp in revision.lamps}
    for action in actions:
        if action.action_id not in effective:
            continue
        lamps[action.lamp] = LampEffect(
            action.lamp, action.color, action.action_id, action.source_action_id,
        )
    return EffectProjection(tuple(lamps.values()), frozenset(effective), len(actions))
