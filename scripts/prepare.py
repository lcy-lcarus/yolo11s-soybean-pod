#!/usr/bin/env python
"""Convert the YOLOPOD COCO annotations into YOLO datasets + splits.

Two protocols are supported:

1. ``--per-region`` (new, default for the "two models" setup)
   Each region is split **independently** 80 / 10 / 10 (train / val / test),
   both drawn at random from that region's own images::

       data/regions/chongzhou/{images,labels}/{train,val,test}
       data/regions/renshou/{images,labels}/{train,val,test}

   -> ``configs/data_chongzhou.yaml`` and ``configs/data_renshou.yaml``

   Chongzhou is the low-branch (dense planting) set, Renshou the
   high-branch (sparse planting) set; each gets its own model.

2. legacy paper protocol (no flag): train/val from Chongzhou 85/15,
   test = all Renshou.  Kept untouched so the old numbers stay reproducible.

Images are **hard-linked** (falls back to copy) so the standard Ultralytics
layout works without duplicating 5.7 GB on disk (E: is one NTFS volume).

Usage:
    python scripts/prepare.py --per-region
    python scripts/prepare.py                    # old paper protocol
    python scripts/prepare.py --per-region --seed 42 --val-frac 0.10 --test-frac 0.10
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
YOLO = ROOT / "data" / "yolo"
REGIONS = ROOT / "data" / "regions"
CACHE = ROOT / "data" / "cache"
CONFIGS = ROOT / "configs"
REPORTS = ROOT / "reports"

REGION_KEYS = ("chongzhou", "renshou")
REGION_LABEL = {"chongzhou": "密植", "renshou": "稀植"}


def link_or_copy(src: Path, dst: Path) -> str:
    """Hard-link if possible, otherwise copy. Returns the method used."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
        return "link"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def ensure_cached(src: Path, long_side: int, quality: int = 92) -> Path:
    """Downscale to `long_side` keeping aspect ratio (no upscaling)."""
    from PIL import Image

    out = CACHE / src.parent.name / src.name
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        scale = long_side / max(w, h)
        if scale < 1.0:
            im = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
        im.save(out, quality=quality, optimize=True)
    return out


