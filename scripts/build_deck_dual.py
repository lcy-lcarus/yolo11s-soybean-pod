# -*- coding: utf-8 -*-
"""生成《大豆荚计数模型（双场景）训练过程》演示文稿。

数据全部取自本项目真实训练/评估记录：
  runs/pod11s_mizhi_chongzhou_1024/results.csv
  runs/pod11s_xizhi_renshou_1024/results.csv
  reports/metrics_mizhi_chongzhou.json
  reports/metrics_xizhi_renshou.json
  reports/split_per_region.json
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_deck as bd
from build_deck import (  # noqa: E402
    ROOT, SW, SH, GREEN, GREEN2, AMBER, RED, BLUE, TX, TX2, TX3, LINE, PANEL, PANEL2,
    background, stage_label, table, bullets, kpi, panel, textbox, para, hairline,
    xy_chart, fit_image, cover_image, crop_img, footer as _footer, page_number, notes,
)

bd.ASSETS = ROOT / "_deck_assets_dual"
OUT = ROOT / "docs" / "大豆荚计数模型_双场景训练过程.pptx"
FOOT = "大豆荚计数模型 · 双场景训练复盘"


def footer(slide):
    _footer(slide, FOOT)


def load_curve(name: str) -> list[dict]:
    rows = []
    with open(ROOT / "reports" / "training_logs" / f"{name}.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "ep": int(float(r["epoch"])),
                "time": float(r["time"]),
                "box": float(r["train/box_loss"]),
                "cls": float(r["train/cls_loss"]),
                "dfl": float(r["train/dfl_loss"]),
                "P": float(r["metrics/precision(B)"]),
                "R": float(r["metrics/recall(B)"]),
                "m50": float(r["metrics/mAP50(B)"]),
                "m5095": float(r["metrics/mAP50-95(B)"]),
                "vbox": float(r["val/box_loss"]),
                "vcls": float(r["val/cls_loss"]),
                "vdfl": float(r["val/dfl_loss"]),
            })
    return rows


def fitness(d: dict) -> float:
    return 0.1 * d["m50"] + 0.9 * d["m5095"]


def main():
    m_cz = json.loads((ROOT / "reports/metrics_mizhi_chongzhou.json").read_text(encoding="utf-8"))
    m_rs = json.loads((ROOT / "reports/metrics_xizhi_renshou.json").read_text(encoding="utf-8"))
    split = json.loads((ROOT / "reports/split_per_region.json").read_text(encoding="utf-8"))
    cz = load_curve("pod11s_mizhi_chongzhou_1024")
    rs = load_curve("pod11s_xizhi_renshou_1024")

    cz_best = max(cz, key=fitness)
    rs_best = max(rs, key=fitness)
    rs_after = [d for d in rs if d["ep"] > rs_best["ep"]]
    rs_after_best = max(rs_after, key=fitness)

    cz_test = m_cz["counting_test_val_tuned_thr"]
    rs_test = m_rs["counting_test_val_tuned_thr"]
    cz_val = m_cz["counting_val"]
    rs_val = m_rs["counting_val"]
    cz_det = m_cz["detection_test"]
    rs_det = m_rs["detection_test"]

    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    blank = prs.slide_layouts[6]
    TOTAL = 15

    # ================================================================ 01 封面
    s = prs.slides.add_slide(blank)
    background(s)
    hairline(s, 0.75, 0.62, 1.4, GREEN, 2.5)
    tf = textbox(s, 0.75, 0.95, 8.5, 0.4)
    para(tf, "SOYBEAN POD COUNTING · DUAL-SCENE TRAINING REPORT", 11, GREEN, first=True, line=1.0)

    tf = textbox(s, 0.75, 1.42, 7.3, 2.2)
    para(tf, "一块地一个模型，", 36, TX, True, first=True, line=1.18)
    para(tf, "两种密度各自数清", 36, GREEN, True, line=1.18)

    tf = textbox(s, 0.75, 3.55, 7.0, 1.1)
    para(tf, "YOLO11s × 2　｜　分产区 80 / 10 / 10　｜　各自定阈值", 13.5, TX2, first=True, line=1.45)
    para(tf, "2026 年 12 月　·　RTX 4060 8 GB　·　两个模型共 112.8 分钟", 13, TX3, space_before=4)

    cover_image(s, ROOT / "docs/samples/chongzhou_0.jpg", 8.45, 1.25, 4.2, 1.62)
    tf = textbox(s, 8.45, 2.9, 4.2, 0.28)
    para(tf, "密植 · 崇州：本图 16 荚（平均 33 荚/张）", 10.5, TX3, first=True, line=1.2)
    cover_image(s, ROOT / "docs/samples/renshou_IMG_2134.jpg", 8.45, 3.25, 4.2, 1.62)
    tf = textbox(s, 8.45, 4.9, 4.2, 0.28)
    para(tf, "稀植 · 仁寿：本图 84 荚（平均 61 荚/张）", 10.5, TX3, first=True, line=1.2)

    cards = [
        ("训练图片", "1448", "张", "两个产区", GREEN),
        ("训练两个模型", "112.8", "分钟", "31.3 + 81.5", GREEN),
        ("密植 test MAE", "2.05", "个/图", "R² 0.927 · 57 张", AMBER),
        ("稀植 test MAE", "3.93", "个/图", "R² 0.967 · 88 张", AMBER),
    ]
    for i, (lab, val, unit, sub, color) in enumerate(cards):
        kpi(s, 0.75 + i * 3.08, 5.62, 2.86, 1.25, lab, val, unit, color, sub)
    footer(s)
    page_number(s, 1, TOTAL)
    notes(s, "开场：同一个数据集，这次按产区拆成两个模型。崇州是密植（荚少枝稀），仁寿是稀植（荚密枝多），两套考卷各自独立，全部数字来自本地真实训练记录。")

    # ================================================================ 02 路线图
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "ROADMAP", "整个流程，走两遍就是两个模型",
                "前 6 步是“按产区训练”，后 2 步是“让两套模型都能用起来”。")
    steps = [
        ("01", "取数据", "1448 张 + annotations.json", "13 分钟"),
        ("02", "转格式", "COCO 框 → YOLO 归一化", "< 1 秒"),
        ("03", "分产区切分", "各 80 / 10 / 10，seed 42", "—"),
        ("04", "分别训练", "密植 100 轮 · 稀植 95 轮", "112.8 分钟"),
        ("05", "各自定阈值", "密植 0.43 · 稀植 0.31", "—"),
        ("06", "各自验收", "57 / 88 张 test 各考一次", "约 2 分钟"),
        ("07", "做工具", "场景下拉 → 切权重与阈值", "—"),
        ("08", "对比与迁移", "两套协议对照 · 拷 38 MB", "—"),
    ]
    for i, (no, title, desc, time) in enumerate(steps):
        col, row = i % 4, i // 4
        l = 0.75 + col * 3.11
        t = 2.35 + row * 2.25
        panel(s, l, t, 2.86, 1.95)
        tf = textbox(s, l + 0.24, t + 0.2, 2.4, 1.6)
        para(tf, no, 12, GREEN, True, first=True, line=1.0)
        para(tf, title, 18, TX, True, space_before=2, line=1.15)
        para(tf, desc, 11.5, TX3, space_before=3, line=1.35)
        tf2 = textbox(s, l + 0.24, t + 1.5, 2.4, 0.3)
        para(tf2, time, 10.5, AMBER, first=True, line=1.0)
    footer(s)
    page_number(s, 2, TOTAL)
    notes(s, "这页是目录：前六步都要按产区各走一遍，形成两个独立模型；第七步在同一个界面里按场景切换，第八步对比两套协议。")

    # ================================================================ 03 任务
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "TASK", "任务：两个产区，两种密度，各训一个模型",
                "崇州=密植（分枝少），仁寿=稀植（分枝多）——株型和遮挡完全不同。")
    bullets(s, 0.75, 2.3, 6.4, 3.8, [
        ("输入　", "黑底拍摄的单株豆枝照片，4752×3168"),
        ("输出　", "每个荚一个框；框的个数就是荚数"),
        ("差异一　", "密度差近 2 倍：约 33 vs 61 荚/张"),
        ("差异二　", "分枝多少、遮挡与株型都不同"),
        ("结论　", "一个模型通吃太勉强 → 按产区各训一个"),
        ("人工基线　", "数一株约 3 分钟；878 张 ≈ 44 小时"),
    ], size=15, gap=8)

    cover_image(s, ROOT / "docs/samples/chongzhou_0.jpg", 7.5, 2.15, 5.0, 1.55)
    tf = textbox(s, 7.5, 3.74, 5.0, 0.3)
    para(tf, "Chongzhou 密植：分支少，本图 16 荚", 10.5, TX3, first=True, line=1.2)
    cover_image(s, ROOT / "docs/samples/renshou_IMG_2140.jpg", 7.5, 4.15, 5.0, 1.55)
    tf = textbox(s, 7.5, 5.74, 5.0, 0.3)
    para(tf, "Renshou 稀植：本图 76 荚，荚体互相叠压", 10.5, TX3, first=True, line=1.2)
    footer(s)
    page_number(s, 3, TOTAL)
    notes(s, "先让听众有直观感受：两张照片密度明显不同。强调结论——不是一个模型不够好，而是两个产区的数据分布不一样，所以按产区各训一个更合理。")

    # ================================================================ 04 数据集
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "DATASET", "数据：1448 张，72,709 个荚",
                "Project-AgML / YOLOPOD Soyabean Pod Counting Dataset，单类 pod。")
    table(s, 0.75, 2.05, 7.7, [
        ["产区", "图片", "框数", "密度（荚/张）", "株型 / 角色"],
        ["Chongzhou（崇州）", "570", "18,757", "32.8", "密植 · 分支少"],
        ["Renshou（仁寿）", "878", "53,952", "61.5", "稀植 · 分支多"],
        ["合计", "1448", "72,709", "50.2", "单类 pod"],
    ], col_w=[2.3, 1.0, 1.3, 1.5, 1.6], row_h=0.46, font_size=13, head_size=11.5,
        aligns=["l", "r", "r", "r", "l"], highlight_rows=(3,))

    bullets(s, 8.75, 2.05, 3.9, 2.6, [
        ("5.68 GiB　", "1448 个 JPG，单张 4–5 MB"),
        ("标注　", "COCO 框，单类 pod"),
        ("协议　", "这版按产区各自切 80/10/10，不再混着训"),
    ], size=14, gap=8)

    hairline(s, 0.75, 5.6, 11.8, LINE)
    tf = textbox(s, 0.75, 5.75, 11.8, 0.8)
    para(tf, "两个产区的密度差近 2 倍——这正是“值得各训一个模型”的理由；同一个数据集，这版只按产区拆开用。",
         13, TX2, first=True, line=1.35)
    footer(s)
    page_number(s, 4, TOTAL)
    notes(s, "强调这只是同一个公开数据集换了一种划分协议，数据本身没变；变的是一张图到底喂给哪个模型。")

    # ================================================================ 05 切分
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "SPLIT", "按产区各切 80 / 10 / 10",
                "每个产区内部随机抽 10% 做验证、10% 做测试，剩下 80% 训练；固定随机种子 42。")

    rows = [["产区", "子集", "图片", "框数", "密度"]]
    for key, label in (("chongzhou", "密植"), ("renshou", "稀植")):
        st = split["regions"][key]["stats"]
        for sub, name in (("train", "训练 train"), ("val", "验证 val"), ("test", "测试 test")):
            rows.append([label, name, str(st[sub]["images"]), f"{st[sub]['boxes']:,}", f"{st[sub]['boxes_per_image']:.1f} /张"])
    table(s, 0.75, 2.1, 7.4, rows, col_w=[2.2, 1.1, 1.1, 1.6, 1.4],
          row_h=0.46, font_size=12.5, head_size=11.5,
          aligns=["l", "l", "r", "r", "r"])

    bullets(s, 8.5, 2.1, 4.1, 3.0, [
        ("随机种子 42　", "切分清单在 reports/split_per_region.json，可复现"),
        ("验证集的作用　", "每轮打分 + 选阈值"),
        ("测试集　", "训练和选阈值期间完全不碰，最后只考一次"),
        ("已知代价　", "同一根豆枝的不同照片可能分到两边，分数偏乐观"),
    ], size=13, gap=8)

    panel(s, 0.75, 5.65, 11.8, 1.05, PANEL2)
    tf = textbox(s, 1.05, 5.82, 11.2, 0.75, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "和旧协议的差别：旧版用崇州 485/85 训练验证、再拿仁寿 878 张整体测试；新版两个产区各自随机切分，两份考卷难度不同。",
         12.5, TX2, first=True, line=1.35)
    footer(s)
    page_number(s, 5, TOTAL)
    notes(s, "重点解释 val / test 的用途，以及为什么不能把随机 80/10/10 和上一版整产区测试直接比——考卷不一样。")

    # ================================================================ 06 模型与超参
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "SETUP", "模型与超参：两个模型，同一套配方",
                "YOLO11s（COCO 预训练）× 2　·　1024px　·　batch 8　·　单卡 RTX 4060 8 GB　·　合计 112.8 分钟。")

    table(s, 0.75, 2.05, 6.1, [
        ["参数", "取值"],
        ["epochs / patience", "100 / 20"],
        ["imgsz / batch", "1024 / 8"],
        ["optimizer", "AdamW"],
        ["lr0 → lrf", "1e-3 → 1e-5（线性衰减）"],
        ["weight_decay", "0.0005"],
        ["warmup_epochs", "3.0"],
        ["close_mosaic", "最后 15 轮关闭 mosaic"],
    ], col_w=[2.5, 3.6], row_h=0.42, font_size=12.5, head_size=11.5)

    table(s, 7.15, 2.05, 5.4, [
        ["数据增广", "取值"],
        ["mosaic", "1.0"],
        ["degrees / scale", "5° / 0.5"],
        ["fliplr / flipud", "0.5 / 0.5"],
        ["auto_augment", "randaugment"],
        ["erasing", "0.4"],
        ["seed", "42"],
    ], col_w=[2.4, 3.0], row_h=0.42, font_size=12.5, head_size=11.5)

    panel(s, 0.75, 5.9, 11.8, 0.9, PANEL2)
    tf = textbox(s, 1.05, 6.02, 11.2, 0.65, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "两个模型的配方完全一致，差别只在数据：密植 456 张训练、稀植 702 张训练。密植跑满 100 轮；稀植第 75 轮最佳、第 95 轮早停。",
         12.5, TX2, first=True, line=1.3)
    footer(s)
    page_number(s, 6, TOTAL)
    notes(s, "被问“调了什么”：只把数据按产区拆开、各自训练；超参直接沿用官方默认，保证可复现。两个模型的唯一差别是训练数据。")

    # ================================================================ 07 训练曲线
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "TRAINING", "两个模型的验证曲线：都很快到平台",
                "每轮在各自产区的验证集上打分（57 / 88 张），综合分最好的那轮存为 best.pt。")

    xy_chart(s, 0.55, 2.0, 6.2, 3.7,
             [("mAP50", [(d["ep"], d["m50"]) for d in cz], GREEN),
              ("mAP50-95", [(d["ep"], d["m5095"]) for d in cz], AMBER)],
             x_fmt="0", y_fmt="0.0", x_major=20, y_major=0.2, x_min=0, x_max=100,
             y_min=0, y_max=1.0)
    tf = textbox(s, 0.8, 5.8, 6.0, 0.5)
    para(tf, f"密植 Chongzhou：best ep {cz_best['ep']}　mAP50 {cz_best['m50']:.3f} / mAP50-95 {cz_best['m5095']:.3f}",
         11.5, TX3, first=True, line=1.2)

    xy_chart(s, 6.95, 2.0, 5.7, 3.7,
             [("mAP50", [(d["ep"], d["m50"]) for d in rs], GREEN),
              ("mAP50-95", [(d["ep"], d["m5095"]) for d in rs], AMBER)],
             x_fmt="0", y_fmt="0.0", x_major=20, y_major=0.2, x_min=0, x_max=95,
             y_min=0, y_max=1.0)
    tf = textbox(s, 7.2, 5.8, 5.6, 0.5)
    para(tf, f"稀植 Renshou：best ep {rs_best['ep']}　mAP50 {rs_best['m50']:.3f} / {rs_best['m5095']:.3f}（早停 ep {rs[-1]['ep']}）",
         11.5, TX3, first=True, line=1.2)

    tf = textbox(s, 0.75, 6.45, 11.8, 0.4)
    para(tf, "两个模型都从 COCO 预训练起跑：第 1 轮 mAP50 就分别有 0.924 和 0.741；后面主要提升更严的 mAP50-95（框要贴得准）。",
         12.5, TX2, first=True, line=1.2)
    footer(s)
    page_number(s, 7, TOTAL)
    notes(s, "两张图放在一起：密植（576 张图相关、更少框）和稀植（702 张训练、更密）。注意稀植曲线只到 95 轮，是早停的结果，不是没训完。")

    # ================================================================ 08 关键轮次与早停
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "MILESTONES", "关键轮次与早停：稀植第 95 轮停，密植跑满",
                "从训练日志里抽出每模型的首轮、最佳轮、末轮，看“练到什么程度”。")

    rows = [["模型", "轮次", "mAP50", "mAP50-95", "P", "R"]]
    for label, curve, picks in (("密植", cz, [1, cz_best["ep"], cz[-1]["ep"]]),
                                ("稀植", rs, [1, rs_best["ep"], rs[-1]["ep"]])):
        for ep in picks:
            d = curve[ep - 1]
            tag = "（最佳）" if ep == (cz_best["ep"] if label == "密植" else rs_best["ep"]) else ""
            rows.append([label, f"{ep}{tag}", f"{d['m50']:.4f}", f"{d['m5095']:.4f}", f"{d['P']:.4f}", f"{d['R']:.4f}"])
    table(s, 0.75, 2.05, 6.8, rows, col_w=[1.2, 1.6, 1.1, 1.2, 0.8, 0.9],
          row_h=0.42, font_size=12, head_size=11.5,
          aligns=["l", "l", "r", "r", "r", "r"], highlight_rows=(2, 5))

    bullets(s, 7.9, 2.05, 4.7, 3.6, [
        ("早停规则　", "fitness = 0.1×mAP50 + 0.9×mAP50-95；连续 20 轮没刷新就停"),
        ("稀植最佳　", f"ep {rs_best['ep']} fitness {fitness(rs_best):.4f}；之后最高 ep {rs_after_best['ep']} 只有 {fitness(rs_after_best):.4f}，差 {fitness(rs_best) - fitness(rs_after_best):.4f}（噪声）"),
        ("为什么停　", f"ep {rs_after_best['ep']}→{rs[-1]['ep']}：val box {rs[rs_after_best['ep']-1]['vbox']:.3f}→{rs[-1]['vbox']:.3f} 回升，train box 仍在降"),
        ("密植　", f"ep {cz_best['ep']} 仍是最佳，跑到 100 轮；patience 20 未触发"),
    ], size=13, gap=8)

    panel(s, 0.75, 5.9, 11.8, 0.9, "12201C", "3A4A22")
    tf = textbox(s, 1.05, 6.02, 11.2, 0.65, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "结论：想再提分，优先加高密度标注、针对性增强或换更大分辨率；硬加轮次只会让稀植模型过拟合。",
         12.5, TX2, first=True, line=1.3)
    footer(s)
    page_number(s, 8, TOTAL)
    notes(s, "解释早停：稀植第 75 轮之后 20 轮没有刷新最佳 fitness，而且验证 box loss 回升、训练 loss 仍降，是轻微过拟合，所以第 95 轮停得合理。")

    # ================================================================ 09 损失曲线
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "LOSS", "损失曲线：都在降，稀植后期略早收敛",
                "左右两张图：训练损失 box / cls / dfl 随轮次下降；竖轴只看趋势。")

    xy_chart(s, 0.55, 2.0, 6.2, 3.7,
             [("box", [(d["ep"], d["box"]) for d in cz], GREEN),
              ("cls", [(d["ep"], d["cls"]) for d in cz], BLUE),
              ("dfl", [(d["ep"], d["dfl"]) for d in cz], RED)],
             x_fmt="0", y_fmt="0.0", x_major=20, y_major=0.2, x_min=0, x_max=100,
             y_min=0, y_max=1.8)
    tf = textbox(s, 0.8, 5.8, 6.0, 0.5)
    para(tf, f"密植：box {cz[0]['box']:.2f}→{cz[-1]['box']:.2f}　cls {cz[0]['cls']:.2f}→{cz[-1]['cls']:.2f}　dfl {cz[0]['dfl']:.2f}→{cz[-1]['dfl']:.2f}",
         11.5, TX3, first=True, line=1.2)

    xy_chart(s, 6.95, 2.0, 5.7, 3.7,
             [("box", [(d["ep"], d["box"]) for d in rs], GREEN),
              ("cls", [(d["ep"], d["cls"]) for d in rs], BLUE),
              ("dfl", [(d["ep"], d["dfl"]) for d in rs], RED)],
             x_fmt="0", y_fmt="0.0", x_major=20, y_major=0.2, x_min=0, x_max=95,
             y_min=0, y_max=1.8)
    tf = textbox(s, 7.2, 5.8, 5.6, 0.5)
    para(tf, f"稀植：box {rs[0]['box']:.2f}→{rs[-1]['box']:.2f}　cls {rs[0]['cls']:.2f}→{rs[-1]['cls']:.2f}　dfl {rs[0]['dfl']:.2f}→{rs[-1]['dfl']:.2f}",
         11.5, TX3, first=True, line=1.2)

    tf = textbox(s, 0.75, 6.45, 11.8, 0.4)
    para(tf, "稀植验证集中期见底：ep84→95 的 val box 1.087→1.105 小幅回升，而 train box 仍在降——属于轻度过拟合，早停合理。",
         12.5, TX2, first=True, line=1.2)
    footer(s)
    page_number(s, 9, TOTAL)
    notes(s, "配着上一页看：训练损失持续降是正常的；关键是验证损失有没有回升。稀植的 val box 在最后 10 轮回升，正是早停的依据。")

    # ================================================================ 10 阈值
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "THRESHOLD", "阈值：每个模型在各自的验证集上选",
                "测试集上把 0.05–0.70 扫了 14 档，仅用于展示趋势；部署阈值分别由各自验证集选定。")

    cz_sw = m_cz["threshold_sweep_test"]
    rs_sw = m_rs["threshold_sweep_test"]
    xy_chart(s, 0.55, 2.0, 7.1, 3.7,
             [("密植 MAE", [(d["threshold"], d["MAE"]) for d in cz_sw], GREEN),
              ("稀植 MAE", [(d["threshold"], d["MAE"]) for d in rs_sw], AMBER)],
             x_fmt="0.00", y_fmt="0", x_major=0.1, y_major=10, x_min=0.05, x_max=0.7,
             y_min=0, y_max=40)
    tf = textbox(s, 0.8, 5.85, 7.0, 0.3)
    para(tf, "横轴 = 置信度阈值；纵轴 = 测试集平均误差 MAE（个）", 11, TX3, first=True, line=1.0)

    kpi(s, 7.95, 2.05, 2.25, 1.2, "密植部署阈值", "0.43", "", AMBER, "val MAE 1.49")
    kpi(s, 10.35, 2.05, 2.25, 1.2, "稀植部署阈值", "0.31", "", GREEN, "val MAE 3.69")

    bullets(s, 7.95, 3.45, 4.6, 2.2, [
        ("阈值调高　", "只认有把握的框 → 漏检变多、越数越少"),
        ("阈值调低　", "什么都算 → 误检变多、越数越多"),
        ("教训　", "上一轮把崇州的 0.41 搬到仁寿，MAE 直接 10.94"),
    ], size=13, gap=7)

    panel(s, 7.95, 5.55, 4.6, 1.1, "12201C", "3A4A22")
    tf = textbox(s, 8.25, 5.7, 4.05, 0.8, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "换一个新场景，第一件事是把阈值重扫一遍。", 12, TX2, first=True, line=1.35)
    footer(s)
    page_number(s, 10, TOTAL)
    notes(s, "这页是双模型协议的关键动机：上一版同一个模型跨产区、阈值直接用崇州的 0.41，导致仁寿 MAE 到 10.94；这次两个模型各自在验证集上选阈值。")

    # ================================================================ 11 成绩单
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "RESULTS", "成绩单：两个模型各自的 test",
                "各产区 test：57 / 88 张，阈值取各自验证集最优，只考一次。")

    rows = [
        ["指标", "密植 Chongzhou（57）", "稀植 Renshou（88）", "原论文（跨产区）"],
        ["检测 mAP50", f"{cz_det['mAP50']:.3f}", f"{rs_det['mAP50']:.3f}", "0.839"],
        ["检测 mAP50-95", f"{cz_det['mAP50_95']:.3f}", f"{rs_det['mAP50_95']:.3f}", "—"],
        ["精确率 P / 召回率 R", f"{cz_det['precision']:.3f} / {cz_det['recall']:.3f}",
         f"{rs_det['precision']:.3f} / {rs_det['recall']:.3f}", "—"],
        ["计数 R²", f"{cz_test['R2']:.3f}", f"{rs_test['R2']:.3f}", "0.967"],
        ["计数 MAE（个）", f"{cz_test['MAE']:.2f}", f"{rs_test['MAE']:.2f}", "4.18"],
        ["计数 RMSE（个）", f"{cz_test['RMSE']:.2f}", f"{rs_test['RMSE']:.2f}", "6.48"],
        ["计数 MAPE", f"{cz_test['MAPE']:.2f}%", f"{rs_test['MAPE']:.2f}%", "10.0%"],
        ["系统偏差 bias（个）", f"{cz_test['bias']:+.2f}", f"{rs_test['bias']:+.2f}", "—"],
        ["误差 ≤5 个占比", f"{cz_test['hit_pm5_pct']:.1f}%", f"{rs_test['hit_pm5_pct']:.1f}%", "—"],
    ]
    table(s, 0.75, 2.0, 11.8, rows, col_w=[3.0, 3.0, 3.0, 2.8],
          row_h=0.4, font_size=12, head_size=11.5, aligns=["l", "r", "r", "r"])

    tf = textbox(s, 0.75, 6.4, 11.8, 0.4)
    para(tf, "口径不同：论文数字是跨产区整图测试，这里是各产区随机 10% 的内部测试，不能直接比高低。",
         12, TX3, first=True, line=1.2)
    footer(s)
    page_number(s, 11, TOTAL)
    notes(s, "读数：密植模型在崇州 test 上 mAP50 0.965、MAE 2.05；稀植模型在仁寿 test 上 R² 0.967、MAE 3.93。注意和上一页考卷不同，不能跟论文或旧协议直接排名。")

    # ================================================================ 12 计数散点
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "COUNTING", "计数散点：点贴着 y = x",
                "每个点是一张测试图；横轴真值、纵轴模型预测，虚线是完美预测。")

    box_l, box_t, box_w, box_h = 0.75, 2.0, 5.8, 3.95
    panel(s, box_l - 0.1, box_t - 0.1, box_w + 0.2, box_h + 0.2, "F4F7F5", None, 0.06)
    fit_image(s, ROOT / "reports/figures/scatter_mizhi_chongzhou.png", box_l, box_t, box_w, box_h)
    tf = textbox(s, 0.75, 6.05, 5.8, 0.35)
    para(tf, f"密植：R² {cz_test['R2']:.3f}　MAE {cz_test['MAE']:.2f} 个　bias {cz_test['bias']:+.2f} 个",
         12, TX2, first=True, line=1.2)

    box_l2 = 6.9
    panel(s, box_l2 - 0.1, box_t - 0.1, box_w + 0.2, box_h + 0.2, "F4F7F5", None, 0.06)
    fit_image(s, ROOT / "reports/figures/scatter_xizhi_renshou.png", box_l2, box_t, box_w, box_h)
    tf = textbox(s, box_l2, 6.05, 5.8, 0.35)
    para(tf, f"稀植：R² {rs_test['R2']:.3f}　MAE {rs_test['MAE']:.2f} 个　bias {rs_test['bias']:+.2f} 个",
         12, TX2, first=True, line=1.2)

    tf = textbox(s, 0.75, 6.5, 11.8, 0.35)
    para(tf, "两个模型都在 y = x 附近；稀植的点更多、更密（88 张 test），bias 略正说明轻微多算。",
         12, TX3, first=True, line=1.2)
    footer(s)
    page_number(s, 12, TOTAL)
    notes(s, "散点是直观的验收：点越贴对角线，数得越准。两张图的坐标范围略有不同，注意看各自的标题。")

    # ================================================================ 13 两套协议对比
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "COMPARE", "两套协议对照：考卷不同，结论才可信",
                "旧协议 = 崇州训练 → 仁寿整产区跨场景测试；新协议 = 每个产区各自随机 80/10/10。")

    table(s, 0.75, 2.05, 11.8, [
        ["协议", "训练", "测试", "mAP50", "R²", "MAE", "误差 ≤5 个"],
        ["旧：单模型跨产区", "崇州 485 张", "仁寿 878 张", "0.832", "0.916", "4.99", "68.5%"],
        ["新：密植模型", "崇州 456 张", "崇州 57 张", "0.965", "0.927", "2.05", "89.5%"],
        ["新：稀植模型", "仁寿 702 张", "仁寿 88 张", "0.921", "0.967", "3.93", "75.0%"],
    ], col_w=[2.4, 1.8, 1.7, 1.6, 1.4, 1.4, 1.5], row_h=0.52, font_size=12.5, head_size=11.5,
        aligns=["l", "r", "r", "r", "r", "r", "r"], highlight_rows=(2, 3))

    bullets(s, 0.75, 4.25, 11.8, 1.7, [
        ("为什么不能直接比　", "旧协议测试集是整产区 878 张；新协议是各产区随机 10%（57 / 88 张），难度不同。"),
        ("新协议看什么　", "同一产区、同一密度下两个模型各自更准；也验证了阈值要按产区定。"),
        ("还要注意　", "随机切分可能让同一株的不同照片分到两边，数字偏乐观；更严格的考法是跨产区。"),
    ], size=13, gap=7)

    panel(s, 0.75, 6.05, 11.8, 0.75, "12201C", "3A4A22")
    tf = textbox(s, 1.05, 6.13, 11.2, 0.55, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "旧协议回答“跨产区能不能用”；新协议回答“每个产区如果专门训一个，能准到什么程度”——两个问题互补。",
         12.5, TX2, first=True, line=1.3)
    footer(s)
    page_number(s, 13, TOTAL)
    notes(s, "这是最容易被误解的一页：千万不要把 0.965 跟旧协议 0.832 直接说成“提升 13 个点”。考卷不一样，要先讲清楚。")

    # ================================================================ 14 工具
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "PRODUCT", "工具：同一个界面，选场景就换模型",
                "app.py 新增“种植场景”下拉框：选密植/稀植自动切权重和阈值；命令行用 --weights / --conf 指定。")

    bullets(s, 0.75, 2.25, 6.2, 2.2, [
        ("计数界面　", "run_gui.bat：上传照片 → 选场景 → 数荚 → 导出标注图 + CSV"),
        ("标注工具　", "run_annotate.bat：模型预标注 + 人工纠错，导出可直接训练的数据集"),
        ("命令行　", "scripts/count.py --source photos --weights weights/<对应权重> --conf <阈值>"),
    ], size=13.5, gap=9)

    table(s, 0.75, 4.35, 6.2, [
        ["场景", "权重文件", "阈值", "本产区 test MAE"],
        ["密植（崇州）", "pod11s_mizhi_chongzhou_1024_best.pt", "0.43", "2.05"],
        ["稀植（仁寿）", "pod11s_xizhi_renshou_1024_best.pt", "0.31", "3.93"],
    ], col_w=[1.2, 3.25, 0.75, 1.0], row_h=0.5, font_size=10.5, head_size=10.5,
        aligns=["l", "l", "r", "r"])

    annot = crop_img(ROOT / "reports/figures/annotate_ui.png", (250, 40, 1600, 800), "annotate_crop")
    fit_image(s, annot, 7.35, 2.25, 5.2, 3.5)
    tf = textbox(s, 7.35, 5.85, 5.2, 0.3)
    para(tf, "标注工具界面：预标注框 + 人工纠错", 10.5, TX3, first=True, line=1.2)

    panel(s, 0.75, 6.2, 11.8, 0.6, PANEL2)
    tf = textbox(s, 1.05, 6.25, 11.2, 0.5, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "还修了一个隐蔽 bug：PIL 读成 RGB 直接喂给模型（Ultralytics 期望 BGR）→ 加 RGB→BGR 后，命令行与评估对齐（仁寿 5593 个、崇州 1832 vs 1830）。",
         12, TX2, first=True, line=1.3)
    footer(s)
    page_number(s, 14, TOTAL)
    notes(s, "工具这页的亮点是“场景下拉”：用户不需要懂权重文件名，只需要选自己是密植还是稀植。BGR bug 提醒部署与评估的预处理必须一致。")

    # ================================================================ 15 结论
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "TAKEAWAYS", "五条能带走的东西",
                "如果只记住一页，记这页。")
    items = [
        ("01", "密度不同，模型就该分开", "33 vs 61 荚/张，株型和遮挡都不一样。"),
        ("02", "按产区各自 80/10/10", "每个产区独立训练、独立验证、独立定阈值。"),
        ("03", "早停是好事", "稀植 ep75 最佳、ep95 自动停，省时间也避免过拟合。"),
        ("04", "阈值是场景相关的超参", "密植 0.43、稀植 0.31；旧协议搬到仁寿的 0.41 会把 MAE 拉到 10.94。"),
        ("05", "读图方式要一致", "PIL RGB vs OpenCV BGR 的 bug 让命令行少算约 12%。"),
    ]
    for i, (no, title, desc) in enumerate(items):
        t = 2.1 + i * 0.92
        tf = textbox(s, 0.75, t, 0.8, 0.4)
        para(tf, no, 15, GREEN2, True, first=True, line=1.0)
        tf = textbox(s, 1.55, t - 0.03, 4.6, 0.4)
        para(tf, title, 17, TX, True, first=True, line=1.0)
        tf = textbox(s, 6.2, t + 0.02, 6.4, 0.5)
        para(tf, desc, 13, TX2, first=True, line=1.3)
        hairline(s, 0.75, t + 0.72, 11.85, "1C2A25")

    tf = textbox(s, 0.75, 6.68, 11.8, 0.35)
    para(tf, "代码、两个权重、标注工具、展示页都在 soybean-pod 目录里，拷约 38 MB 就能在别的电脑上跑。",
         11.5, TX3, first=True, line=1.0)
    footer(s)
    page_number(s, 15, TOTAL)
    notes(s, "收尾：五条方法论。最后落到“两套模型 + 场景切换”这个可交付成果，而不是单单一个权重文件。")

    prs.save(OUT)
    print("saved", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
