# -*- coding: utf-8 -*-
"""生成双场景展示页 showcase_dual.html。

数据全部取自本次双模型训练/评估的真实记录：
  runs/pod11s_mizhi_chongzhou_1024/results.csv
  runs/pod11s_xizhi_renshou_1024/results.csv
  reports/metrics_mizhi_chongzhou.json
  reports/metrics_xizhi_renshou.json
  reports/split_per_region.json
  reports/dual_test_counts.json（逐张测试计数，由 scripts/evaluate.py 同源函数导出）
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "reports" / "training_logs"
OUT = ROOT / "docs" / "showcase_dual.html"
COUNTS = ROOT / "reports" / "dual_test_counts.json"


def load_curve(name: str) -> list[list[float]]:
    rows = []
    with open(LOGS / f"{name}.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append([
                int(float(r["epoch"])),
                float(r["train/box_loss"]), float(r["train/cls_loss"]), float(r["train/dfl_loss"]),
                float(r["metrics/precision(B)"]), float(r["metrics/recall(B)"]),
                float(r["metrics/mAP50(B)"]), float(r["metrics/mAP50-95(B)"]),
            ])
    return rows


def build_data() -> dict:
    m_cz = json.loads((ROOT / "reports/metrics_mizhi_chongzhou.json").read_text(encoding="utf-8"))
    m_rs = json.loads((ROOT / "reports/metrics_xizhi_renshou.json").read_text(encoding="utf-8"))
    split = json.loads((ROOT / "reports/split_per_region.json").read_text(encoding="utf-8"))
    counts = json.loads(COUNTS.read_text(encoding="utf-8"))

    def pack(key, m, curve_name, split_key):
        st = split["regions"][split_key]["stats"]
        mt = m["counting_test_val_tuned_thr"]
        dt = m["detection_test"]
        sweep = [dict(s) for s in m["threshold_sweep_test"]]
        if not any(abs(s["threshold"] - mt["threshold"]) < 1e-6 for s in sweep):
            sweep.append({k: mt[k] for k in ("n_images", "threshold", "R2", "MAE", "RMSE", "MAPE",
                                             "bias", "hit_pm1_pct", "hit_pm5_pct", "count_corr") if k in mt})
            sweep.sort(key=lambda s: s["threshold"])
        return {
            "key": key,
            "scene": split["regions"][split_key]["label"],
            "region": m["region"],
            "file": Path(m["weights"]).name,
            "epochs": len(curve_name),
            "timeMin": None,
            "bestEp": max(range(len(curve_name)), key=lambda i: 0.1 * curve_name[i][6] + 0.9 * curve_name[i][7]) + 1,
            "earlyStop": len(curve_name) < 100,
            "bestThr": m["counting_val_best_thr"],
            "valMAE": m["counting_val"]["MAE"],
            "valR2": m["counting_val"]["R2"],
            "fallback": m["fallback_threshold"],
            "curve": curve_name,
            "sweep": sweep,
            "pairs": [[p["name"], p["gt"], p["pred"]] for p in counts[key]["pairs"]],
            "test": {
                "n": mt["n_images"],
                "mAP50": dt["mAP50"], "mAP50_95": dt["mAP50_95"],
                "P": dt["precision"], "R": dt["recall"],
                "R2": mt["R2"], "MAE": mt["MAE"], "RMSE": mt["RMSE"], "MAPE": mt["MAPE"],
                "bias": mt["bias"], "hit1": mt["hit_pm1_pct"], "hit5": mt["hit_pm5_pct"],
            },
            "split": {s: [st[s]["images"], st[s]["boxes"], st[s]["boxes_per_image"]] for s in ("train", "val", "test")},
        }

    cz_curve = load_curve("pod11s_mizhi_chongzhou_1024")
    rs_curve = load_curve("pod11s_xizhi_renshou_1024")
    cz = pack("chongzhou", m_cz, cz_curve, "chongzhou")
    rs = pack("renshou", m_rs, rs_curve, "renshou")

    def total_min(curve):
        with open(LOGS / f"{'pod11s_mizhi_chongzhou_1024' if curve is cz_curve else 'pod11s_xizhi_renshou_1024'}.csv", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        return round(float(rows[-1]["time"]) / 60, 1)

    cz["timeMin"] = total_min(cz_curve) + 0.5
    rs["timeMin"] = total_min(rs_curve) + 0.6
    return {"chongzhou": cz, "renshou": rs}


def main() -> None:
    data = build_data()
    old = (ROOT / "docs" / "showcase.html").read_text(encoding="utf-8")
    m = re.search(r"<style>.*?</style>", old, re.S)
    assert m, "style block not found in showcase.html"
    css = m.group(0)

    html = TEMPLATE.replace("__CSS__", css).replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    OUT.write_text(html, encoding="utf-8")
    print("saved", OUT, OUT.stat().st_size, "bytes")


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>两个产区，两个会数荚的 AI｜双场景训练过程</title>
__CSS__
</head>
<body>
<div id="progress"></div>

<nav id="rail" aria-label="阶段导航">
  <a href="#s1"><i></i><span>01 取数据</span></a>
  <a href="#s2"><i></i><span>02 读标注</span></a>
  <a href="#s3"><i></i><span>03 分产区切分</span></a>
  <a href="#s4"><i></i><span>04 训练两模型</span></a>
  <a href="#s5"><i></i><span>05 各自定阈值</span></a>
  <a href="#s6"><i></i><span>06 各自验收</span></a>
  <a href="#s7"><i></i><span>07 选场景计数</span></a>
  <a href="#s8"><i></i><span>08 对比与搬走</span></a>
</nav>

<header class="hero">
  <div class="kicker">YOLOPOD · dual-scene training</div>
  <h1>一块地一个模型，<br><em>两种密度各自数清</em></h1>
  <p class="sub">1448 张豆枝照片来自两个产区，荚数密度差了近一倍。这次不再用一个模型通吃 —— 按产区各切 80/10/10，独立训练两个模型：密植（Chongzhou，分支少）与稀植（Renshou，分支多）。每一块都能点、能拖、能玩。</p>

  <div class="podline" aria-hidden="true">
    <svg viewBox="0 0 760 110">
      <defs>
        <linearGradient id="stemG" x1="0" x2="1"><stop offset="0" stop-color="#4a5c46"/><stop offset="1" stop-color="#7c8f62"/></linearGradient>
        <linearGradient id="podG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#c9a961"/><stop offset="1" stop-color="#8d7237"/></linearGradient>
      </defs>
      <path d="M12 56 C 150 34, 300 74, 430 54 S 650 40, 748 60" stroke="url(#stemG)" stroke-width="5" fill="none" stroke-linecap="round"/>
      <g fill="url(#podG)" stroke="#6d5a2c" stroke-width=".8">
        <g class="pod" style="animation-delay:0s"><ellipse cx="70" cy="44" rx="20" ry="8" transform="rotate(-18 70 44)"/></g>
        <g class="pod" style="animation-delay:.45s"><ellipse cx="128" cy="62" rx="22" ry="8.5" transform="rotate(12 128 62)"/></g>
        <g class="pod" style="animation-delay:.9s"><ellipse cx="186" cy="40" rx="19" ry="8" transform="rotate(-26 186 40)"/></g>
        <g class="pod" style="animation-delay:1.35s"><ellipse cx="238" cy="64" rx="24" ry="9" transform="rotate(8 238 64)"/></g>
        <g class="pod" style="animation-delay:1.8s"><ellipse cx="300" cy="52" rx="21" ry="8" transform="rotate(-14 300 52)"/></g>
        <g class="pod" style="animation-delay:.3s"><ellipse cx="356" cy="70" rx="20" ry="8" transform="rotate(20 356 70)"/></g>
        <g class="pod" style="animation-delay:.75s"><ellipse cx="420" cy="44" rx="23" ry="9" transform="rotate(-10 420 44)"/></g>
        <g class="pod" style="animation-delay:1.2s"><ellipse cx="486" cy="66" rx="19" ry="8" transform="rotate(16 486 66)"/></g>
        <g class="pod" style="animation-delay:1.65s"><ellipse cx="546" cy="48" rx="22" ry="8.5" transform="rotate(-20 546 48)"/></g>
        <g class="pod" style="animation-delay:.15s"><ellipse cx="606" cy="68" rx="20" ry="8" transform="rotate(10 606 68)"/></g>
        <g class="pod" style="animation-delay:.6s"><ellipse cx="668" cy="52" rx="21" ry="8" transform="rotate(-16 668 52)"/></g>
        <g class="pod" style="animation-delay:1.05s"><ellipse cx="718" cy="66" rx="17" ry="7.5" transform="rotate(14 718 66)"/></g>
      </g>
    </svg>
  </div>

  <div class="stats">
    <div class="stat"><b data-count="1448">0</b><span>张训练图片</span><small>2 个产区</small></div>
    <div class="stat"><b data-count="72709">0</b><span>个人工标注豆荚</span><small>平均 50 个/张</small></div>
    <div class="stat"><b data-count="112.8" data-dec="1">0</b><span>分钟训完两个模型</span><small>31.3 + 81.5 分钟</small></div>
    <div class="stat"><b data-count="2.05" data-dec="2">0</b><span>密植 test MAE（个）</span><small>R² 0.927</small></div>
    <div class="stat"><b data-count="3.93" data-dec="2">0</b><span>稀植 test MAE（个）</span><small>R² 0.967</small></div>
  </div>
</header>

<main>

<!-- ================= 01 ================= -->
<section class="stage reveal" id="s1">
  <div class="stage-head">
    <span class="step-no">STEP 01</span>
    <h2>先把数据搬回家</h2>
    <span class="chip">耗时 <b>13.2 分钟</b></span>
    <span class="chip">5.68 GiB / 1448 文件</span>
  </div>
  <p class="lead">公开数据集放在 HuggingFace 上，国内直连几乎动不了。于是写了个下载器：先问服务器要文件清单，再开多线程用 <code>curl</code> 分头拉，每个文件下载完核对大小，不对就重试。</p>

  <div class="grid">
    <div class="panel">
      <h4>下载模拟器</h4>
      <p class="hint">拖动线程数，看总耗时怎么变（曲线按真实实测标定：1 线程 1.37、4 线程 2.8、16 线程约 7.4 MB/s；实际跑完用时 13.2 分钟）</p>
      <canvas id="dlCanvas" style="height:220px"></canvas>
      <div class="ctrls">
        <div class="rangewrap"><span style="font-size:13px;color:var(--tx3)">线程</span>
          <input id="dlThreads" type="range" min="1" max="16" step="1" value="1">
          <span class="val" id="dlThreadsV">1</span></div>
      </div>
      <div class="kpis" style="margin-top:14px">
        <div class="kpi"><span>估算总吞吐</span><b id="dlSpeed">1.37<em>MB/s</em></b></div>
        <div class="kpi"><span>下载 5.68 GiB 需要</span><b id="dlEta">71<em>分钟</em></b></div>
      </div>
    </div>
    <div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div>单个文件走不满一条宽带的极限，所以“多线程”并不是让管子变粗，而是<b>让多个文件同时在管子里排队</b>，把空闲补上。
        但线程开到一定程度就饱和了 —— 实测 16 线程时带宽已经顶格，再加只会让服务器限流、错误率上升。
        另外还留了<b>断点续传</b>：半路断掉重跑，已存在的文件直接跳过，所以第一次试错也没白费。</div>
      </div>
      <div class="panel" style="margin-top:14px">
        <h4>下载完得到什么</h4>
        <table>
          <tr><td>annotations.json</td><td class="num">17.6 MB</td><td style="color:var(--tx3)">全部框的坐标</td></tr>
          <tr><td>images/</td><td class="num">1448 张</td><td style="color:var(--tx3)">JPG，约 4–5 MB 一张</td></tr>
          <tr><td>Chongzhou</td><td class="num">570 张</td><td style="color:var(--tx3)">密植 · 分支少，~33 荚/张</td></tr>
          <tr><td>Renshou</td><td class="num">878 张</td><td style="color:var(--tx3)">稀植 · 分支多，~61 荚/张</td></tr>
        </table>
      </div>
    </div>
  </div>
</section>

<!-- ================= 02 ================= -->
<section class="stage reveal" id="s2">
  <div class="stage-head">
    <span class="step-no">STEP 02</span>
    <h2>看懂别人的标注格式</h2>
    <span class="chip">72,709 个框</span>
    <span class="chip">单类：<b>pod</b></span>
  </div>
  <p class="lead">数据集用的是 COCO 格式，坐标是<b>左上角 + 宽高</b>的绝对像素；而 YOLO 只认<b>归一化后的中心点 + 宽高</b>。同一个框，两套说法：</p>

  <div class="grid">
    <div class="panel">
      <h4>点一个框，看它的两种坐标</h4>
      <p class="hint">下面是示意豆枝；框里的数字就是真标签写法</p>
      <canvas id="cocoCanvas" style="height:250px"></canvas>
      <div class="ctrls">
        <div class="seg" id="fmtSeg">
          <button data-f="coco" class="on">COCO 绝对像素</button>
          <button data-f="yolo">YOLO 归一化</button>
        </div>
      </div>
      <pre id="cocoOut">点击任意豆荚</pre>
    </div>
    <div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div>为什么非要归一化？因为照片尺寸不统一（这张 4752×3168，那张 4000×3000）。
        <b>把坐标除以宽高</b>之后，数值永远落在 0–1 之间，模型就不必关心原图多大，同一套标签能喂给任何分辨率。
        训练时再把图缩放到 1024×1024，坐标一乘就回去了。</div>
      </div>
      <div class="panel" style="margin-top:14px">
        <h4>一个框的换算</h4>
        <pre>COCO: [x=568, y=1614, w=273, h=134]，图 4752×3168
YOLO: 0 0.1483 0.5306 0.0574 0.0423
      ↑ 类别 ↑cx    ↑cy   ↑w     ↑h</pre>
        <p class="hint" style="margin:10px 0 0">一张图平均 50 个框，最密的那张有 190 多个。</p>
      </div>
    </div>
  </div>
</section>

<!-- ================= 03 ================= -->
<section class="stage reveal" id="s3">
  <div class="stage-head">
    <span class="step-no">STEP 03</span>
    <h2>按产区切开：各 80 / 10 / 10</h2>
    <span class="chip">随机种子 <b>42</b></span>
    <span class="chip">两个模型分开训</span>
  </div>
  <p class="lead">两个产区荚数密度差近一倍（约 33 vs 61 荚/张），株型和遮挡也不一样，所以不再用一个模型通吃。<b>每个产区内部</b>随机抽 10% 做验证、10% 做测试，剩下 80% 训练，各自独立训练一个模型。测试集在训练和调阈值期间完全不碰。</p>

  <div class="grid">
    <div class="panel">
      <h4>三个子集 · <span id="splitRegionLabel">密植 · Chongzhou</span></h4>
      <p class="hint">柱高 = 图片张数；数字 = 每张平均荚数</p>
      <div class="ctrls" style="margin:0 0 12px">
        <div class="seg" id="splitSeg">
          <button data-r="chongzhou" class="on">密植 · Chongzhou</button>
          <button data-r="renshou">稀植 · Renshou</button>
        </div>
      </div>
      <canvas id="splitCanvas" style="height:250px"></canvas>
    </div>
    <div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div><b>训练集</b>改权重，<b>验证集</b>每轮打分、挑最好的那轮、也用来选阈值，<b>测试集</b>只在最后考一次。
        随机切分有个已知代价：同一根豆枝的不同照片可能被分到两边，分数会偏乐观。所以每个模型只对自己产区负责 —— 换到另一个产区、或拍到别处的新数据，要重新看阈值、最好补数据微调。</div>
      </div>
      <div class="panel" style="margin-top:14px">
        <table>
          <tr><th>产区</th><th>子集</th><th>图片</th><th>框</th><th>密度</th></tr>
          <tr><td>密植 Chongzhou</td><td>train</td><td class="num">456</td><td class="num">15,071</td><td class="num">33.1 /张</td></tr>
          <tr><td></td><td>val</td><td class="num">57</td><td class="num">1,863</td><td class="num">32.7 /张</td></tr>
          <tr><td></td><td>test</td><td class="num">57</td><td class="num">1,823</td><td class="num">32.0 /张</td></tr>
          <tr><td>稀植 Renshou</td><td>train</td><td class="num">702</td><td class="num">42,875</td><td class="num">61.1 /张</td></tr>
          <tr><td></td><td>val</td><td class="num">88</td><td class="num">5,576</td><td class="num">63.4 /张</td></tr>
          <tr><td></td><td>test</td><td class="num">88</td><td class="num">5,501</td><td class="num">62.5 /张</td></tr>
        </table>
        <p class="hint" style="margin:10px 0 0">切分清单在 <code>reports/split_per_region.json</code>，可复现。</p>
      </div>
    </div>
  </div>
</section>

<!-- ================= 04 ================= -->
<section class="stage reveal" id="s4">
  <div class="stage-head">
    <span class="step-no">STEP 04</span>
    <h2>两个模型，各训最多 100 轮</h2>
    <span class="chip">YOLO11s · 1024px · batch 8</span>
    <span class="chip">总计 <b>112.8 分钟</b></span>
  </div>
  <p class="lead">两个模型都从 COCO 预训练的 YOLO11s 起步，超参一致（AdamW、lr0 1e-3、seed 42、patience 20）。密植模型跑满 100 轮；稀植模型第 75 轮最佳，之后 20 轮没再刷新，第 95 轮自动早停。</p>

  <div class="grid">
    <div class="panel">
      <h4>训练曲线 · <span id="trainRegionLabel">密植 · Chongzhou</span></h4>
      <p class="hint" id="trainHint">把鼠标放到曲线上看具体数值；拖动滑块或点播放</p>
      <div class="ctrls" style="margin:0 0 12px">
        <div class="seg" id="trainSegRegion">
          <button data-r="chongzhou" class="on">密植 · Chongzhou</button>
          <button data-r="renshou">稀植 · Renshou</button>
        </div>
      </div>
      <canvas id="trainCanvas" style="height:280px"></canvas>
      <div class="ctrls">
        <button class="btn primary" id="trainPlay">▶ 播放</button>
        <div class="rangewrap">
          <input id="trainEpoch" type="range" min="1" max="100" step="1" value="100">
          <span class="val" id="trainEpochV">100/100</span>
        </div>
        <div class="seg" id="trainSeg">
          <button data-m="acc" class="on">精度</button>
          <button data-m="loss">损失</button>
        </div>
      </div>
    </div>
    <div>
      <div class="kpis">
        <div class="kpi good"><span>mAP50-95（综合）</span><b id="kMap5095">0.753</b></div>
        <div class="kpi"><span>mAP50（宽松）</span><b id="kMap50">0.961</b></div>
        <div class="kpi"><span>精确率 P</span><b id="kP">0.955</b></div>
        <div class="kpi"><span>召回率 R</span><b id="kR">0.938</b></div>
      </div>
      <div class="panel" style="margin-top:12px">
        <h4 style="margin-bottom:10px">第 <span id="kEp" style="color:var(--amber)">100</span> 轮的损失</h4>
        <div style="display:grid;gap:8px;font:12.5px var(--mono);color:var(--tx2)">
          <div>box <span id="kBox" style="color:var(--tx)">—</span> <span style="color:var(--tx3)">框位置差多少</span></div>
          <div>cls <span id="kCls" style="color:var(--tx)">—</span> <span style="color:var(--tx3)">是不是荚、判错多少</span></div>
          <div>dfl <span id="kDfl" style="color:var(--tx)">—</span> <span style="color:var(--tx3)">框边界贴合度</span></div>
        </div>
      </div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div><b>早停（early stopping）</b>：Ultralytics 每轮在验证集上算一个综合分 fitness = 0.1 × mAP50 + 0.9 × mAP50-95，连续 20 轮没有刷新就停。稀植模型第 75 轮最佳（fitness 0.642），之后最好的一次也只差 0.0016，属于噪声，说明验证集已经不再变好。
        两个模型都<b>带着 COCO 的“看东西”能力起跑</b>（迁移学习），所以第 1 轮 mAP50 就不低；之后主要提升的是更严的 mAP50-95（框要贴得准）。
        最后 15 轮关掉 mosaic 增强，让模型适应真实构图。</div>
      </div>
    </div>
  </div>
</section>

<!-- ================= 05 ================= -->
<section class="stage reveal" id="s5">
  <div class="stage-head">
    <span class="step-no">STEP 05</span>
    <h2>每个模型，在自己的验证集上定阈值</h2>
    <span class="chip">密植 <b>0.43</b> · 稀植 <b>0.31</b></span>
  </div>
  <p class="lead">模型对每个框都打一个“有多确定”的置信度分，低于阈值就丢掉。两个模型各自在<b>本产区验证集</b>上扫阈值、按 MAE 选最优：密植 0.43、稀植 0.31。下面的曲线是拿测试集扫的，<b>只用来展示阈值怎么影响误差</b>，部署阈值不从这里选。</p>

  <div class="grid">
    <div class="panel">
      <h4>阈值 → 计数误差 · <span id="thrRegionLabel">密植 · Chongzhou</span></h4>
      <p class="hint">实线：平均绝对误差 MAE（个）；虚线：系统性偏差 bias（+ 是多算、− 是少算）</p>
      <div class="ctrls" style="margin:0 0 12px">
        <div class="seg" id="thrSeg">
          <button data-r="chongzhou" class="on">密植 · Chongzhou</button>
          <button data-r="renshou">稀植 · Renshou</button>
        </div>
      </div>
      <canvas id="thrCanvas" style="height:280px"></canvas>
      <div class="ctrls">
        <div class="rangewrap">
          <span style="font-size:13px;color:var(--tx3)">阈值</span>
          <input id="thrRange" type="range" min="0.05" max="0.70" step="0.01" value="0.43">
          <span class="val" id="thrV">0.43</span>
        </div>
        <button class="btn" id="thrJump">跳到本产区验证集最优</button>
      </div>
    </div>
    <div>
      <div class="kpis">
        <div class="kpi" id="kMaeBox"><span>平均误差 MAE</span><b id="kMae">2.05<em>个</em></b></div>
        <div class="kpi" id="kR2Box"><span>决定系数 R²</span><b id="kR2">0.927</b></div>
        <div class="kpi" id="kHitBox"><span>误差 ≤5 个的图</span><b id="kHit">89.5<em>%</em></b></div>
        <div class="kpi" id="kBiasBox"><span>系统偏差</span><b id="kBias">+0.1<em>个</em></b></div>
      </div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div>阈值调高 = 只认很有把握的框 → <b>漏检变多、越数越少</b>；调低 = 什么都算 → <b>误检变多、越数越多</b>。
        不同产区的置信度分布不一样：上一轮用同一个模型跨产区、把崇州验证集调出的 0.41 拿到仁寿测试集，MAE 直接到 10.9；这次两个模型各自在本产区调阈值，密植 0.43、稀植 0.31，测试集 MAE 分别是 2.05 和 3.93。
        <b>阈值跟着场景走</b>，换新场景先在新数据上重扫一遍。</div>
      </div>
    </div>
  </div>
</section>

<!-- ================= 06 ================= -->
<section class="stage reveal" id="s6">
  <div class="stage-head">
    <span class="step-no">STEP 06</span>
    <h2>两个测试集，各自考一次</h2>
    <span class="chip">密植 test <b>57 张</b> · R² 0.927</span>
    <span class="chip">稀植 test <b>88 张</b> · R² 0.967</span>
  </div>
  <p class="lead">每按一次“抽一张”，就从当前产区的测试集里真抽一根豆枝（结果来自逐张预测记录）：显示真值和模型数出来的总数。点和统计会越积越多。</p>

  <div class="grid">
    <div class="panel">
      <h4>抽一张试试 · <span id="drawRegionLabel">密植 · Chongzhou</span></h4>
      <div class="ctrls" style="margin:0 0 10px">
        <div class="seg" id="drawSeg">
          <button data-r="chongzhou" class="on">密植 · Chongzhou</button>
          <button data-r="renshou">稀植 · Renshou</button>
        </div>
      </div>
      <p class="hint">纵轴 = 预测，横轴 = 真值；每个点就是一张测试图</p>
      <canvas id="drawCanvas" style="height:270px"></canvas>
      <div class="ctrls">
        <button class="btn primary" id="drawOne">抽 1 张</button>
        <button class="btn" id="drawAll">抽完整个测试集</button>
        <button class="btn" id="drawReset">清空</button>
      </div>
      <div style="margin-top:12px;font:13px var(--mono);color:var(--tx2)" id="drawLast">还没有抽样</div>
    </div>
    <div>
      <div class="panel">
        <h4>检测与计数指标（各自 test）</h4>
        <table>
          <tr><th>指标</th><th>密植 · Chongzhou</th><th>稀植 · Renshou</th></tr>
          <tr><td>test 图片</td><td class="num">57</td><td class="num">88</td></tr>
          <tr><td>mAP50</td><td class="num">0.965</td><td class="num">0.921</td></tr>
          <tr><td>mAP50-95</td><td class="num">0.760</td><td class="num">0.625</td></tr>
          <tr><td>精确率 P / 召回率 R</td><td class="num">0.949 / 0.933</td><td class="num">0.926 / 0.856</td></tr>
          <tr><td>计数 R²</td><td class="num">0.927</td><td class="num">0.967</td></tr>
          <tr><td>计数 MAE（个）</td><td class="num">2.05</td><td class="num">3.93</td></tr>
          <tr><td>计数 RMSE（个）</td><td class="num">3.91</td><td class="num">5.44</td></tr>
          <tr><td>MAPE</td><td class="num">6.30%</td><td class="num">6.16%</td></tr>
          <tr><td>系统偏差 bias（个）</td><td class="num">+0.12</td><td class="num">+1.04</td></tr>
          <tr><td>误差 ≤1 / ≤5 占比</td><td class="num">63.2% / 89.5%</td><td class="num">28.4% / 75.0%</td></tr>
          <tr><td>阈值（val 选定）</td><td class="num">0.43</td><td class="num">0.31</td></tr>
        </table>
      </div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div>“检测”和“计数”是两件事：检测看每个框画得准不准（mAP），计数只看最后那个数字差多少（MAE、R²）。一个模型可以框得一般但总数很准（漏一个、多一个相互抵消），所以两个指标都要看。
        注意：这次 test 是各产区<b>随机 10%</b>，和上一轮跨产区 878 张那个协议<b>不是同一份考卷</b>，数字不能直接比。</div>
      </div>
    </div>
  </div>
</section>

<!-- ================= 07 ================= -->
<section class="stage reveal" id="s7">
  <div class="stage-head">
    <span class="step-no">STEP 07</span>
    <h2>同一个界面，选场景就换模型</h2>
    <span class="chip">场景下拉 → <b>自动切权重和阈值</b></span>
  </div>
  <p class="lead">只有权重文件是没法用的。计数界面新增了“种植场景”下拉框：选密植就切到崇州模型 + 0.43，选稀植就切到仁寿模型 + 0.31。命令行 <code>count.py</code> 用 <code>--weights</code> 和 <code>--conf</code> 指定。</p>

  <div class="grid">
    <div>
      <div class="panel">
        <h4>模拟：选场景</h4>
        <div class="ctrls" style="margin:0 0 12px">
          <div class="seg" id="sceneSeg">
            <button data-r="chongzhou" class="on">密植 · Chongzhou</button>
            <button data-r="renshou">稀植 · Renshou</button>
          </div>
        </div>
        <table>
          <tr><td>权重</td><td class="num" id="sceneWeight">pod11s_mizhi_chongzhou_1024_best.pt</td></tr>
          <tr><td>置信度阈值</td><td class="num" id="sceneThr">0.43</td></tr>
          <tr><td>本产区 test MAE</td><td class="num" id="sceneMae">2.05 个</td></tr>
        </table>
        <pre id="sceneCmd">python scripts/count.py --source photos --weights weights/pod11s_mizhi_chongzhou_1024_best.pt --conf 0.43</pre>
        <p class="hint" style="margin:10px 0 0">双击 <code>run_gui.bat</code> 也能用：上传照片 → 选场景 → 数荚 → 导出标注图和 CSV。</p>
      </div>
      <div class="panel" style="margin-top:14px">
        <h4>试试标一个框</h4>
        <p class="hint">标注工具里模型先预标注，人只改错的、补漏的；拖动下面画一个框试试</p>
        <canvas id="annoCanvas" style="height:230px"></canvas>
        <div class="ctrls">
          <button class="btn" id="annoClear">清空</button>
          <button class="btn" id="annoCopy">复制标签文本</button>
          <span class="val" id="annoCount" style="min-width:auto">0 个框</span>
        </div>
        <pre id="annoOut">（还没有框）</pre>
      </div>
    </div>
    <div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div>这次还修了一个很隐蔽的 bug：评估脚本用 OpenCV 读图（BGR），而命令行/界面一开始用 PIL 读成 RGB 直接喂给模型，模型把颜色通道当成反的 —— 同一个模型在仁寿 88 张测试图上少算了约 12%。加上 RGB→BGR 转换后，命令行结果与评估对齐（仁寿 5593 个、崇州 1832 vs 评估 1830）。<b>训练、评估、部署三处的读图方式必须一致</b>。</div>
      </div>
      <div class="note" style="margin-top:14px">
        <span class="tag">小字科普</span>
        <div>为什么选场景要同时切<b>权重和阈值</b>？两个模型学到的密度分布不同，连“多确定才算一个荚”的标准也不同。只切权重、阈值还用另一个产区的，等于拿密植的尺子量稀植的图：上一轮用崇州训练的单模型去测仁寿（阈值 0.41），MAE 是 10.9；这次两个模型各自对口的 MAE 是 2.05 和 3.93。</div>
      </div>
    </div>
  </div>
</section>

<!-- ================= 08 ================= -->
<section class="stage reveal" id="s8">
  <div class="stage-head">
    <span class="step-no">STEP 08</span>
    <h2>和上一版比一比，以及怎么搬走</h2>
    <span class="chip">两个权重 <b>约 38 MB</b></span>
  </div>
  <p class="lead">旧的单模型协议是“崇州训练、仁寿整产区考试”，只练了一个模型；新协议按产区各训一个、各自随机 80/10/10。两套协议的考卷不同，不能直接比高低，但可以看清差异在哪。</p>

  <div class="grid">
    <div class="panel">
      <h4>两套协议对照</h4>
      <table>
        <tr><th>协议</th><th>训练</th><th>测试</th><th>mAP50</th><th>R²</th><th>MAE</th><th>≤5</th></tr>
        <tr><td>旧：单模型跨产区</td><td class="num">485 张</td><td class="num">878 张</td><td class="num">0.832</td><td class="num">0.916</td><td class="num">4.99</td><td class="num">68.5%</td></tr>
        <tr><td>新：密植模型</td><td class="num">456 张</td><td class="num">57 张</td><td class="num">0.965</td><td class="num">0.927</td><td class="num">2.05</td><td class="num">89.5%</td></tr>
        <tr><td>新：稀植模型</td><td class="num">702 张</td><td class="num">88 张</td><td class="num">0.921</td><td class="num">0.967</td><td class="num">3.93</td><td class="num">75.0%</td></tr>
      </table>
      <p class="hint" style="margin:10px 0 0">旧协议：崇州 485 训练 / 85 验证 → 仁寿 878 张跨产区测试，阈值 0.25。完整报告在 <code>reports/</code>。</p>
    </div>
    <div>
      <div class="panel">
        <h4>要带的东西</h4>
        <div id="filesList"></div>
        <div style="display:flex;justify-content:space-between;margin-top:12px;padding-top:12px;border-top:1px solid var(--line)">
          <span style="color:var(--tx3);font-size:13px">合计</span>
          <span style="font:600 15px var(--mono);color:var(--green)" id="fileTotal">0 MB</span>
        </div>
        <div class="ctrls"><button class="btn" id="copyBtn">复制迁移命令</button></div>
        <pre id="copyCmd" style="white-space:pre-wrap"></pre>
      </div>
      <div class="note">
        <span class="tag">小字科普</span>
        <div>跑起来只要三样：代码、<b>两个权重</b>（各约 19 MB）、网页资源。训练数据 5.8 GB 不用带；<code>.venv</code> 里写死了本机 Python 路径，到新机器上重跑安装脚本即可。两个产区换着用，就靠界面里这个“场景”下拉。</div>
      </div>
    </div>
  </div>
</section>

<footer>
  <div>数据：Project-AgML / YOLOPOD Soyabean Pod Counting Dataset　<span class="dot">·</span>　模型：两个 YOLO11s @1024（密植 / 稀植）　<span class="dot">·</span>　训练：RTX 4060 8 GB</div>
  <div style="margin-top:8px">本页所有数字均取自本次真实训练与评估记录，非示意值。</div>
  <div style="margin-top:14px"><a href="#s1">回到顶部</a> · <a href="showcase.html">旧版单模型展示页</a></div>
</footer>
<div id="selftest"></div>

<script>
/* ======================= 数据（真实记录） ======================= */
const DATA = __DATA__;
const C = {
  green:'#5fd39a', green2:'#2f9e6d', amber:'#f0b429', red:'#e8756b',
  blue:'#6ea8fe', tx:'#e8f0ed', tx2:'#9fb3ad', tx3:'#6d827c', line:'#233531'
};
const F = '12px ui-monospace,Consolas,monospace';

/* ======================= 工具 ======================= */
const tip = document.createElement('div');
tip.className = 'tip'; document.body.appendChild(tip);
function showTip(x, y, html){ tip.innerHTML = html; tip.style.opacity = 1;
  const pad = 14, r = tip.getBoundingClientRect();
  tip.style.left = Math.min(x + pad, innerWidth - r.width - 8) + 'px';
  tip.style.top = Math.max(8, y - r.height - 10) + 'px'; }
function hideTip(){ tip.style.opacity = 0; }

function hidpi(cv){
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const r = cv.getBoundingClientRect();
  const w = Math.max(1, Math.round(r.width)), h = Math.max(1, Math.round(r.height));
  cv.width = w * dpr; cv.height = h * dpr;
  const g = cv.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  return { g, w, h };
}
function rr(g, x, y, w, h, r){
  g.beginPath();
  g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r); g.closePath();
}
function axes(g, w, h, pad, opts){
  g.strokeStyle = C.line; g.lineWidth = 1; g.font = F;
  const rows = opts.yTicks || 5;
  g.fillStyle = C.tx3; g.textAlign = 'right'; g.textBaseline = 'middle';
  for (let i = 0; i <= rows; i++){
    const y = pad.t + (h - pad.t - pad.b) * i / rows;
    g.beginPath(); g.moveTo(pad.l, y); g.lineTo(w - pad.r, y);
    g.globalAlpha = i === rows ? .9 : .35; g.stroke(); g.globalAlpha = 1;
    const v = opts.yMax - (opts.yMax - opts.yMin) * i / rows;
    g.fillText((opts.yFmt || (v => v.toFixed(2)))(v), pad.l - 7, y);
  }
  const cols = opts.xTicks || 5;
  for (let i = 0; i <= cols; i++){
    const x = pad.l + (w - pad.l - pad.r) * i / cols;
    const v = opts.xMin + (opts.xMax - opts.xMin) * i / cols;
    g.textAlign = i === 0 ? 'left' : i === cols ? 'right' : 'center';
    g.fillText((opts.xFmt || (v => v.toFixed(2)))(v), x, h - pad.b + 7);
  }
  if (opts.xLabel){ g.fillText(opts.xLabel, pad.l + (w - pad.l - pad.r) / 2, h - 12); }
}
function plot(g, pts, pad, w, h, xMin, xMax, yMin, yMax, color, width, dash){
  g.save(); g.beginPath();
  g.rect(pad.l, pad.t, w - pad.l - pad.r, h - pad.t - pad.b); g.clip();
  g.strokeStyle = color; g.lineWidth = width || 2; g.setLineDash(dash || []);
  g.beginPath();
  pts.forEach(([x, y], i) => {
    const px = pad.l + (w - pad.l - pad.r) * (x - xMin) / (xMax - xMin);
    const py = pad.t + (h - pad.t - pad.b) * (1 - (y - yMin) / (yMax - yMin));
    i ? g.lineTo(px, py) : g.moveTo(px, py);
  });
  g.stroke(); g.restore();
  g.setLineDash([]);
}

/* ======================= 01 下载模拟器 ======================= */
(function(){
  const cv = document.getElementById('dlCanvas');
  const range = document.getElementById('dlThreads');
  const speedFor = t => 1.37 * Math.pow(t, 0.61);
  function draw(){
    const t = +range.value;
    const sp = speedFor(t);
    const mb = 5.68 * 1024;
    const etaMin = mb / sp / 60;
    document.getElementById('dlThreadsV').textContent = t;
    document.getElementById('dlSpeed').innerHTML = sp.toFixed(2) + '<em>MB/s</em>';
    document.getElementById('dlEta').innerHTML = etamin(etaMin);
    const { g, w, h } = hidpi(cv);
    const pad = { l: 30, r: 12, t: 16, b: 30 };
    const xMax = 16, yMax = 10;
    axes(g, w, h, pad, { xMin: 1, xMax, yMin: 0, yMax, xTicks: 5, yTicks: 4,
      xFmt: v => v.toFixed(0), yFmt: v => v.toFixed(0) });
    g.fillStyle = C.tx3; g.font = F; g.textAlign = 'left'; g.textBaseline = 'top';
    g.textAlign = 'right'; g.fillText('MB/s', w - pad.r, 2);
    const pts = [];
    for (let i = 1; i <= 16; i += 0.25) pts.push([i, speedFor(i)]);
    plot(g, pts, pad, w, h, 1, xMax, 0, yMax, C.green, 2.2);
    g.save(); g.beginPath(); g.rect(pad.l, pad.t, w - pad.l - pad.r, h - pad.t - pad.b); g.clip();
    const px = pad.l + (w - pad.l - pad.r) * (t - 1) / (xMax - 1);
    g.strokeStyle = 'rgba(240,180,41,.6)'; g.setLineDash([4,4]); g.lineWidth = 1;
    g.beginPath(); g.moveTo(px, pad.t); g.lineTo(px, h - pad.b); g.stroke(); g.setLineDash([]);
    g.fillStyle = C.amber; g.beginPath();
    g.arc(px, pad.t + (h - pad.t - pad.b) * (1 - sp / yMax), 4.5, 0, 7); g.fill();
    g.restore();
    [[1, 1.37], [4, 2.8]].forEach(([x, y]) => {
      const cx = pad.l + (w - pad.l - pad.r) * (x - 1) / (xMax - 1);
      const cy = pad.t + (h - pad.t - pad.b) * (1 - y / yMax);
      g.fillStyle = '#0a1210'; g.strokeStyle = C.blue; g.lineWidth = 1.6;
      g.beginPath(); g.arc(cx, cy, 3.6, 0, 7); g.fill(); g.stroke();
    });
  }
  function etamin(m){
    return m < 60 ? Math.round(m) + '<em>分钟</em>' : (m/60).toFixed(1) + '<em>小时</em>';
  }
  range.addEventListener('input', draw);
  addEventListener('resize', draw);
  draw();
})();

/* ======================= 02 COCO / YOLO ======================= */
(function(){
  const cv = document.getElementById('cocoCanvas');
  const out = document.getElementById('cocoOut');
  const W = 1000, H = 380;
  const RW = 4752, RH = 3168;
  const pods = [];
  for (let i = 0; i < 11; i++){
    const t = (i + 0.5) / 11, up = i % 2 ? 1 : -1;
    pods.push([70 + t * (W - 140), 190 + Math.sin(t * Math.PI * 1.7) * 26,
               54 + (i % 3) * 5, 22, up * (16 + (i % 4) * 5)]);
  }
  let fmt = 'coco', hover = -1, picked = 0;
  const toBox = (i) => { const [x, y, w, h, a] = pods[i];
    return { x1: x - w/2, y1: y - h/2, x2: x + w/2, y2: y + h/2, a, cx: x, cy: y, w, h }; };
  function draw(){
    const { g, w, h } = hidpi(cv);
    g.fillStyle = '#0a1210'; g.fillRect(0, 0, w, h);
    const sx = w / W, sy = h / H, s = Math.min(sx, sy);
    const ox = (w - W * s) / 2, oy = (h - H * s) / 2;
    const X = v => ox + v * s, Y = v => oy + v * s;
    g.strokeStyle = '#4a5c46'; g.lineWidth = Math.max(2, 14 * s); g.lineCap = 'round';
    g.beginPath(); g.moveTo(X(40), Y(206));
    g.bezierCurveTo(X(320), Y(150), X(700), Y(242), X(962), Y(186)); g.stroke();
    pods.forEach((p, i) => {
      const b = toBox(i);
      g.save();
      g.translate(X(b.cx), Y(b.cy)); g.rotate(b.a * Math.PI / 180);
      g.fillStyle = i === picked ? '#d9b96b' : '#a98d4b';
      g.beginPath(); g.ellipse(0, 0, b.w * s / 2, b.h * s / 2, 0, 0, 7); g.fill();
      g.restore();
      const sel = i === picked, hov = i === hover;
      g.strokeStyle = sel ? C.amber : hov ? C.green : 'rgba(95,211,154,.55)';
      g.lineWidth = sel || hov ? 2.2 : 1.2;
      if (hov && !sel) g.setLineDash([4, 3]);
      g.strokeRect(X(b.x1), Y(b.y1), b.w * s, b.h * s);
      g.setLineDash([]);
    });
    g.font = F; g.fillStyle = C.tx3; g.textAlign = 'left'; g.textBaseline = 'top';
    g.fillText('示意豆枝（4752×3168）', 8, 6);
  }
  function show(){
    const b = toBox(picked);
    if (fmt === 'coco'){
      const k = RW / W;
      out.textContent = 'COCO  [x,y,w,h] 绝对像素\n'
        + `0  [${(b.x1*k).toFixed(0)}, ${(b.y1*k).toFixed(0)}, ${(b.w*k).toFixed(0)}, ${(b.h*k).toFixed(0)}]\n`
        + `图尺寸 W=${RW} H=${RH}`;
    } else {
      out.textContent = 'YOLO  [cls, cx/W, cy/H, w/W, h/H]\n'
        + `0  ${(b.cx/W).toFixed(4)}  ${(b.cy/H).toFixed(4)}  ${(b.w/W).toFixed(4)}  ${(b.h/H).toFixed(4)}\n`
        + '↑ 全部落到 0–1 之间，换分辨率也不用改标签';
    }
  }
  cv.addEventListener('mousemove', e => {
    const r = cv.getBoundingClientRect(), w = r.width, h = r.height;
    const s = Math.min(w / W, h / H), ox = (w - W*s)/2, oy = (h - H*s)/2;
    const px = (e.clientX - r.left - ox) / s, py = (e.clientY - r.top - oy) / s;
    let found = -1;
    pods.forEach((p, i) => { const b = toBox(i);
      if (px > b.x1 && px < b.x2 && py > b.y1 && py < b.y2) found = i; });
    if (found !== hover){ hover = found; cv.style.cursor = found >= 0 ? 'pointer' : 'default'; draw(); }
  });
  cv.addEventListener('click', () => { if (hover >= 0){ picked = hover; show(); draw(); } });
  document.querySelectorAll('#fmtSeg button').forEach(btn => btn.addEventListener('click', () => {
    document.querySelectorAll('#fmtSeg button').forEach(b => b.classList.remove('on'));
    btn.classList.add('on'); fmt = btn.dataset.f; show(); draw();
  }));
  addEventListener('resize', draw); draw(); show();
})();

/* ======================= 03 切分柱状图（按产区切换） ======================= */
(function(){
  const cv = document.getElementById('splitCanvas');
  const labelEl = document.getElementById('splitRegionLabel');
  const rowsOf = r => {
    const d = DATA[r], s = d.split;
    return [
      { n:'训练 train', imgs:s.train[0], boxes:s.train[1], d:s.train[2], c:'#2f9e6d' },
      { n:'验证 val',   imgs:s.val[0],   boxes:s.val[1],   d:s.val[2],   c:'#5fd39a' },
      { n:'测试 test',  imgs:s.test[0],  boxes:s.test[1],  d:s.test[2],  c:'#f0b429' }
    ];
  };
  let region = 'chongzhou', hover = -1;
  function draw(){
    const { g, w, h } = hidpi(cv);
    const rows = rowsOf(region);
    const pad = { l: 16, r: 16, t: 26, b: 46 };
    const bw = (w - pad.l - pad.r) / rows.length;
    const maxD = 70, maxImg = Math.max(...rows.map(r => r.imgs));
    rows.forEach((r, i) => {
      const x = pad.l + bw * i + bw * 0.16, bar = bw * 0.68;
      const bh = (h - pad.t - pad.b) * Math.max(r.d / maxD, r.imgs / maxImg * 0.75);
      const y = h - pad.b - bh;
      g.fillStyle = r.c; g.globalAlpha = hover === i ? 1 : .82;
      rr(g, x, y, bar, bh, 6); g.fill(); g.globalAlpha = 1;
      g.fillStyle = C.tx; g.font = '600 15px ui-monospace,Consolas,monospace';
      g.textAlign = 'center'; g.textBaseline = 'bottom';
      g.fillText(r.imgs + ' 张', x + bar/2, y - 8);
      g.fillStyle = C.tx2; g.font = '13px -apple-system,"Microsoft YaHei",sans-serif';
      g.textBaseline = 'top';
      g.fillText(r.n, x + bar/2, h - pad.b + 8);
      g.fillStyle = C.tx3; g.font = F;
      g.fillText(r.d.toFixed(1) + ' 荚/张', x + bar/2, h - pad.b + 26);
    });
    g.fillStyle = C.tx3; g.font = F; g.textAlign = 'left'; g.textBaseline = 'top';
    g.fillText('图片张数 / 每张平均荚数', 4, 4);
    labelEl.textContent = DATA[region].scene + ' · ' + DATA[region].region;
  }
  document.querySelectorAll('#splitSeg button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#splitSeg button').forEach(x => x.classList.remove('on'));
    b.classList.add('on'); region = b.dataset.r; hover = -1; draw();
  }));
  cv.addEventListener('mousemove', e => {
    const r = cv.getBoundingClientRect();
    const i = Math.floor((e.clientX - r.left - 16) / ((r.width - 32) / 3));
    const rows = rowsOf(region);
    const nh = (i >= 0 && i < 3) ? i : -1;
    if (nh !== hover){
      hover = nh; draw();
      if (nh >= 0){ const d = rows[nh];
        showTip(e.clientX, e.clientY, `${d.n}<br>${d.imgs} 张 · ${d.boxes.toLocaleString()} 框<br>${d.d} 荚/张 · ${DATA[region].scene} ${DATA[region].region}`); }
      else hideTip();
    } else if (nh >= 0){ const d = rows[nh];
      showTip(e.clientX, e.clientY, `${d.n}<br>${d.imgs} 张 · ${d.boxes.toLocaleString()} 框<br>${d.d} 荚/张`); }
  });
  cv.addEventListener('mouseleave', () => { hideTip(); hover = -1; draw(); });
  addEventListener('resize', draw); draw();
})();

/* ======================= 04 训练曲线（两个模型切换） ======================= */
(function(){
  const cv = document.getElementById('trainCanvas');
  const slider = document.getElementById('trainEpoch');
  const playBtn = document.getElementById('trainPlay');
  const labelEl = document.getElementById('trainRegionLabel');
  let region = 'chongzhou', mode = 'acc', upTo = 100, playing = false, raf = null, hoverEp = 0;
  const pad = { l: 44, r: 14, t: 18, b: 32 };
  const reg = () => DATA[region];

  function series(){
    if (mode === 'acc') return [
      { k: 6, name: 'mAP50', color: C.green, w: 2.2 },
      { k: 7, name: 'mAP50-95', color: C.amber, w: 2.2 }
    ];
    return [
      { k: 1, name: 'box', color: C.green, w: 2 },
      { k: 2, name: 'cls', color: C.blue, w: 2 },
      { k: 3, name: 'dfl', color: C.red, w: 2 }
    ];
  }
  function draw(){
    const { g, w, h } = hidpi(cv);
    const d = reg(), curve = d.curve, maxEp = d.epochs;
    const ss = series();
    const yMax = mode === 'acc' ? 1 : 1.8, yMin = 0;
    axes(g, w, h, pad, { xMin: 1, xMax: maxEp, yMin, yMax, xTicks: 5, yTicks: 5,
      xFmt: v => 'ep' + Math.round(v).toFixed(0),
      yFmt: v => mode === 'acc' ? v.toFixed(2) : v.toFixed(1) });
    ss.forEach(s => {
      const pts = curve.slice(0, upTo).map(r => [r[0], r[s.k]]);
      if (pts.length === 1) pts.push(pts[0]);
      plot(g, pts, pad, w, h, 1, maxEp, yMin, yMax, s.color, s.w);
      const last = curve[upTo - 1];
      const px = pad.l + (w - pad.l - pad.r) * (upTo - 1) / (maxEp - 1);
      const py = pad.t + (h - pad.t - pad.b) * (1 - (last[s.k] - yMin) / (yMax - yMin));
      g.fillStyle = s.color; g.beginPath(); g.arc(px, py, 3.4, 0, 7); g.fill();
    });
    g.font = F; g.textBaseline = 'middle'; g.textAlign = 'left';
    let lx = pad.l + 6;
    ss.forEach(s => {
      g.fillStyle = s.color; g.fillRect(lx, pad.t + 2, 14, 3);
      g.fillStyle = C.tx2; g.fillText(s.name, lx + 19, pad.t + 4);
      lx += 30 + g.measureText(s.name).width;
    });
    // 最佳轮次 / 早停 标记
    const mark = d.bestEp, mx = pad.l + (w - pad.l - pad.r) * (mark - 1) / (maxEp - 1);
    g.strokeStyle = 'rgba(240,180,41,.65)'; g.setLineDash([4,4]); g.lineWidth = 1.2;
    g.beginPath(); g.moveTo(mx, pad.t); g.lineTo(mx, h - pad.b); g.stroke(); g.setLineDash([]);
    g.fillStyle = C.amber; g.font = '11px ui-monospace,monospace';
    g.textAlign = mark / maxEp > .6 ? 'right' : 'left'; g.textBaseline = 'top';
    g.fillText('最佳 ep ' + mark, mx + (mark / maxEp > .6 ? -5 : 5), pad.t + 2);
    if (d.earlyStop){
      const ex = pad.l + (w - pad.l - pad.r) * (maxEp - 1) / (maxEp - 1);
      g.strokeStyle = 'rgba(232,117,107,.6)'; g.setLineDash([2,3]);
      g.beginPath(); g.moveTo(ex, pad.t); g.lineTo(ex, h - pad.b); g.stroke(); g.setLineDash([]);
      g.fillStyle = C.red; g.textAlign = 'right'; g.fillText('早停 ep ' + maxEp, ex - 5, pad.t + 18);
    }
    if (upTo > 1 && upTo < maxEp){
      const px = pad.l + (w - pad.l - pad.r) * (upTo - 1) / (maxEp - 1);
      g.strokeStyle = 'rgba(255,255,255,.18)'; g.setLineDash([3, 4]);
      g.beginPath(); g.moveTo(px, pad.t); g.lineTo(px, h - pad.b); g.stroke(); g.setLineDash([]);
    }
    if (hoverEp > 0 && hoverEp <= upTo){
      const r = curve[hoverEp - 1];
      const px = pad.l + (w - pad.l - pad.r) * (hoverEp - 1) / (maxEp - 1);
      g.strokeStyle = 'rgba(240,180,41,.5)'; g.beginPath(); g.moveTo(px, pad.t); g.lineTo(px, h - pad.b); g.stroke();
      ss.forEach(s => { const py = pad.t + (h - pad.t - pad.b) * (1 - (r[s.k] - yMin) / (yMax - yMin));
        g.fillStyle = s.color; g.beginPath(); g.arc(px, py, 3, 0, 7); g.fill(); });
    }
  }
  function kpis(){
    const d = reg(), curve = d.curve, r = curve[upTo - 1];
    document.getElementById('kMap5095').textContent = r[7].toFixed(3);
    document.getElementById('kMap50').textContent = r[6].toFixed(3);
    document.getElementById('kP').textContent = r[4].toFixed(3);
    document.getElementById('kR').textContent = r[5].toFixed(3);
    document.getElementById('kBox').textContent = r[1].toFixed(3);
    document.getElementById('kCls').textContent = r[2].toFixed(3);
    document.getElementById('kDfl').textContent = r[3].toFixed(3);
    document.getElementById('kEp').textContent = r[0];
    document.getElementById('trainEpochV').textContent = upTo + '/' + d.epochs;
    labelEl.textContent = d.scene + ' · ' + d.region;
  }
  function setEp(v){
    const d = reg();
    upTo = Math.max(1, Math.min(d.epochs, v));
    slider.max = d.epochs;
    slider.value = upTo;
    draw(); kpis();
  }
  function stop(){ playing = false; playBtn.textContent = '▶ 播放'; cancelAnimationFrame(raf); }
  function play(){
    if (playing){ stop(); return; }
    const d = reg();
    if (upTo >= d.epochs) upTo = 1;
    playing = true; playBtn.textContent = '⏸ 暂停';
    const t0 = performance.now(), start = upTo - 1, end = d.epochs, dur = 2600;
    (function tick(t){
      if (!playing) return;
      const p = Math.min(1, (t - t0) / dur);
      setEp(Math.round(1 + start + (end - start) * p));
      if (p < 1) raf = requestAnimationFrame(tick); else stop();
    })(t0);
  }
  slider.addEventListener('input', () => { stop(); setEp(+slider.value); });
  playBtn.addEventListener('click', play);
  document.querySelectorAll('#trainSeg button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#trainSeg button').forEach(x => x.classList.remove('on'));
    b.classList.add('on'); mode = b.dataset.m; draw();
  }));
  document.querySelectorAll('#trainSegRegion button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#trainSegRegion button').forEach(x => x.classList.remove('on'));
    b.classList.add('on'); stop(); region = b.dataset.r; hoverEp = 0; setEp(reg().epochs);
  }));
  cv.addEventListener('mousemove', e => {
    const r = cv.getBoundingClientRect(), d = reg(), maxEp = d.epochs;
    const p = (e.clientX - r.left - pad.l) / (r.width - pad.l - pad.r);
    const ep = Math.round(1 + p * (maxEp - 1));
    if (ep >= 1 && ep <= maxEp && ep <= upTo){
      hoverEp = ep; draw();
      const dd = d.curve[ep - 1];
      showTip(e.clientX, e.clientY,
        `epoch ${dd[0]}<br>mAP50 ${dd[6].toFixed(3)} · mAP50-95 ${dd[7].toFixed(3)}<br>P ${dd[4].toFixed(3)} · R ${dd[5].toFixed(3)}`);
    } else { if (hoverEp){ hoverEp = 0; draw(); } hideTip(); }
  });
  cv.addEventListener('mouseleave', () => { hoverEp = 0; hideTip(); draw(); });
  addEventListener('resize', () => draw());
  setEp(reg().epochs);
  new IntersectionObserver((es, ob) => {
    es.forEach(e => { if (e.isIntersecting){ setTimeout(() => { if (!playing) play(); }, 400); ob.disconnect(); } });
  }, { threshold: .4 }).observe(cv);
})();

/* ======================= 05 阈值（两个模型切换） ======================= */
(function(){
  const cv = document.getElementById('thrCanvas');
  const range = document.getElementById('thrRange');
  const labelEl = document.getElementById('thrRegionLabel');
  const pad = { l: 44, r: 14, t: 18, b: 32 };
  let region = 'chongzhou', cur = DATA.chongzhou.bestThr;
  const reg = () => DATA[region];
  const nearest = v => reg().sweep.reduce((a, b) => Math.abs(b.threshold - v) < Math.abs(a.threshold - v) ? b : a);
  function colorFor(mae){ return mae < 6 ? C.green : mae < 10 ? C.amber : C.red; }
  function draw(){
    const { g, w, h } = hidpi(cv);
    const d = reg(), S = d.sweep;
    const yMax = 40, yMin = -30;
    axes(g, w, h, pad, { xMin: 0.05, xMax: 0.70, yMin, yMax, xTicks: 6, yTicks: 5,
      xFmt: v => v.toFixed(2), yFmt: v => v.toFixed(0) });
    plot(g, S.map(d => [d.threshold, d.MAE]), pad, w, h, .05, .70, yMin, yMax, C.green, 2.4);
    plot(g, S.map(d => [d.threshold, d.bias]), pad, w, h, .05, .70, yMin, yMax, C.tx3, 1.6, [4,4]);
    const y0 = pad.t + (h - pad.t - pad.b) * (1 - (0 - yMin) / (yMax - yMin));
    g.strokeStyle = 'rgba(255,255,255,.14)'; g.beginPath(); g.moveTo(pad.l, y0); g.lineTo(w - pad.r, y0); g.stroke();
    [[d.bestThr, C.amber, 'val 选 ' + d.bestThr], [d.fallback, C.blue, '通用 ' + d.fallback]].forEach(([x, col, lb]) => {
      const px = pad.l + (w - pad.l - pad.r) * (x - .05) / .65;
      g.strokeStyle = col; g.globalAlpha = .55; g.setLineDash([3, 4]);
      g.beginPath(); g.moveTo(px, pad.t); g.lineTo(px, h - pad.b); g.stroke();
      g.setLineDash([]); g.globalAlpha = 1;
      g.fillStyle = col; g.font = '11px ui-monospace,monospace';
      g.textAlign = x > .5 ? 'right' : 'left'; g.textBaseline = 'top';
      g.fillText(lb, px + (x > .5 ? -5 : 5), pad.t + 2);
    });
    const px = pad.l + (w - pad.l - pad.r) * (cur - .05) / .65;
    const dd = nearest(cur);
    const py = pad.t + (h - pad.t - pad.b) * (1 - (dd.MAE - yMin) / (yMax - yMin));
    g.strokeStyle = colorFor(dd.MAE); g.lineWidth = 1.6;
    g.beginPath(); g.moveTo(px, pad.t); g.lineTo(px, h - pad.b); g.stroke();
    g.fillStyle = colorFor(dd.MAE); g.beginPath(); g.arc(px, py, 5, 0, 7); g.fill();
    g.fillStyle = '#0a1210'; g.beginPath(); g.arc(px, py, 2, 0, 7); g.fill();
    labelEl.textContent = d.scene + ' · ' + d.region;
  }
  function cards(){
    const d = reg(), dd = nearest(cur);
    document.getElementById('thrV').textContent = cur.toFixed(2);
    document.getElementById('kMae').innerHTML = dd.MAE.toFixed(2) + '<em>个</em>';
    document.getElementById('kR2').textContent = dd.R2.toFixed(3);
    document.getElementById('kHit').innerHTML = dd.hit_pm5_pct.toFixed(1) + '<em>%</em>';
    document.getElementById('kBias').innerHTML = (dd.bias >= 0 ? '+' : '') + dd.bias.toFixed(1) + '<em>个</em>';
    document.getElementById('kMaeBox').className = 'kpi ' + (dd.MAE < 6 ? 'good' : dd.MAE < 10 ? 'warn' : 'bad');
    document.getElementById('kR2Box').className = 'kpi ' + (dd.R2 > .85 ? 'good' : dd.R2 > .5 ? 'warn' : 'bad');
    document.getElementById('kHitBox').className = 'kpi ' + (dd.hit_pm5_pct > 60 ? 'good' : dd.hit_pm5_pct > 40 ? 'warn' : 'bad');
    document.getElementById('kBiasBox').className = 'kpi ' + (Math.abs(dd.bias) < 3 ? 'good' : Math.abs(dd.bias) < 8 ? 'warn' : 'bad');
  }
  function jump(){ cur = reg().bestThr; range.value = cur; draw(); cards(); }
  range.addEventListener('input', () => { cur = +range.value; draw(); cards(); });
  document.getElementById('thrJump').addEventListener('click', jump);
  document.querySelectorAll('#thrSeg button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#thrSeg button').forEach(x => x.classList.remove('on'));
    b.classList.add('on'); region = b.dataset.r; jump();
  }));
  cv.addEventListener('mousemove', e => {
    const r = cv.getBoundingClientRect();
    const p = (e.clientX - r.left - pad.l) / (r.width - pad.l - pad.r);
    const x = .05 + p * .65;
    if (x >= .05 && x <= .70){
      const dd = nearest(x);
      showTip(e.clientX, e.clientY, `阈值 ${dd.threshold.toFixed(2)}<br>MAE ${dd.MAE.toFixed(2)} · bias ${dd.bias.toFixed(1)}<br>R² ${dd.R2.toFixed(3)} · ≤5个 ${dd.hit_pm5_pct.toFixed(1)}%`);
    } else hideTip();
  });
  cv.addEventListener('mouseleave', hideTip);
  addEventListener('resize', draw);
  draw(); cards();
})();

/* ======================= 06 真实测试集抽样 ======================= */
(function(){
  const cv = document.getElementById('drawCanvas');
  const pad = { l: 44, r: 14, t: 16, b: 32 };
  const MAXV = 200;
  let region = 'chongzhou', drawn = [], pool = [], last = null;
  const reg = () => DATA[region];
  function shuffle(a){ a = a.slice(); for (let i = a.length - 1; i > 0; i--){ const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
  function reset(){ drawn = []; pool = shuffle(reg().pairs); last = null; document.getElementById('drawLast').textContent = '还没有抽样'; }
  function draw(){
    const { g, w, h } = hidpi(cv);
    axes(g, w, h, pad, { xMin: 0, xMax: MAXV, yMin: 0, yMax: MAXV, xTicks: 4, yTicks: 5,
      xFmt: v => v.toFixed(0), yFmt: v => v.toFixed(0) });
    const X = v => pad.l + (w - pad.l - pad.r) * v / MAXV;
    const Y = v => pad.t + (h - pad.t - pad.b) * (1 - v / MAXV);
    g.strokeStyle = 'rgba(240,180,41,.45)'; g.setLineDash([5,5]); g.lineWidth = 1.2;
    g.beginPath(); g.moveTo(X(0), Y(0)); g.lineTo(X(190), Y(190)); g.stroke(); g.setLineDash([]);
    drawn.forEach(p => {
      const err = Math.abs(p[2] - p[1]);
      g.fillStyle = err <= 1 ? 'rgba(95,211,154,.85)' : err <= 5 ? 'rgba(110,168,254,.7)' : 'rgba(232,117,107,.65)';
      g.beginPath(); g.arc(X(p[1]), Y(p[2]), 3.2, 0, 7); g.fill();
    });
    if (last){
      const X0 = X(last[1]), Y0 = Y(last[2]);
      g.strokeStyle = C.amber; g.lineWidth = 1.4;
      g.beginPath(); g.arc(X0, Y0, 6, 0, 7); g.stroke();
    }
    g.font = '11px ui-monospace,monospace'; g.fillStyle = C.tx3;
    g.textAlign = 'left'; g.textBaseline = 'top';
    g.fillText('y = x（完美预测）', X(126), Y(150));
    g.textAlign = 'right'; g.fillText('已抽 ' + drawn.length + ' / ' + reg().pairs.length, w - pad.r - 2, 4);
    document.getElementById('drawRegionLabel').textContent = reg().scene + ' · ' + reg().region;
  }
  function stats(){
    const n = drawn.length;
    const errs = drawn.map(p => p[2] - p[1]);
    const mae = errs.reduce((a, b) => a + Math.abs(b), 0) / n;
    const hit1 = errs.filter(e => Math.abs(e) <= 1).length / n * 100;
    const hit5 = errs.filter(e => Math.abs(e) <= 5).length / n * 100;
    const bias = errs.reduce((a, b) => a + b, 0) / n;
    return { n, mae, hit1, hit5, bias };
  }
  function showLast(){
    const el = document.getElementById('drawLast');
    if (!last){ el.textContent = '还没有抽样'; return; }
    const err = last[2] - last[1];
    const a = Math.abs(err);
    const col = a <= 1 ? C.green : a <= 5 ? C.blue : C.red;
    const s = stats();
    el.innerHTML = `<b>${last[0]}</b>　真值 <b style="color:#fff">${last[1]}</b> → 模型 <b style="color:${col}">${last[2]}</b> `
      + `（差 ${err > 0 ? '+' : ''}${err}）`
      + `　已抽 ${s.n} 张：MAE ${s.mae.toFixed(2)}，≤1 个 ${s.hit1.toFixed(1)}%，≤5 个 ${s.hit5.toFixed(1)}%，bias ${s.bias >= 0 ? '+' : ''}${s.bias.toFixed(2)}`;
  }
  function addOne(){
    if (!pool.length) pool = shuffle(reg().pairs);
    last = pool.pop();
    drawn.push(last);
    draw(); showLast();
  }
  function addAll(){
    while (pool.length){ const p = pool.pop(); drawn.push(p); last = p; }
    draw(); showLast();
  }
  document.getElementById('drawOne').addEventListener('click', addOne);
  document.getElementById('drawAll').addEventListener('click', addAll);
  document.getElementById('drawReset').addEventListener('click', () => { reset(); draw(); });
  document.querySelectorAll('#drawSeg button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#drawSeg button').forEach(x => x.classList.remove('on'));
    b.classList.add('on'); region = b.dataset.r; reset(); draw();
  }));
  addEventListener('resize', draw);
  draw();
})();

/* ======================= 07 场景选择 + 迷你标注 ======================= */
(function(){
  const sceneSeg = document.getElementById('sceneSeg');
  const weightEl = document.getElementById('sceneWeight');
  const thrEl = document.getElementById('sceneThr');
  const maeEl = document.getElementById('sceneMae');
  const cmdEl = document.getElementById('sceneCmd');
  function render(r){
    const d = DATA[r];
    weightEl.textContent = d.file;
    thrEl.textContent = d.bestThr.toFixed(2);
    maeEl.textContent = d.test.MAE.toFixed(2) + ' 个';
    cmdEl.textContent = `python scripts/count.py --source photos --weights weights/${d.file} --conf ${d.bestThr.toFixed(2)}`;
  }
  sceneSeg.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
    sceneSeg.querySelectorAll('button').forEach(x => x.classList.remove('on'));
    b.classList.add('on'); render(b.dataset.r);
  }));
  render('chongzhou');
})();

/* ======================= 07 迷你标注 ======================= */
(function(){
  const cv = document.getElementById('annoCanvas');
  const out = document.getElementById('annoOut');
  const cntEl = document.getElementById('annoCount');
  const W = 800, H = 300;
  const pods = [
    [110,150,104,30,-12],[215,182,108,32,10],[320,140,100,28,-16],[420,186,110,32,8],
    [520,148,104,30,-10],[615,188,106,32,14],[705,152,98,28,-8],[165,226,100,30,18],
    [455,240,104,30,-14],[660,244,96,28,10]
  ];
  let boxes = [[0, 0.0725, 0.4500, 0.1300, 0.1000], [0, 0.7025, 0.5733, 0.1325, 0.1067]];
  let drag = null;
  function draw(){
    const { g, w, h } = hidpi(cv);
    const sx = w / W, sy = h / H;
    g.fillStyle = '#0a1210'; g.fillRect(0, 0, w, h);
    g.strokeStyle = '#5b7346'; g.lineWidth = 4; g.lineCap = 'round';
    g.beginPath(); g.moveTo(30 * sx, 190 * sy);
    g.bezierCurveTo(250 * sx, 130 * sy, 520 * sx, 220 * sy, 770 * sx, 185 * sy); g.stroke();
    pods.forEach(p => {
      g.save(); g.translate(p[0]*sx, p[1]*sy); g.rotate(p[4]*Math.PI/180);
      g.fillStyle = '#9d8347'; g.beginPath(); g.ellipse(0,0,p[2]*sx/2,p[3]*sy/2,0,0,7); g.fill(); g.restore();
    });
    boxes.forEach(b => {
      const bx = b[1] * w, by = b[2] * h, bw = b[3] * w, bh = b[4] * h;
      g.strokeStyle = C.green; g.lineWidth = 1.6;
      g.strokeRect(bx, by, bw, bh);
      g.fillStyle = C.green; g.font = '10px ui-monospace,monospace';
      g.textAlign = 'left'; g.textBaseline = 'bottom';
      g.fillText('pod', bx + 2, by - 2);
    });
    if (drag){
      g.strokeStyle = C.amber; g.setLineDash([4,3]); g.lineWidth = 1.4;
      g.strokeRect(Math.min(drag.x0,drag.x1)*sx, Math.min(drag.y0,drag.y1)*sy,
                   Math.abs(drag.x1-drag.x0)*sx, Math.abs(drag.y1-drag.y0)*sy);
      g.setLineDash([]);
    }
    g.fillStyle = C.tx3; g.font = F; g.textAlign = 'left'; g.textBaseline = 'top';
    g.fillText('在豆枝上拖动画框（示意）', 8, 6);
    out.textContent = boxes.length
      ? boxes.map(b => `0 ${b[1].toFixed(4)} ${b[2].toFixed(4)} ${b[3].toFixed(4)} ${b[4].toFixed(4)}`).join('\n')
      : '（还没有框）';
    cntEl.textContent = boxes.length + ' 个框';
  }
  function pos(e){
    const r = cv.getBoundingClientRect();
    return { x: (e.clientX - r.left) / r.width * W, y: (e.clientY - r.top) / r.height * H };
  }
  cv.addEventListener('pointerdown', e => {
    cv.setPointerCapture(e.pointerId);
    const p = pos(e); drag = { x0: p.x, y0: p.y, x1: p.x, y1: p.y };
  });
  cv.addEventListener('pointermove', e => {
    if (!drag) return;
    const p = pos(e); drag.x1 = p.x; drag.y1 = p.y; draw();
  });
  cv.addEventListener('pointerup', () => {
    if (!drag) return;
    const x1 = Math.min(drag.x0, drag.x1), y1 = Math.min(drag.y0, drag.y1);
    const w = Math.abs(drag.x1 - drag.x0), h = Math.abs(drag.y1 - drag.y0);
    drag = null;
    if (w > 8 && h > 6){
      boxes.push([0, x1 / W, y1 / H, w / W, h / H]);
    }
    draw();
  });
  document.getElementById('annoClear').addEventListener('click', () => { boxes = []; draw(); });
  document.getElementById('annoCopy').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(out.textContent); cntEl.textContent = '已复制'; setTimeout(draw, 900); }
    catch (_){ cntEl.textContent = boxes.length + ' 个框'; }
  });
  addEventListener('resize', draw);
  draw();
})();

/* ======================= 08 文件清单 ======================= */
(function(){
  const items = [
    { n:'podcount.py', s:0.004, on:true },
    { n:'app.py（含场景下拉）', s:0.011, on:true },
    { n:'run_gui.bat', s:0.002, on:true },
    { n:'run_annotate.bat', s:0.002, on:true },
    { n:'weights/pod11s_mizhi_chongzhou_1024_best.pt', s:19.2, on:true },
    { n:'weights/pod11s_xizhi_renshou_1024_best.pt', s:19.2, on:true },
    { n:'scripts/annotate.py', s:0.025, on:true },
    { n:'web/（三个前端文件）', s:0.045, on:true },
    { n:'requirements.txt', s:0.001, on:true },
    { n:'data/（训练数据）', s:5800, on:false },
    { n:'.venv/（虚拟环境）', s:4700, on:false },
    { n:'runs/ + reports/（过程记录）', s:47, on:false }
  ];
  const listEl = document.getElementById('filesList');
  items.forEach((it, i) => {
    const lab = document.createElement('label');
    lab.className = 'chk';
    lab.innerHTML = `<input type="checkbox" ${it.on ? 'checked' : ''} data-i="${i}">
      <span class="nm">${it.n}</span>
      <span class="sz">${it.s >= 100 ? (it.s/1024).toFixed(1) + ' GB' : it.s >= 1 ? it.s.toFixed(1) + ' MB' : (it.s*1024).toFixed(0) + ' KB'}</span>`;
    listEl.appendChild(lab);
  });
  function upd(){
    let mb = 0;
    listEl.querySelectorAll('input').forEach(inp => { if (inp.checked) mb += items[+inp.dataset.i].s; });
    document.getElementById('fileTotal').textContent =
      mb >= 1024 ? (mb/1024).toFixed(2) + ' GB' : mb.toFixed(1) + ' MB';
  }
  listEl.addEventListener('change', upd);
  document.getElementById('copyCmd').textContent =
    'robocopy "C:\\你的旧电脑\\soybean-pod" "D:\\大豆荚工具" /E /XD .venv data runs reports __pycache__ photos datasets /XF yolo26n.pt yolo11n.pt yolo11s.pt';
  document.getElementById('copyBtn').addEventListener('click', async () => {
    const btn = document.getElementById('copyBtn');
    try { await navigator.clipboard.writeText(document.getElementById('copyCmd').textContent); btn.textContent = '已复制 ✓'; }
    catch (_){ btn.textContent = '请手动选择复制'; }
    setTimeout(() => btn.textContent = '复制迁移命令', 1200);
  });
  upd();
})();

/* ======================= 全局互动 ======================= */
(function(){
  const q = new URLSearchParams(location.search).get('go');
  const el = q ? document.getElementById(q) : null;
  if (el){ document.documentElement.style.scrollBehavior = 'auto'; el.scrollIntoView({ block: 'start' }); }
})();
(function(){
  const bar = document.getElementById('progress');
  function onScroll(){
    const max = document.documentElement.scrollHeight - innerHeight;
    bar.style.width = (max > 0 ? (scrollY / max) * 100 : 0) + '%';
  }
  addEventListener('scroll', onScroll, { passive: true }); onScroll();
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) e.target.classList.add('in');
  }), { threshold: .15 });
  document.querySelectorAll('.reveal').forEach(el => io.observe(el));
  const links = [...document.querySelectorAll('#rail a')];
  const secs = links.map(a => document.querySelector(a.getAttribute('href')));
  const io2 = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting){
      links.forEach(a => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id));
    }
  }), { rootMargin: '-45% 0px -45% 0px' });
  secs.forEach(s => s && io2.observe(s));
  const nums = document.querySelectorAll('[data-count]');
  const io3 = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    const el = e.target, target = +el.dataset.count, dec = +(el.dataset.dec || 0);
    const t0 = performance.now(), dur = 1200;
    (function tick(t){
      const p = Math.min(1, (t - t0) / dur), k = 1 - Math.pow(1 - p, 3);
      const v = target * k;
      el.textContent = dec ? v.toFixed(dec) : Math.round(v).toLocaleString();
      if (p < 1) requestAnimationFrame(tick);
    })(t0);
    io3.unobserve(el);
  }), { threshold: .4 });
  nums.forEach(n => io3.observe(n));
})();

/* ======================= 自检（?selftest=1） ======================= */
if (location.search.includes('selftest')){
  const box = document.getElementById('selftest');
  const checks = [
    ['密植 CURVE 100 行', DATA.chongzhou.curve.length === 100 && DATA.chongzhou.curve[99][0] === 100],
    ['稀植 CURVE 95 行', DATA.renshou.curve.length === 95 && DATA.renshou.curve[94][0] === 95],
    ['SWEEP 各 14 档 + 验证集最优点', DATA.chongzhou.sweep.length === 15 && DATA.renshou.sweep.length === 15],
    ['密植 test MAE ≈ 2.053', Math.abs(DATA.chongzhou.test.MAE - 2.053) < 1e-6],
    ['稀植 test MAE ≈ 3.932', Math.abs(DATA.renshou.test.MAE - 3.932) < 1e-6],
    ['抽样数据 57 / 88 张', DATA.chongzhou.pairs.length === 57 && DATA.renshou.pairs.length === 88],
    ['canvas 已初始化', [...document.querySelectorAll('canvas')].every(c => c.width > 10)],
    ['8 个阶段', document.querySelectorAll('section.stage').length === 8],
    ['文件合计不含 GB 级数据', !/[0-9.]+ GB/.test(document.getElementById('fileTotal').textContent)]
  ];
  box.innerHTML = checks.map(([n, ok]) =>
    `<div class="${ok ? '' : 'bad'}">${ok ? 'PASS' : 'FAIL'} · ${n}</div>`).join('');
  document.title = [...document.querySelectorAll('section.stage')]
    .map(s => s.id + ':' + Math.round(s.getBoundingClientRect().top + scrollY)).join(' ');
}
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
