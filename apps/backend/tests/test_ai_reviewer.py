"""
Офлайн-тесты ИИ-судьи: синтетический план + подставной ответ модели.
Сеть не нужна. Запуск: venv\\Scripts\\python -m pytest tests -q
"""

import json

import cv2
import numpy as np
import pytest

from app.parsing.ai_reviewer import (
    AIReviewer, Frame, PREFIX, build_marks, render_marks, transform_audit,
)
from app.parsing.vlm_client import VLMClient, VLMUnavailable, parse_json_reply

T = 12  # толщина стены на синтетическом плане, px


def make_plan(k=1):
    """
    Прямоугольная квартира 600×400 (×k): сплошные стены, дверь-разрыв в верхней
    стене, окно (светлая секция с тонкими линиями) в нижней, размерная линия под
    планом. Возвращает (картинка, стены, двери, окна) — как «детекция YOLO»,
    в которую подмешаны ложные элементы.
    """
    img = np.full((600 * k, 800 * k, 3), 255, np.uint8)
    s = lambda *v: tuple(int(c * k) for c in v)
    cv2.rectangle(img, s(100, 100), s(700, 500), (0, 0, 0), T * k)
    cv2.rectangle(img, s(350, 90), s(420, 110), (255, 255, 255), -1)   # дверь
    cv2.rectangle(img, s(300, 490), s(450, 510), (255, 255, 255), -1)  # окно
    for y in (494, 500, 506):
        cv2.line(img, s(300, y), s(450, y), (0, 0, 0), 1)
    cv2.line(img, s(100, 560), s(700, 560), (0, 0, 0), 1)              # размерная линия

    def wall(i, a, b):
        return {"id": f"wall_{i}", "start": list(s(*a)), "end": list(s(*b)), "thickness": T * k}

    walls = [
        wall(1, (100, 100), (700, 100)),
        wall(2, (700, 100), (700, 500)),
        wall(3, (700, 500), (100, 500)),
        wall(4, (100, 500), (100, 100)),
        wall(5, (100, 560), (700, 560)),  # ЛОЖНАЯ: размерная линия
    ]
    doors = [
        {"id": "door_1", "position": list(s(385, 100)), "width": 70 * k},  # настоящая
        {"id": "door_2", "position": list(s(100, 300)), "width": 70 * k},  # ложная: сплошная стена
        {"id": "door_3", "position": list(s(400, 300)), "width": 70 * k},  # ложная: середина комнаты
    ]
    windows = [{"id": "win_1", "position": list(s(375, 500)), "width": 150 * k}]  # настоящее
    return img, walls, doors, windows


class FakeClient:
    model = "fake-vlm"

    def __init__(self, reply=None, exc=None):
        self.reply, self.exc, self.calls = reply, exc, 0
        self.prompts = []

    def is_configured(self):
        return True

    def ask_json(self, prompt, image_png):
        self.calls += 1
        self.prompts.append(prompt)
        if self.exc:
            raise self.exc
        return json.loads(json.dumps(self.reply)), {"latency_s": 0.0}


def grid_center(frame, item):
    if "start" in item:
        return frame.to_grid((item["start"][0] + item["end"][0]) / 2, (item["start"][1] + item["end"][1]) / 2)
    return frame.to_grid(*item["position"])


def reply_for(img, walls, doors, windows, calib_shift=0):
    frame = Frame(img.shape[1], img.shape[0])
    calib = [{"id": "W1", "center": [c + calib_shift for c in grid_center(frame, walls[0])]},
             {"id": "W5", "center": [c + calib_shift for c in grid_center(frame, walls[4])]},
             {"id": "D3", "center": grid_center(frame, doors[2])}]
    return {
        "calibration": calib,
        "verdicts": [
            {"id": "W5", "verdict": "remove", "reason": "dimension line"},
            {"id": "W1", "verdict": "remove", "reason": "model is wrong here"},
            {"id": "D1", "verdict": "remove", "reason": "model is wrong here"},
            {"id": "D2", "verdict": "remove", "reason": "solid wall"},
            {"id": "D3", "verdict": "remove", "reason": "inside room"},
            {"id": "O1", "verdict": "retype", "new_type": "door", "reason": "?"},
            {"id": "W99", "verdict": "remove"},            # несуществующий ID
            {"id": "W2", "verdict": "explode"},             # мусорный вердикт
        ],
        "missing": [{"type": "wall", "from": [125, 167], "to": [125, 833], "reason": "left wall"},
                    {"type": "door", "at": [500, 500]}],
    }


