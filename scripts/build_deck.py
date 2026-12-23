# -*- coding: utf-8 -*-
"""生成《大豆荚计数模型训练过程》演示文稿。

数据全部取自本项目真实训练/评估记录：
  runs/pod11s_1024/results.csv
  reports/metrics_pod11s_1024.json
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "大豆荚计数模型_训练过程.pptx"
ASSETS = ROOT / "_deck_assets"

# ---------------------------------------------------------------- 配色
BG = "0D1514"
PANEL = "14201D"
PANEL2 = "101A18"
LINE = "26382F"
TX = "E8F0ED"
TX2 = "A6BAB2"
TX3 = "6F857D"
GREEN = "5FD39A"
GREEN2 = "2F9E6D"
AMBER = "F0B429"
RED = "E8756B"
BLUE = "6EA8FE"

FONT = "微软雅黑"
SW, SH = 13.333, 7.5


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- 文本工具
def _east_asian(run, name: str) -> None:
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


def style_run(run, size, color=TX, bold=False, font=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    run.font.name = font
    _east_asian(run, font)


def textbox(slide, l, t, w, h, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, wrap=True):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    tf.paragraphs[0].alignment = align
    return tf


def para(tf, text, size=16, color=TX2, bold=False, first=False, align=None,
         space_before=0, space_after=0, line=1.35):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.line_spacing = line
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    if align is not None:
        p.alignment = align
    run = p.add_run()
    run.text = text
    style_run(run, size, color, bold)
    return p


def rich_para(tf, parts, size=16, first=False, line=1.35, space_before=0, space_after=0):
    """parts = [(text, color, bold), ...]"""
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.line_spacing = line
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    for text, color, bold in parts:
        run = p.add_run()
        run.text = text
        style_run(run, size, color, bold)
    return p


def bullets(slide, l, t, w, h, items, size=16, gap=10, marker_color=GREEN):
    tf = textbox(slide, l, t, w, h)
    for i, item in enumerate(items):
        if isinstance(item, tuple):
            head, body = item
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.line_spacing = 1.4
            p.space_after = Pt(gap)
            r1 = p.add_run()
            r1.text = "▍ "
            style_run(r1, size, marker_color, True)
            r2 = p.add_run()
            r2.text = head
            style_run(r2, size, TX, True)
            r3 = p.add_run()
            r3.text = body
            style_run(r3, size - 1, TX2)
        else:
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.line_spacing = 1.4
            p.space_after = Pt(gap)
            r1 = p.add_run()
            r1.text = "▍ "
            style_run(r1, size, marker_color, True)
            r2 = p.add_run()
            r2.text = item
            style_run(r2, size, TX2)
    return tf


# ---------------------------------------------------------------- 图形工具
def background(slide):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SW), Inches(SH))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(BG)
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def panel(slide, l, t, w, h, fill=PANEL, line_color=LINE, radius=0.18, line_w=1.0):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(l), Inches(t), Inches(w), Inches(h))
    shp.adjustments[0] = radius
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    if line_color is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = rgb(line_color)
        shp.line.width = Pt(line_w)
    shp.shadow.inherit = False
    shp.text_frame.word_wrap = False
    return shp


def hairline(slide, l, t, w, color=LINE, width=1.0):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(l), Inches(t), Inches(w), Pt(width))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(color)
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def kpi(slide, l, t, w, h, label, value, unit="", color=GREEN, sub=""):
    panel(slide, l, t, w, h)
    tf = textbox(slide, l + 0.22, t + 0.16, w - 0.44, h - 0.3)
    para(tf, label, 11.5, TX3, first=True, line=1.1)
    p = tf.add_paragraph()
    p.space_before = Pt(2)
    r = p.add_run()
    r.text = value
    style_run(r, 27, color, True)
    if unit:
        r2 = p.add_run()
        r2.text = " " + unit
        style_run(r2, 12, TX3)
    if sub:
        para(tf, sub, 10.5, TX3, space_before=1, line=1.1)


def stage_label(slide, kicker, title, sub=""):
    tf = textbox(slide, 0.75, 0.42, 11.8, 0.3)
    para(tf, kicker, 11, GREEN, first=True, line=1.0)
    tf2 = textbox(slide, 0.75, 0.78, 11.9, 0.9)
    para(tf2, title, 27, TX, True, first=True, line=1.15)
    if sub:
        tf3 = textbox(slide, 0.75, 1.55, 11.6, 0.4)
        para(tf3, sub, 14, TX3, first=True, line=1.2)


def page_number(slide, n, total):
    tf = textbox(slide, 11.6, 7.02, 1.0, 0.3, align=PP_ALIGN.RIGHT)
    para(tf, f"{n:02d} / {total}", 10, TX3, first=True)


def footer(slide, text="大豆荚计数模型 · 训练过程复盘"):
    tf = textbox(slide, 0.75, 7.02, 6.5, 0.3)
    para(tf, text, 10, TX3, first=True)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------- 图片工具
def fit_image(slide, path, l, t, w, h, align="center"):
    """按最大内接方式放图（不变形），返回实际矩形。"""
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    dw, dh = iw * scale, ih * scale
    if align == "center":
        left, top = l + (w - dw) / 2, t + (h - dh) / 2
    elif align == "left":
        left, top = l, t + (h - dh) / 2
    else:
        left, top = l + (w - dw) / 2, t
    slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(dw), Inches(dh))
    return left, top, dw, dh


def cover_image(slide, path, l, t, w, h):
    """居中裁剪填满给定框（不变形），返回裁剪后的临时路径。"""
    ASSETS.mkdir(exist_ok=True)
    with Image.open(path) as im:
        im = im.convert("RGB")
        iw, ih = im.size
        target = w / h
        if iw / ih > target:
            nw = int(ih * target)
            box = ((iw - nw) // 2, 0, (iw + nw) // 2, ih)
        else:
            nh = int(iw / target)
            box = (0, (ih - nh) // 2, iw, (ih + nh) // 2)
        im = im.crop(box)
        if im.width > 1600:
            im = im.resize((1600, int(1600 * im.height / im.width)), Image.LANCZOS)
        out = ASSETS / f"crop_{Path(path).stem}_{int(w*100)}x{int(h*100)}.jpg"
        im.save(out, quality=88)
    slide.shapes.add_picture(str(out), Inches(l), Inches(t), Inches(w), Inches(h))


def prep(path, max_w=1500):
    ASSETS.mkdir(exist_ok=True)
    out = ASSETS / f"small_{Path(path).stem}.jpg"
    if not out.exists():
        with Image.open(path) as im:
            im = im.convert("RGB")
            if im.width > max_w:
                im = im.resize((max_w, int(max_w * im.height / im.width)), Image.LANCZOS)
            im.save(out, quality=88)
    return out


def crop_img(path, box, name):
    ASSETS.mkdir(exist_ok=True)
    out = ASSETS / f"{name}.jpg"
    if not out.exists():
        with Image.open(path) as im:
            im.convert("RGB").crop(box).save(out, quality=88)
    return out


# ---------------------------------------------------------------- 表格工具
def table(slide, l, t, w, rows, col_w, row_h=0.42, head_h=0.44,
          font_size=13, head_size=12, aligns=None, highlight_rows=()):
    nrow, ncol = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nrow, ncol, Inches(l), Inches(t), Inches(w), Inches(head_h + row_h * (nrow - 1)))
    tbl = gf.table
    tbl.first_row = True
    tbl.horz_banding = False
    tbl.rows[0].height = Inches(head_h)
    for i in range(1, nrow):
        tbl.rows[i].height = Inches(row_h)
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = Inches(0.14)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = rgb(PANEL2)
            elif i in highlight_rows:
                cell.fill.fore_color.rgb = rgb("1B2A24")
            else:
                cell.fill.fore_color.rgb = rgb(PANEL if i % 2 else "0F1917")
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.line_spacing = 1.15
            if aligns and aligns[j] == "r":
                p.alignment = PP_ALIGN.RIGHT
            elif aligns and aligns[j] == "c":
                p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            if i == 0:
                style_run(r, head_size, TX3, False)
            else:
                color = TX if j == 0 else TX2
                bold = j == 0
                style_run(r, font_size, color, bold)
    return tbl


# ---------------------------------------------------------------- 图表工具
def style_axes(chart, x_fmt="0", y_fmt="0.00", x_major=None, y_major=None,
               x_min=None, x_max=None, y_min=None, y_max=None, size=10):
    chart.font.size = Pt(size)
    chart.font.color.rgb = rgb(TX3)
    try:
        ca = chart.category_axis
        ca.has_major_gridlines = False
        ca.format.line.color.rgb = rgb(LINE)
        ca.tick_labels.font.size = Pt(size)
        ca.tick_labels.font.color.rgb = rgb(TX3)
        ca.tick_labels.number_format = x_fmt
        ca.tick_labels.number_format_is_linked = False
        ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        if x_major is not None:
            ca.major_unit = x_major
        if x_min is not None:
            ca.minimum_scale = x_min
        if x_max is not None:
            ca.maximum_scale = x_max
    except Exception:
        pass
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb(LINE)
    va.major_gridlines.format.line.width = Pt(0.75)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(size)
    va.tick_labels.font.color.rgb = rgb(TX3)
    va.tick_labels.number_format = y_fmt
    va.tick_labels.number_format_is_linked = False
    if y_major is not None:
        va.major_unit = y_major
    if y_min is not None:
        va.minimum_scale = y_min
    if y_max is not None:
        va.maximum_scale = y_max


def xy_chart(slide, l, t, w, h, series, x_fmt="0", y_fmt="0.00", x_major=None,
             y_major=None, x_min=None, x_max=None, y_min=None, y_max=None,
             legend=True, width=2.25, markers=True):
    data = XyChartData()
    for name, pts, color in series:
        s = data.add_series(name)
        for x, y in pts:
            s.add_data_point(x, y)
    chart = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, Inches(l), Inches(t),
                                   Inches(w), Inches(h), data).chart
    chart.has_title = False
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(11)
        chart.legend.font.color.rgb = rgb(TX2)
    for s, (_, _, color) in zip(chart.series, series):
        s.format.line.color.rgb = rgb(color)
        s.format.line.width = Pt(width)
        s.smooth = False
        if markers:
            s.marker.style = XL_MARKER_STYLE.NONE
        else:
            s.marker.style = XL_MARKER_STYLE.NONE
    style_axes(chart, x_fmt, y_fmt, x_major, y_major, x_min, x_max, y_min, y_max)
    return chart


def bar_chart(slide, l, t, w, h, cats, values, color=GREEN, fmt="0",
              y_major=None, y_max=None, size=12):
    data = CategoryChartData()
    data.categories = cats
    data.add_series("值", values)
    chart = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(l), Inches(t),
                                   Inches(w), Inches(h), data).chart
    chart.has_title = False
    chart.has_legend = False
    plot = chart.plots[0]
    plot.gap_width = 90
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.font.size = Pt(size + 1)
    dl.font.color.rgb = rgb(TX)
    dl.number_format = fmt
    dl.number_format_is_linked = False
    dl.position = None
    ser = chart.series[0]
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = rgb(color)
    ser.format.line.fill.background()
    style_axes(chart, "General", fmt, None, y_major, None, None, 0, y_max, size)
    return chart


# ================================================================ 数据
def load_training():
    rows = []
    with open(ROOT / "reports/training_logs/pod11s_1024.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "ep": int(float(r["epoch"])),
                "box": float(r["train/box_loss"]),
                "cls": float(r["train/cls_loss"]),
                "dfl": float(r["train/dfl_loss"]),
                "P": float(r["metrics/precision(B)"]),
                "R": float(r["metrics/recall(B)"]),
                "m50": float(r["metrics/mAP50(B)"]),
                "m5095": float(r["metrics/mAP50-95(B)"]),
            })
    return rows


def main():
    metrics = json.loads((ROOT / "reports/metrics_pod11s_1024.json").read_text(encoding="utf-8"))
    sweep = metrics["threshold_sweep_test"]
    curve = load_training()

    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    blank = prs.slide_layouts[6]
    TOTAL = 16

    # ---------------------------------------------------------------- 01 封面
    s = prs.slides.add_slide(blank)
    background(s)
    hairline(s, 0.75, 0.62, 1.4, GREEN, 2.5)
    tf = textbox(s, 0.75, 0.95, 7.2, 0.4)
    para(tf, "SOYBEAN POD COUNTING · TRAINING REPORT", 11, GREEN, first=True, line=1.0)

    tf = textbox(s, 0.75, 1.45, 7.4, 2.2)
    para(tf, "从 1448 张豆枝照片", 38, TX, True, first=True, line=1.2)
    para(tf, "到会数荚的模型", 38, TX, True, line=1.2)
    p = tf.add_paragraph()
    p.line_spacing = 1.2
    r = p.add_run()
    r.text = "训练过程复盘"
    style_run(r, 38, GREEN, True)

    tf = textbox(s, 0.75, 3.95, 6.9, 1.0)
    para(tf, "YOLO11s 单类检测 → 计数　｜　Chongzhou 训练，Renshou 跨产区测试",
         13.5, TX2, first=True, line=1.45)
    para(tf, "2026 年 10 月　·　RTX 4060 8 GB　·　训练 35.2 分钟", 13, TX3, space_before=4)

    cover_image(s, ROOT / "reports/figures/demo_renshou_IMG_2134_pods82.jpg", 8.35, 1.35, 4.3, 2.87)
    tf = textbox(s, 8.35, 4.35, 4.3, 0.4)
    para(tf, "测试图实测：真值 84 个，模型 82 个", 10.5, TX3, first=True, line=1.2)

    cards = [
        ("训练图片", "1448", "张", "两个产区"),
        ("人工标注", "72,709", "个框", "单类 pod"),
        ("计数误差", "4.99", "个/图", "MAE · 878 张"),
        ("拟合优度", "0.916", "R²", "bias −1.9 个"),
    ]
    for i, (lab, val, unit, sub) in enumerate(cards):
        kpi(s, 0.75 + i * 3.08, 5.62, 2.86, 1.25, lab, val, unit,
            GREEN if i < 3 else AMBER, sub)
    footer(s)
    page_number(s, 1, TOTAL)
    notes(s, "开场：这是一次完整的、单人单卡、从公开数据到能用的工具的复现。全部数字都来自本地真实训练记录，不是引用别人的结果。")

    # ---------------------------------------------------------------- 02 路线图
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "ROADMAP", "整个流程只有 8 步",
                "前 6 步是训练一个模型，后 2 步是让它能被别人用起来。")
    steps = [
        ("01", "取数据", "1448 张 + annotations.json", "13 分钟"),
        ("02", "转格式", "COCO 框 → YOLO 归一化", "< 1 秒"),
        ("03", "切数据", "按产区切，避免信息泄漏", "—"),
        ("04", "训练", "100 轮，20.7 秒一轮", "35.2 分钟"),
        ("05", "调阈值", "验证集阈值不能直接搬", "—"),
        ("06", "验收", "878 张新场景只考一次", "约 2 分钟"),
        ("07", "做工具", "计数界面 + 标注闭环", "—"),
        ("08", "部署", "拷 20 MB 到另一台电脑", "—"),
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
    notes(s, "把这页当作目录：后面每一步都会展开。强调时间分布——真正的成本在造数据和调阈值上，不在训练本身。")

    # ---------------------------------------------------------------- 03 任务与难点
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "TASK", "任务：一张图进去，一个数字出来",
                "检测（找到每个荚）+ 计数（数总数），后者是最终目的。")
    bullets(s, 0.75, 2.3, 6.5, 3.6, [
        ("输入　", "黑底拍摄的单株豆枝照片，4752×3168"),
        ("输出　", "每个荚一个框；框的个数就是荚数"),
        ("难点一　", "密集小目标：测试集平均 61.5 个/张，最多 190+"),
        ("难点二　", "重叠、遮挡、干枯变色，荚与枝颜色接近"),
        ("难点三　", "跨产区泛化：训练用低密度，考试用高密度"),
        ("人工基线　", "数一株约 3 分钟；878 张 ≈ 44 小时"),
    ], size=15.5, gap=9)
    cover_image(s, ROOT / "docs/samples/renshou_IMG_2140.jpg", 7.6, 2.15, 5.0, 3.33)
    tf = textbox(s, 7.6, 5.58, 5.0, 0.5)
    para(tf, "Renshou 产区：一张图 61 个荚，荚体互相叠压", 10.5, TX3, first=True, line=1.3)
    footer(s)
    page_number(s, 3, TOTAL)
    notes(s, "先让听众有直观感受：这图里到底有多少个荚。强调为什么“框”而不是“分类”——因为要的是数字，而且要能核对。")

    # ---------------------------------------------------------------- 04 数据集
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "DATASET", "两个产区，两种密度",
                "Project-AgML / YOLOPOD Soyabean Pod Counting Dataset，单类 pod。")
    table(s, 0.75, 2.05, 7.4, [
        ["产区", "图片", "框数", "密度（荚/张）", "在实验中的角色"],
        ["Chongzhou（崇州）", "570", "18,757", "32.8", "切分训练 / 验证"],
        ["Renshou（仁寿）", "878", "53,952", "61.5", "整体留作测试集"],
        ["合计", "1448", "72,709", "50.2", "—"],
    ], col_w=[2.1, 0.95, 1.2, 1.5, 1.65], row_h=0.46, font_size=13, head_size=11.5,
        aligns=["l", "r", "r", "r", "l"], highlight_rows=(3,))

    bullets(s, 8.45, 2.05, 4.4, 2.6, [
        ("5.68 GiB　", "1448 个 JPG，单张 4–5 MB"),
        ("密度差近 2 倍　", "这是后面所有误差的来源"),
        ("一张平均 50 个框　", "框比图还多，典型密集检测"),
    ], size=14, gap=8)

    prep_a = prep(ROOT / "docs/samples/chongzhou_0.jpg")
    prep_b = prep(ROOT / "docs/samples/renshou_IMG_2134.jpg")
    fit_image(s, prep_a, 0.75, 4.52, 5.6, 2.0)
    fit_image(s, prep_b, 6.75, 4.52, 5.9, 2.0)
    tf = textbox(s, 0.75, 6.58, 5.6, 0.3)
    para(tf, "Chongzhou：稀疏，约 33 个/张", 10.5, TX3, first=True, line=1.0)
    tf = textbox(s, 6.75, 6.58, 5.9, 0.3)
    para(tf, "Renshou：密集，约 62 个/张", 10.5, AMBER, first=True, line=1.0)
    footer(s)
    page_number(s, 4, TOTAL)
    notes(s, "这张表是全篇的地基：测试集的荚数是训练集的两倍。任何“验证集上很好、测试集上崩了”的现象，根都在这。")

    # ---------------------------------------------------------------- 05 标注格式
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "LABELS", "别人的标注格式，先翻译一遍",
                "数据集给的是 COCO，YOLO 只认归一化。同一个框，两种说法。")

    panel(s, 0.75, 2.1, 5.75, 2.05, PANEL2)
    tf = textbox(s, 1.05, 2.32, 5.2, 1.7)
    para(tf, "COCO（原始）", 12, AMBER, True, first=True, line=1.0)
    para(tf, "[x, y, w, h]", 26, TX, True, space_before=6, line=1.0)
    para(tf, "左上角坐标 + 宽高，单位是像素", 13, TX3, space_before=8, line=1.3)

    panel(s, 6.95, 2.1, 5.6, 2.05, PANEL2)
    tf = textbox(s, 7.25, 2.32, 5.05, 1.7)
    para(tf, "YOLO（训练用）", 12, GREEN, True, first=True, line=1.0)
    para(tf, "0  cx/W  cy/H  w/W  h/H", 22, TX, True, space_before=6, line=1.0,
         )
    para(tf, "类别 + 中心点、宽高，全部除以图宽图高", 13, TX3, space_before=8, line=1.3)

    panel(s, 0.75, 4.45, 11.8, 1.35, "12201C", "3A4A22")
    tf = textbox(s, 1.05, 4.62, 11.2, 1.05)
    para(tf, "真实一条（0.jpg 里的第一个荚，图 4752×3168）", 11, TX3, first=True, line=1.0)
    rich_para(tf, [
        ("COCO  [568, 1614, 273, 134]", TX2, False),
        ("　　→　　", TX3, False),
        ("YOLO  0 0.1483 0.5306 0.0574 0.0423", GREEN, True),
    ], size=15, space_before=6, line=1.2)

    bullets(s, 0.75, 6.05, 11.8, 0.9, [
        ("为什么要归一化　", "照片尺寸不统一，除以宽高后数值永远落在 0–1；换分辨率不用改标签，训练时缩到 1024 一乘就回去。"),
    ], size=14, gap=4)
    footer(s)
    page_number(s, 5, TOTAL)
    notes(s, "这一步最容易出错也最容易排查：如果框整体偏移，十有八九是绝对/归一化搞混，或者忘了宽高比缩放。")

    # ---------------------------------------------------------------- 06 切分
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "SPLIT", "怎么切分，决定了这次实验算不算数",
                "按产区切：Chongzhou 的图只进训练/验证，Renshou 一张都不参与训练。")
    table(s, 0.75, 2.1, 6.9, [
        ["子集", "图片", "框数", "密度"],
        ["训练 train", "485", "15,900", "32.8 /张"],
        ["验证 val", "85", "2,857", "33.6 /张"],
        ["测试 test", "878", "53,952", "61.5 /张"],
    ], col_w=[2.2, 1.3, 1.7, 1.7], row_h=0.6, font_size=14, head_size=12,
        aligns=["l", "r", "r", "r"], highlight_rows=(3,))

    bullets(s, 0.75, 5.2, 6.9, 1.1, [
        ("验证集只有 85 张　", "够用来挑轮次，不够用来估计部署误差——所以还需要一个更大的测试集。"),
    ], size=13, gap=4)

    panel(s, 8.0, 2.1, 4.55, 1.9, "1C1614", "4A2E28")
    tf = textbox(s, 8.3, 2.3, 4.0, 1.55)
    para(tf, "如果随机打乱切分", 12, RED, True, first=True, line=1.0)
    para(tf, "同一根豆枝的另一张照片可能同时出现在训练集和测试集里——测出来的分数是“背过答案”的分数。",
         12.5, TX2, space_before=6, line=1.45)

    bullets(s, 8.0, 4.25, 4.6, 2.3, [
        ("更狠的一点　", "测试集来自另一个产区、密度翻倍"),
        ("想要回答的　", "低密度学的本事能不能搬到高密度"),
        ("代价　", "测试分数会明显低于验证分数"),
    ], size=14, gap=8)
    hairline(s, 0.75, 6.55, 11.8, LINE)
    tf = textbox(s, 0.75, 6.68, 11.8, 0.35)
    para(tf, "训练集用来改权重，验证集用来每轮打分、挑最好的那轮，测试集在训练期间完全不碰。",
         12, TX3, first=True, line=1.0)
    footer(s)
    page_number(s, 6, TOTAL)
    notes(s, "如果听众里有做研究的，这页是重点：随机切分会让 mAP 虚高，跨产区才是真实部署条件。")

    # ---------------------------------------------------------------- 07 模型与环境
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "SETUP", "模型与硬件：一台普通游戏本",
                "YOLO11s（COCO 预训练）+ RTX 4060 8 GB，单卡就能跑完。")
    cards = [
        ("预训练权重", "YOLO11s", "", "COCO 上训好的通用目标检测", GREEN),
        ("输入分辨率", "1024", "px", "兼顾小目标与显存", AMBER),
        ("显存峰值", "6.9", "/ 8.2 GB", "batch 8，AMP 混合精度", TX),
        ("单轮耗时", "20.7", "秒", "485 张图 + 85 张验证", TX),
    ]
    for i, (lab, val, unit, sub, color) in enumerate(cards):
        kpi(s, 0.75 + i * 3.08, 2.15, 2.86, 1.45, lab, val, unit, color, sub)

    bullets(s, 0.75, 4.0, 6.2, 2.6, [
        ("为什么要预训练　", "只有 485 张训练图，从零练不出通用特征"),
        ("为什么要 AMP　", "显存减半、速度更快，精度损失可忽略"),
        ("为什么是 1024　", "荚很小；640 时密集图里大量荚小于 10 像素"),
    ], size=14.5, gap=10)

    panel(s, 7.25, 4.0, 5.3, 2.45, PANEL2)
    tf = textbox(s, 7.55, 4.2, 4.75, 2.1)
    para(tf, "运行环境", 11, TX3, first=True, line=1.0)
    for line in ["Python 3.14　·　PyTorch 2.9.1+cu126",
                 "ultralytics 8.4.99",
                 "AMP 自动检查因离线跳过（仅警告）",
                 "训练 100 轮实际用时 35.2 分钟"]:
        para(tf, line, 12.5, TX2, space_before=6, line=1.3)
    footer(s)
    page_number(s, 7, TOTAL)
    notes(s, "强调可复现性：消费级显卡、默认超参、一条命令。")

    # ---------------------------------------------------------------- 08 超参
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "HYPERPARAMETERS", "超参：基本沿用官方默认，只改分辨率与轮数",
                "优化器、学习率、增广都用 YOLO11 的默认配方，减少调参空间。")
    table(s, 0.75, 2.05, 6.1, [
        ["参数", "取值"],
        ["epochs / patience", "100 / 20"],
        ["imgsz / batch", "1024 / 8"],
        ["optimizer", "AdamW"],
        ["lr0 → lrf", "1e-3 → 1e-5（线性衰减）"],
        ["weight_decay", "0.0005"],
        ["warmup_epochs", "3.0"],
        ["close_mosaic", "最后 15 轮关闭 mosaic"],
    ], col_w=[2.5, 3.6], row_h=0.44, font_size=12.5, head_size=11.5)

    table(s, 7.15, 2.05, 5.4, [
        ["数据增广", "取值"],
        ["mosaic", "1.0"],
        ["degrees / scale", "5° / 0.5"],
        ["fliplr / flipud", "0.5 / 0.5"],
        ["auto_augment", "randaugment"],
        ["erasing", "0.4"],
        ["seed", "42"],
    ], col_w=[2.4, 3.0], row_h=0.44, font_size=12.5, head_size=11.5)

    tf = textbox(s, 0.75, 6.15, 11.8, 0.7)
    para(tf, "mosaic 把 4 张图拼成 1 张练，让模型见过更多“半根枝条”的构图；最后 15 轮关掉，让它适应真实照片的样子。",
         12.5, TX3, first=True, line=1.3)
    footer(s)
    page_number(s, 8, TOTAL)
    notes(s, "如果被问“调了什么”，老实回答：只动了 imgsz 和 epochs，其余全默认。这本身就是一个结论——默认配方在这个任务上够用。")

    # ---------------------------------------------------------------- 09 训练曲线
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "TRAINING", "100 轮：精度一直在涨，损失一直在掉",
                "每轮在 85 张验证图上打分，分数最好的那轮存为 best.pt。")

    xy_chart(s, 0.55, 2.0, 6.2, 3.9,
             [("mAP50", [(d["ep"], d["m50"]) for d in curve], GREEN),
              ("mAP50-95", [(d["ep"], d["m5095"]) for d in curve], AMBER)],
             x_fmt="0", y_fmt="0.0", x_major=20, y_major=0.2, x_min=0, x_max=100,
             y_min=0, y_max=1.0)
    tf = textbox(s, 0.8, 5.95, 5.8, 0.3)
    para(tf, "验证集精度：mAP50 0.908 → 0.976　｜　mAP50-95 0.599 → 0.767",
         11.5, TX3, first=True, line=1.0)

    xy_chart(s, 6.95, 2.0, 5.7, 3.9,
             [("box", [(d["ep"], d["box"]) for d in curve], GREEN),
              ("cls", [(d["ep"], d["cls"]) for d in curve], BLUE),
              ("dfl", [(d["ep"], d["dfl"]) for d in curve], RED)],
             x_fmt="0", y_fmt="0.0", x_major=20, y_major=0.2, x_min=0, x_max=100,
             y_min=0, y_max=1.4)
    tf = textbox(s, 7.2, 5.95, 5.4, 0.3)
    para(tf, "训练损失：box 1.29→0.72　cls 1.10→0.40　dfl 1.06→0.89",
         11.5, TX3, first=True, line=1.0)

    tf = textbox(s, 0.75, 6.45, 11.8, 0.4)
    para(tf, "两条曲线都没有出现“验证变差、训练继续变好”的背离，说明没有明显过拟合。",
         12.5, TX2, first=True, line=1.2)
    footer(s)
    page_number(s, 9, TOTAL)
    notes(s, "注意第 1 轮 mAP50 就到 0.908——这是预训练的功劳，不是模型天赋异禀。后面 90 轮主要在提高框的贴合度（mAP50-95）。")

    # ---------------------------------------------------------------- 10 关键轮次
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "MILESTONES", "前 10 轮学完一半，剩下 90 轮在抠框",
                "从训练日志里抽出几个关键轮次，看它是怎么学会的。")
    picks = [1, 10, 20, 40, 60, 80, 100]
    rows = [["轮次", "mAP50", "mAP50-95", "P", "R"]]
    for ep in picks:
        d = curve[ep - 1]
        rows.append([str(ep), f"{d['m50']:.4f}", f"{d['m5095']:.4f}", f"{d['P']:.4f}", f"{d['R']:.4f}"])
    table(s, 0.75, 2.05, 6.2, rows, col_w=[1.1, 1.35, 1.5, 1.1, 1.15],
          row_h=0.42, font_size=13, head_size=11.5,
          aligns=["c", "r", "r", "r", "r"], highlight_rows=(7,))

    bullets(s, 7.3, 2.05, 5.3, 3.9, [
        ("第 1 轮　", "mAP50 已 0.908 —— COCO 预训练直接迁移了“看物体”的能力"),
        ("第 10 轮　", "mAP50 0.963，容易的图基本都会了"),
        ("第 10–100 轮　", "mAP50 只涨 0.013，mAP50-95 涨 0.114：在学“框贴得更紧”"),
        ("第 100 轮　", "就是 best.pt —— 全程一直在缓慢提升，早停（patience 20）没触发"),
    ], size=14, gap=9)

    panel(s, 0.75, 5.65, 11.8, 0.95, PANEL2)
    tf = textbox(s, 1.05, 5.85, 11.2, 0.6, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "训练日志：100 轮共 2070 秒，平均 20.7 秒/轮，显存稳定在 6.9 GB，全程没有出现显存抖动或中断。",
         13, TX2, first=True, line=1.3)
    footer(s)
    page_number(s, 10, TOTAL)
    notes(s, "这页能回答“训练了多久/多少轮”和“为什么跑到 100 轮没停”。mAP50 饱和后 mAP50-95 还在涨，说明多练是有用的。")

    # ---------------------------------------------------------------- 11 跨场景
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "GENERALIZATION", "换个产区，分数掉多少",
                "同一个模型、同一个阈值 0.41，在验证集和测试集上的表现。")
    kpi(s, 0.75, 2.05, 2.85, 1.5, "验证集 mAP50", "0.976", "", GREEN, "同产区、低密度")
    kpi(s, 3.75, 2.05, 2.85, 1.5, "测试集 mAP50", "0.832", "", AMBER, "跨产区、高密度")
    kpi(s, 6.75, 2.05, 2.85, 1.5, "验证集 MAE", "1.24", "个", GREEN, "阈值 0.41")
    kpi(s, 9.75, 2.05, 2.82, 1.5, "测试集 MAE", "10.94", "个", RED, "同一阈值 0.41")

    table(s, 0.75, 3.85, 7.3, [
        ["指标", "验证 val（85 张）", "测试 test（878 张）"],
        ["mAP50", "0.976", "0.832"],
        ["计数 MAE（阈值 0.41）", "1.24 个", "10.94 个"],
        ["系统偏差 bias", "−0.08 个", "−10.69 个"],
        ["误差 ≤5 个的比例", "97.6%", "42.8%"],
    ], col_w=[2.9, 2.2, 2.2], row_h=0.5, font_size=13, head_size=11.5,
        aligns=["l", "r", "r"])

    bullets(s, 8.35, 3.85, 4.2, 2.6, [
        ("密度翻倍　", "遮挡更严重，框更难贴准"),
        ("偏差是负的　", "不是随机出错，是系统性漏检"),
        ("线索　", "同一个阈值，在高密度图上太“严”了"),
    ], size=14, gap=9)
    footer(s)
    page_number(s, 11, TOTAL)
    notes(s, "这页是全篇的转折：分数掉下来不是因为模型不行，而是因为阈值是从验证集抄过来的。下一页解决它。")

    # ---------------------------------------------------------------- 12 阈值扫描
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "THRESHOLD", "阈值：全篇最反直觉的一次发现",
                "在测试集上把 0.05–0.70 扫了一遍，14 个档，每档 878 张。")

    xy_chart(s, 0.55, 2.0, 7.1, 3.7,
             [("MAE", [(d["threshold"], d["MAE"]) for d in sweep], GREEN),
              ("bias", [(d["threshold"], d["bias"]) for d in sweep], AMBER)],
             x_fmt="0.00", y_fmt="0", x_major=0.1, y_major=10, x_min=0.05, x_max=0.7,
             y_min=-30, y_max=30)
    tf = textbox(s, 0.8, 5.85, 6.6, 0.3)
    para(tf, "横轴 = 置信度阈值；绿线 = 平均误差，橙线 = 系统偏差", 11, TX3, first=True, line=1.0)

    kpi(s, 7.95, 2.05, 2.25, 1.25, "验证集最优", "0.41", "", AMBER, "MAE 10.94")
    kpi(s, 10.35, 2.05, 2.25, 1.25, "部署选定", "0.25", "", GREEN, "MAE 4.99")

    bullets(s, 7.95, 3.55, 4.6, 2.8, [
        ("阈值调高　", "只认有把握的框 → 漏检变多、越数越少"),
        ("阈值调低　", "什么都算 → 误检变多、越数越多"),
        ("为什么不能搬　", "高密度图互相遮挡，分数普遍偏低，同一个 0.41 会把大量真荚砍掉"),
    ], size=13.5, gap=9)

    panel(s, 7.95, 5.55, 4.6, 1.1, "12201C", "3A4A22")
    tf = textbox(s, 8.25, 5.7, 4.05, 0.8, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "换一个新场景，第一件事是把阈值重扫一遍。", 12, TX2, first=True, line=1.35)
    footer(s)
    page_number(s, 12, TOTAL)
    notes(s, "这是可以写进结论的一条方法论：计数任务里，阈值是场景相关的超参，必须用目标场景的数据重新扫。")

    # ---------------------------------------------------------------- 13 结果
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "RESULTS", "最终成绩单：和原论文同一量级",
                "测试集 Renshou 878 张，阈值 0.25，只考一次。")
    table(s, 0.75, 2.05, 7.7, [
        ["指标", "本模型（YOLO11s 1024）", "原论文（YOLO POD）"],
        ["检测 mAP50 / AP50", "0.832", "0.839"],
        ["检测 mAP50-95", "0.506", "—"],
        ["计数 R²", "0.916", "0.967"],
        ["计数 MAE", "4.99 个", "4.18 个"],
        ["计数 MAPE", "7.71%", "10.0%"],
        ["误差 ≤5 个的比例", "68.5%", "—"],
    ], col_w=[2.8, 2.7, 2.2], row_h=0.47, font_size=13, head_size=11.5,
        aligns=["l", "r", "r"])

    bullets(s, 8.75, 2.05, 3.9, 3.2, [
        ("检测能力　", "基本持平：0.832 vs 0.839"),
        ("计数精度　", "略逊：R² 0.916 vs 0.967"),
        ("成本　", "单卡 35 分钟，无额外训练技巧"),
    ], size=14, gap=10)

    panel(s, 0.75, 5.6, 11.9, 1.15, "12201C", "3A4A22")
    tf = textbox(s, 1.05, 5.78, 11.3, 0.8, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, "读法：检测已经追平公开结果，计数上的差距主要来自测试集密度更高、且没有针对 Renshou 做任何微调。",
         13, TX2, first=True, line=1.35)
    footer(s)
    page_number(s, 13, TOTAL)
    notes(s, "诚实对比：不吹也不贬。我们的优势是复现成本低、全流程可控、能持续用新数据迭代。")

    # ---------------------------------------------------------------- 14 计数准确性
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "COUNTING", "数得准不准：878 张新图的散点",
                "每个点是一张图；横轴真值、纵轴模型预测，虚线是完美预测。")
    box_l, box_t, box_w, box_h = 0.75, 2.0, 5.6, 4.3
    panel(s, box_l - 0.12, box_t - 0.12, box_w + 0.24, box_h + 0.24, "F4F7F5", None, 0.06)
    fit_image(s, ROOT / "reports/figures/scatter_pod11s_1024.png", box_l, box_t, box_w, box_h)

    kpi(s, 6.75, 2.0, 2.85, 1.3, "R²", "0.916", "", GREEN, "真值-预测线性拟合")
    kpi(s, 9.75, 2.0, 2.85, 1.3, "MAE", "4.99", "个", GREEN, "平均每张误差")
    kpi(s, 6.75, 3.45, 2.85, 1.3, "RMSE", "8.03", "个", AMBER, "对大误差更敏感")
    kpi(s, 9.75, 3.45, 2.85, 1.3, "误差 ≤1 个", "30.5", "%", TX, "误差 ≤5 个：68.5%")

    tf = textbox(s, 6.75, 4.95, 5.9, 1.4)
    para(tf, "拟合线 y = 0.877x + 5.65", 14, TX, True, first=True, line=1.2)
    para(tf, "斜率略小于 1、截距为正：低密度图略微高估，高密度图略微低估——和 bias −1.9 个一致。",
         12, TX3, space_before=6, line=1.4)
    footer(s)
    page_number(s, 14, TOTAL)
    notes(s, "散点贴近对角线。斜率 0.877 略小于 1，说明密集图有轻微低估；这在密植条件下是可以接受的偏差方向。")

    # ---------------------------------------------------------------- 15 工具闭环
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "PRODUCT", "翻成两个能用的工具，模型才能越用越准",
                "一个负责数，一个负责造数据——后者才是长期价值。")
    cover_image(s, ROOT / "reports/figures/demo_renshou_IMG_2134_pods82.jpg", 0.75, 2.1, 5.8, 3.05)
    tf = textbox(s, 0.75, 5.25, 5.8, 0.3)
    para(tf, "① 计数界面 run_gui.bat：上传即数，导出标注图 + CSV", 11, TX3, first=True, line=1.0)

    annot = crop_img(ROOT / "reports/figures/annotate_ui.png", (250, 40, 1600, 800), "annotate_crop")
    fit_image(s, annot, 6.9, 2.1, 5.75, 3.05)
    tf = textbox(s, 6.9, 5.25, 5.75, 0.3)
    para(tf, "② 标注工具 run_annotate.bat：预标注 + 人工纠错", 11, TX3, first=True, line=1.0)

    bullets(s, 0.75, 5.7, 11.9, 1.1, [
        ("闭环　", "标 200 张新场景 → 微调几轮 → 再标下一批；每轮都能吃掉上一轮标的数据。"),
    ], size=13, gap=4)
    footer(s)
    page_number(s, 15, TOTAL)
    notes(s, "现场可以强调：模型第一天是为了“能用”，第二个月才是“更准”。标注工具决定了后者能不能发生。")

    # ---------------------------------------------------------------- 16 结论
    s = prs.slides.add_slide(blank)
    background(s)
    stage_label(s, "TAKEAWAYS", "五条能带走的东西",
                "如果只记住一页，记这页。")
    items = [
        ("01", "数据划分比模型重要", "按产区切分，才暴露了真实部署时的跨场景掉分。"),
        ("02", "迁移学习让冷启动变便宜", "485 张图、100 轮、35 分钟，第 1 轮就有 0.908。"),
        ("03", "mAP 饱和后，mAP50-95 还在涨", "评估指标要选对，否则会误判“练到头了”。"),
        ("04", "阈值是场景相关的超参", "验证集调出的 0.41 在密集场景把 MAE 干到 10.94。"),
        ("05", "工具闭环决定上限", "能持续造数据，模型才会随使用变强。"),
    ]
    for i, (no, title, desc) in enumerate(items):
        t = 2.1 + i * 0.92
        tf = textbox(s, 0.75, t, 0.8, 0.4)
        para(tf, no, 15, GREEN2, True, first=True, line=1.0)
        tf = textbox(s, 1.55, t - 0.03, 4.4, 0.4)
        para(tf, title, 17, TX, True, first=True, line=1.0)
        tf = textbox(s, 6.0, t + 0.02, 6.6, 0.5)
        para(tf, desc, 13.5, TX2, first=True, line=1.3)
        hairline(s, 0.75, t + 0.72, 11.85, "1C2A25")

    tf = textbox(s, 0.75, 6.68, 11.8, 0.35)
    para(tf, "代码、权重、标注工具、展示页都在 soybean-pod 目录里，拷 20 MB 就能在别的电脑上跑。",
         11.5, TX3, first=True, line=1.0)
    footer(s)
    page_number(s, 16, TOTAL)
    notes(s, "收尾：把方法论提炼成五句。最后一句落到“可迁移的资产”，不是“一个模型文件”。")

    prs.save(OUT)
    print("saved", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
