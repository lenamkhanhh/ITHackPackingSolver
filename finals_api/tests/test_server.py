"""The bridge without HTTP, then the whole path: page request -> server -> worker process -> page data."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import partial
import gzip
from dataclasses import replace
import json
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request as HttpRequest, urlopen

import pytest

from finals_api import server
from finals_api.bridge import RequestError, marker_to_renest, parse_request, web_piece
from finals_core.checker import check_solution
from finals_core.pipeline import nest_single_marker
from finals_core.schema import Limits, Marker, Solution, load_instance, make_placement, rotate_instance

SHAPE = [[0, 0], [300, 0], [300, 40], [120, 90], [0, 60]]
INPUT = {"W": 500, "order": {"S": 12, "M": 18}, "pieces": [
    {"id": pid, "size": s, "quantity": q, "vertices": v} for s in ("S", "M")
    for pid, q, v in (("A", 2, [[0, 0], [100, 0], [100, 100], [0, 100]]), ("B", 1, SHAPE))]}
SETTINGS = {"mode": "free", "theta": None, "maxLayers": None, "maxSets": None, "tableLength": None, "angles": {}}


def request(task="solve", **kw):
    settings = {**SETTINGS, **kw.pop("settings", {})}
    return {"task": task, "input": INPUT, "settings": settings, "seconds": 10, **kw}


def core_markers(plan):
    """What finals_web/js/plan.js draws for a plan, as checkable markers."""
    inst = rotate_instance(load_instance(INPUT), plan["theta"])
    out = []
    for m in plan["markers"]:
        placed = [make_placement(inst.pieces[p["type"]], 180 if p["turned"] else 0, p["x"], p["y"], set_id=p["set"])
                  for p in m["placed"]]
        out.append(Marker(m["id"], {}, m["spreads"], placed))
    return inst, out


# ------------------------------------------------------------------------------------------------------- bridge
@pytest.mark.parametrize("change", [
    {"task": "rm"}, {"input": None}, {"input": {"W": 1}}, {"input": {**INPUT, "W": -5}},
    {"input": {**INPUT, "order": {"S": 0}}}, {"input": {**INPUT, "order": {"XXL": 3}}},
    {"settings": {"mode": "sideways"}}, {"settings": {"maxSets": 2.5}}, {"settings": {"maxLayers": -1}},
    {"settings": {"tableLength": "8000"}}, {"settings": {"angles": {"A": 90}}}, {"theta": "x"},
    {"seconds": -3}, {"task": "nest", "sets": []}, {"task": "nest", "sets": [{"id": 1, "size": "L"}]},
    {"task": "nest", "sets": [{"id": 1, "size": "S"}, {"id": 1, "size": "M"}]}])
def test_bad_requests_are_refused(change):
    with pytest.raises(RequestError):
        parse_request(request(**change))


def test_time_is_clamped_and_theta_is_proposed_unless_given():
    r = parse_request(request(seconds=9999))
    assert r.seconds == 240.0 and r.find_theta and r.instance.pieces == load_instance(INPUT).pieces
    fixed = parse_request(request(theta=90))
    assert not fixed.find_theta and fixed.instance.pieces[0].vertices[1] == (0.0, 100.0)


def test_locked_pieces_with_quantity_two():
    sets = [{"id": 7, "size": "S"}]
    lock = {"type": 0, "set": 7, "turned": True, "x": 100, "y": 100}
    marker, locked, settled = marker_to_renest(parse_request(request("nest", sets=sets, locked=[lock])))
    assert locked == [0] and settled == [] and [p.piece_id for p in marker.placements] == ["A", "A", "B"]
    for bad in ([lock] * 3, [{**lock, "set": 8}], [{**lock, "type": 99}], [{**lock, "type": 2}], [{**lock, "x": None}], ["?"]):
        with pytest.raises(RequestError):
            marker_to_renest(parse_request(request("nest", sets=sets, locked=bad)))


def test_only_pieces_in_the_way_lose_their_place():
    sets = [{"id": 1, "size": "S"}]
    lock = {"type": 0, "set": 1, "turned": False, "x": 0, "y": 0}
    others = [{**lock, "x": 50}, {"type": 1, "set": 1, "turned": False, "x": 0, "y": 120}]        # 50 overlaps the lock
    marker, locked, settled = marker_to_renest(parse_request(request("nest", sets=sets, locked=[lock], others=others)))
    assert locked == [0] and settled == [1] and [p.piece_id for p in marker.placements] == ["A", "B", "A"]


def test_renest_keeps_locks_and_never_makes_a_good_marker_longer():
    from finals_api.worker import renest
    inst = load_instance(INPUT)
    ratio = {"S": 2, "M": 2}
    start, _ = nest_single_marker(inst, ratio, "free_180", time_s=3.0, workers=4)
    pieces = [web_piece(inst, p, p.set_id) for p in start.placements]
    sets = [{"id": i, "size": s} for i, s in enumerate(["S", "S", "M", "M"], start=1)]
    out = renest(parse_request(request("nest", sets=sets, locked=pieces[3:5], others=pieces[:3] + pieces[5:], seconds=3)))
    assert out.length <= start.length + 1e-6 and len(out.placements) == len(pieces)
    assert [web_piece(inst, p, p.set_id)["x"] for p in out.placements[:2]] == [p["x"] for p in pieces[3:5]]
    one = replace(inst, order=ratio)
    assert check_solution(one, Solution([out]).to_output_json(), "free_180").ok


# ----------------------------------------------------------------------------------------------------------- HTTP
@pytest.fixture(scope="module")
def base():
    jobs = server.Jobs()
    httpd = server.Server(("127.0.0.1", 0), partial(server.Handler, jobs=jobs))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    for job in list(jobs.jobs.values()):
        jobs.cancel(job)
    httpd.shutdown()


def call(url, method="GET", body=None, kind="application/json"):
    data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
    try:
        with urlopen(HttpRequest(url, data, {"Content-Type": kind}, method=method), timeout=20) as r:
            return r.status, json.loads(r.read())
    except HTTPError as e:
        return e.code, json.loads(e.read())


def until(url, test, limit=40.0):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        view = call(url)[1]
        if test(view):
            return view
        time.sleep(0.2)
    raise AssertionError(f"timed out: {view}")


def start(base, body):
    status, out = call(f"{base}/api/jobs", "POST", body)
    assert status == 201, out
    return f"{base}/api/jobs/{out['id']}"


def test_solve_gives_three_valid_plans(base):
    view = until(start(base, request(settings={"maxLayers": 5})), lambda v: v["state"] != "running" and v["state"] != "queued")
    assert view["state"] == "ready", view
    plans = view["result"]["plans"]
    assert len(plans) >= 3 and plans[0]["name"] == "Ít vải nhất"
    for plan in plans:
        inst, markers = core_markers(plan)
        assert plan["theta"] == plans[0]["theta"] and 0 <= plan["theta"] < 180
        assert check_solution(inst, Solution(markers).to_output_json(), "free_180", Limits(max_plies=5)).ok


def test_finish_keeps_the_best_plan_and_the_queue_moves_on(base):
    first, second = start(base, request(seconds=200)), start(base, request(seconds=200))
    assert until(second, lambda v: "ahead" in v)["ahead"] == 1
    assert call(f"{second}/finish", "POST", {})[0] == 409
    until(first, lambda v: v.get("best") and v["nested"] >= 6)
    status, live = call(f"{first}/best")                       # drawn by the page while the search runs
    assert status == 200 and live["version"] >= 1 and 0 < live["at"] <= 200
    inst, markers = core_markers(live["plans"][0])
    assert check_solution(inst, Solution(markers).to_output_json(), "free_180").ok
    assert call(f"{second}/best")[0] == 409
    status, view = call(f"{first}/finish", "POST", {})
    assert status == 200
    view = until(first, lambda v: v["state"] in server.DONE, server.FINISH_S + 5)
    assert view["state"] == "ready" and view["result"]["stopped"] and len(view["result"]["plans"]) >= 3
    for plan in view["result"]["plans"]:
        inst, markers = core_markers(plan)
        assert check_solution(inst, Solution(markers).to_output_json(), "free_180").ok
    until(second, lambda v: v["state"] == "running", 10)
    assert call(second, "DELETE")[1]["state"] == "cancelled"


def test_nest_keeps_locked_pieces_and_set_ids(base):
    lock = {"type": 0, "set": 9, "turned": True, "x": 400.25, "y": 300.5, "locked": True}
    sets = [{"id": 4, "size": "M"}, {"id": 9, "size": "S"}]
    view = until(start(base, request("nest", theta=0, sets=sets, locked=[lock], seconds=3)), lambda v: v["state"] in server.DONE)
    placed = view["result"]["placed"]
    assert lock in placed and len(placed) == 6 and {p["set"] for p in placed} == {4, 9}
    free = until(start(base, request("nest", sets=sets, seconds=3)), lambda v: v["state"] in server.DONE)["result"]["placed"]
    assert {(p["set"], p["type"] >= 2) for p in free} == {(4, True), (9, False)}


def test_impossible_limits_are_explained(base):
    view = until(start(base, request(settings={"tableLength": 50})), lambda v: v["state"] in server.DONE)
    assert view["state"] == "failed" and "Hãy tăng chiều dài bàn cắt" in view["error"]


def test_hostile_requests(base):
    assert call(f"{base}/api/jobs", "POST", b"{", "application/json")[0] == 400
    assert call(f"{base}/api/jobs", "POST", b"[" * 100000, "application/json")[0] == 400
    assert call(f"{base}/api/jobs", "POST", request(), "text/plain")[0] == 415
    assert call(f"{base}/api/jobs", "POST", [1])[0] == 400
    assert call(f"{base}/api/jobs/unknown")[0] == 404
    for path in ("/../pytest.ini", "/%2e%2e/pytest.ini", "/..%5cpytest.ini", "/js/"):
        try:
            with urlopen(base + path, timeout=5) as r:       # an odd path may lead to the start page, never outside
                assert r.read() == (server.WEB / "index.html").read_bytes()
        except HTTPError as e:
            assert e.code == 404


def test_unusual_but_legal_input_is_read():
    square = [[0, 0], [0, 100], [100, 100], [100, 0]]                                               # clockwise
    raw = {"W": "1450", "note": "x", "order": {"S": 0, "M": 5.0, "L": "3", "XXL": 0}, "pieces": [
        {"id": 7, "size": "M", "quantity": "2", "vertices": square + [[0, 0]], "color": "red"},      # closed
        {"id": 8, "size": "L", "quantity": 1.0, "vertices": [["0", 0], [50, 0], [50, 0], [100, 0], [100, 90]]}]}
    inst = parse_request(request(input=raw)).instance
    assert inst.W == 1450 and inst.sizes() == ["M", "L"] and [p.id for p in inst.pieces] == ["7", "8"]
    assert inst.pieces[0].quantity == 2 and [list(v) for v in inst.pieces[0].vertices] == square
    assert len(inst.pieces[1].vertices) == 4                                     # the collinear vertex stays


@pytest.mark.parametrize("change, words", [
    ({"W": "rộng"}, "Khổ vải"), ({"W": 10 ** 400}, "Khổ vải"), ({"order": [1]}, "đơn hàng"),
    ({"order": {"S": 2.5}}, "số nguyên"), ({"order": {"S": float("inf")}}, "số nguyên"), ({"order": {"L": 5}}, "không có chi tiết cỡ L"),
    ({"pieces": [{"id": "A"}]}, "thiếu id hoặc size"), ({"pieces": [INPUT["pieces"][0]] * 2}, "hai lần"),
    ({"pieces": [{**INPUT["pieces"][0], "quantity": 10 ** 9}]}, "quantity"),
    ({"pieces": [{**INPUT["pieces"][0], "vertices": [[0, 0], [1, 1]]}]}, "3 đỉnh"),
    ({"pieces": [{**INPUT["pieces"][0], "vertices": [[0, 0, 0], [1], 5]}]}, "danh sách đỉnh")])
def test_input_mistakes_are_named_in_vietnamese(change, words):
    with pytest.raises(RequestError) as e:
        parse_request(request(input={**INPUT, **change}))
    assert words in str(e.value) and not any(w in str(e.value) for w in ("needs", "must", "piece ", "could not"))


def test_unusual_shapes_are_solved(base):
    raw = {"W": 500, "order": {"S": 0, "M": 6}, "pieces": [
        {"id": 1, "size": "M", "quantity": 2, "vertices": [[0, 0], [0, 100], [100, 100], [100, 0], [0, 0]]},
        {"id": 2, "size": "M", "quantity": 1, "vertices": [[0, 0], [150, 0], [300, 0], [300, 40], [120, 90], [0, 60], [0, 0]]}]}
    body = json.dumps(request(input=raw, settings={"tableLength": 2000, "maxLayers": 80})).encode("utf-8-sig")
    view = until(start(base, body), lambda v: v["state"] in server.DONE)
    assert view["state"] == "ready", view
    for plan in view["result"]["plans"]:                     # checked against the file as the visitor gave it
        inst = rotate_instance(load_instance(raw), plan["theta"])
        markers = [Marker(m["id"], {}, m["spreads"], [make_placement(inst.pieces[p["type"]], 180 if p["turned"] else 0,
                                                                     p["x"], p["y"], set_id=p["set"]) for p in m["placed"]])
                   for m in plan["markers"]]
        assert check_solution(inst, Solution(markers).to_output_json(), "free_180", Limits(max_plies=80, max_table_len=2000)).ok


def test_a_visitor_who_left_does_not_block_the_next(base, monkeypatch):
    left = start(base, request(seconds=200))
    until(left, lambda v: v["state"] == "running")
    monkeypatch.setattr(server, "GONE_S", 1.5)
    waiting = start(base, request(seconds=200))
    until(waiting, lambda v: v["state"] == "running", 15)
    assert "nhường lượt" in call(left)[1]["error"]
    call(waiting, "DELETE")


def test_a_worker_that_cannot_start_does_not_stop_the_queue(base, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(server, "ROOT", server.ROOT / "missing")                              # Popen raises
        view = until(start(base, request()), lambda v: v["state"] in server.DONE, 10)
        assert view["state"] == "failed" and "tính lại" in view["error"]
    job = start(base, request(seconds=200))
    until(job, lambda v: v["state"] == "running", 10)
    call(job, "DELETE")


def test_left_visitors_do_not_fill_the_queue(monkeypatch):
    monkeypatch.setattr(server.threading.Thread, "start", lambda self: None)           # nothing runs
    jobs = server.Jobs()
    first = [jobs.add(request()) for _ in range(server.MAX_WAITING)]
    with pytest.raises(OverflowError):
        jobs.add(request())
    first[0].seen -= server.GONE_S + 1
    jobs.add(request())
    assert first[0].state == "cancelled" and first[1].state == "queued"


def test_page_files_are_compressed_and_only_page_files_are_served(base):
    def get(path, **headers):
        return urlopen(HttpRequest(base + path, headers={"Accept-Encoding": "gzip", **headers}), timeout=10)
    for path, name in (("/js/plan.js", "js/plan.js"), ("/", "index.html"), ("/ban-cat.html?x=1", "ban-cat.html")):
        with get(path) as r:
            data, stamp = r.read(), r.headers["Last-Modified"]
            assert r.headers["Content-Encoding"] == "gzip" and gzip.decompress(data) == (server.WEB / name).read_bytes()
        with pytest.raises(HTTPError) as e:
            get(path, **{"If-Modified-Since": stamp})
        assert e.value.code == 304
    with urlopen(f"{base}/js/plan.js", timeout=10) as r:
        assert r.headers["Content-Encoding"] is None and r.read() == (server.WEB / "js/plan.js").read_bytes()
    for path in ("/serve.py", "/README.md", "/package.json", "/test/plan.test.js", "/tools/parity.py", "/js"):
        with pytest.raises(HTTPError) as e:
            get(path)
        assert e.value.code == 404


def test_impossible_limits_are_explained_in_plain_vietnamese():
    from finals_api.bridge import why_failed, why_impossible
    from finals_core.schema import Limits, Marker, load_instance
    inst = load_instance({"W": 400, "order": {"M": 5}, "pieces": [
        {"id": "than", "size": "M", "quantity": 1, "vertices": [[0, 0], [1000, 0], [1000, 480], [0, 480]]}]}, "x")
    assert "than cỡ M" in why_impossible(inst, Limits()) and "khổ vải 400 mm" in why_impossible(inst, Limits())
    wide = load_instance({"W": 1450, "order": {"M": 5}, "pieces": [
        {"id": "than", "size": "M", "quantity": 1, "vertices": [[0, 0], [1000, 0], [1000, 480], [0, 480]]}]}, "x")
    assert why_impossible(wide, Limits()) is None and why_impossible(wide, Limits(max_table_len=900)) is None   # turned by 90
    assert "bàn cắt 450 mm" in why_impossible(wide, Limits(max_table_len=450))
    from finals_core.schema import make_placement
    one = Marker(1, {"M": 1}, [5], [make_placement(wide.piece("M", "than"), 0, 0.0, 0.0, marker_id=1, set_id=1)])
    text = why_failed(wide, Limits(max_table_len=900), [one])
    assert "một bộ cỡ M" in text and "1.000 mm" in text
    assert not any(w in text for w in ("limit", "max_", "outside"))


def test_a_page_opened_through_a_tunnel_gets_every_file(base):
    """A tunnel opens many connections at once; none may be refused."""
    with ThreadPoolExecutor(60) as pool:
        got = list(pool.map(lambda _: urlopen(f"{base}/js/plan.js", timeout=15).status, range(200)))
    assert got == [200] * 200
