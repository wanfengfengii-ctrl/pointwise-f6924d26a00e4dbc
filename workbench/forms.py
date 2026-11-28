from dataclasses import dataclass
from urllib.parse import parse_qsl

import re

from record.batches import ACTION, ROW, SET, BatchRow


@dataclass(frozen=True)
class PresentedChoice:
    rehearsal: str
    source_action_id: int


@dataclass(frozen=True)
class SampleForm:
    choice: PresentedChoice
    target: str


class FormError(ValueError):
    pass


def sample_choice_fields(choice: PresentedChoice) -> dict[str, str]:
    return {'rehearsal': choice.rehearsal, 'source_action_id': str(choice.source_action_id)}


def parse_form(data: str) -> dict[str, str]:
    try:
        pairs = parse_qsl(data, keep_blank_values=True, strict_parsing=True,
                          encoding='utf-8', errors='strict', max_num_fields=32)
    except ValueError as exc:
        raise FormError('请求字段无法解析。') from exc
    fields = dict(pairs)
    if len(fields) != len(pairs) or '' in fields:
        raise FormError('请求包含重复或空字段名。')
    return fields


def required(fields: dict[str, str], key: str) -> str:
    value = fields.get(key, '').strip()
    if not value:
        raise FormError(f'缺少字段 {key}。')
    return value


def positive_number(fields: dict[str, str], key: str) -> int:
    value = required(fields, key)
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        raise FormError(f'{key} 须为正整数。')
    number = int(value)
    if not 0 < number <= 2**63 - 1:
        raise FormError(f'{key} 超出允许的正整数范围。')
    return number


def parse_sample_form(fields: dict[str, str]) -> SampleForm:
    choice = PresentedChoice(required(fields, 'rehearsal'), positive_number(fields, 'source_action_id'))
    return SampleForm(choice, required(fields, 'target'))


_IDENTIFIER = re.compile(r'[A-Za-z0-9_-]{1,40}\Z')
_METHOD = re.compile(r'(set|action|row)\s+(\S+)\Z')


def _batch_row(line: str, number: int) -> BatchRow:
    parts = [part.strip() for part in line.split('|')]
    if len(parts) != 3:
        raise FormError(f'试色单第 {number} 行须用 | 分开行名、目标灯和试色方式。')
    name, target, method = parts
    if _IDENTIFIER.fullmatch(name) is None:
        raise FormError(f'试色单第 {number} 行的行名无效。')
    if _IDENTIFIER.fullmatch(target) is None:
        raise FormError(f'试色单第 {number} 行的目标灯标识无效。')
    parsed = _METHOD.fullmatch(method)
    if parsed is None:
        raise FormError(f'试色单第 {number} 行的试色方式无效。')
    verb, value = parsed.groups()
    if verb == SET:
        if _IDENTIFIER.fullmatch(value) is None:
            raise FormError(f'试色单第 {number} 行的色样标识无效。')
        return BatchRow(name, target, SET, value)
    if verb == ACTION:
        if not value.isascii() or not value.isdecimal() or len(value) > 19:
            raise FormError(f'试色单第 {number} 行的动作原号须为正整数。')
        number_value = int(value)
        if not 0 < number_value <= 2**63 - 1:
            raise FormError(f'试色单第 {number} 行的动作原号超出允许范围。')
        return BatchRow(name, target, ACTION, number_value)
    if _IDENTIFIER.fullmatch(value) is None:
        raise FormError(f'试色单第 {number} 行引用的行名无效。')
    return BatchRow(name, target, ROW, value)


def parse_batch_rows(text: str) -> tuple[BatchRow, ...]:
    rows = []
    names: set[str] = set()
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        row = _batch_row(line, number)
        if row.name in names:
            raise FormError(f'行名 {row.name} 在同一张单中重复。')
        names.add(row.name)
        rows.append(row)
    if not rows:
        raise FormError('试色单须至少填写一行。')
    return tuple(rows)