def by_id(audit):
    return {d["id"]: d for d in audit["decisions"]}


# ───────────── Set-of-Marks: метки на настоящих местах ─────────────

@pytest.mark.parametrize("k", [1, 4])  # k=4 → картинка 3200 px, рендер уменьшает
def test_marks_drawn_at_true_position(k):
    img, walls, doors, windows = make_plan(k)
    png = render_marks(img, walls, doors, windows)
    out = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    sx, sy = out.shape[1] / img.shape[1], out.shape[0] / img.shape[0]
    assert abs(sx - sy) < 0.01, "масштаб по осям должен быть единым"
    # точка на стене W2 (вне подписи) — цвет стены, а не чертёж
    x, y = int(700 * k * sx), int(200 * k * sy)
    b, g, r = out[y, x].astype(int)
    assert r > 150 and b > 150 and g < 80, out[y, x]


def test_prompt_coords_in_grid():
    img, walls, doors, windows = make_plan()
    client = FakeClient({"verdicts": []})
    AIReviewer(client).review(img, walls, doors, windows)
    p = client.prompts[0]
    assert "W2: wall (875,167)-(875,833)" in p
    assert "D1: door at (481,167)" in p
    assert "O1: window at (469,833)" in p
    # калибровочные элементы — без координат, иначе модель пересчитает их из текста
    assert "W1: wall (position not given" in p and "(125,167)-(875,167)" not in p
    assert "W5: wall (position not given" in p


# ───────────── вердикты проверяются картинкой ─────────────

def test_verdicts_verified_by_image():
    img, walls, doors, windows = make_plan()
    reviewer = AIReviewer(FakeClient(reply_for(img, walls, doors, windows)))
    nw, nd, nwin, audit = reviewer.review(img, walls, doors, windows)
    d = by_id(audit)

    assert audit["status"] == "ok"
    assert d["W5"]["status"] == "applied"        # размерная линия — убрана
    assert d["W1"]["status"] == "rejected_cv"    # сплошная стена — не дали убрать
    assert d["D1"]["status"] == "rejected_cv"    # настоящий разрыв — не дали убрать
    assert d["D2"]["status"] == "applied"        # «дверь» в сплошной стене
    assert d["D3"]["status"] == "applied"        # «дверь» посреди комнаты
    assert d["O1"]["status"] == "applied"        # смена типа: проём на картинке есть
    assert "W99" not in d and "W2" not in d      # мусор из ответа отброшен

    assert [w["id"] for w in nw] == ["wall_1", "wall_2", "wall_3", "wall_4"]
    assert [x["id"] for x in nd] == ["door_1", "door_ai_2"]
    assert nd[1]["ai_retyped"] and nwin == []
    assert d["O1"]["new_id"] == "door_ai_2"  # по нему Confirm откатывает смену типа
    assert d["W5"]["original"]["id"] == "wall_5"  # удалённое сохранено для отката
    assert audit["summary"] == {"applied": 4, "rejected_cv": 2, "rejected_invalid": 0, "suggested": 0}
    # вход не мутирован
    assert len(walls) == 5 and len(doors) == 3 and "original" not in walls[4]


def test_calibration_gates_suggestions():
    img, walls, doors, windows = make_plan()
    ok = AIReviewer(FakeClient(reply_for(img, walls, doors, windows))).review(img, walls, doors, windows)[3]
    assert ok["calibration"]["trusted"] and ok["calibration"]["max_err_grid"] <= 1
    assert [s["status"] for s in ok["suggestions"]] == ["suggested", "suggested"]
    # предложенная стена лежит на настоящей левой стене → CV её подтверждает
    assert ok["suggestions"][0]["cv"]["wall_frac"] > 0.9

    bad = AIReviewer(FakeClient(reply_for(img, walls, doors, windows, calib_shift=80))).review(img, walls, doors, windows)[3]
    assert not bad["calibration"]["trusted"]
    assert {s["status"] for s in bad["suggestions"]} == {"untrusted_calibration"}


