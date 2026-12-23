#!/usr/bin/env python
"""Train a soybean-pod detector with Ultralytics YOLO.

Examples
--------
    # main model
    python scripts/train.py --model yolo11s.pt --imgsz 1024 --batch 8 --epochs 100 --name pod11s

    # lightweight baseline (used for the "fast" preset in the GUI)
    python scripts/train.py --model yolo11n.pt --imgsz 1024 --batch 16 --epochs 100 --name pod11n

    # quick smoke test on the pipeline
    python scripts/train.py --model yolo11n.pt --epochs 2 --imgsz 640 --name smoke

    # find the largest batch that fits in 8 GB
    python scripts/train.py --model yolo11s.pt --probe
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

from _data_paths import resolve_data_yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "configs" / "data.yaml"
WEIGHTS = ROOT / "weights"
RUNS = ROOT / "runs"


def probe_batch(model_name: str, imgsz: int, data: str, max_batch: int = 16) -> int:
    """Return the largest power-of-two batch that trains without OOM."""
    import torch
    from ultralytics import YOLO
    from ultralytics.models.yolo.detect import DetectionTrainer

    best = 0
    for batch in [b for b in (max_batch, 8, 4, 2, 1) if b <= max_batch]:
        try:
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            overrides = dict(model=model_name, data=data, imgsz=imgsz, batch=batch,
                             epochs=1, device=0, workers=0, plots=False, val=False,
                             project=str(RUNS), name="probe", exist_ok=True, verbose=False)
            trainer = DetectionTrainer(overrides=overrides)
            trainer.model.train()
            im = torch.zeros(batch, 3, imgsz, imgsz, device=0)
            out = trainer.model(im)
            loss = sum(o.sum() for o in out) if isinstance(out, (list, tuple)) else out.sum()
            loss.backward()
            peak = torch.cuda.max_memory_allocated() / 2**30
            print(f"  batch={batch:2d} imgsz={imgsz} OK  peak={peak:.2f} GiB")
            del trainer, out, loss, im
            torch.cuda.empty_cache()
            best = max(best, batch)
            if peak < 5.5:
                break
        except RuntimeError as exc:
            if "out of memory" in str(exc).lower():
                print(f"  batch={batch:2d} OOM")
                torch.cuda.empty_cache()
                continue
            raise
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="yolo11s.pt")
    ap.add_argument("--data", default=str(DATA),
                    help="data.yaml；默认 configs/data.yaml，也可指向标注工具导出的数据集")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--patience", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--name", default=None)
    ap.add_argument("--device", default="0")
    ap.add_argument("--lr0", type=float, default=0.001)
    ap.add_argument("--optimizer", default="AdamW")
    ap.add_argument("--resume", default=None)
    ap.add_argument("--probe", action="store_true", help="only probe max batch size")
    args = ap.parse_args()

    data_yaml = resolve_data_yaml(args.data)
    if not data_yaml.exists():
        print(f"missing {data_yaml}; run scripts/prepare.py first", file=sys.stderr)
        return 1

    if args.probe:
        b = probe_batch(args.model, args.imgsz, str(data_yaml))
        print(f"=> recommended batch: {b}")
        return 0

    import torch
    from ultralytics import YOLO

    print(f"torch {torch.__version__}  cuda_available={torch.cuda.is_available()}  "
          f"device={torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'}")

    name = args.name or f"{Path(args.model).stem}_{args.imgsz}"
    t0 = time.time()

    model = YOLO(args.resume or args.model)
    results = model.train(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        project=str(RUNS),
        name=name,
        exist_ok=True,
        optimizer=args.optimizer,
        lr0=args.lr0,
        patience=args.patience,
        amp=True,
        seed=42,
        deterministic=True,
        mosaic=1.0,
        close_mosaic=15,
        degrees=5.0,
        translate=0.1,
        scale=0.5,
        fliplr=0.5,
        flipud=0.5,
        hsv_h=0.015,
        hsv_s=0.5,
        hsv_v=0.4,
        plots=True,
        verbose=True,
    )
    dur = (time.time() - t0) / 60
    print(f"training finished in {dur:.1f} min")

    best = RUNS / name / "weights" / "best.pt"
    if best.exists():
        WEIGHTS.mkdir(parents=True, exist_ok=True)
        dst = WEIGHTS / f"{name}_best.pt"
        shutil.copy2(best, dst)
        print(f"copied best weights -> {dst}")
    _ = results
    return 0


if __name__ == "__main__":
    sys.exit(main())
