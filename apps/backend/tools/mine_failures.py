"""
Добыча провалов детекции (active learning) — что размечать в первую очередь.

Зачем: размечать сотни планов наугад неэффективно. Прогоняем ТЕКУЩУЮ модель по
всему пулу планов, считаем признаки проблем и выдаём рейтинг «размечать первым».
150-300 отобранных планов дают больше прироста, чем тысячи случайных.

Ключевой сигнал — РАСХОЖДЕНИЕ МОДЕЛИ С ИЗОБРАЖЕНИЕМ. У нас есть независимая
проверка по чертежу (_refine_openings_from_image): если модель говорит «тут
проём», а на картинке в этом месте сплошная стена — проём не «снапнулся».
Высокая доля неснапнутых = модель врёт именно на этом плане.

Запуск (из apps/backend):
    PYTHONPATH=. venv/Scripts/python.exe tools/mine_failures.py
    PYTHONPATH=. venv/Scripts/python.exe tools/mine_failures.py --top 30 --out ../../_mining

Результат: CSV со всеми признаками + оверлеи худших планов для глаз.
Прогонять заново после каждого переобучения — увидишь, что реально починилось.
"""

import argparse
import csv
import glob
import hashlib
import math
import os
import statistics

import cv2
import numpy as np
from shapely.geometry import LineString
from shapely.ops import unary_union

from app.parsing.pipeline import ParsingPipeline
from app.parsing.yolo_seg_detector import yolo_seg_detector

MAX_PERP = 70  # как в _cut_openings: дальше этого проём отбрасывается


def wall_fragments(walls):
    """Число несвязных кусков сети стен. Много кусков = стены рвутся."""
    lines = []
    for w in walls:
        s, e = w.get("start"), w.get("end")
        if s and e and list(s) != list(e):
            try:
                lines.append(LineString([tuple(s), tuple(e)]))
            except Exception:
                pass
    if not lines:
        return 0
    try:
        merged = unary_union(lines).buffer(6)
        return len(getattr(merged, "geoms", [merged]))
    except Exception:
        return 0


def nearest_wall_dist(pos, walls):
    """Перпендикулярное расстояние до ближайшей стены."""
    best = None
    for w in walls:
        ax, ay = w["start"]
        bx, by = w["end"]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 == 0:
            continue
        t = max(0.0, min(1.0, ((pos[0] - ax) * dx + (pos[1] - ay) * dy) / l2))
        d = math.hypot(pos[0] - (ax + t * dx), pos[1] - (ay + t * dy))
        if best is None or d < best:
            best = d
    return best if best is not None else 1e9


def count_duplicates(items):
    """Пары одного типа практически в одном месте — модель дублирует детекцию."""
    dup = 0
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            pi = items[i].get("position")
            pj = items[j].get("position")
            if not pi or not pj:
                continue
            lim = 0.5 * max(items[i].get("width", 40), items[j].get("width", 40))
            if math.hypot(pi[0] - pj[0], pi[1] - pj[1]) < lim:
                dup += 1
    return dup


def analyze(path, pipe):
    img = cv2.imread(path)
    if img is None:
        return None
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    H, W = gray.shape

    res = yolo_seg_detector.detect(path)
    walls = res["walls"]
    doors = res["doors"]
    windows = res["windows"]
    openings = doors + windows

    confs = [o.get("confidence") for o in walls + openings if o.get("confidence") is not None]
    conf_mean = float(np.mean(confs)) if confs else 0.0

    # проёмы, которые пайплайн выбросит: слишком далеко от любой стены
    orphan = sum(1 for o in openings
                 if o.get("position") and nearest_wall_dist(o["position"], walls) > MAX_PERP)

    dup = count_duplicates(doors) + count_duplicates(windows)

    # ГЛАВНЫЙ сигнал: согласие модели с чертежом
    try:
        pipe._refine_openings_from_image(gray, walls, doors, windows)
    except Exception:
        pass
    snapped = sum(1 for o in openings if o.get("snapped"))
    unsnapped_frac = (1.0 - snapped / len(openings)) if openings else 1.0

    try:
        _, floor_ok = pipe._measure_floor_px(img)
    except Exception:
        floor_ok = False

    frags = wall_fragments(walls)

    # покрытие: габарит стен относительно кадра (мало = детекция потеряла план)
    xs, ys = [], []
    for w in walls:
        xs += [w["start"][0], w["end"][0]]
        ys += [w["start"][1], w["end"][1]]
    coverage = (((max(xs) - min(xs)) * (max(ys) - min(ys))) / float(W * H)) if xs else 0.0

    # Приоритет разметки: наверх всплывают ЯВНЫЕ отказы (нет стен/дверей, модель
    # расходится с чертежом), а не мелкие шероховатости.
    score = 0.0
    score += 2.0 if len(walls) < 4 else 0.0
    score += 1.0 if not doors else 0.0
    score += 0.5 if not windows else 0.0
    score += 1.5 * unsnapped_frac
    score += 1.0 * (orphan / len(openings) if openings else 1.0)
    score += 1.0 * min(1.0, dup / max(1, len(openings)))
    score += 1.0 if not floor_ok else 0.0
    score += 0.5 * min(1.0, frags / 5.0)
    score += 1.0 * max(0.0, 0.35 - coverage) / 0.35
    score += 0.8 * max(0.0, 0.5 - conf_mean) / 0.5

    norm = path.replace("\\", "/")
    project = norm.split("/projects/")[-1].split("/")[0][:8] if "/projects/" in norm else ""
    return {
        "file": norm,
        "project": project,
        "w": W, "h": H,
        "walls": len(walls), "doors": len(doors), "windows": len(windows),
        "wall_frags": frags,
        "conf_mean": round(conf_mean, 3),
        "unsnapped_frac": round(unsnapped_frac, 3),
        "orphan_openings": orphan,
        "dup_openings": dup,
        "floor_ok": int(bool(floor_ok)),
        "coverage": round(coverage, 3),
        "score": round(score, 3),
        "_walls": walls, "_doors": doors, "_windows": windows,
    }


