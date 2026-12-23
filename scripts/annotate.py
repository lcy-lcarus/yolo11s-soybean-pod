#!/usr/bin/env python
"""Interactive pod annotation tool (model pre-labelling + manual correction).

The tool is a small local web app:

    python scripts/annotate.py --source data/raw/Chongzhou/images

Open the printed URL, and for every image you get:

* model pre-drawn pod boxes (可一键重新预框、可调置信度),
* mouse/keyboard editing: draw / select / move / resize / delete / undo,
* one click export to a YOLO training set (images + labels + data.yaml)
  or to a COCO ``annotations.json`` compatible with the original dataset.

Labels are saved continuously as plain YOLO ``.txt`` files, one per image, so
nothing is lost if the browser is closed.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import random
import re
import shutil
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from podcount import IMAGE_EXTS, list_images, load_rgb, to_bgr  # noqa: E402

WEB_DIR = BASE / "web"
DEFAULT_WEIGHTS = BASE / "weights" / "best.pt"
CLASS_NAMES = ["pod"]

IMAGE_MIME = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".bmp": "image/bmp", ".webp": "image/webp",
    ".tif": "image/tiff", ".tiff": "image/tiff",
}


# ----------------------------------------------------------------------------
# label io
# ----------------------------------------------------------------------------
def default_labels_dir(source: Path) -> Path:
    """Sibling ``labels`` dir when the source is named ``images``, else ``<name>_labels``."""
    if source.name.lower() in {"images", "image", "imgs", "img", "photos"}:
        return source.parent / "labels"
    return source.parent / f"{source.name}_labels"


# -- EXIF orientation ---------------------------------------------------------
# Phone / camera photos are often stored sideways with an EXIF tag telling the
# viewer to rotate them.  The browser honours that tag, so everything the tool
# serves (and everything it exports) has to be upright too, otherwise boxes are
# drawn at the wrong place.
_ROTATED = {5, 6, 7, 8}


def exif_orientation(path: Path) -> int:
    try:
        from PIL import Image

        with Image.open(path) as im:
            return int(im.getexif().get(0x0112, 1) or 1)
    except Exception:  # noqa: BLE001 - unreadable EXIF is not fatal
        return 1


def oriented_size(path: Path) -> tuple[int, int]:
    """Pixel size as displayed upright (width, height)."""
    from PIL import Image

    with Image.open(path) as im:
        w, h = im.size
        ori = int(im.getexif().get(0x0112, 1) or 1)
    return (h, w) if ori in _ROTATED else (w, h)


def upright_jpeg_bytes(path: Path, quality: int = 95) -> bytes:
    """Re-encoded upright JPEG (used when the file carries a rotation tag)."""
    import io

    from PIL import Image, ImageOps

    with Image.open(path) as im:
        img = ImageOps.exif_transpose(im)
        if img.mode != "RGB":
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()


def read_label(path: Path, width: int, height: int) -> list[dict]:
    """Read a YOLO txt file into absolute-pixel boxes."""
    if not path.exists():
        return []
    boxes: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        try:
            cls = int(float(parts[0]))
            cx, cy, w, h = (float(v) for v in parts[1:5])
        except ValueError:
            continue
        x1 = (cx - w / 2) * width
        y1 = (cy - h / 2) * height
        boxes.append({
            "x1": x1, "y1": y1, "x2": x1 + w * width, "y2": y1 + h * height,
            "cls": cls, "conf": None, "src": "file",
        })
    return boxes


def write_label(path: Path, boxes: list[dict], width: int, height: int) -> int:
    """Write absolute-pixel boxes as YOLO txt (normalised, clamped to the image)."""
    lines: list[str] = []
    for b in boxes:
        x1, y1, x2, y2 = clamp_box(b, width, height)
        w, h = x2 - x1, y2 - y1
        if w < 2 or h < 2:
            continue
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        lines.append(f"{int(b.get('cls', 0))} {cx / width:.6f} {cy / height:.6f} "
                     f"{w / width:.6f} {h / height:.6f}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return len(lines)


def clamp_box(b: dict, width: int, height: int) -> tuple[float, float, float, float]:
    x1, x2 = sorted((float(b["x1"]), float(b["x2"])))
    y1, y2 = sorted((float(b["y1"]), float(b["y2"])))
    x1, x2 = max(0.0, min(x1, width)), max(0.0, min(x2, width))
    y1, y2 = max(0.0, min(y1, height)), max(0.0, min(y2, height))
    return x1, y1, x2, y2


# ----------------------------------------------------------------------------
# detector
# ----------------------------------------------------------------------------
class Detector:
    """Lazily built Ultralytics predictor; safe to call from request threads."""

    def __init__(self, weights: Path, imgsz: int = 1024, device: str = "0") -> None:
        self.weights = weights
        self.imgsz = int(imgsz)
        self.device = device
        self._model = None
        self._lock = threading.Lock()
        self.error: str | None = None

    @property
    def ready(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is not None or self.error:
            return
        try:
            from ultralytics import YOLO

            self._model = YOLO(str(self.weights))
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI
            self.error = f"{type(exc).__name__}: {exc}"

    def detect(self, path: Path, conf: float, iou: float, max_det: int = 1000):
        self.load()
        if self._model is None:
            raise RuntimeError(self.error or "model unavailable")
        img = load_rgb(path)
        with self._lock:
            res = self._model.predict(
                to_bgr(img), imgsz=self.imgsz, conf=conf, iou=iou, device=self.device,
                verbose=False, max_det=max_det,
            )[0]
        h, w = res.orig_shape
        boxes: list[dict] = []
        if res.boxes is not None and len(res.boxes):
            xyxy = res.boxes.xyxy.cpu().numpy().tolist()
            confs = res.boxes.conf.cpu().numpy().tolist()
            clss = res.boxes.cls.cpu().numpy().astype(int).tolist()
            for (x1, y1, x2, y2), c, k in zip(xyxy, confs, clss):
                boxes.append({"x1": float(x1), "y1": float(y1),
                              "x2": float(x2), "y2": float(y2),
                              "cls": int(k), "conf": float(c), "src": "model"})
        boxes.sort(key=lambda b: -float(b["conf"] or 0))
        return boxes, int(w), int(h)


# ----------------------------------------------------------------------------
# application state
# ----------------------------------------------------------------------------
class State:
    def __init__(self, args: argparse.Namespace) -> None:
        self.source = Path(args.source).expanduser().resolve()
        # Guard rail: never scatter label files inside the downloaded dataset.
        data_root = (BASE / "data").resolve()
        if args.labels is None and data_root in self.source.parents:
            raise SystemExit(
                "\n[拒绝执行] 图片目录位于 data/（初始数据集）里面，标注工具不会把标签写进去。\n"
                f"  当前目录：{self.source}\n"
                "  两个办法：\n"
                '    1) 把要标的照片复制到 photos\\ 再双击 run_annotate.bat；\n'
                '    2) 用 --labels "D:\\标签目录" 明确指定标签写到别处。\n'
            )
        self.files = list_images(self.source)
        self.labels_dir = Path(args.labels).resolve() if args.labels \
            else default_labels_dir(self.source)
        self.labels_dir.mkdir(parents=True, exist_ok=True)
        self.detector = Detector(Path(args.weights).resolve(), args.imgsz, args.device)
        self.conf = float(args.conf)
        self.iou = float(args.iou)
        self.stem_names = self._unique_names()
        self.sizes: dict[int, tuple[int, int]] = {}
        self.job: dict = {"running": False, "done": 0, "total": 0, "current": "",
                          "saved": 0, "cancelled": False}
        self.job_lock = threading.Lock()
        self.save_lock = threading.Lock()

    # -- helpers --------------------------------------------------------
    def _unique_names(self) -> list[str]:
        """Label file stem per image; prefix duplicate basenames with the parent dir."""
        counts: dict[str, int] = {}
        for p in self.files:
            counts[p.stem] = counts.get(p.stem, 0) + 1
        out: list[str] = []
        for p in self.files:
            if counts[p.stem] > 1:
                out.append(f"{p.parent.name}__{p.stem}")
            else:
                out.append(p.stem)
        return out

    def label_path(self, idx: int) -> Path:
        return self.labels_dir / f"{self.stem_names[idx]}.txt"

    def size(self, idx: int) -> tuple[int, int]:
        if idx not in self.sizes:
            self.sizes[idx] = oriented_size(self.files[idx])
        return self.sizes[idx]

    def rel(self, idx: int) -> str:
        try:
            return str(self.files[idx].relative_to(self.source))
        except ValueError:
            return self.files[idx].name

    def summary(self) -> list[dict]:
        rows = []
        for i, p in enumerate(self.files):
            lp = self.label_path(i)
            n = None
            if lp.exists():
                txt = lp.read_text(encoding="utf-8").strip()
                n = len(txt.splitlines()) if txt else 0
            rows.append({"i": i, "name": p.name, "rel": self.rel(i),
                         "label": self.stem_names[i], "n": n,
                         "size": p.stat().st_size})
        return rows

    # -- bulk prelabelling ----------------------------------------------
    def start_prelabel(self, conf: float, overwrite: bool) -> dict:
        with self.job_lock:
            if self.job.get("running"):
                return {"ok": False, "error": "已有任务在运行"}
            todo = [i for i in range(len(self.files))
                    if overwrite or not self.label_path(i).exists()]
            self.job = {"running": bool(todo), "done": 0, "total": len(todo),
                        "current": "", "saved": 0, "cancelled": False,
                        "started": time.time()}
        if todo:
            threading.Thread(target=self._prelabel_worker, args=(todo, conf),
                             daemon=True).start()
        return {"ok": True, "total": len(todo)}

    def _prelabel_worker(self, todo: list[int], conf: float) -> None:
        for i in todo:
            if self.job.get("cancelled"):
                break
            try:
                boxes, w, h = self.detector.detect(self.files[i], conf, self.iou)
                with self.save_lock:
                    write_label(self.label_path(i), boxes, w, h)
                self.job["saved"] += 1
            except Exception as exc:  # noqa: BLE001 - keep the batch going
                print(f"[warn] {self.files[i].name}: {exc}", flush=True)
            self.job["done"] += 1
            self.job["current"] = self.files[i].name
        self.job["running"] = False


# ----------------------------------------------------------------------------
# export
# ----------------------------------------------------------------------------
def export_dataset(state: State, out: Path, val_frac: float = 0.15, seed: int = 42,
                   link: bool = True, only_labeled: bool = True,
                   make_coco: bool = True) -> dict:
    out = out.resolve()
    items: list[tuple[int, int]] = []
    for i in range(len(state.files)):
        if only_labeled and not state.label_path(i).exists():
            continue
        items.append(i)
    if not items:
        raise RuntimeError("没有已标注的图片可导出（先保存几张标签）")

    rng = random.Random(seed)
    rng.shuffle(items)
    n_val = int(round(len(items) * val_frac)) if val_frac > 0 else 0
    n_val = min(n_val, max(0, len(items) - 1)) if len(items) > 1 else 0
    val = set(items[:n_val])

    for split in ("train", "val"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    coco = {"info": {"description": "soybean pod annotation (podcount tool)",
                     "date_created": time.strftime("%Y-%m-%dT%H:%M:%S")},
            "images": [], "annotations": [], "categories": [
                {"id": 0, "name": "pod", "supercategory": "none"}]}
    ann_id = 0
    per_image: list[dict] = []

    for i in sorted(items):
        split = "val" if i in val else "train"
        src = state.files[i]
        stem = state.stem_names[i]
        dst_img = out / "images" / split / f"{stem}{src.suffix.lower()}"
        dst_lbl = out / "labels" / split / f"{stem}.txt"
        for dst in (dst_img, dst_lbl):
            if dst.exists():
                dst.unlink()
        # A hardlink keeps the original bytes, which is only safe when the file
        # needs no rotation: Ultralytics reads images with cv2, which ignores the
        # EXIF orientation tag.  Rotated photos are therefore re-encoded upright.
        if exif_orientation(src) in _ROTATED:
            from PIL import Image, ImageOps

            with Image.open(src) as im:
                img = ImageOps.exif_transpose(im)
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                save_kwargs = {"quality": 95} if src.suffix.lower() in (".jpg", ".jpeg") else {}
                img.save(dst_img, **save_kwargs)
        elif link:
            try:
                os.link(src, dst_img)
            except OSError:
                shutil.copy2(src, dst_img)
        else:
            shutil.copy2(src, dst_img)
        shutil.copy2(state.label_path(i), dst_lbl)

        w, h = state.size(i)
        boxes = read_label(state.label_path(i), w, h)
        per_image.append({"image": f"images/{split}/{dst_img.name}", "split": split,
                          "pods": len(boxes)})
        if make_coco:
            image_id = len(coco["images"]) + 1
            coco["images"].append({"id": image_id, "file_name": f"images/{split}/{dst_img.name}",
                                   "width": w, "height": h, "split": split})
            for b in boxes:
                x1, y1, x2, y2 = clamp_box(b, w, h)
                bw, bh = x2 - x1, y2 - y1
                if bw < 2 or bh < 2:
                    continue
                ann_id += 1
                coco["annotations"].append({
                    "id": ann_id, "image_id": image_id, "category_id": 0,
                    "bbox": [round(x1, 2), round(y1, 2), round(bw, 2), round(bh, 2)],
                    "area": round(bw * bh, 2), "iscrowd": 0})

    n_train = len(items) - n_val
    (out / "data.yaml").write_text(
        f"path: {out.as_posix()}\ntrain: images/train\nval: images/val\n"
        f"nc: {len(CLASS_NAMES)}\nnames: [{', '.join(repr(n) for n in CLASS_NAMES)}]\n",
        encoding="utf-8")
    if make_coco:
        (out / "annotations.json").write_text(
            json.dumps(coco, ensure_ascii=False, indent=1), encoding="utf-8")
    report = {
        "source": str(state.source),
        "labels_dir": str(state.labels_dir),
        "out": str(out),
        "images": len(items),
        "train": n_train,
        "val": n_val,
        "pods_total": sum(r["pods"] for r in per_image),
        "pods_mean": round(sum(r["pods"] for r in per_image) / max(1, len(items)), 2),
        "empty_images": sum(1 for r in per_image if r["pods"] == 0),
        "val_frac": val_frac,
        "seed": seed,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "per_image": per_image,
    }
    (out / "export_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


# ----------------------------------------------------------------------------
# http server
# ----------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "PodAnnotate/1.0"
    state: State  # injected

    def log_message(self, fmt, *args):  # quieter console
        if "/api/job" in (args[0] if args else ""):
            return
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    # -- plumbing -------------------------------------------------------
    def _send(self, code: int, body: bytes, ctype: str = "application/json",
              extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _file(self, path: Path, ctype: str | None = None) -> None:
        if not path.exists():
            self._json({"ok": False, "error": f"not found: {path.name}"}, 404)
            return
        data = path.read_bytes()
        self._send(200, data, ctype or mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return {}

    # -- routing --------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        p = u.path

        # explicit MIME types: on Windows mimetypes reads the registry and may
        # report text/plain for .js, which some browsers refuse to execute.
        STATIC = {
            "/": ("annotate.html", "text/html; charset=utf-8"),
            "/index.html": ("annotate.html", "text/html; charset=utf-8"),
            "/annotate.js": ("annotate.js", "text/javascript; charset=utf-8"),
            "/annotate.css": ("annotate.css", "text/css; charset=utf-8"),
        }
        if p in STATIC:
            name, ctype = STATIC[p]
            self._file(WEB_DIR / name, ctype)
        elif p == "/api/config":
            self._json({
                "ok": True,
                "source": str(self.state.source),
                "labels": str(self.state.labels_dir),
                "weights": str(self.state.detector.weights),
                "total": len(self.state.files),
                "conf": self.state.conf,
                "iou": self.state.iou,
                "imgsz": self.state.detector.imgsz,
                "classes": CLASS_NAMES,
                "model_ready": self.state.detector.ready,
                "model_error": self.state.detector.error,
            })
        elif p == "/api/list":
            self._json({"ok": True, "images": self.state.summary()})
        elif p.startswith("/img/"):
            try:
                i = int(p.split("/")[-1])
                f = self.state.files[i]
            except (ValueError, IndexError):
                self._json({"ok": False, "error": "bad image id"}, 400)
                return
            try:
                if exif_orientation(f) in _ROTATED:
                    self._send(200, upright_jpeg_bytes(f), "image/jpeg")
                else:
                    self._file(f, IMAGE_MIME.get(
                        f.suffix.lower(), mimetypes.guess_type(f.name)[0] or "image/jpeg"))
            except Exception as exc:  # noqa: BLE001 - bad/unreadable image
                self._json({"ok": False, "error": str(exc)}, 500)
        elif p.startswith("/api/boxes/"):
            try:
                i = int(p.split("/")[-1])
                f = self.state.files[i]
            except (ValueError, IndexError):
                self._json({"ok": False, "error": "bad image id"}, 400)
                return
            use = q.get("use", "auto")
            w, h = self.state.size(i)
            boxes: list[dict]
            source = "file"
            if use == "model" or (use == "auto" and not self.state.label_path(i).exists()):
                try:
                    boxes, w, h = self.state.detector.detect(
                        f, float(q.get("conf", self.state.conf)),
                        float(q.get("iou", self.state.iou)))
                    source = "model"
                except Exception as exc:  # noqa: BLE001
                    self._json({"ok": False, "error": str(exc), "width": w, "height": h}, 200)
                    return
            else:
                boxes = read_label(self.state.label_path(i), w, h)
            self._json({"ok": True, "i": i, "name": f.name, "width": w, "height": h,
                        "boxes": boxes, "source": source,
                        "labels": [f"labels/{self.state.stem_names[i]}.txt"]})
        elif p == "/api/job":
            self._json({"ok": True, **self.state.job,
                        "model_ready": self.state.detector.ready,
                        "model_error": self.state.detector.error})
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        p = urlparse(self.path).path
        body = self._body()

        if p == "/api/save":
            i = int(body.get("i", -1))
            if not (0 <= i < len(self.state.files)):
                self._json({"ok": False, "error": "bad image id"}, 400)
                return
            w, h = self.state.size(i)
            lp = self.state.label_path(i)
            with self.state.save_lock:
                n = write_label(lp, body.get("boxes", []), w, h)
            self._json({"ok": True, "n": n, "file": str(lp)})
        elif p == "/api/prelabel":
            i = int(body.get("i", -1))
            if not (0 <= i < len(self.state.files)):
                self._json({"ok": False, "error": "bad image id"}, 400)
                return
            try:
                boxes, w, h = self.state.detector.detect(
                    self.state.files[i], float(body.get("conf", self.state.conf)),
                    float(body.get("iou", self.state.iou)))
            except Exception as exc:  # noqa: BLE001
                self._json({"ok": False, "error": str(exc)}, 200)
                return
            self._json({"ok": True, "boxes": boxes, "width": w, "height": h,
                        "source": "model"})
        elif p == "/api/prelabel_all":
            self._json({"ok": True, **self.state.start_prelabel(
                float(body.get("conf", self.state.conf)),
                bool(body.get("overwrite", False)))})
        elif p == "/api/cancel":
            self.state.job["cancelled"] = True
            self._json({"ok": True})
        elif p == "/api/export":
            try:
                rep = export_dataset(
                    self.state, Path(body.get("out") or BASE / "datasets" / "podset"),
                    float(body.get("val_frac", 0.15)), int(body.get("seed", 42)),
                    bool(body.get("link", True)), bool(body.get("only_labeled", True)),
                    bool(body.get("coco", True)))
                self._json({"ok": True, "report": rep})
            except Exception as exc:  # noqa: BLE001
                self._json({"ok": False, "error": str(exc)}, 200)
        else:
            self._json({"ok": False, "error": "not found"}, 404)


def free_port(host: str, port: int) -> int:
    """Return ``port`` or the next free one so several tools can coexist."""
    for candidate in range(port, port + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, candidate))
            except OSError:
                continue
            return candidate
    return port


def main() -> int:
    ap = argparse.ArgumentParser(description="豆荚标注工具（模型预框 + 人工校验）")
    ap.add_argument("--source", required=True, help="待标注图片目录（或单张图）")
    ap.add_argument("--labels", default=None, help="标签输出目录（默认同级 labels/）")
    ap.add_argument("--weights", default=str(DEFAULT_WEIGHTS), help="预标注使用的模型")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--conf", type=float, default=0.25, help="预标注置信度阈值")
    ap.add_argument("--iou", type=float, default=0.7)
    ap.add_argument("--device", default="0")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7863)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--export", default=None,
                    help="不启动界面，直接把现有标签导出到该目录")
    ap.add_argument("--val-frac", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    try:
        state = State(args)
    except FileNotFoundError as exc:
        src = Path(args.source).expanduser().resolve()
        empty = "no images" in str(exc)
        print("=" * 52)
        if empty:
            print(f"  这个文件夹里还没有图片：{src}")
            print("  支持 .jpg/.jpeg/.png/.bmp/.webp/.tif")
            print("  把要标注的大豆照片放进去，然后重新运行即可。")
        else:
            print(f"  找不到文件夹：{src}")
            print("  把照片放进一个文件夹，再把该文件夹拖到 run_annotate.bat 上。")
        print("=" * 52, flush=True)
        if empty and sys.platform == "win32":
            try:  # pop the folder open so it is obvious where to drop the photos
                os.startfile(src)  # noqa: S606
            except OSError:
                pass
        return 1

    if args.export:
        rep = export_dataset(state, Path(args.export), args.val_frac, args.seed)
        print(f"exported {rep['images']} images ({rep['train']} train / {rep['val']} val), "
              f"{rep['pods_total']} pods -> {rep['out']}")
        return 0

    port = free_port(args.host, args.port)
    srv = ThreadingHTTPServer((args.host, port), Handler)
    srv.daemon_threads = True
    Handler.state = state
    url = f"http://{args.host}:{port}/"

    print("=" * 52)
    print("  大豆荚标注工具")
    print(f"  图片目录 : {state.source}")
    print(f"  标签目录 : {state.labels_dir}")
    print(f"  模型     : {state.detector.weights}")
    print(f"  图片数量 : {len(state.files)}")
    print(f"  打开地址 : {url}")
    print("  关闭此窗口即停止服务")
    print("=" * 52, flush=True)

    threading.Thread(target=state.detector.load, daemon=True).start()
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
