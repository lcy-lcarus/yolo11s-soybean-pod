#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""汇总两个产区模型的评估结果 -> reports/compare_per_region.md

读取 reports/metrics_<name>.json（由 scripts/evaluate.py 生成），
输出一张对照表和几条自动生成的结论。不依赖训练时的任何中间文件。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

MODELS = [
    ("mizhi_chongzhou", "密植 · Chongzhou（分支少）", "pod11s_mizhi_chongzhou_1024_best.pt"),
    ("xizhi_renshou", "稀植 · Renshou（分支多）", "pod11s_xizhi_renshou_1024_best.pt"),
]


def load(name: str) -> dict | None:
    p = REPORTS / f"metrics_{name}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def fmt(v, nd=3):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def main() -> int:
    data = {n: load(n) for n, _, _ in MODELS}
    have = {k: v for k, v in data.items() if v}
    if not have:
        print("no metrics_*.json found; run scripts/evaluate.py first", file=sys.stderr)
        return 1

    lines = ["# 双场景模型对照（2026-12 新协议：各产区 80/10/10）\n",
             "两个模型都从 COCO 预训练的 YOLO11s 独立起训，超参一致（imgsz 1024 / batch 8 / "
             "100 轮 / patience 20 / seed 42）。表中阈值是在**各自验证集**上按 MAE 选出的，"
             "测试集只用来报告。\n"]

    lines += ["## 1. 检测与计数（各自 test）\n",
              "| 场景 | 权重 | test 图 | mAP50 | mAP50-95 | P | R | 阈值(val 选) | R² | MAE | RMSE | MAPE | bias | ≤5 占比 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, label, wname in MODELS:
        m = data.get(name)
        if not m:
            lines.append(f"| {label} | {wname} | — | — | — | — | — | — | — | — | — | — | — | — |")
            continue
        det = m.get("detection_test") or {}
        c = m.get("counting_test_val_tuned_thr") or {}
        lines.append(
            f"| {label} | `{wname}` | {c.get('n_images', '—')} | {fmt(det.get('mAP50'))} | "
            f"{fmt(det.get('mAP50_95'))} | {fmt(det.get('precision'))} | {fmt(det.get('recall'))} | "
            f"{fmt(m.get('counting_val_best_thr'), 2)} | {fmt(c.get('R2'))} | {fmt(c.get('MAE'), 2)} | "
            f"{fmt(c.get('RMSE'), 2)} | {fmt(c.get('MAPE'), 2)}% | {fmt(c.get('bias'), 2)} | "
            f"{fmt(c.get('hit_pm5_pct'), 1)}% |"
        )

    lines += ["", "## 2. 划分（`reports/split_per_region.json`）\n"]
    sp = REPORTS / "split_per_region.json"
    if sp.exists():
        s = json.loads(sp.read_text(encoding="utf-8"))
        regions = s.get("regions", s)
        lines += ["| 产区 | train 图/框 | val 图/框 | test 图/框 |",
                  "|---|---|---|---|"]
        for reg, info in regions.items():
            if not isinstance(info, dict):
                continue
            st = info.get("stats", info)
            tr = st.get("train", {})
            va = st.get("val", {})
            te = st.get("test", {})
            lines.append(
                f"| {reg} | {tr.get('images')}/{tr.get('boxes')} | {va.get('images')}/{va.get('boxes')} | "
                f"{te.get('images')}/{te.get('boxes')} |")
    else:
        lines.append("（未找到 split_per_region.json）")

    lines += ["", "## 3. 读法\n",
              "- **mAP** 看「框找得准不准」，**MAE / R²** 看「总数数得准不准」，两者要一起看。",
              "- 新 test 是各自产区的随机 10%，比旧协议的跨产区测试容易；跟 "
              "`reports/results_pod11s_1024.md`（Chongzhou 训练 → Renshou 测试）**不可直接比较**。",
              "- 阈值随场景而变：换一个产区/密度，先在新数据上重扫阈值。",
              ""]

    out = REPORTS / "compare_per_region.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
