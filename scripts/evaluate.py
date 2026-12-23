#!/usr/bin/env python
"""Evaluate a trained pod detector: detection mAP + counting accuracy.

* Detection metrics (mAP50, mAP50-95, P, R) are computed on the **test split**
  (all 878 Renshou images, never seen during training).
* Counting is reported at a **fixed deployment threshold** (``--conf``, default
  0.25) and, for comparison, at the threshold tuned on the val split.
* A threshold sweep is printed/exported for analysis only (it is computed on
  the test set, so it must never be used as the deployed threshold).
* Counting metrics: R2, MAE, MAPE, RMSE, +-1 / +-5 hit rate, error histogram.

Usage:
    python scripts/evaluate.py --weights weights/pod11s_best.pt --name pod11s
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

from _data_paths import resolve_data_yaml

ROOT = Path(__file__).resolve().parents[1]
YOLO = ROOT / "data" / "yolo"
DATA = ROOT / "configs" / "data.yaml"
REPORTS = ROOT / "reports"
FIGS = REPORTS / "figures"

MIN_CONF = 0.05
THRESHOLDS = np.round(np.arange(MIN_CONF, 0.551, 0.01), 3)
SWEEP = np.round(np.arange(0.05, 0.701, 0.05), 3)

# set from --data in main(); keeps the module-level helpers simple
YOLO_DIR = YOLO


def load_data_cfg(path: str) -> dict:
    """Read a data.yaml and return its parsed mapping."""
    import yaml

    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

# Reference numbers reported by the original paper (YOLO POD, Plant Methods 2023)
PAPER = {"model": "YOLO POD", "AP50": 0.839, "AP50_VOC": 0.8741,
         "R2": 0.967, "MAE": 4.18, "MAPE": 10.0, "RMSE": 6.48}


def gt_counts(split: str) -> dict[str, int]:
    labels = YOLO_DIR / "labels" / split
    out = {}
    for p in sorted(labels.glob("*.txt")):
        n = sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip())
        out[p.stem] = n
    return out


def predict_confidences(model, split: str, imgsz: int, batch: int, device: str) -> dict[str, np.ndarray]:
    """Per-image array of box confidences (all boxes with conf >= MIN_CONF)."""
    img_dir = YOLO_DIR / "images" / split
    paths = sorted(img_dir.glob("*.jpg"))
    print(f"  predicting {len(paths)} images from {img_dir.name} ...")
    out: dict[str, np.ndarray] = {}
    for i in range(0, len(paths), batch):
        chunk = [str(p) for p in paths[i:i + batch]]
        results = model.predict(chunk, imgsz=imgsz, conf=MIN_CONF, iou=0.7,
                                device=device, verbose=False, max_det=1000)
        for p, r in zip(chunk, results):
            conf = r.boxes.conf.cpu().numpy() if r.boxes is not None and len(r.boxes) else np.array([])
            out[Path(p).stem] = conf
    return out


def counting_metrics(gt: dict[str, int], confs: dict[str, np.ndarray], thr: float) -> dict:
    keys = sorted(set(gt) & set(confs))
    y_true = np.array([gt[k] for k in keys], dtype=float)
    y_pred = np.array([float((confs[k] >= thr).sum()) for k in keys], dtype=float)
    err = y_pred - y_true
    ss_res = float(((y_true - y_pred) ** 2).sum())
    ss_tot = float(((y_true - y_true.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    nz = y_true > 0
    return {
        "n_images": int(len(keys)),
        "threshold": float(thr),
        "R2": round(r2, 4),
        "MAE": round(float(np.abs(err).mean()), 3),
        "RMSE": round(float(np.sqrt((err ** 2).mean())), 3),
        "MAPE": round(float((np.abs(err[nz]) / y_true[nz]).mean() * 100), 2),
        "bias": round(float(err.mean()), 3),
        "hit_pm1_pct": round(float((np.abs(err) <= 1).mean() * 100), 1),
        "hit_pm5_pct": round(float((np.abs(err) <= 5).mean() * 100), 1),
        "count_corr": round(float(np.corrcoef(y_true, y_pred)[0, 1]), 4),
    }, y_true, y_pred


def make_figures(y_true, y_pred, tag: str, region: str = "test") -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGS.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(5.2, 5.0), dpi=160)
    ax.scatter(y_true, y_pred, s=7, alpha=0.45, edgecolors="none", color="#1f77b4")
    lim = float(max(y_true.max(), y_pred.max())) * 1.05
    ax.plot([0, lim], [0, lim], "--", color="#d62728", lw=1.2, label="y = x")
    m, b = np.polyfit(y_true, y_pred, 1)
    ax.plot([0, lim], [b, m * lim + b], "-", color="#2ca02c", lw=1.2,
            label=f"fit: y={m:.3f}x+{b:.2f}")
    ax.set_xlabel("Ground-truth pod count")
    ax.set_ylabel("Predicted pod count")
    ax.set_title(f"Pod counting accuracy (test: {region})")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    fig.tight_layout()
    fig.savefig(FIGS / f"scatter_{tag}.png")
    plt.close(fig)

    err = y_pred - y_true
    fig, ax = plt.subplots(figsize=(5.6, 3.2), dpi=160)
    ax.hist(err, bins=41, color="#4c72b0", edgecolor="white", linewidth=0.4)
    ax.axvline(0, color="#d62728", lw=1)
    ax.set_xlabel("Prediction error (pods)")
    ax.set_ylabel("Number of images")
    ax.set_title(f"Count error distribution (test: {region})")
    fig.tight_layout()
    fig.savefig(FIGS / f"error_hist_{tag}.png")
    plt.close(fig)


def save_samples(model, imgsz: int, device: str, tag: str, k: int = 4) -> None:
    import random

    from PIL import Image, ImageDraw

    paths = sorted((YOLO_DIR / "images" / "test").glob("*.jpg"))
    random.Random(0).shuffle(paths)
    chosen = paths[:k]
    FIGS.mkdir(parents=True, exist_ok=True)
    results = model.predict([str(p) for p in chosen], imgsz=imgsz, conf=0.25,
                            device=device, verbose=False, max_det=1000)
    for p, r in zip(chosen, results):
        im = Image.open(p).convert("RGB")
        draw = ImageDraw.Draw(im)
        for (x1, y1, x2, y2) in r.boxes.xyxy.cpu().numpy():
            draw.rectangle([x1, y1, x2, y2], outline=(0, 255, 0), width=4)
        n = 0 if r.boxes is None else len(r.boxes)
        draw.text((12, 12), f"pods={n}", fill=(0, 255, 0))
        im.thumbnail((1100, 1100))
        im.save(FIGS / f"sample_{tag}_{p.stem}.jpg", quality=88)
    print(f"  saved {len(chosen)} sample detections")


def main() -> int:
    global YOLO_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default=str(ROOT / "weights" / "best.pt"))
    ap.add_argument("--data", default=str(DATA),
                    help="data.yaml whose test split is evaluated (default: legacy configs/data.yaml)")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--device", default="0")
    ap.add_argument("--name", default="model")
    ap.add_argument("--region", default="test",
                    help="label shown in report titles (e.g. Chongzhou / Renshou)")
    ap.add_argument("--conf", type=float, default=0.25,
                    help="fallback deployment counting threshold (not tuned on test)")
    ap.add_argument("--skip-val", action="store_true",
                    help="skip the (slow) mAP pass, only do counting")
    args = ap.parse_args()

    from ultralytics import YOLO as UltralyticsYOLO

    weights = Path(args.weights)
    if not weights.exists():
        print(f"weights not found: {weights}", file=sys.stderr)
        return 1
    data_yaml = resolve_data_yaml(args.data)
    if not data_yaml.exists():
        print(f"data.yaml not found: {data_yaml}", file=sys.stderr)
        return 1

    cfg = load_data_cfg(data_yaml)
    YOLO_DIR = Path(cfg.get("path") or YOLO)
    if not YOLO_DIR.is_absolute():
        YOLO_DIR = (ROOT / YOLO_DIR).resolve()
    print(f"dataset: {YOLO_DIR}  (data.yaml: {data_yaml})")
    if not (YOLO_DIR / "images" / "test").exists():
        print(f"missing test split under {YOLO_DIR}", file=sys.stderr)
        return 1

    model = UltralyticsYOLO(str(weights))
    REPORTS.mkdir(parents=True, exist_ok=True)

    det = {}
    if not args.skip_val:
        print("[1/3] detection metrics on test split ...")
        m = model.val(data=str(data_yaml), split="test", imgsz=args.imgsz, batch=args.batch,
                      device=args.device, plots=True, project=str(ROOT / "runs"),
                      name=f"val_test_{args.name}", exist_ok=True, verbose=True)
        det = {
            "mAP50": round(float(m.box.map50), 4),
            "mAP50_95": round(float(m.box.map), 4),
            "precision": round(float(m.box.mp), 4),
            "recall": round(float(m.box.mr), 4),
        }
        print(f"   {det}")
        pr = next((Path(m.save_dir) / n for n in ("PR_curve.png", "BoxPR_curve.png")
                   if (Path(m.save_dir) / n).exists()), None)
        if pr is not None:
            FIGS.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pr, FIGS / f"PR_curve_{args.name}.png")

    print("[2/3] counting: tune threshold on val, then apply to test ...")
    gt_val, gt_test = gt_counts("val"), gt_counts("test")
    conf_val = predict_confidences(model, "val", args.imgsz, args.batch, args.device)
    conf_test = predict_confidences(model, "test", args.imgsz, args.batch, args.device)

    best_thr, best = 0.25, None
    for thr in THRESHOLDS:
        mt, _, _ = counting_metrics(gt_val, conf_val, float(thr))
        if best is None or mt["MAE"] < best["MAE"]:
            best_thr, best = float(thr), mt
    print(f"   best threshold on val: {best_thr} (MAE={best['MAE']})")

    test_m, y_true, y_pred = counting_metrics(gt_test, conf_test, best_thr)
    print(f"   test counting @val-tuned thr: {test_m}")

    deploy_m = counting_metrics(gt_test, conf_test, args.conf)[0]
    print(f"   test counting @fallback thr={args.conf}: {deploy_m}")

    print("   threshold sweep on test (analysis only) ...")
    sweep_rows = [counting_metrics(gt_test, conf_test, float(t))[0] for t in SWEEP]
    for s in sweep_rows:
        print("     ", s)

    print("[3/3] figures ...")
    make_figures(y_true, y_pred, args.name, args.region)
    save_samples(model, args.imgsz, args.device, args.name)

    n_val, n_test = len(gt_val), len(gt_test)
    out = {
        "weights": str(weights),
        "data": args.data,
        "dataset_root": str(YOLO_DIR),
        "region": args.region,
        "imgsz": args.imgsz,
        "detection_test": det,
        "counting_val_best_thr": best_thr,
        "counting_val": best,
        "counting_test_val_tuned_thr": test_m,
        "counting_test_fallback_thr": deploy_m,
        "fallback_threshold": args.conf,
        "threshold_sweep_test": sweep_rows,
        "paper_reference": PAPER,
    }
    (REPORTS / f"metrics_{args.name}.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    rows = [
        f"# 评估结果 — {args.name}\n",
        f"- 权重: `{weights}`",
        f"- 数据: `{args.data}`（root `{YOLO_DIR}`）",
        f"- 区域: {args.region}　val {n_val} 张 / test {n_test} 张\n",
        f"## 检测指标（测试集 {args.region} {n_test} 张）\n",
        "| 指标 | 本模型 |",
        "|---|---|",
        f"| mAP50 | {det.get('mAP50', 'n/a')} |",
        f"| mAP50-95 | {det.get('mAP50_95', 'n/a')} |",
        f"| Precision | {det.get('precision', 'n/a')} |",
        f"| Recall | {det.get('recall', 'n/a')} |",
        "",
        f"## 计数指标（测试集 {args.region} {n_test} 张，阈值 = {best_thr}，在 val 上选定）\n",
        "| 指标 | 本模型 |",
        "|---|---|",
        f"| R² | {test_m['R2']} |",
        f"| MAE | {test_m['MAE']} |",
        f"| RMSE | {test_m['RMSE']} |",
        f"| MAPE | {test_m['MAPE']}% |",
        f"| bias | {test_m['bias']} |",
        f"| 误差≤1 占比 | {test_m['hit_pm1_pct']}% |",
        f"| 误差≤5 占比 | {test_m['hit_pm5_pct']}% |",
        "",
        f"- val 上的最优阈值: **{best_thr}**（val MAE={best['MAE']}，val 共 {n_val} 张）",
        f"- 同一阈值下测试集 bias = {test_m['bias']}，计数相关系数 = {test_m['count_corr']}",
        "",
        "## 阈值敏感性（在测试集上扫描，仅作分析，不作为部署阈值）\n",
        "| 阈值 | MAE | RMSE | bias | MAPE | R² | ≤5 命中率 |",
        "|---|---|---|---|---|---|---|",
        *[f"| {s['threshold']} | {s['MAE']} | {s['RMSE']} | {s['bias']} | "
          f"{s['MAPE']}% | {s['R2']} | {s['hit_pm5_pct']}% |" for s in sweep_rows],
        "",
        "## 图",
        f"- 散点回归图: `reports/figures/scatter_{args.name}.png`",
        f"- 误差分布: `reports/figures/error_hist_{args.name}.png`",
        f"- PR 曲线: `reports/figures/PR_curve_{args.name}.png`",
        f"- 样例检测: `reports/figures/sample_{args.name}_*.jpg`",
    ]
    (REPORTS / f"results_{args.name}.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS / f'results_{args.name}.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
