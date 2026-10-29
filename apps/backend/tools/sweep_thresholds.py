"""
Подбор порогов инференса (conf / iou / масштабы) БЕЗ переобучения.

Идея метрики без ручной разметки: чертёж сам себе разметка. Проверка
_refine_openings_from_image говорит, соответствует ли задетектированный проём
РЕАЛЬНОМУ разрыву в стене на картинке. Отсюда прокси-точность:

    snap_rate = снапнувшиеся проёмы / все проёмы

Растёт conf -> меньше ложных срабатываний -> snap_rate выше, но проёмов меньше
(можно потерять настоящие). Ищем точку, где дубли падают, а число проёмов ещё
не проседает.

ВАЖНО: прокси, а не истина. Считаем только на планах, где image-refine вообще
работает (стиль «толстая тёмная стена»); на CAD-контурных планах он слепнет и
метрика бессмысленна — такие планы исключаются параметром --min-snap.

Запуск (из apps/backend):
    PYTHONPATH=. venv/Scripts/python.exe tools/sweep_thresholds.py
"""

import argparse
import csv
import math
import os

import cv2

from app.parsing.pipeline import ParsingPipeline
from app.parsing.yolo_seg_detector import yolo_seg_detector

MAX_PERP = 70


def count_duplicates(items):
    dup = 0
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            pi, pj = items[i].get("position"), items[j].get("position")
            if not pi or not pj:
                continue
            lim = 0.5 * max(items[i].get("width", 40), items[j].get("width", 40))
            if math.hypot(pi[0] - pj[0], pi[1] - pj[1]) < lim:
                dup += 1
    return dup


def evaluate(files, pipe, conf, iou, scales):
    tot_open = tot_snap = tot_dup = tot_walls = 0
    plans = 0
    for path in files:
        img = cv2.imread(path)
        if img is None:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        try:
            res = yolo_seg_detector.detect(path, conf=conf, iou=iou, scales=scales)
        except Exception:
            continue
        walls, doors, windows = res["walls"], res["doors"], res["windows"]
        openings = doors + windows
        try:
            pipe._refine_openings_from_image(gray, walls, doors, windows)
        except Exception:
            pass
        tot_open += len(openings)
        tot_snap += sum(1 for o in openings if o.get("snapped"))
        tot_dup += count_duplicates(doors) + count_duplicates(windows)
        tot_walls += len(walls)
        plans += 1
    if not plans:
        return None
    return {
        "conf": conf, "iou": iou, "scales": "x".join(str(s) for s in scales),
        "plans": plans,
        "openings_per_plan": round(tot_open / plans, 2),
        "snap_rate": round(tot_snap / tot_open, 3) if tot_open else 0.0,
        "dups_per_plan": round(tot_dup / plans, 2),
        "walls_per_plan": round(tot_walls / plans, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default="../../_mining/mining_report.csv",
                    help="CSV от mine_failures.py — берём из него набор планов")
    ap.add_argument("--min-snap", type=float, default=0.7,
                    help="брать планы, где на дефолтных порогах снапнулось >= этой доли")
    ap.add_argument("--out", default="../../_mining/sweep.csv")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.report, encoding="utf-8")))
    # уникальные по содержимому + только те, где image-refine работает
    seen, files = set(), []
    for r in rows:
        if 1.0 - float(r["unsnapped_frac"]) < args.min_snap:
            continue
        key = (r["w"], r["h"], r["walls"], r["doors"], r["windows"])
        if key in seen:
            continue
        seen.add(key)
        if os.path.exists(r["file"]):
            files.append(r["file"])
    print("plans in sweep set: %d" % len(files))
    if not files:
        print("nothing to sweep (try lower --min-snap)")
        return

    pipe = ParsingPipeline.__new__(ParsingPipeline)
    grid = []
    for scales in [(1024, 640), (1024,)]:
        for conf in [0.18, 0.30, 0.45]:
            grid.append((conf, 0.4, scales))

    results = []
    for conf, iou, scales in grid:
        r = evaluate(files, pipe, conf, iou, scales)
        if r:
            results.append(r)
            print("  conf=%.2f iou=%.1f scales=%-9s -> openings/plan=%5.2f snap_rate=%.3f dups/plan=%4.2f walls/plan=%5.2f" % (
                r["conf"], r["iou"], r["scales"], r["openings_per_plan"],
                r["snap_rate"], r["dups_per_plan"], r["walls_per_plan"]))

    if results:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
            w.writeheader()
            for r in results:
                w.writerow(r)
        print("saved: %s" % args.out)


if __name__ == "__main__":
    main()