def test_duplicates_removed_but_one_kept():
    img, walls, doors, windows = make_plan()
    windows = windows + [dict(windows[0], id="win_2", position=[378, 501])]  # дубль окна
    doors = doors + [dict(doors[0], id="door_4", position=[388, 99])]        # дубль двери
    walls = walls + [dict(walls[1], id="wall_6", start=[701, 120], end=[701, 480])]  # дубль стены
    reply = {"verdicts": [{"id": "O1", "verdict": "remove", "reason": "duplicate of O2"},
                          {"id": "O2", "verdict": "remove", "reason": "duplicate of O1"},
                          {"id": "D4", "verdict": "remove", "reason": "duplicate"},
                          {"id": "W6", "verdict": "remove", "reason": "duplicate of W2"},
                          {"id": "W2", "verdict": "remove", "reason": "duplicate of W6"}]}
    nw, nd, nwin, audit = AIReviewer(FakeClient(reply)).review(img, walls, doors, windows)
    d = by_id(audit)
    assert d["O1"]["status"] == "applied" and "O2" in d["O1"]["why"]
    assert d["O2"]["status"] == "rejected_cv"      # пара: второй не удаляем
    assert d["D4"]["status"] == "applied" and "D1" in d["D4"]["why"]
    assert d["W6"]["status"] == "applied" and "W2" in d["W6"]["why"]
    assert d["W2"]["status"] == "rejected_cv"
    assert [w["id"] for w in nwin] == ["win_2"]
    assert "wall_2" in [w["id"] for w in nw] and "wall_6" not in [w["id"] for w in nw]


def test_outline_walls_recognized():
    # технический чертёж: стены — двойной контур, внутри белое (как план 22896745)
    img = np.full((600, 800, 3), 255, np.uint8)
    for off in (-6, 6):
        cv2.rectangle(img, (100 + off, 100 + off), (700 - off, 500 - off), (0, 0, 0), 1)
    cv2.line(img, (100, 560), (700, 560), (0, 0, 0), 1)  # размерная линия
    cv2.line(img, (0, 595), (799, 595), (0, 0, 0), 1)    # рамка листа
    walls = [{"id": f"wall_{i + 1}", "start": a, "end": b, "thickness": 12} for i, (a, b) in enumerate([
        ([100, 100], [700, 100]), ([700, 100], [700, 500]), ([700, 500], [100, 500]), ([100, 500], [100, 100]),
        ([100, 560], [700, 560]), ([0, 595], [799, 595])])]
    reply = {"verdicts": [{"id": f"W{i}", "verdict": "remove"} for i in (1, 5, 6)]}
    nw, _, _, audit = AIReviewer(FakeClient(reply)).review(img, walls, [], [])
    d = by_id(audit)
    assert d["W1"]["status"] == "rejected_cv" and d["W1"]["cv"]["wall_frac"] > 0.9
    assert d["W5"]["status"] == "applied" and d["W6"]["status"] == "applied"
    assert [w["id"] for w in nw] == ["wall_1", "wall_2", "wall_3", "wall_4"]
    assert audit["walls_checked"] == 3


def test_thin_partition_not_removed_automatically():
    # перегородка одной линией 4 px: ни заливки, ни контура — но это не размерная
    # линия (1 px). Удалять её по слову модели нельзя, только предложить.
    # Ось YOLO сдвинута от линии на 5 px, как на реальных планах (на оси линия
    # дала бы тушь по обе стороны и считалась бы стеной — тоже безопасно).
    img, walls, doors, windows = make_plan()
    cv2.line(img, (405, 106), (405, 494), (0, 0, 0), 4)
    walls = walls + [{"id": "wall_6", "start": [400, 106], "end": [400, 494], "thickness": T}]
    reply = {"verdicts": [{"id": "W6", "verdict": "remove", "reason": "furniture"},
                          {"id": "W5", "verdict": "remove", "reason": "dimension line"}]}
    nw, _, _, audit = AIReviewer(FakeClient(reply)).review(img, walls, doors, windows)
    d = by_id(audit)
    assert d["W6"]["status"] == "suggested" and d["W6"]["cv"]["line_px"] >= 3
    assert d["W5"]["status"] == "applied" and d["W5"]["cv"]["line_px"] <= 1
    assert "wall_6" in [w["id"] for w in nw]


