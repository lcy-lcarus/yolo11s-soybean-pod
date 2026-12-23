#!/usr/bin/env python
"""大豆荚计数 —— 图形界面（Gradio）

启动：
    run_gui.bat
    # 或者
    .venv\\Scripts\\python.exe app.py [--port 7860] [--weights weights\\best.pt]

功能：
    * 单张：上传图片 -> 自动标注 + 荚数，拖动置信度滑条实时重算
    * 批量：一次选多张 -> 表格给每张图的荚数与置信度 -> 下载 CSV / 标注图
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

# A system-wide proxy (e.g. Clash in the Windows registry) makes even
# 127.0.0.1 go through the proxy, which breaks Gradio's startup self-check
# with "failed (code 502)". Whitelist localhost before importing gradio.
_locals = ["127.0.0.1", "localhost", "::1"]
for _k in ("NO_PROXY", "no_proxy"):
    _have = [p for p in os.environ.get(_k, "").split(",") if p.strip()]
    os.environ[_k] = ",".join(_have + [h for h in _locals if h not in _have])
del _locals, _k, _have

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import gradio as gr  # noqa: E402

from podcount import PodCounter, list_images  # noqa: E402

WEIGHTS_DIR = ROOT / "weights"
DEFAULT_CONF = 0.25
DEFAULT_IMGSZ = 1024

# 两个场景各训一个模型（2026-12 新协议：按产区各取 80/10/10 切分）
SCENE_WEIGHTS = {
    "密植 · Chongzhou（分支少）": "pod11s_mizhi_chongzhou_1024_best.pt",
    "稀植 · Renshou（分支多）": "pod11s_xizhi_renshou_1024_best.pt",
}
SCENE_CONF = {
    "密植 · Chongzhou（分支少）": 0.43,
    "稀植 · Renshou（分支多）": 0.31,
}  # 各模型在各自 val 上按 MAE 选出的阈值

_cache: dict[tuple[str, int, str], PodCounter] = {}


def available_weights() -> list[str]:
    w = sorted(WEIGHTS_DIR.glob("*.pt"))
    if not w:
        return []
    # put the main model first
    main = [p for p in w if p.name in ("best.pt", "pod11s_best.pt")]
    rest = [p for p in w if p not in main]
    return [str(p) for p in main + rest]


def get_counter(weights: str, imgsz: int, device: str) -> PodCounter:
    w = weights or (str(WEIGHTS_DIR / "best.pt") if (WEIGHTS_DIR / "best.pt").exists()
                    else (available_weights() or [""])[0])
    if not w or not Path(w).exists():
        raise gr.Error("没有找到模型权重，请先运行训练（scripts/train.py），"
                       "或把 .pt 文件放到 weights/ 目录下。")
    device = "cpu" if str(device).lower().startswith("cpu") else str(device)
    key = (str(w), int(imgsz), device)
    if key not in _cache:
        _cache.clear()
        _cache[key] = PodCounter(w, imgsz=int(imgsz), conf=0.05,
                                 iou=0.7, device=device)
    return _cache[key]


def _set_conf(counter: PodCounter, conf: float) -> None:
    counter.conf = float(conf)


# ---------------------------------------------------------------------------
# single image
# ---------------------------------------------------------------------------
def count_single(image_path, conf, imgsz, device, weights):
    if not image_path:
        return None, "请先上传一张图片"
    try:
        counter = get_counter(weights, imgsz, device)
        _set_conf(counter, conf)
        res = counter.count_one(image_path)
        vis = PodCounter.render(image_path, res)
        msg = (f"### 检出荚数：**{res.count}**\n"
               f"平均置信度 {res.mean_conf:.3f}｜阈值 {conf:.2f}｜"
               f"图像 {res.width}×{res.height}")
        return vis, msg
    except gr.Error:
        raise
    except Exception as exc:  # noqa: BLE001
        return None, f"识别失败：{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# batch
# ---------------------------------------------------------------------------
def count_batch(files, conf, imgsz, device, weights, folder_path):
    paths: list[Path] = []
    if files:
        paths += [Path(f if isinstance(f, str) else f.name) for f in files]
    if folder_path and str(folder_path).strip():
        try:
            paths += list_images(str(folder_path).strip())
        except FileNotFoundError as exc:
            raise gr.Error(str(exc)) from exc
    paths = [p for p in dict.fromkeys(paths) if p.exists()]
    if not paths:
        raise gr.Error("请上传图片，或填写一个包含图片的文件夹路径")

    counter = get_counter(weights, imgsz, device)
    _set_conf(counter, conf)

    rows, vis_paths = [], []
    tmpdir = Path(tempfile.mkdtemp(prefix="podvis_"))
    B = 8
    for i in range(0, len(paths), B):
        chunk = paths[i:i + B]
        for p, r in zip(chunk, counter.predict_batch(chunk)):
            rows.append([p.name, int(r.count), round(r.mean_conf, 3)])
            vis = PodCounter.render(p, r)
            out = tmpdir / f"{p.stem}_pods{r.count}.jpg"
            vis.save(out, quality=88)
            vis_paths.append(str(out))

    import csv

    csv_path = tmpdir / "pod_counts.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "pod_count", "mean_conf"])
        w.writerows(rows)

    zip_path = tmpdir / "annotated_images.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for v in vis_paths:
            zf.write(v, arcname=Path(v).name)

    total = sum(r[1] for r in rows)
    summary = (f"### 共 {len(rows)} 张图，合计 **{total}** 个荚，"
               f"平均 {total/len(rows):.1f} 个/张")
    return summary, rows, str(csv_path), str(zip_path), vis_paths[:6]


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
def build_ui() -> gr.Blocks:
    weights = available_weights()
    with gr.Blocks(title="大豆荚计数") as demo:
        gr.Markdown("# 🌱 大豆荚计数\n"
                    "上传单株大豆图片，模型自动框出每一个豆荚并统计数量。")
        with gr.Row():
            with gr.Column(scale=1, min_width=260):
                scene_dd = gr.Dropdown(list(SCENE_WEIGHTS),
                                       value=list(SCENE_WEIGHTS)[0],
                                       label="种植场景",
                                       info="选场景会自动切到对应的模型与阈值")
                w_dd = gr.Dropdown(weights, value=(weights[0] if weights else None),
                                   label="模型权重", info="weights/ 目录下的 .pt 文件")
                conf_sl = gr.Slider(0.05, 0.9, value=DEFAULT_CONF, step=0.01,
                                    label="置信度阈值",
                                    info="调低 -> 检出更多（可能误检）；调高 -> 更保守")
                imgsz_sl = gr.Slider(640, 1536, value=DEFAULT_IMGSZ, step=64,
                                     label="推理分辨率 imgsz")
                dev_radio = gr.Radio(["0", "cpu"], value="0", label="设备",
                                     info="0 = 使用 GPU (RTX 4060)")

                def _on_scene(scene):
                    fname = SCENE_WEIGHTS.get(scene)
                    if fname and (WEIGHTS_DIR / fname).exists():
                        return (gr.update(value=str(WEIGHTS_DIR / fname)),
                                gr.update(value=SCENE_CONF.get(scene, DEFAULT_CONF)))
                    return gr.update(), gr.update()

                scene_dd.change(_on_scene, scene_dd, [w_dd, conf_sl])

            with gr.Column(scale=3):
                with gr.Tab("单张图片"):
                    with gr.Row():
                        img_in = gr.Image(type="filepath", label="上传图片", height=420)
                        img_out = gr.Image(label="识别结果", height=420)
                    info = gr.Markdown("等待上传……")
                    with gr.Row():
                        btn1 = gr.Button("开始计数", variant="primary")
                        clr1 = gr.Button("清空")
                    btn1.click(count_single, [img_in, conf_sl, imgsz_sl, dev_radio, w_dd],
                               [img_out, info])
                    conf_sl.release(count_single, [img_in, conf_sl, imgsz_sl, dev_radio, w_dd],
                                    [img_out, info])
                    clr1.click(lambda: (None, None, "等待上传……"), None, [img_in, img_out, info])

                with gr.Tab("批量计数"):
                    gr.Markdown("可以一次选多张图，也可以直接填一个文件夹路径（更快）。")
                    files_in = gr.File(file_count="multiple", file_types=["image"],
                                       label="选择图片（可多选）")
                    folder_in = gr.Textbox(label="或填写文件夹路径",
                                           placeholder=r"例如 D:\照片\我的大豆照片")
                    with gr.Row():
                        btn2 = gr.Button("批量计数", variant="primary")
                    summary = gr.Markdown("")
                    table = gr.Dataframe(headers=["文件", "荚数", "平均置信度"],
                                         interactive=False, label="逐图结果")
                    with gr.Row():
                        csv_out = gr.File(label="下载 CSV")
                        zip_out = gr.File(label="下载标注图 (zip)")
                    gallery = gr.Gallery(label="标注示例", columns=3, height=340)
                    btn2.click(count_batch,
                               [files_in, conf_sl, imgsz_sl, dev_radio, w_dd, folder_in],
                               [summary, table, csv_out, zip_out, gallery])
        gr.Markdown("---\n"
                    "模型：Ultralytics YOLO · 数据："
                    "[Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset]"
                    "(https://huggingface.co/datasets/Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset) · "
                    "仅供科研使用")
    return demo


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--share", action="store_true")
    ap.add_argument("--no-browser", action="store_true",
                    help="不自动打开浏览器（服务器/远程桌面时用）")
    args = ap.parse_args()

    if not available_weights():
        print("[warn] weights/ 目录下没有 .pt 文件，界面会提示先训练。")

    demo = build_ui()
    demo.queue().launch(server_name=args.host, server_port=args.port,
                        share=args.share, inbrowser=not args.no_browser,
                        show_error=True, theme=gr.themes.Soft())
    return 0


if __name__ == "__main__":
    sys.exit(main())
