#!/usr/bin/env python
"""Batch pod counting CLI.

Examples
--------
    python scripts/count.py --source E:\\data\\my_photos --conf 0.25
    python scripts/count.py --source one.jpg --weights weights/pod11s_best.pt --no-vis
    python scripts/count.py --source folder --weights weights/pod11n_best.pt --out runs/count_n
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from podcount import DEFAULT_WEIGHTS, PodCounter, list_images  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="image file or folder")
    ap.add_argument("--weights", default=str(DEFAULT_WEIGHTS))
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--iou", type=float, default=0.7)
    ap.add_argument("--device", default="0", help="'0' for GPU, 'cpu' for CPU")
    ap.add_argument("--out", default=str(ROOT / "runs" / "count"), help="output directory")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--no-vis", action="store_true", help="do not save annotated images")
    args = ap.parse_args()

    files = list_images(args.source)
    print(f"images: {len(files)}  weights: {args.weights}  conf: {args.conf}")

    counter = PodCounter(args.weights, imgsz=args.imgsz, conf=args.conf,
                         iou=args.iou, device=args.device)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vis_dir = out / "vis"
    if not args.no_vis:
        vis_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    t0 = time.time()
    total = 0
    for i in range(0, len(files), args.batch):
        chunk = files[i:i + args.batch]
        results = counter.predict_batch(chunk)
        for p, r in zip(chunk, results):
            total += r.count
            rows.append({
                "file": str(p),
                "name": p.name,
                "pod_count": r.count,
                "mean_conf": round(r.mean_conf, 4),
                "width": r.width,
                "height": r.height,
            })
            if not args.no_vis:
                img = PodCounter.render(p, r)
                img.save(vis_dir / f"{p.stem}_pods{r.count}.jpg", quality=88)
        print(f"  {min(i + args.batch, len(files))}/{len(files)}", end="\r", flush=True)

    dur = time.time() - t0
    csv_path = out / "results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=["file", "name", "pod_count", "mean_conf",
                                                "width", "height"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"\ndone: {len(rows)} images, {total} pods in {dur:.1f}s "
          f"({len(rows)/dur:.2f} img/s)")
    print(f"csv: {csv_path}")
    if not args.no_vis:
        print(f"annotated: {vis_dir}")
    if rows:
        counts = [r["pod_count"] for r in rows]
        print(f"per-image count: mean={sum(counts)/len(counts):.1f} "
              f"min={min(counts)} max={max(counts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