def test_sheet_border_at_image_edge_is_not_a_wall():
    # рамка листа 2 px в последних строках кадра (как на плане 22896745): точки
    # за краем не должны «размножать» тёмную крайнюю строку
    img, walls, doors, windows = make_plan()
    img[-2:, :] = 0
    H, W = img.shape[:2]
    walls = walls + [{"id": "wall_6", "start": [5, H - 2], "end": [W - 5, H - 2], "thickness": T}]
    reply = {"verdicts": [{"id": "W6", "verdict": "remove", "reason": "sheet border"}]}
    nw, _, _, audit = AIReviewer(FakeClient(reply)).review(img, walls, doors, windows)
    d = by_id(audit)["W6"]
    assert d["status"] == "applied", d
    assert d["cv"]["wall_frac"] < 0.25 and d["cv"]["line_px"] <= 2


def test_edge_of_dark_furniture_is_not_a_wall():
    # «стена» YOLO по краю залитого серым дивана: заливка есть только с одной
    # стороны и тянется дальше 3 толщин — это не полоса стены. Удалять сразу
    # нельзя (под линией толстое тёмное), но и отклонять как «стену» неверно.
    img, walls, doors, windows = make_plan()
    cv2.rectangle(img, (250, 250), (400, 330), (90, 90, 90), -1)  # диван
    walls = walls + [{"id": "wall_6", "start": [250, 255], "end": [250, 325], "thickness": T}]
    reply = {"verdicts": [{"id": "W6", "verdict": "remove", "reason": "sofa"}]}
    _, _, _, audit = AIReviewer(FakeClient(reply)).review(img, walls, doors, windows)
    d = by_id(audit)["W6"]
    assert d["status"] == "suggested", d
    assert d["cv"]["wall_frac"] < 0.5


def test_wall_removal_only_suggested_when_style_uncheckable():
    # стены «нарисованы» белым (или YOLO сдвинут): CV не подтвердит ни одну —
    # значит и удаление по нему подтверждать нельзя
    img, walls, doors, windows = make_plan()
    img[:] = 255
    reply = {"verdicts": [{"id": "W5", "verdict": "remove", "reason": "dimension line"}]}
    nw, _, _, audit = AIReviewer(FakeClient(reply)).review(img, walls, doors, windows)
    d = by_id(audit)["W5"]
    assert d["status"] == "suggested" and d["cv"]["style_wall_share"] == 0.0
    assert len(nw) == 5


# ───────────── отказоустойчивость ─────────────

def test_unavailable_returns_input_unchanged():
    img, walls, doors, windows = make_plan()
    nw, nd, nwin, audit = AIReviewer(FakeClient(exc=VLMUnavailable("нет баланса"))).review(img, walls, doors, windows)
    assert (nw, nd, nwin) == (walls, doors, windows)
    assert audit["status"] == "skipped" and "баланс" in audit["reason"]


@pytest.mark.parametrize("reply", [{}, {"verdicts": "nope", "missing": 5}, {"verdicts": [1, None, {"id": []}]},
                                   {"calibration": [{"id": "W1", "center": "x"}], "missing": [{"type": "wall"}]}])
def test_garbage_reply_changes_nothing(reply):
    img, walls, doors, windows = make_plan()
    nw, nd, nwin, audit = AIReviewer(FakeClient(reply)).review(img, walls, doors, windows)
    assert audit["status"] == "ok"
    assert (nw, nd, nwin) == (walls, doors, windows)
    assert not audit["calibration"]["trusted"]


