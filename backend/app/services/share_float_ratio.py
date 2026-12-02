"""把 share_floats 里的同一笔解禁合成一次，再按占总股本 % 相加。

同一笔会重复入库：公告日不同但股东和股数相同（L-241），以及东财、小石各写一行日历。
日历行的 holder_name 带 ``eastmoney:`` / ``xiaoshi:`` 前缀，后面是限售类型而不是股东姓名
（例如「追加承诺限售股份上市流通」）。按原始字符串去重时，这两行不会碰上，48.6947%
会被加总成 97.39%。

2026-12-02 的 301310：东财 RPT_LIFT_GD 该批 LIFT_SHARES_ALL = 93,418,892 股，占总股本
48.6947%。页面上的 97.39% 是这一笔被两个来源各计了一次。
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable, Mapping, NamedTuple

VENDOR_PREFIXES: tuple[str, ...] = ("eastmoney:", "xiaoshi:")
# 股数只差浮点尾数（93,418,892 与 93,418,900）仍视为同一批。1% 量级的不同批次不合并。
_SHARE_TOLERANCE = 1e-4

# 去掉来源前缀后的股东/限售类型。%% 是给 str.format 用的，拼进 SQL 前要换成单个 %。
HOLDER_NORM_SQL = """CASE
  WHEN holder_name LIKE 'eastmoney:%%' THEN SUBSTRING(holder_name, 11)
  WHEN holder_name LIKE 'xiaoshi:%%' THEN SUBSTRING(holder_name, 9)
  ELSE IFNULL(holder_name, '')
END"""

VENDOR_FLAG_SQL = """CASE
  WHEN holder_name LIKE 'eastmoney:%%' OR holder_name LIKE 'xiaoshi:%%' THEN 1
  ELSE 0
END"""


class FloatEvent(NamedTuple):
    code: str
    float_date: str
    ratio: float
    ann_date: str | None


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def vendor_prefix(holder: str | None) -> str:
    text = _text(holder)
    for prefix in VENDOR_PREFIXES:
        if text.startswith(prefix):
            return prefix
    return ""


def normalize_holder_name(holder: str | None) -> str:
    text = _text(holder)
    prefix = vendor_prefix(text)
    return text[len(prefix) :].strip() if prefix else text


def _date_key(value: Any) -> str:
    return _text(value).replace("-", "")[:8]


def _shares(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def _ratio(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):  # NaN
        return None
    return number


def _shares_close(left: int | None, right: int | None) -> bool:
    if left is None or right is None:
        return left is right
    if left == right:
        return True
    return abs(left - right) / max(abs(left), abs(right), 1) <= _SHARE_TOLERANCE


class _Row(NamedTuple):
    code: str
    float_date: str
    holder_key: str
    vendor: bool
    shares: int | None
    ratio: float
    ann_date: str | None
    anonymous: bool


def _mapping(row: Any) -> Mapping[str, Any] | None:
    if isinstance(row, Mapping):
        return row
    if isinstance(row, (tuple, list)):
        if len(row) >= 6:
            code, float_date, holder, shares, ratio, ann = row[:6]
        elif len(row) >= 5:
            code, float_date, holder, shares, ratio = row[:5]
            ann = None
        else:
            return None
        return {
            "code": code,
            "float_date": float_date,
            "holder_name": holder,
            "float_share": shares,
            "float_ratio": ratio,
            "ann_date": ann,
        }
    return None


def _parse(row: Any) -> _Row | None:
    mapped = _mapping(row)
    if mapped is None:
        return None
    ratio = _ratio(mapped.get("float_ratio"))
    if ratio is None:
        return None
    holder = mapped.get("holder_name", mapped.get("holder"))
    shares = _shares(mapped.get("float_share", mapped.get("shares")))
    prefix = vendor_prefix(holder)
    holder_key = normalize_holder_name(holder)
    ann = _text(mapped.get("ann_date", mapped.get("ann"))) or None
    anonymous = not prefix and not holder_key and shares is None
    return _Row(
        code=_text(mapped.get("code")),
        float_date=_date_key(mapped.get("float_date", mapped.get("fd"))),
        holder_key=holder_key,
        vendor=bool(prefix),
        shares=shares,
        ratio=ratio,
        ann_date=ann,
        anonymous=anonymous,
    )


def _same_event(left: _Row, right: _Row) -> bool:
    """同一代码、同一解禁日之内，这两行是不是同一笔。"""
    if left.holder_key == right.holder_key and _shares_close(left.shares, right.shares):
        # 无前缀的股东名为空、股数也空：身份不够，不当成同一笔。
        if not left.holder_key and left.shares is None:
            return False
        return True
    if left.vendor and right.vendor:
        if left.holder_key and left.holder_key == right.holder_key:
            return True
        if (
            left.shares is not None
            and _shares_close(left.shares, right.shares)
            and round(left.ratio, 4) == round(right.ratio, 4)
        ):
            return True
    return False


def deduped_float_events(rows: Iterable[Any]) -> list[FloatEvent]:
    """重复的解禁只留一笔（比例取较大值，公告日取较早值）。无法识别的行逐条保留。"""
    parsed = [item for item in (_parse(row) for row in rows) if item is not None]
    grouped: dict[tuple[str, str], list[_Row]] = defaultdict(list)
    anonymous: list[_Row] = []
    for item in parsed:
        if item.anonymous:
            anonymous.append(item)
        else:
            grouped[(item.code, item.float_date)].append(item)

    kept: list[FloatEvent] = []
    for (code, float_date), items in grouped.items():
        parent = list(range(len(items)))

        def find(index: int) -> int:
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        def union(left: int, right: int) -> None:
            root_left, root_right = find(left), find(right)
            if root_left != root_right:
                parent[root_right] = root_left

        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if _same_event(items[i], items[j]):
                    union(i, j)
        clusters: dict[int, list[int]] = defaultdict(list)
        for index in range(len(items)):
            clusters[find(index)].append(index)
        for indexes in clusters.values():
            best = max(indexes, key=lambda index: (items[index].ratio, -index))
            announcements = [
                items[index].ann_date for index in indexes if items[index].ann_date
            ]
            kept.append(
                FloatEvent(
                    code=code,
                    float_date=float_date,
                    ratio=items[best].ratio,
                    ann_date=min(announcements) if announcements else None,
                )
            )
    for item in anonymous:
        kept.append(FloatEvent(item.code, item.float_date, item.ratio, item.ann_date))
    return kept


def sum_unique_float_ratios(rows: Iterable[Any]) -> float:
    """去重后的解禁比例合计（占总股本 %）。"""
    return sum(event.ratio for event in deduped_float_events(rows))


def aggregate_deduped_events(
    rows: Iterable[Any],
) -> dict[str, list[tuple[str, str, float]]]:
    """去重后按 (代码, 解禁日, 公告日) 相加。公告日不同的不同股东仍分开，供 PIT 过滤。"""
    bucket: dict[tuple[str, str, str], float] = defaultdict(float)
    for event in deduped_float_events(rows):
        if not event.code:
            continue
        bucket[(event.code, event.float_date, event.ann_date or "")] += event.ratio
    out: dict[str, list[tuple[str, str, float]]] = defaultdict(list)
    for (code, float_date, ann_date), ratio in bucket.items():
        out[code].append((float_date, ann_date, ratio))
    return dict(out)
