# -*- coding: utf-8 -*-
"""桌面校验：ONNX Runtime 推理 vs Ultralytics PyTorch 推理。

验证预处理/后处理/阈值/NMS 与训练库一致，确保 Android 端照此实现不会走样。
用法:  .venv/Scripts/python.exe scripts/verify_onnx.py
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
import onnxruntime as ort

ROOT = Path(__file__).parent.parent

CASES = [
    # (名字, 区域, onnx 路径, 阈值, 额外指定图片名（从 images/ 下所有子集里找）)
    ("密植", "chongzhou", "weights/pod11s_mizhi_chongzhou_1024_best.onnx", 0.43, []),
    ("稀植", "renshou", "weights/pod11s_xizhi_renshou_1024_best.onnx", 0.31,
     ["renshou__IMG_2134.jpg", "renshou__IMG_2140.jpg"]),
]
IMGSZ = 1024
IOU = 0.7
PAD = 114


def letterbox(rgb: np.ndarray, size: int = IMGSZ) -> tuple[np.ndarray, float, float, float]:
    """RGB HWC uint8 -> NCHW float32 0..1, 返回 (NCHW, 缩放比, 左填充, 上填充)

    用 OpenCV INTER_LINEAR（BGR 通道）缩放，与 Ultralytics 预处理一致；
    这样手动 ORT 推理的计数与 Ultralytics 自己跑 ONNX 完全相同。
    Android 端用 Bitmap 双线性缩放，临界框可能有 1~2 个差异。
    """
    import cv2
    h, w = rgb.shape[:2]
    r = min(size / w, size / h)
    nw, nh = int(round(w * r)), int(round(h * r))
    im = cv2.resize(rgb[:, :, ::-1], (nw, nh), interpolation=cv2.INTER_LINEAR)
    canvas = np.full((size, size, 3), PAD, dtype=np.uint8)
    left, top = (size - nw) // 2, (size - nh) // 2
    canvas[top:top + nh, left:left + nw] = im
    arr = canvas[:, :, ::-1].astype(np.float32) / 255.0
    arr = np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None])
    return arr, r, float(left), float(top)


def nms(boxes: np.ndarray, scores: np.ndarray, iou_thr: float) -> list[int]:
    """boxes xyxy, scores; 返回保留下标（按分数降序）。"""
    order = scores.argsort()[::-1]
    keep = []
    areas = (boxes[:, 2] - boxes[:, 0]).clip(0) * (boxes[:, 3] - boxes[:, 1]).clip(0)
    while order.size:
        i = order[0]
        keep.append(int(i))
        if order.size == 1:
            break
        rest = order[1:]
        x1 = np.maximum(boxes[i, 0], boxes[rest, 0])
        y1 = np.maximum(boxes[i, 1], boxes[rest, 1])
        x2 = np.minimum(boxes[i, 2], boxes[rest, 2])
        y2 = np.minimum(boxes[i, 3], boxes[rest, 3])
        inter = (x2 - x1).clip(0) * (y2 - y1).clip(0)
        iou = inter / (areas[i] + areas[rest] - inter + 1e-9)
        order = rest[iou <= iou_thr]
    return keep


def run_onnx(sess, rgb, conf_thr):
    im, r, left, top = letterbox(rgb)
    out = sess.run(None, {sess.get_inputs()[0].name: im})[0]  # (1, 5, N)
    pred = out[0].T  # (N, 5): cx, cy, w, h, conf|cls
    scores = pred[:, 4]
    mask = scores >= conf_thr
    pred = pred[mask]
    scores = scores[mask]
    # 模型输出框是 1024 输入坐标系（letterbox 后的），先映射回原图
    cx, cy, w, h = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
    x1 = (cx - w / 2 - left) / r
    y1 = (cy - h / 2 - top) / r
    x2 = (cx + w / 2 - left) / r
    y2 = (cy + h / 2 - top) / r
    boxes = np.stack([x1, y1, x2, y2], axis=1)
    keep = nms(boxes, scores, IOU)
    return len(keep), float(scores[keep].mean()) if keep else 0.0


def main():
    from ultralytics import YOLO

    for name, region, onnx_path, conf_thr, extra_names in CASES:
        print(f"\n=== {name}  阈值 {conf_thr} ===")
        sess = ort.InferenceSession(str(ROOT / onnx_path), providers=["CPUExecutionProvider"])
        inp = sess.get_inputs()[0]
        out = sess.get_outputs()[0]
        print("input", inp.name, inp.shape, inp.type, "| output", out.name, out.shape, out.type)
        model = YOLO(str(ROOT / onnx_path.replace(".onnx", ".pt")))
        model_onnx = YOLO(str(ROOT / onnx_path))
        img_root = ROOT / "data/regions" / region / "images"
        test_files = sorted((img_root / "test").glob("*.jpg"))[:3]
        extra = []
        for fn in extra_names:
            hits = list(img_root.rglob(fn))
            if hits:
                extra.append(hits[0])
            else:
                print("  MISSING", fn)
        for p in test_files + extra:
            rgb = np.asarray(ImageOps.exif_transpose(Image.open(p)).convert("RGB"))
            n_onnx, mean_conf = run_onnx(sess, rgb, conf_thr)
            # PyTorch 参考
            res = model.predict(source=str(p), imgsz=IMGSZ, conf=conf_thr, iou=IOU, verbose=False, device="cpu")[0]
            n_torch = 0 if res.boxes is None else len(res.boxes)
            # Ultralytics 自己跑 ONNX 的参考
            res_o = model_onnx.predict(source=str(p), imgsz=IMGSZ, conf=conf_thr, iou=IOU, verbose=False, device="cpu")[0]
            n_uonnx = 0 if res_o.boxes is None else len(res_o.boxes)
            print(f"  {p.name:28s} torch={n_torch:3d}  ultralytics_onnx={n_uonnx:3d}  manual_ort={n_onnx:3d}  mean_conf={mean_conf:.3f}")


if __name__ == "__main__":
    main()
