"""Translate between the page's data (finals_web/js/plan.js) and finals_core.

The page places a piece as { type, set, turned, x, y, locked }: vertex = (x, y) + p, or (x, y) - p when turned, with p
taken from the pattern already turned by the base angle. That is exactly Placement(tx, ty, angle) on
`rotate_instance(instance, theta)`, so no geometry is computed here.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Iterable, Mapping

from finals_core.schema import (SIZE_ORDER, InputError, Instance, Limits, Marker, Placement, load_instance,
                                make_placement, rotate_instance)

MODES = {"one": "one_way", "set": "bundle_one_way", "free": "free_180"}
PLAN_NAMES = {
    "max_efficiency": "Ít vải nhất",
    "min_markers": "Ít sơ đồ",
    "balanced_factory": "Sơ đồ ngắn, dễ trải",
    "single_size_baseline": "Mỗi sơ đồ một cỡ",
}
MAX_PIECES, MAX_VERTICES, MAX_SETS = 400, 1000, 60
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
    locked: list[dict[str, Any]]
    find_theta: bool = False    # the user asked for a base angle other than the pattern file's


def _number(value: Any, label: str, *, whole: bool = False) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise RequestError(f"{label} phải là số dương.")
    if whole and value != int(value):
        raise RequestError(f"{label} phải là số nguyên dương.")
    return value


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
        instance = load_instance(raw, "web")
    except InputError as exc:
        raise RequestError(f"Đầu vào không đúng cấu trúc: {exc}") from exc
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
    find_theta = settings.get("findTheta") is True and body.get("theta") is None and settings.get("theta") is None
    theta = body["theta"] if body.get("theta") is not None else settings.get("theta")
    theta = 0.0 if theta is None else theta
    if isinstance(theta, bool) or not isinstance(theta, (int, float)) or not math.isfinite(theta):
        raise RequestError("Góc gốc phải là một số độ.")
    angles = settings.get("angles") or {}
    if not isinstance(angles, Mapping) or any(a not in (0, 180) for a in angles.values()):
        raise RequestError("Góc riêng của chi tiết chỉ được là 0 hoặc 180.")
    shortest, longest, default = SECONDS[task]
    seconds = min(longest, max(shortest, _number(body.get("seconds"), "Thời gian tính") or default))

    sets, locked = body.get("sets") or [], body.get("locked") or []
    if task == "nest":
        sizes = {p.size for p in instance.pieces}
        if not isinstance(sets, list) or not 1 <= len(sets) <= MAX_SETS or not isinstance(locked, list):
            raise RequestError(f"Sơ đồ cần từ 1 tới {MAX_SETS} bộ.")
        if any(not isinstance(s, Mapping) or s.get("size") not in sizes or not isinstance(s.get("id"), int) for s in sets) \
                or len({s["id"] for s in sets}) != len(sets):
            raise RequestError("Danh sách bộ không hợp lệ.")
    mode = MODES[settings["mode"]]
    theta = float(theta) % 360.0
    return Request(task, rotate_instance(instance, theta), theta, mode, limits,
                   {str(k): int(a) for k, a in angles.items()} if angles and mode == "free_180" else None,
                   float(seconds), [dict(s) for s in sets], list(locked), find_theta)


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


def locked_marker(req: Request) -> tuple[Marker, list[int]]:
    """The marker to re-nest: locked pieces where the user left them, every other piece of the sets still to place."""
    inst = req.instance
    size_of = {s["id"]: s["size"] for s in req.sets}
    placements: list[Placement] = []
    have: dict[tuple[int, str], int] = {}
    for item in req.locked:
        try:
            piece, set_id = inst.pieces[int(item["type"])], item["set"]
            x, y, turned = float(item["x"]), float(item["y"]), bool(item["turned"])
            if item["type"] < 0 or size_of[set_id] != piece.size or not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError
        except (KeyError, IndexError, TypeError, ValueError):
            raise RequestError("Danh sách chi tiết đã khóa không hợp lệ.") from None
        have[(set_id, piece.id)] = have.get((set_id, piece.id), 0) + 1
        if have[(set_id, piece.id)] > piece.quantity:
            raise RequestError(f"Bộ {set_id} có thừa chi tiết {piece.id} đã khóa.")
        placements.append(make_placement(piece, 180 if turned else 0, x, y, marker_id=1, set_id=set_id, locked=True))
    n_locked = len(placements)
    for set_id, size in size_of.items():
        for piece in inst.pieces_of(size):
            for _ in range(piece.quantity - have.get((set_id, piece.id), 0)):
                placements.append(make_placement(piece, 0, 0.0, 0.0, marker_id=1, set_id=set_id))
    ratio: dict[str, int] = {}
    for size in size_of.values():
        ratio[size] = ratio.get(size, 0) + 1
    return Marker(1, ratio, [1], placements), list(range(n_locked))
