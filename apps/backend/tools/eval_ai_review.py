"""
Замер ИИ-судьи на реальных планах — ДО того, как включать AI_REVIEW_ENABLED.

Прогоняет настоящий pipeline.run() (YOLO → судья → комнаты → ...) по уникальным
планам из storage/projects (дубли по md5 отбрасываются) и для каждого сохраняет:
  <md5>_marks.png  — ровно то, что видит модель (Set-of-Marks);
  <md5>_after.png  — решения: красное = применено (удалено/сменён тип),
                     жёлтое = модель хотела, картинка не подтвердила,
                     голубое = предложенные пропуски;
  <md5>_audit.json — полный аудит ai_review.
И сводку summary.csv: статус, сколько применено/отклонено, ошибка калибровки,
латентность, токены. Решения проверяются глазами по *_after.png — это и есть
замер точности (правильно убрал / зря хотел убрать / пропустил).

БД не трогает: pipeline.run() только считает. Ответы модели кешируются
(storage/ai_review_cache) — повторный прогон бесплатный.

Запуск (из apps/backend):
    PYTHONPATH=. venv/Scripts/python.exe tools/eval_ai_review.py --limit 20 --out ../../_eval
    PYTHONPATH=. venv/Scripts/python.exe tools/eval_ai_review.py --model glm-4.6v-flash --limit 20
    PYTHONPATH=. venv/Scripts/python.exe tools/eval_ai_review.py --fake --limit 3   # без сети
"""

import argparse
import copy
import csv
import glob
import hashlib
import json
import os

import cv2
import numpy as np

from app.core.config import settings
from app.parsing import ai_reviewer as ar
from app.parsing import pipeline as pl
from app.parsing.vlm_client import VLMClient, VLMUnavailable


class EmptyClient:
    """--fake: модель, которая ничего не находит. Проверка интеграции без сети."""
    model = "fake-empty"

    def is_configured(self):
        return True

    def ask_json(self, prompt, image_png):
        return {"calibration": [], "verdicts": [], "missing": []}, {"latency_s": 0.0}


class CacheOnlyClient:
    """
    --cache-only: только ответы из кеша, в сеть НЕ ходит (запросы платные).
    Для перепроверки правок CV на уже купленных ответах: кеш не зависит от CV.
    Промах кеша → план пропускается, а не оплачивается.
    """

    def __init__(self, model):
        self.model = model

    def is_configured(self):
        return True

    def ask_json(self, prompt, image_png):
        raise VLMUnavailable("нет в кеше (--cache-only, запрос не отправлен)")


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