def test_cache_hit_skips_model(tmp_path):
    img, walls, doors, windows = make_plan()
    client = FakeClient(reply_for(img, walls, doors, windows))
    a1 = AIReviewer(client, str(tmp_path)).review(img, walls, doors, windows)[3]
    a2 = AIReviewer(client, str(tmp_path)).review(img, walls, doors, windows)[3]
    assert client.calls == 1
    assert a1["cached"] is False and a2["cached"] is True
    assert a1["decisions"] == a2["decisions"]


def test_transform_audit_to_normalized_space():
    img, walls, doors, windows = make_plan()
    audit = AIReviewer(FakeClient(reply_for(img, walls, doors, windows))).review(img, walls, doors, windows)[3]
    tx = lambda x, y: (int(x * 0.5 + 10), int(y * 0.5 + 10))
    transform_audit(audit, tx, 0.5)
    assert audit["space"] == "normalized_px"
    w5 = by_id(audit)["W5"]["original"]
    assert w5["start"] == [60, 290] and w5["thickness"] == T   # толщину _normalize не трогает
    assert by_id(audit)["D2"]["original"]["width"] == 35


# ───────────── клиент VLM ─────────────

@pytest.mark.parametrize("text", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure! Here: {"a": 1} hope it helps'])
def test_parse_json_reply(text):
    assert parse_json_reply(text) == {"a": 1}


class FakeResp:
    def __init__(self, status, body, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}
        self.text = json.dumps(body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), 0

    def post(self, *a, **kw):
        self.calls += 1
        return self.responses.pop(0)


OK = FakeResp(200, {"choices": [{"message": {"content": '{"verdicts": []}'}}], "usage": {"total_tokens": 5}})


def client(responses, sleeps):
    return VLMClient("https://x/v1", "m", "k", session=FakeSession(responses), sleep=sleeps.append)


def test_client_retries_429_with_retry_after():
    sleeps = []
    c = client([FakeResp(429, {"error": {"code": "1305"}}, {"Retry-After": "7"}), OK], sleeps)
    reply, meta = c.ask_json("p", b"png")
    assert reply == {"verdicts": []} and meta["attempts"] == 2 and sleeps == [7.0]


def test_client_reads_google_retry_delay_from_body():
    # Gemini: тело — список, пауза в details[].retryDelay, заголовка нет
    sleeps = []
    body = [{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                       "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"}]}}]
    c = client([FakeResp(429, body), OK], sleeps)
    c.ask_json("p", b"png")
    assert sleeps == [37.0]


def test_client_daily_quota_not_retried():
    # retryDelay 49773s = дневная квота: повторы её только сжигают
    sleeps = []
    body = [{"error": {"code": 429, "details": [{"retryDelay": "49773s"}]}}]
    c = client([FakeResp(429, body), OK], sleeps)
    with pytest.raises(VLMUnavailable, match="квота"):
        c.ask_json("p", b"png")
    assert c._session.calls == 1 and sleeps == []


def test_client_default_backoff_without_hint():
    sleeps = []
    c = client([FakeResp(503, [{"error": {"code": 503}}]), FakeResp(503, {}), OK], sleeps)
    c.ask_json("p", b"png")
    assert sleeps == [15.0, 30.0]


@pytest.mark.parametrize("resp", [FakeResp(429, {"error": {"code": "1113"}}), FakeResp(402, {"error": {}}),
                                  FakeResp(401, {"error": {}}),
                                  FakeResp(503, {"error": {"code": "model_tariff_unavailable"}})])
def test_client_no_retry_on_quota_or_auth(resp):
    sleeps = []
    c = client([resp, OK], sleeps)
    with pytest.raises(VLMUnavailable):
        c.ask_json("p", b"png")
    assert c._session.calls == 1 and sleeps == []


def test_client_gives_up_after_retries():
    sleeps = []
    c = client([FakeResp(503, {})] * 4, sleeps)
    with pytest.raises(VLMUnavailable):
        c.ask_json("p", b"png")
    assert c._session.calls == 4


def test_client_not_configured():
    with pytest.raises(VLMUnavailable):
        VLMClient("https://x/v1", "m", "").ask_json("p", b"png")
