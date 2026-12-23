#!/usr/bin/env python
"""Core pod-counting helpers shared by the CLI and the GUI.

Design notes
------------
* Images are loaded with :mod:`PIL` and passed to Ultralytics as numpy arrays,
  so Windows paths containing non-ASCII characters (e.g. ``D:\\论文``) never hit
  ``cv2.imread``.
* One model instance is reused across calls; results are plain dicts so both
  consumers stay decoupled from the Ultralytics result objects.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

DEFAULT_WEIGHTS = Path(__file__).resolve().parent / "weights" / "best.pt"


@dataclass
class PodResult:
    name: str
    count: int
    mean_conf: float
    boxes: list[tuple[float, float, float, float]]
    confs: list[float]
    width: int
    height: int


def _natural_key(p: Path) -> list:
    """Sort 1.jpg < 2.jpg < 10.jpg instead of 1, 10, 2."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(p))]


def list_images(source: str | os.PathLike) -> list[Path]:
    p = Path(source)
    if p.is_file():
        return [p]
    if not p.is_dir():
        raise FileNotFoundError(f"not found: {p}")
    files = [q for q in p.rglob("*") if q.suffix.lower() in IMAGE_EXTS]
    files.sort(key=_natural_key)
    if not files:
        raise FileNotFoundError(f"no images under {p}")
    return files


def load_rgb(path: str | os.PathLike) -> np.ndarray:
    """Read an image upright, honouring EXIF orientation (phone / camera photos)."""
    from PIL import Image, ImageOps

    with Image.open(path) as im:
        return np.asarray(ImageOps.exif_transpose(im).convert("RGB"))


def to_bgr(img: np.ndarray) -> np.ndarray:
    """Ultralytics treats numpy inputs as BGR; our loaders hand it RGB."""
    return np.ascontiguousarray(img[:, :, ::-1])


class PodCounter:
    """Thin wrapper around an Ultralytics detector tuned for pod counting."""

    def __init__(self, weights: str | os.PathLike | None = None,
                 imgsz: int = 1024, conf: float = 0.25,
                 iou: float = 0.7, device: str = "0", max_det: int = 1000) -> None:
        from ultralytics import YOLO

        w = Path(weights) if weights else DEFAULT_WEIGHTS
        if not w.exists():
            raise FileNotFoundError(
                f"weights not found: {w}\nTrain first (scripts/train.py) or pass --weights.")
        self.model = YOLO(str(w))
        self.imgsz = int(imgsz)
        self.conf = float(conf)
        self.iou = float(iou)
        self.device = device
        self.max_det = int(max_det)

    # -- inference ------------------------------------------------------
    def predict_batch(self, paths: Iterable[str | os.PathLike]) -> list[PodResult]:
        imgs = [to_bgr(load_rgb(p)) for p in paths]
        if not imgs:
            return []
        results = self.model.predict(
            imgs, imgsz=self.imgsz, conf=self.conf, iou=self.iou,
            device=self.device, verbose=False, max_det=self.max_det,
        )
        out: list[PodResult] = []
        for p, r in zip(paths, results):
            n = 0 if r.boxes is None else len(r.boxes)
            confs = r.boxes.conf.cpu().numpy().tolist() if n else []
            boxes = r.boxes.xyxy.cpu().numpy().tolist() if n else []
            h, w = (r.orig_shape if r.orig_shape else (0, 0))
            out.append(PodResult(
                name=Path(p).name, count=int(n),
                mean_conf=float(np.mean(confs)) if confs else 0.0,
                boxes=[tuple(map(float, b)) for b in boxes], confs=[float(c) for c in confs],
                width=int(w), height=int(h),
            ))
        return out

    def count_one(self, path: str | os.PathLike) -> PodResult:
        return self.predict_batch([path])[0]

    # -- rendering ------------------------------------------------------
    @staticmethod
    def render(path: str | os.PathLike, res: PodResult, max_side: int = 1600):
        """Return an annotated PIL image (not saved)."""
        from PIL import Image, ImageDraw

        img = Image.open(path).convert("RGB")
        draw = ImageDraw.Draw(img)
        scale = max(img.size) / float(max_side)
        lw = max(2, int(round(4 * max(scale, 0.5))))
        for (x1, y1, x2, y2) in res.boxes:
            draw.rectangle([x1, y1, x2, y2], outline=(0, 255, 0), width=lw)
        label = f"pods = {res.count}"
        ty = 10
        draw.rectangle([8, ty - 4, 8 + 13 * len(label), ty + 22], fill=(0, 0, 0))
        draw.text((12, ty), label, fill=(0, 255, 0))
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side))
        return img