def save_overlay(rec, out_dir, rank):
    img = cv2.imread(rec["file"])
    if img is None:
        return
    for w in rec["_walls"]:
        cv2.line(img, tuple(map(int, w["start"])), tuple(map(int, w["end"])), (0, 190, 0), 2)
    for o in rec["_doors"]:
        p = o.get("position")
        if p:
            cv2.circle(img, (int(p[0]), int(p[1])), 6, (0, 0, 255), 2)
    for o in rec["_windows"]:
        p = o.get("position")
        if p:
            cv2.circle(img, (int(p[0]), int(p[1])), 6, (255, 140, 0), 2)
    txt = "score=%.2f walls=%d doors=%d win=%d unsnap=%.2f orphan=%d dup=%d" % (
        rec["score"], rec["walls"], rec["doors"], rec["windows"],
        rec["unsnapped_frac"], rec["orphan_openings"], rec["dup_openings"])
    cv2.rectangle(img, (0, 0), (img.shape[1], 26), (255, 255, 255), -1)
    cv2.putText(img, txt, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    name = "%02d_%s_%s.png" % (rank, rec["project"], os.path.basename(rec["file"])[:12])
    cv2.imwrite(os.path.join(out_dir, name), img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="storage/projects/*/original/*")
    ap.add_argument("--out", default="../../_mining")
    ap.add_argument("--top", type=int, default=25, help="сколько худших сохранить оверлеями")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    files = [p for p in sorted(glob.glob(args.glob))
             if os.path.splitext(p)[1].lower() in (".jpg", ".jpeg", ".png")]
    print("plans found: %d" % len(files))

    pipe = ParsingPipeline.__new__(ParsingPipeline)
    recs = []
    for i, p in enumerate(files, 1):
        try:
            r = analyze(p, pipe)
        except Exception as e:
            print("  ERROR %s: %s" % (os.path.basename(p), str(e)[:60]))
            continue
        if r:
            recs.append(r)
        if i % 20 == 0:
            print("  processed %d/%d" % (i, len(files)))

    # Дедуп по содержимому файла: один и тот же план часто загружен в несколько
    # проектов (в пуле было 171 файл на 33 уникальных плана). Размечать копии
    # бессмысленно — оставляем по одному представителю и считаем число копий.
    by_hash = {}
    for r in recs:
        try:
            h = hashlib.md5(open(r["file"], "rb").read()).hexdigest()
        except Exception:
            h = "ERR:" + r["file"]
        by_hash.setdefault(h, []).append(r)
    uniq = []
    for h, group in by_hash.items():
        rep = group[0]
        rep["md5"] = h
        rep["copies"] = len(group)
        uniq.append(rep)
    print("unique plans: %d (of %d files)" % (len(uniq), len(recs)))
    recs = uniq

    recs.sort(key=lambda r: -r["score"])

    cols = ["score", "project", "file", "copies", "md5", "w", "h", "walls", "doors", "windows",
            "wall_frags", "conf_mean", "unsnapped_frac", "orphan_openings",
            "dup_openings", "floor_ok", "coverage"]
    csv_path = os.path.join(args.out, "mining_report.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        for r in recs:
            writer.writerow({k: r[k] for k in cols})

    ov_dir = os.path.join(args.out, "overlays")
    os.makedirs(ov_dir, exist_ok=True)
    for rank, r in enumerate(recs[:args.top], 1):
        save_overlay(r, ov_dir, rank)

    print("")
    print("=== SUMMARY (%d plans) ===" % len(recs))
    if recs:
        print("  score:          median=%.2f  worst=%.2f" % (
            statistics.median([r["score"] for r in recs]), recs[0]["score"]))
        print("  unsnapped_frac: median=%.2f" % statistics.median([r["unsnapped_frac"] for r in recs]))
        print("  plans with <4 walls:        %d" % sum(1 for r in recs if r["walls"] < 4))
        print("  plans with 0 doors:         %d" % sum(1 for r in recs if r["doors"] == 0))
        print("  plans with 0 windows:       %d" % sum(1 for r in recs if r["windows"] == 0))
        print("  plans with orphan openings: %d" % sum(1 for r in recs if r["orphan_openings"] > 0))
        print("  plans with duplicates:      %d" % sum(1 for r in recs if r["dup_openings"] > 0))
        print("  plans floor NOT confident:  %d" % sum(1 for r in recs if not r["floor_ok"]))
        print("")
        print("  TOP-15 to label first:")
        for i, r in enumerate(recs[:15], 1):
            print("   %2d. score=%.2f %s walls=%d d=%d w=%d unsnap=%.2f orph=%d dup=%d %dx%d" % (
                i, r["score"], r["project"], r["walls"], r["doors"], r["windows"],
                r["unsnapped_frac"], r["orphan_openings"], r["dup_openings"], r["w"], r["h"]))
    print("")
    print("  CSV:      %s" % csv_path)
    print("  overlays: %s" % ov_dir)


if __name__ == "__main__":
    main()
