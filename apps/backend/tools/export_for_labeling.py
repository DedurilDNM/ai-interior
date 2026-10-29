"""
Готовит пакет для разметки с ПРЕАННОТАЦИЕЙ текущей моделью.

Зачем: размечать полигоны сегментации с нуля дорого. Если открыть картинку, где
модель уже проставила стены/двери/окна, человек только ПРАВИТ — это в 3-5 раз
быстрее. Плюс правки автоматически бьют в слабые места модели.

Что делает:
  1. дедуп по содержимому (в пуле 171 файл на 33 уникальных плана);
  2. ранжирует по приоритету из mine_failures.py (сначала провалы);
  3. кладёт картинки + преаннотацию в формате YOLO-seg (нормализованные полигоны);
  4. пишет data.yaml и priority.csv (что править внимательнее всего).

Преаннотация делается на ОДНОМ масштабе 1024 (как при обучении) и с пониженным
conf: для разметки важнее полнота (лишнее удалить проще, чем дорисовать), а
дубли от мультимасштаба только мешают разметчику.

Запуск (из apps/backend):
    PYTHONPATH=. venv/Scripts/python.exe tools/export_for_labeling.py
    PYTHONPATH=. venv/Scripts/python.exe tools/export_for_labeling.py --limit 20 --out ../../datasets/to_label
"""

import argparse
import csv
import hashlib
import os
import shutil

import cv2

from app.parsing.yolo_seg_detector import yolo_seg_detector

CLASS_NAMES = ["wall", "door", "window"]
CLASS_BY_KEYWORD = {"wall": 0, "door": 1, "window": 2}


def class_id_of(name):
    low = str(name).lower()
    for kw, cid in CLASS_BY_KEYWORD.items():
        if kw in low:
            return cid
    return None


def preannotate(path, conf, imgsz):
    """YOLO-seg строки: '<cls> x1 y1 x2 y2 ...' в нормализованных координатах."""
    model = yolo_seg_detector.model
    if model is None:
        return []
    img = cv2.imread(path)
    if img is None:
        return []
    H, W = img.shape[:2]
    lines = []
    results = model(path, verbose=False, conf=conf, iou=0.4, imgsz=imgsz, augment=False)
    for res in results:
        if res.boxes is None:
            continue
        has_masks = res.masks is not None and len(res.masks) > 0
        for i, b in enumerate(res.boxes):
            cid = class_id_of(model.names.get(int(b.cls[0]), ""))
            if cid is None:
                continue
            pts = None
            if has_masks and i < len(res.masks.xy):
                poly = res.masks.xy[i]
                if poly is not None and len(poly) >= 3:
                    pts = [(float(x) / W, float(y) / H) for x, y in poly]
            if pts is None:
                # без маски — прямоугольник из bbox (разметчик поправит)
                x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
                pts = [(x1 / W, y1 / H), (x2 / W, y1 / H), (x2 / W, y2 / H), (x1 / W, y2 / H)]
            flat = []
            for x, y in pts:
                flat.append("%.6f" % min(max(x, 0.0), 1.0))
                flat.append("%.6f" % min(max(y, 0.0), 1.0))
            lines.append("%d %s" % (cid, " ".join(flat)))
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default="../../_mining/mining_report.csv")
    ap.add_argument("--out", default="../../datasets/to_label")
    ap.add_argument("--limit", type=int, default=0, help="0 = все уникальные")
    ap.add_argument("--conf", type=float, default=0.15)
    ap.add_argument("--imgsz", type=int, default=1024)
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.report, encoding="utf-8")))

    # дедуп по содержимому файла
    by_hash = {}
    for r in rows:
        try:
            h = hashlib.md5(open(r["file"], "rb").read()).hexdigest()
        except Exception:
            continue
        by_hash.setdefault(h, []).append(r)
    uniq = []
    for h, group in by_hash.items():
        rep = dict(group[0])
        rep["copies"] = len(group)
        uniq.append(rep)
    uniq.sort(key=lambda r: -float(r["score"]))
    if args.limit:
        uniq = uniq[: args.limit]

    img_dir = os.path.join(args.out, "images")
    lbl_dir = os.path.join(args.out, "labels")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(lbl_dir, exist_ok=True)

    exported = []
    for rank, r in enumerate(uniq, 1):
        src = r["file"]
        ext = os.path.splitext(src)[1].lower()
        stem = "p%03d_%s" % (rank, r["project"] or "na")
        dst_img = os.path.join(img_dir, stem + ext)
        try:
            shutil.copyfile(src, dst_img)
        except Exception as e:
            print("  skip %s: %s" % (src, str(e)[:50]))
            continue
        try:
            lines = preannotate(src, args.conf, args.imgsz)
        except Exception as e:
            print("  preannotate failed %s: %s" % (stem, str(e)[:50]))
            lines = []
        with open(os.path.join(lbl_dir, stem + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        r["export_name"] = stem + ext
        r["preannot_objects"] = len(lines)
        exported.append(r)
        if rank % 10 == 0:
            print("  exported %d/%d" % (rank, len(uniq)))

    with open(os.path.join(args.out, "data.yaml"), "w", encoding="utf-8") as f:
        f.write("path: .\ntrain: images\nval: images\nnc: 3\nnames:\n")
        for i, n in enumerate(CLASS_NAMES):
            f.write("  %d: %s\n" % (i, n))

    cols = ["rank", "export_name", "score", "project", "copies", "preannot_objects",
            "w", "h", "walls", "doors", "windows", "unsnapped_frac",
            "orphan_openings", "dup_openings", "floor_ok", "file"]
    with open(os.path.join(args.out, "priority.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        for i, r in enumerate(exported, 1):
            row = {c: r.get(c, "") for c in cols}
            row["rank"] = i
            wr.writerow(row)

    print("")
    print("exported plans: %d" % len(exported))
    print("  images: %s" % img_dir)
    print("  labels: %s (YOLO-seg preannotation)" % lbl_dir)
    print("  data.yaml + priority.csv in %s" % args.out)
    print("")
    print("NEXT: import folder into CVAT/Roboflow as YOLOv8 segmentation,")
    print("      fix preannotation top-down by priority.csv, then split train/val.")


if __name__ == "__main__":
    main()
