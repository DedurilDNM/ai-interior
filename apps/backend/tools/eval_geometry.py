"""
Стенд геометрии: прогоняет настоящий pipeline.run() по уникальным планам из
storage/projects и рисует ИТОГ (то, что уйдёт в 3D) поверх исходной картинки —
контур стен, проёмы, комнаты. Смотреть глазами: совпало ли с чертежом.

ИИ-судья здесь ВЫКЛЮЧЕН принудительно (запросы платные); БД не трогается.

Запуск (из apps/backend):
    PYTHONPATH=. venv/Scripts/python.exe tools/eval_geometry.py --out ../../_eval_geo
    PYTHONPATH=. venv/Scripts/python.exe tools/eval_geometry.py --only 9ed23641 7c1b515c
Результат: листы sheet_N.png, по плану <md5>.png и summary.csv
(источник геометрии, число стен/проёмов/комнат, масштаб, время).
"""

import argparse
import csv
import glob
import hashlib
import os
import time

import cv2
import numpy as np

from app.core.config import settings

settings.AI_REVIEW_ENABLED = False          # до импорта пайплайна: никаких платных запросов

from app.parsing import pipeline as pl      # noqa: E402

ROOM_COLORS = [(230, 216, 200), (200, 230, 210), (210, 210, 240), (200, 235, 240), (235, 215, 235), (215, 235, 215)]


def unique_plans(root):
    seen, out = set(), []
    for p in sorted(glob.glob(os.path.join(root, "projects", "*", "original", "*"))):
        if not p.lower().endswith((".png", ".jpg", ".jpeg")):
            continue
        with open(p, "rb") as f:
            h = hashlib.md5(f.read()).hexdigest()
        if h not in seen:
            seen.add(h)
            out.append((h, p))
    return out


def draw_result(img, res, k=2.0):
    """Итог пайплайна поверх картинки. Координаты результата нормализованы → обратно в пиксели оригинала."""
    norm = (res.get("geometry") or {}).get("norm") or {"scale": 1.0, "dx": 0.0, "dy": 0.0}

    def back(pts):
        a = np.asarray(pts, np.float64)
        a = (a - [norm["dx"], norm["dy"]]) / norm["scale"]
        return np.round(a * k).astype(np.int32)

    out = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    out = cv2.addWeighted(out, 0.45, np.full_like(out, 255), 0.55, 0)
    lay = out.copy()
    for i, r in enumerate(res.get("rooms") or []):
        if len(r["polygon"]) >= 3:
            cv2.fillPoly(lay, [back(r["polygon"])], ROOM_COLORS[i % len(ROOM_COLORS)])
    out = cv2.addWeighted(lay, 0.55, out, 0.45, 0)
    lay = out.copy()
    for rw in res.get("render_walls") or []:
        cv2.fillPoly(lay, [back(rw["polygon"])] + [back(h) for h in rw.get("holes", [])], (70, 70, 70))
    for o in res.get("openings") or []:
        cv2.fillPoly(lay, [back(o["polygon"])], (40, 170, 40) if o["type"] == "door" else (230, 140, 30))
    out = cv2.addWeighted(lay, 0.75, out, 0.25, 0)
    for rw in res.get("render_walls") or []:
        cv2.polylines(out, [back(rw["polygon"])] + [back(h) for h in rw.get("holes", [])], True, (0, 0, 0), 1, cv2.LINE_AA)
    return out


def sheet(images, labels, cols, cell, path):
    rows = (len(images) + cols - 1) // cols
    out = np.full((rows * cell, cols * cell, 3), 255, np.uint8)
    for i, (im, lb) in enumerate(zip(images, labels)):
        s = (cell - 26) / max(im.shape[:2])
        r = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        y, x = (i // cols) * cell, (i % cols) * cell
        out[y + 22:y + 22 + r.shape[0], x + 4:x + 4 + r.shape[1]] = r
        cv2.putText(out, lb, (x + 4, y + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 200), 1, cv2.LINE_AA)
    cv2.imwrite(path, out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../../_eval_geo")
    ap.add_argument("--only", nargs="*", help="префиксы md5 планов")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    plans = unique_plans(settings.STORAGE_PATH)
    if args.only:
        plans = [x for x in plans if any(x[0].startswith(o) for o in args.only)]
    if args.limit:
        plans = plans[:args.limit]

    rows, ims, lbs = [], [], []
    for h, path in plans:
        t0 = time.time()
        try:
            res = pl.parsing_pipeline.run(path)
        except Exception as e:
            rows.append({"md5": h[:8], "source": f"CRASH {type(e).__name__}: {e}"})
            print(h[:8], "CRASH", type(e).__name__, e)
            continue
        g = res.get("geometry") or {}
        row = {"md5": h[:8], "source": g.get("source"), "style": g.get("style", ""), "coverage": g.get("coverage", ""),
               "reason": g.get("reason", ""), "walls": len(res["walls"]), "doors": len(res["doors"]),
               "windows": len(res["windows"]), "rooms": len(res["rooms"]), "openings3d": len(res.get("openings", [])),
               "ppm": (res.get("scale") or {}).get("pixels_per_meter"),
               "scale_method": (res.get("scale") or {}).get("scale_method", ""), "sec": round(time.time() - t0, 1)}
        rows.append(row)
        print(" ".join(f"{k}={v}" for k, v in row.items() if v != "").encode("ascii", "replace").decode())
        img = cv2.imread(path)
        if img is not None and res["walls"]:
            vis = draw_result(img, res)
            cv2.imwrite(os.path.join(args.out, f"{h[:8]}.png"), vis)
            ims.append(vis)
            lbs.append(f"{h[:8]} {row['source']} W{row['walls']} D{row['doors']} O{row['windows']} R{row['rooms']}")
    for i in range(0, len(ims), 4):
        sheet(ims[i:i + 4], lbs[i:i + 4], 2, 920, os.path.join(args.out, f"sheet_{i // 4}.png"))
    keys = sorted({k for r in rows for k in r})
    with open(os.path.join(args.out, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
