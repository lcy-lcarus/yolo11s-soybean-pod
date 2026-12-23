# -*- coding: utf-8 -*-
"""把两个双场景权重导出为与安卓 App 一致的 ONNX（固定输入 1024x1024）。

用法：
    python scripts/export_onnx.py
输出（与权重同目录）：
    weights/pod11s_mizhi_chongzhou_1024_best.onnx
    weights/pod11s_xizhi_renshou_1024_best.onnx
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = [
    "pod11s_mizhi_chongzhou_1024_best",
    "pod11s_xizhi_renshou_1024_best",
]


def main() -> int:
    from ultralytics import YOLO

    for name in NAMES:
        src = ROOT / "weights" / f"{name}.pt"
        if not src.exists():
            print(f"[skip] 找不到权重: {src}")
            continue
        out = YOLO(str(src)).export(
            format="onnx",
            imgsz=1024,
            opset=12,
            simplify=True,
            dynamic=False,
            half=False,
            device="cpu",
        )
        out_path = Path(out) if out else src.with_suffix(".onnx")
        size_mb = out_path.stat().st_size / 1024 / 1024 if out_path.exists() else 0
        print(f"[ok] {out_path} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