def write_split(out_root: Path, splits: dict, per_img: dict, cache: int) -> dict:
    """Write images + labels for {train,val,test} under out_root, return stats."""
    stats = {}
    for split, ims in splits.items():
        n_boxes = 0
        n_empty = 0
        methods = collections.Counter()
        for im in ims:
            loc = im.get("location")
            src = RAW / "images" / loc / os.path.basename(im["file_name"])
            if not src.exists():
                src = RAW / "images" / loc / im["file_name"]
            if not src.exists():
                print(f"WARN missing image: {src}")
                continue

            W, H = im["width"], im["height"]
            dst_name = f"{loc}__{Path(im['file_name']).stem}.jpg"
            dst_img = out_root / "images" / split / dst_name

            if cache:
                cached = ensure_cached(src, cache)
                methods[link_or_copy(cached, dst_img)] += 1
                from PIL import Image
                with Image.open(cached) as ci:
                    W, H = ci.size
            else:
                methods[link_or_copy(src, dst_img)] += 1

            lines = []
            for x, y, w, h in per_img.get(im["id"], []):
                # clip to the (possibly rescaled) canvas
                x1, y1 = max(0.0, x), max(0.0, y)
                x2, y2 = min(float(W), x + w), min(float(H), y + h)
                if x2 - x1 <= 1 or y2 - y1 <= 1:
                    continue
                cx, cy = (x1 + x2) / 2 / W, (y1 + y2) / 2 / H
                bw, bh = (x2 - x1) / W, (y2 - y1) / H
                lines.append(f"0 {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            if not lines:
                n_empty += 1
            n_boxes += len(lines)
            lbl = out_root / "labels" / split / (dst_img.stem + ".txt")
            lbl.parent.mkdir(parents=True, exist_ok=True)
            lbl.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

        stats[split] = {
            "images": len(ims),
            "boxes": n_boxes,
            "empty_labels": n_empty,
            "boxes_per_image": round(n_boxes / max(1, len(ims)), 2),
            "method": dict(methods),
        }
        print(f"  {split:5s} images={len(ims):4d} boxes={n_boxes:6d} "
              f"density={stats[split]['boxes_per_image']:.1f}")
    return stats


def split_region(imgs: list[dict], rng: random.Random, val_frac: float, test_frac: float) -> dict:
    """Random (per-image, within one region) split with count rounding."""
    n = len(imgs)
    assert n >= 10, f"region too small: {n} images"
    shuffled = sorted(imgs, key=lambda im: im["id"])[:]
    rng.shuffle(shuffled)

    n_train = int(round(n * (1.0 - val_frac - test_frac)))
    n_val = int(round(n * val_frac))
    n_test = n - n_train - n_val
    assert n_train > 0 and n_val > 0 and n_test > 0, (n_train, n_val, n_test)

    train = shuffled[:n_train]
    val = shuffled[n_train:n_train + n_val]
    test = shuffled[n_train + n_val:]

    # hard invariants
    ids = [im["id"] for im in shuffled]
    assert len(set(ids)) == n, "duplicate image id in region"
    assert len(train) + len(val) + len(test) == n
    assert len({im["id"] for im in train} & {im["id"] for im in val}) == 0
    assert len({im["id"] for im in train} & {im["id"] for im in test}) == 0
    assert len({im["id"] for im in val} & {im["id"] for im in test}) == 0
    return {"train": train, "val": val, "test": test}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=int, default=0,
                    help="downscale long side to N px into data/cache (0 = disabled)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--val-frac", type=float, default=0.15,
                    help="legacy mode: val fraction of Chongzhou; per-region: default 0.10")
    ap.add_argument("--test-frac", type=float, default=0.10,
                    help="per-region mode only: test fraction of each region")
    ap.add_argument("--per-region", action="store_true",
                    help="two independent models: each region split 80/10/10")
    ap.add_argument("--rebuild", action="store_true", help="wipe the output dataset dir first")
    args = ap.parse_args()

    if args.per_region and args.val_frac == 0.15:
        args.val_frac = 0.10

    out_root = REGIONS if args.per_region else YOLO

    ann_path = RAW / "annotations.json"
    if not ann_path.exists():
        print(f"missing {ann_path}; run scripts/download.py first", file=sys.stderr)
        return 1

    print(f"loading {ann_path} ...")
    data = json.loads(ann_path.read_text(encoding="utf-8"))
    images = data["images"]
    anns = data["annotations"]
    cats = {c["id"]: c["name"] for c in data["categories"]}
    print(f"images={len(images)} annotations={len(anns)} categories={cats}")

    # ---- group annotations by image -------------------------------------
    per_img: dict[int, list[tuple[float, float, float, float]]] = collections.defaultdict(list)
    dropped = 0
    for a in anns:
        x, y, w, h = a["bbox"]
        if w <= 1 or h <= 1:
            dropped += 1
            continue
        per_img[a["image_id"]].append((x, y, w, h))

    rng = random.Random(args.seed)

    # =====================================================================
    # protocol 1: per-region 80/10/10, one dataset + model per region
    # =====================================================================
    if args.per_region:
        if args.rebuild and REGIONS.exists():
            shutil.rmtree(REGIONS)

        CONFIGS.mkdir(parents=True, exist_ok=True)
        REPORTS.mkdir(parents=True, exist_ok=True)
        manifest: dict = {"protocol": "per-region 80/10/10 (independent models)",
                          "seed": args.seed, "val_frac": args.val_frac,
                          "test_frac": args.test_frac, "regions": {}}
        report = ["# 分产区数据集统计（各自 80 / 10 / 10）\n",
                  f"- 来源: `Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset`",
                  f"- 划分方式: 每个产区内部独立随机打乱，seed={args.seed}, "
                  f"train={1 - args.val_frac - args.test_frac:.0%} / "
                  f"val={args.val_frac:.0%} / test={args.test_frac:.0%}",
                  f"- 说明: Chongzhou 视为密植（分支少），Renshou 视为稀植（分支多）；"
                  f"两个产区各训练一个独立模型\n",
                  "| 产区 | split | 图像 | 标注框 | 均值框/图 | 空标签图 |",
                  "|---|---|---|---|---|---|"]

        for idx, region in enumerate(REGION_KEYS):
            imgs = [im for im in images if im.get("location") == region]
            if not imgs:
                print(f"ERROR: no images for region {region}", file=sys.stderr)
                return 1
            rrng = random.Random(args.seed + idx)
            splits = split_region(imgs, rrng, args.val_frac, args.test_frac)

            root = REGIONS / region
            if args.rebuild and root.exists():
                shutil.rmtree(root)
            print(f"[{region}] total={len(imgs)} -> "
                  f"train={len(splits['train'])} val={len(splits['val'])} test={len(splits['test'])}")
            stats = write_split(root, splits, per_img, args.cache)

            # data yaml
            yaml_txt = (
                f"# auto-generated by scripts/prepare.py --per-region\n"
                f"# region: {region} ({REGION_LABEL[region]})\n"
                f"path: data/regions/{region}\n"
                f"train: images/train\n"
                f"val: images/val\n"
                f"test: images/test\n"
                f"names:\n  0: pod\n"
            )
            cfg = CONFIGS / f"data_{region}.yaml"
            cfg.write_text(yaml_txt, encoding="utf-8")
            print(f"  wrote {cfg}")

            # stats tables
            for split in ("train", "val", "test"):
                s = stats[split]
                report.append(
                    f"| {region}（{REGION_LABEL[region]}） | {split} | {s['images']} | "
                    f"{s['boxes']} | {s['boxes_per_image']} | {s['empty_labels']} |"
                )

            # sanity: every image of the region appears exactly once
            n_total = sum(stats[s]["images"] for s in ("train", "val", "test"))
            assert n_total == len(imgs), (n_total, len(imgs))

            manifest["regions"][region] = {
                "label": REGION_LABEL[region],
                "total": len(imgs),
                "stats": stats,
                "files": {s: sorted(Path(im["file_name"]).stem for im in splits[s])
                          for s in ("train", "val", "test")},
            }

        report.append("")
        report.append("> 每个产区内部随机切分，train/val/test 互不重叠；"
                      "完整文件名清单见 `reports/split_per_region.json`。")
        (REPORTS / "split_per_region.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (REPORTS / "dataset_stats_per_region.md").write_text(
            "\n".join(report) + "\n", encoding="utf-8")
        print(f"wrote {REPORTS / 'split_per_region.json'}")
        print(f"wrote {REPORTS / 'dataset_stats_per_region.md'}")
        return 0

    # =====================================================================
    # protocol 2: legacy paper protocol (Chongzhou 85/15, Renshou = test)
    # =====================================================================
    if args.rebuild and YOLO.exists():
        shutil.rmtree(YOLO)

    chongzhou = [im for im in images if im.get("location") == "chongzhou"]
    renshou = [im for im in images if im.get("location") == "renshou"]
    other = [im for im in images if im.get("location") not in ("chongzhou", "renshou")]
    if other:
        print(f"warning: {len(other)} images with unknown location, assigned to train")

    # stratify by resolution so train/val see the same camera mix
    buckets: dict[tuple[int, int], list[dict]] = collections.defaultdict(list)
    for im in chongzhou + other:
        buckets[(im["width"], im["height"])].append(im)
    val_ids: set[int] = set()
    for res, bucket in sorted(buckets.items()):
        bucket = bucket[:]
        rng.shuffle(bucket)
        n_val = max(1, round(len(bucket) * args.val_frac))
        val_ids.update(im["id"] for im in bucket[:n_val])

    splits = {"train": [], "val": [], "test": []}
    for im in chongzhou + other:
        splits["val" if im["id"] in val_ids else "train"].append(im)
    splits["test"] = renshou

    stats = write_split(YOLO, splits, per_img, args.cache)

    # ---- data.yaml ------------------------------------------------------
    CONFIGS.mkdir(parents=True, exist_ok=True)
    yaml_txt = (
        f"# auto-generated by scripts/prepare.py\n"
        f"path: data/yolo\n"
        f"train: images/train\n"
        f"val: images/val\n"
        f"test: images/test\n"
        f"names:\n  0: pod\n"
    )
    (CONFIGS / "data.yaml").write_text(yaml_txt, encoding="utf-8")
    print(f"wrote {CONFIGS / 'data.yaml'}")

    # ---- report ---------------------------------------------------------
    REPORTS.mkdir(parents=True, exist_ok=True)
    total_boxes = sum(s["boxes"] for s in stats.values())
    lines = [
        "# 数据集统计\n",
        f"- 来源: `Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset`",
        f"- 原始标注: {len(images)} 张图 / {len(anns)} 个框（丢弃无效框 {dropped} 个）",
        f"- 类别: {cats}",
        f"- 划分协议: 原论文协议（Chongzhou 内部 85/15 分层切分，Renshou 全部作为测试集）",
        f"- seed={args.seed}, val_frac={args.val_frac}, cache={args.cache or 'off'}",
        "",
        "| split | 图像 | 标注框 | 均值框/图 | 空标签图 | 来源 |",
        "|---|---|---|---|---|---|",
        f"| train | {stats['train']['images']} | {stats['train']['boxes']} | "
        f"{stats['train']['boxes_per_image']} | {stats['train']['empty_labels']} | Chongzhou |",
        f"| val | {stats['val']['images']} | {stats['val']['boxes']} | "
        f"{stats['val']['boxes_per_image']} | {stats['val']['empty_labels']} | Chongzhou |",
        f"| test | {stats['test']['images']} | {stats['test']['boxes']} | "
        f"{stats['test']['boxes_per_image']} | {stats['test']['empty_labels']} | Renshou |",
        "",
        f"合计写入框数: {total_boxes}",
    ]
    (REPORTS / "dataset_stats.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS / 'dataset_stats.md'}")

    # ---- sanity checks --------------------------------------------------
    assert stats["train"]["images"] + stats["val"]["images"] == len(chongzhou) + len(other)
    train_val_boxes = stats["train"]["boxes"] + stats["val"]["boxes"]
    cz_boxes = sum(len(v) for k, v in per_img.items()
                   if k in {im['id'] for im in chongzhou + other})
    print(f"box conservation: written {train_val_boxes} vs chongzhou total {cz_boxes}")
    if train_val_boxes < cz_boxes * 0.97:
        print("WARNING: lost more than 3% of boxes during clipping/conversion")
    return 0


if __name__ == "__main__":
    sys.exit(main())
