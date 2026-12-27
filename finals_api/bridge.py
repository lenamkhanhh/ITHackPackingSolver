"""Translate between the page's data (finals_web/js/plan.js) and finals_core.

The page places a piece as { type, set, turned, x, y, locked }: vertex = (x, y) + p, or (x, y) - p when turned, with p
taken from the pattern already turned by the base angle. That is exactly Placement(tx, ty, angle) on
`rotate_instance(instance, theta)`, so no geometry is computed here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Iterable, Mapping

from shapely.geometry import Polygon

from finals_core.schema import (SIZE_ORDER, InputError, Instance, Limits, Marker, Placement, load_instance,
                                make_placement, rotate_instance)

MODES = {"one": "one_way", "set": "bundle_one_way", "free": "free_180"}
PLAN_NAMES = {
    "max_efficiency": "Ít vải nhất",
    "min_markers": "Ít sơ đồ",
    "few_plies": "Ít lớp vải",
    "low_tables": "Bàn ít lớp, dễ cắt",
}
MAX_PIECES, MAX_VERTICES, MAX_SETS = 400, 1000, 60
MAX_QUANTITY, MAX_ORDER = 200, 1_000_000
SECONDS = {"solve": (10.0, 240.0, 240.0), "nest": (3.0, 60.0, 30.0)}     # shortest, longest, default


class RequestError(ValueError):
    """The request cannot be run; the message is shown to the user."""


@dataclass
class Request:
    task: str
    instance: Instance          # already turned by theta
    theta: float
    mode: str
    limits: Limits
    angles: dict[str, int] | None
    seconds: float
    sets: list[dict[str, Any]]
    locked: list[Any]           # pieces that must not move
    others: list[Any]           # the other pieces on the table, where they lie now
    find_theta: bool = True     # no angle given: the program proposes one
    start: list[Any] = field(default_factory=list)       # layouts made while choosing it


def _number(value: Any, label: str, *, whole: bool = False) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise RequestError(f"{label} phải là số dương.")
    if whole and value != int(value):
        raise RequestError(f"{label} phải là số nguyên dương.")
    return value


def _count(value: Any, label: str, low: int, high: int) -> int:
    """A whole number, also written as 12.0 or "12". Never rounded: 12.5 products is a mistake to report."""
    try:
        number = float(value) if not isinstance(value, bool) else math.nan
    except (TypeError, ValueError, OverflowError):
        number = math.nan
    if not low <= number <= high or number != int(number):
        raise RequestError(f"{label} phải là số nguyên từ {low} tới {high}.")
    return int(number)


def clean_input(raw: Mapping[str, Any]) -> dict[str, Any]:
    """The order file with plain numbers and texts, or a RequestError the user can act on. Pieces keep their positions
    in the list (the page refers to them by index) and vertices their coordinates; only repeated vertices go."""
    try:
        W = float(raw["W"]) if not isinstance(raw["W"], bool) else math.nan
    except (KeyError, TypeError, ValueError, OverflowError):
        W = math.nan
    if not (math.isfinite(W) and W > 0):
        raise RequestError("Khổ vải W phải là số dương.")
    if not isinstance(raw.get("order"), Mapping):
        raise RequestError("Thiếu đơn hàng `order`: số lượng của từng cỡ S, M, L, XL.")
    order = {str(s).strip(): _count(q, f"Số lượng cỡ {s}", 0, MAX_ORDER) for s, q in raw["order"].items()}
    order = {s: q for s, q in order.items() if q or s in SIZE_ORDER}
    pieces, seen = [], set()
    for i, r in enumerate(raw["pieces"], start=1):
        if not isinstance(r, Mapping) or r.get("id") in (None, "") or r.get("size") in (None, ""):
            raise RequestError(f"Chi tiết thứ {i}: thiếu id hoặc size.")
        pid, size = str(r["id"]), str(r["size"]).strip()
        name = f"Chi tiết {pid} cỡ {size}"
        if (pid, size) in seen:
            raise RequestError(f"{name} bị khai báo hai lần.")
        seen.add((pid, size))
        quantity = _count(r.get("quantity", 1), f"{name}: quantity", 1, MAX_QUANTITY)
        try:
            points = [(float(x), float(y)) for x, y in r["vertices"]]
        except (KeyError, TypeError, ValueError, OverflowError):
            raise RequestError(f"{name}: vertices phải là danh sách đỉnh [x, y].") from None
        if not all(math.isfinite(c) for p in points for c in p):
            raise RequestError(f"{name}: tọa độ đỉnh phải là số hữu hạn.")
        points = [p for k, p in enumerate(points) if p != points[(k + 1) % len(points)]]   # closed: the last one goes
        if len(points) < 3:
            raise RequestError(f"{name}: cần ít nhất 3 đỉnh khác nhau.")
        pieces.append({"id": pid, "size": size, "quantity": quantity, "vertices": points})
    for s, q in order.items():
        if q and s in SIZE_ORDER and not any(p["size"] == s for p in pieces):
            raise RequestError(f"Đơn hàng có cỡ {s} nhưng không có chi tiết cỡ {s}.")
    return {"W": W, "order": order, "pieces": pieces}


def parse_request(body: Any) -> Request:
    """Validate everything that comes from the network before any work starts."""
    if not isinstance(body, Mapping) or body.get("task") not in SECONDS:
        raise RequestError("Yêu cầu không hợp lệ.")
    task = body["task"]
    raw = body.get("input")
    if not isinstance(raw, Mapping) or not isinstance(raw.get("pieces"), list):
        raise RequestError("Đầu vào phải có W, order và pieces.")
    if len(raw["pieces"]) > MAX_PIECES:
        raise RequestError(f"Tối đa {MAX_PIECES} mục chi tiết.")
    try:
        instance = load_instance(clean_input(raw), "web")
    except InputError as exc:                                # clean_input should have named the problem already
        raise RequestError("Đầu vào không đúng cấu trúc của đề.") from exc
    if any(len(p.vertices) > MAX_VERTICES or p.area <= 0 or not all(math.isfinite(c) for v in p.vertices for c in v)
           for p in instance.pieces):
        raise RequestError(f"Mỗi chi tiết cần diện tích dương và tối đa {MAX_VERTICES} đỉnh hữu hạn.")
    if any(s not in SIZE_ORDER for s in instance.order) or not instance.sizes():
        raise RequestError("Đơn hàng cần ít nhất một sản phẩm, cỡ S, M, L hoặc XL.")

    settings = body.get("settings") or {}
    if not isinstance(settings, Mapping) or settings.get("mode") not in MODES:
        raise RequestError("Chưa chọn chiều hướng giác.")
    limits = Limits(_number(settings.get("maxLayers"), "Số lớp tối đa", whole=True),
                    _number(settings.get("maxSets"), "Số bộ tối đa", whole=True),
                    _number(settings.get("tableLength"), "Chiều dài bàn cắt"))
    theta = body.get("theta")                                # only re-nesting names one: the angle of the open plan
    find_theta = theta is None
    theta = 0.0 if theta is None else theta
    if isinstance(theta, bool) or not isinstance(theta, (int, float)) or not math.isfinite(theta):
        raise RequestError("Góc gốc phải là một số độ.")
    angles = settings.get("angles") or {}
    if not isinstance(angles, Mapping) or any(a not in (0, 180) for a in angles.values()):
        raise RequestError("Góc riêng của chi tiết chỉ được là 0 hoặc 180.")
    shortest, longest, default = SECONDS[task]
    seconds = min(longest, max(shortest, _number(body.get("seconds"), "Thời gian tính") or default))

    sets, locked, others = body.get("sets") or [], body.get("locked") or [], body.get("others") or []
    if task == "nest":
        sizes = {p.size for p in instance.pieces}
        if not isinstance(sets, list) or not 1 <= len(sets) <= MAX_SETS or not isinstance(locked, list) \
                or not isinstance(others, list):
            raise RequestError(f"Sơ đồ cần từ 1 tới {MAX_SETS} bộ.")
        if any(not isinstance(s, Mapping) or s.get("size") not in sizes or not isinstance(s.get("id"), int) for s in sets) \
                or len({s["id"] for s in sets}) != len(sets):
            raise RequestError("Danh sách bộ không hợp lệ.")
    mode = MODES[settings["mode"]]
    theta = float(theta) % 360.0
    return Request(task, rotate_instance(instance, theta), theta, mode, limits,
                   {str(k): int(a) for k, a in angles.items()} if angles and mode == "free_180" else None,
                   float(seconds), [dict(s) for s in sets], list(locked), list(others),
                   find_theta)


def _mm(value: float) -> str:
    return f"{math.ceil(value - 1e-6):,}".replace(",", ".") + " mm"


def why_impossible(instance: Instance, limits: Limits) -> str | None:
    """A piece that fits neither along nor across the fabric: no search can help. The advice for the user, or None."""
    W, table = instance.W, limits.max_table_len or math.inf
    boxes = [(p, p.bbox[2] - p.bbox[0], p.bbox[3] - p.bbox[1]) for s in instance.sizes() for p in instance.pieces_of(s)]
    if any(all(h <= W and w <= table for _, w, h in turned)
           for turned in (boxes, [(p, h, w) for p, w, h in boxes])):
        return None
    piece, w, h = max(boxes, key=lambda b: (min(b[1], b[2]) > W, max(b[1], b[2])))
    size = f"Chi tiết {piece.id} cỡ {piece.size} có kích thước {_mm(w)} × {_mm(h)}"
    if min(w, h) > W:
        return f"{size}, không đặt lọt khổ vải {_mm(W)}. Cần khổ vải rộng hơn."
    if table == math.inf:
        return f"{size}. Các chi tiết của đơn này không cùng đặt lọt khổ vải {_mm(W)}. Cần khổ vải rộng hơn."
    return f"{size}. Các chi tiết của đơn này không cùng đặt lọt khổ vải {_mm(W)} và bàn cắt {_mm(table)}. Hãy tăng chiều dài bàn cắt."


def why_failed(instance: Instance, limits: Limits, markers: Iterable[Marker]) -> str:
    """The search found no valid plan. `markers`: those of the closest plan."""
    table = limits.max_table_len
    single = [m for m in markers if sum(m.ratio.values()) == 1 and table and m.length > table]
    if single:
        m = max(single, key=lambda m: m.length)
        return (f"Bàn cắt {_mm(table)} quá ngắn: riêng một bộ cỡ {next(iter(m.ratio))} đã cần khoảng {_mm(m.length)}. "
                f"Hãy đặt chiều dài bàn cắt từ {_mm(m.length)} trở lên.")
    return "Chưa tìm được kế hoạch nào đúng mọi giới hạn đã nhập. Hãy tăng chiều dài bàn cắt hoặc bỏ bớt giới hạn."


def web_piece(instance: Instance, p: Placement, set_id: int) -> dict[str, Any]:
    index = next(i for i, q in enumerate(instance.pieces) if q.size == p.size and q.id == p.piece_id)
    return {"type": index, "set": set_id, "turned": p.angle == 180, "x": p.tx, "y": p.ty, "locked": p.locked}


def web_marker(instance: Instance, m: Marker) -> dict[str, Any]:
    sizes = {p.set_id: p.size for p in m.placements}
    return {"id": m.marker_id, "spreads": list(m.spreads), "sets": [{"id": i, "size": sizes[i]} for i in sorted(sizes)],
            "placed": [web_piece(instance, p, p.set_id) for p in m.placements]}


def web_plan(instance: Instance, theta: float, strategy: str, markers: Iterable[Marker]) -> dict[str, Any]:
    base = strategy.split("+")[0]
    name = PLAN_NAMES.get(base) or f"Phương án khác {base.rsplit('_', 1)[-1]}"
    return {"name": name, "theta": theta, "markers": [web_marker(instance, m) for m in markers]}


def marker_to_renest(req: Request) -> tuple[Marker, list[int], list[int]]:
    """The marker on the table, the indices of its locked pieces and of the pieces that lie well where they are.

    Pieces the user removed, and unlocked ones that overlap or stick out, come last and still need a place."""
    inst = req.instance
    size_of = {s["id"]: s["size"] for s in req.sets}
    have: dict[tuple[int, str], int] = {}

    def read(item: Any, locked: bool) -> Placement:
        try:
            if item["type"] < 0:
                raise ValueError
            piece, set_id = inst.pieces[item["type"]], item["set"]
            x, y = float(item["x"]), float(item["y"])
            if size_of[set_id] != piece.size or not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError
            angle = 180 if item["turned"] else 0
        except (KeyError, IndexError, TypeError, ValueError):
            raise RequestError("Danh sách chi tiết trên sơ đồ không hợp lệ.") from None
        have[(set_id, piece.id)] = have.get((set_id, piece.id), 0) + 1
        if have[(set_id, piece.id)] > piece.quantity:
            raise RequestError(f"Bộ {set_id} có thừa chi tiết {piece.id}.")
        return make_placement(piece, angle, x, y, marker_id=1, set_id=set_id, locked=locked)

    placements = [read(item, True) for item in req.locked]
    n_locked = len(placements)
    lying = [Polygon(p.vertices).buffer(0) for p in placements]
    homeless: list[Placement] = []
    for p in sorted((read(item, False) for item in req.others), key=lambda p: min(x for x, _ in p.vertices)):
        shape = Polygon(p.vertices).buffer(0)
        x0, y0, _, y1 = shape.bounds
        if x0 >= -1e-6 and y0 >= -1e-6 and y1 <= inst.W + 1e-6 and all(shape.intersection(q).area <= 1e-6 for q in lying):
            placements.append(p)
            lying.append(shape)
        else:
            homeless.append(p)
    settled = list(range(n_locked, len(placements)))
    placements += homeless
    for set_id, size in size_of.items():
        for piece in inst.pieces_of(size):
            for _ in range(piece.quantity - have.get((set_id, piece.id), 0)):
                placements.append(make_placement(piece, 0, 0.0, 0.0, marker_id=1, set_id=set_id))
    ratio: dict[str, int] = {}
    for size in size_of.values():
        ratio[size] = ratio.get(size, 0) + 1
    return Marker(1, ratio, [1], placements), list(range(n_locked)), settled