def draw_after(img, walls, doors, windows, audit):
    out = img.copy()
    marks = ar.build_marks(walls, doors, windows)
    lists = {"wall": walls, "door": doors, "window": windows}
    lw = max(2, int(min(img.shape[:2]) / 300))
    color = {"applied": (0, 0, 255), "rejected_cv": (0, 200, 255)}
    for d in audit.get("decisions") or []:
        c = color.get(d["status"])
        if c is None:
            continue
        typ, idx = marks[d["id"]]
        it = lists[typ][idx]
        if typ == "wall":
            a, b = tuple(map(int, it["start"])), tuple(map(int, it["end"]))
            cv2.line(out, a, b, c, lw * 2)
            pos = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
        else:
            pos = tuple(map(int, it["position"]))
            cv2.circle(out, pos, max(int(it.get("width", 20)) // 2, 8), c, lw * 2)
        cv2.putText(out, f"{d['id']} {d['verdict']}", (pos[0] + 6, pos[1] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, c, 2, cv2.LINE_AA)
    for s in audit.get("suggestions") or []:
        c = (255, 200, 0) if s["status"] == "suggested" else (200, 200, 200)
        if "start" in s:
            cv2.line(out, tuple(map(int, s["start"])), tuple(map(int, s["end"])), c, lw)
        elif "position" in s:
            cv2.drawMarker(out, tuple(map(int, s["position"])), c, cv2.MARKER_CROSS, 30, lw)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--out", default="../../_eval")
    ap.add_argument("--model", help="модель вместо AI_MODEL из .env (тот же провайдер)")
    ap.add_argument("--fake", action="store_true", help="без сети: модель с пустым ответом")
    ap.add_argument("--cache-only", action="store_true",
                    help="без сети: только ответы из кеша (бесплатная перепроверка CV)")
    args = ap.parse_args()

    if args.fake:
        client = EmptyClient()
    elif args.cache_only:
        client = CacheOnlyClient(args.model or settings.AI_MODEL)
    else:
        client = VLMClient(settings.AI_API_BASE, args.model or settings.AI_MODEL, settings.AI_API_KEY)
    reviewer = ar.AIReviewer(client, None if args.fake else os.path.join(settings.STORAGE_PATH, "ai_review_cache"))

    # перехватываем вход судьи, чтобы нарисовать решения на тех же координатах.
    # КОПИЯ обязательна: дальше _normalize переписывает координаты стен на месте,
    # и картинка, нарисованная после run(), съезжает (поймано на первом прогоне).
    captured = {}

    class Capturing:
        def review(self, img, walls, doors, windows):
            captured.update(img=img, walls=copy.deepcopy(walls), doors=copy.deepcopy(doors),
                            windows=copy.deepcopy(windows))
            return reviewer.review(img, walls, doors, windows)

    settings.AI_REVIEW_ENABLED = True
    pl.get_ai_reviewer = lambda: Capturing()

    out_dir = os.path.join(args.out, client.model.replace("/", "_"))
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for h, path in unique_plans(settings.STORAGE_PATH)[:args.limit]:
        captured.clear()
        try:
            result = pl.parsing_pipeline.run(path)
        except Exception as e:
            rows.append({"md5": h, "file": path, "status": f"pipeline_error: {e}"})
            continue
        audit = result.get("ai_review") or {"status": "not_run"}
        row = {"md5": h, "file": path, "status": audit.get("status"), "reason": audit.get("reason", ""),
               "walls": len(captured.get("walls") or []), "doors": len(captured.get("doors") or []),
               "windows": len(captured.get("windows") or [])}
        if audit.get("status") == "ok":
            row.update(audit["summary"])
            row["missing"] = len(audit["suggestions"])
            row["walls_checked"] = audit.get("walls_checked")
            row["calib_err"] = audit["calibration"]["max_err_grid"]
            row["calib_trusted"] = audit["calibration"]["trusted"]
            row["cached"] = audit.get("cached")
            meta = audit.get("meta") or {}
            row["latency_s"] = meta.get("latency_s")
            row["tokens"] = (meta.get("usage") or {}).get("total_tokens")
        if captured.get("img") is not None:
            c = captured
            with open(os.path.join(out_dir, f"{h}_marks.png"), "wb") as f:
                f.write(ar.render_marks(c["img"], c["walls"], c["doors"], c["windows"]))
            # аудит уже в нормализованном пространстве — рисуем по снятой копии
            # входа (координаты оригинала), сопоставляя решения по ID меток
            cv2.imwrite(os.path.join(out_dir, f"{h}_after.png"),
                        draw_after(c["img"], c["walls"], c["doors"], c["windows"], audit))
        with open(os.path.join(out_dir, f"{h}_audit.json"), "w", encoding="utf-8") as f:
            json.dump(audit, f, ensure_ascii=False, indent=1)
        rows.append(row)
        print(f"{h[:8]} {row['status']:8} W{row['walls']} D{row['doors']} O{row['windows']} "
              f"applied={row.get('applied', '-')} rejected={row.get('rejected_cv', '-')} suggested={row.get('suggested', '-')} checked={row.get('walls_checked', '-')} "
              f"calib={row.get('calib_err', '-')} {row.get('latency_s', '-')}s {row.get('reason', '')}"
              .encode("ascii", "replace").decode())

    keys = sorted({k for r in rows for k in r})
    with open(os.path.join(out_dir, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"-> {out_dir}")


if __name__ == "__main__":
    main()
