<div align="center">

# 大豆荚计数 · YOLO11s

**从数据准备、双场景训练、阈值校准，到桌面工具与安卓 App 的一站式大豆荚计数项目。**

[![Dataset](https://img.shields.io/badge/Dataset-YOLOPOD-2F9E6D?style=flat-square)](https://huggingface.co/datasets/Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset)
[![Model](https://img.shields.io/badge/Model-YOLO11s-1E40AF?style=flat-square)](https://docs.ultralytics.com/models/yolo11/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-F0B429?style=flat-square)](requirements.txt)
[![Deploy](https://img.shields.io/badge/Deploy-ONNX%20%7C%20Android-E8756B?style=flat-square)](android/README.md)
[![License](https://img.shields.io/badge/License-MIT-6F857D?style=flat-square)](LICENSE)

</div>

> 数据集 **1448 张**豆枝照片、**72,709** 个荚框（CC BY 4.0，不随仓库分发）；模型为单类 `pod` 检测器。  
> 两个产区场景分别独立训练：**密植 · Chongzhou（分支少）** 与 **稀植 · Renshou（分支多）**，各自使用自己的权重与置信度阈值。

<p align="center">
  <img src="reports/figures/sample_mizhi_chongzhou_chongzhou__212.jpg" width="49%" alt="密植场景示例">
  <img src="reports/figures/sample_xizhi_renshou_renshou___MG_0343.jpg" width="49%" alt="稀植场景示例">
</p>

---

## 目录

- [亮点](#亮点)
- [结果](#结果)
- [项目结构](#项目结构)
- [快速开始](#快速开始)
- [训练与复现](#训练与复现)
- [使用](#使用)
- [交互式展示页与 PPT](#交互式展示页与-ppt)
- [安卓 App](#安卓-app)
- [数据与许可](#数据与许可)
- [引用](#引用)

---

## 亮点

- **双场景模型**：崇州 / 仁寿各按 80/10/10 独立切分、独立训练，避免跨产区密度差异带来的阈值漂移。
- **可复现训练**：YOLO11s + 固定 seed=42，训练日志、逐轮曲线、评估 JSON、图表与报告全部保留在 `reports/`。
- **桌面工具链**：`scripts/count.py` 批量计数并生成标注图；`app.py` 提供 Gradio 图形界面；`scripts/annotate.py` 是「模型预框 + 人工矫正 + 可训练数据导出」的本地 Web 标注工具。
- **安卓 App「菽图同归」**：Jetpack Compose + ONNX Runtime，支持相册多选批量计数、框选叠加、CSV 导出、**按场景切换权重与阈值**，以及用 3–10 张已知荚数的照片自动校准阈值。
- **可交互展示页**：`docs/showcase_dual.html` 以真实训练数据驱动 8 个可操作阶段；PPT 使用原生可编辑图表并附演讲备注。

### 为什么是两个模型？

两个产区的单图荚数密度相差近一倍（崇州平均 **33** 荚/张，仁寿平均 **61** 荚/张），同一个置信度阈值很难同时适配。  
新协议下两个模型各自训练、各自在验证集上选择阈值，测试集只用于报告；旧协议（Chongzhou 训练、Renshou 全量测试）的模型和报告也保留在仓库中，便于对照。

---

## 结果

### 双场景模型（推荐，新协议 80/10/10）

阈值在**各自验证集**上按 MAE 最小选出，再冻结用于各自测试集。

| 场景 | test 图 | 阈值 | mAP50 | mAP50-95 | Precision | Recall | R² | MAE | RMSE | MAPE | bias | ≤1 荚 | ≤5 荚 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 密植 · Chongzhou | 57 | 0.43 | **0.9649** | 0.7597 | 0.9489 | 0.9331 | 0.9272 | **2.053** | 3.914 | 6.30% | +0.123 | 63.2% | 89.5% |
| 稀植 · Renshou | 88 | 0.31 | **0.9215** | 0.6246 | 0.9265 | 0.8557 | **0.9673** | **3.932** | 5.438 | 6.16% | +1.045 | 28.4% | 75.0% |

<details>
<summary>阈值敏感性：为什么不能直接沿用 0.25</summary>

在各自测试集上扫描阈值（**仅用于分析，不用于选阈值**）：

| 场景 | 通用 0.25 的 MAE | 选定阈值的 MAE | 说明 |
| --- | ---: | ---: | --- |
| 密植 · Chongzhou | 2.684 | **2.053 @ 0.43** | 崇州验证集选 0.43；0.25 会多检 |
| 稀植 · Renshou | 5.330 | **3.932 @ 0.31** | 仁寿验证集选 0.31；0.25 会多检 |

安卓 App 里可以手动调整阈值，或用少量带真实荚数的照片在 0.05–0.90 间自动扫描（MAE 最小），并把结果按场景持久化保存。

</details>

### 历史协议：单场景模型

| 模型 | 训练 / 验证 / 测试 | 阈值 | mAP50 | mAP50-95 | R² | MAE | RMSE | MAPE | ≤5 荚 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `weights/best.pt` | Chongzhou 485/85；Renshou 878 全量测试 | 0.25 | 0.8319 | 0.5058 | 0.9163 | 4.995 | 8.030 | 7.71% | 68.5% |

> ⚠️ 两套协议的测试集不同，**不能直接比较绝对数字**。新项目请把双场景模型和对应阈值一起使用。旧模型在验证集上选出的阈值 0.41 迁移到 Renshou 时 MAE 达到 10.94，这也是后来改为分产区训练与校准的直接原因。

论文参考（Xiang et al., 2023）：AP50 0.839、R² 0.967、MAE 4.18、MAPE 10.0%、RMSE 6.48。

---

## 项目结构

```text
yolo11s-soybean-pod/
├─ app.py                     # Gradio 图形界面（单张 / 批量）
├─ podcount.py                # 桌面推理核心：路径、EXIF、letterbox、NMS、渲染
├─ run_gui.bat                # Windows 双击启动 GUI
├─ run_annotate.bat           # Windows 双击启动标注工具（默认 photos\）
├─ requirements.txt / LICENSE / CHANGELOG.md
├─ configs/                   # 数据集 YAML（相对路径，可移植）
│  ├─ data.yaml               #   旧协议
│  ├─ data_chongzhou.yaml     #   密植 · 崇州
│  └─ data_renshou.yaml       #   稀植 · 仁寿
├─ scripts/
│  ├─ download.py             # 从 hf-mirror 断点续传下载数据集（curl 并发）
│  ├─ prepare.py              # COCO → YOLO；支持 --per-region 双场景切分
│  ├─ train.py                # 训练封装（自动测 batch、复制 best.pt）
│  ├─ evaluate.py             # 检测 + 计数评估、阈值扫描、图表与报告
│  ├─ compare_regions.py      # 双场景结果对照表
│  ├─ count.py                # 命令行批量计数
│  ├─ annotate.py             # 本地 Web 标注工具
│  ├─ export_onnx.py          # 导出双场景 ONNX
│  ├─ verify_onnx.py          # 桌面 ORT 与 PyTorch 一致性校验
│  ├─ build_showcase_dual.py  # 生成交互式展示页
│  └─ build_deck*.py          # 生成汇报 PPT（需 python-pptx）
├─ web/                       # 标注工具前端（原生 Canvas，无外部依赖）
├─ weights/
│  ├─ pod11s_mizhi_chongzhou_1024_best.pt / .onnx
│  ├─ pod11s_xizhi_renshou_1024_best.pt / .onnx
│  ├─ best.pt                 # 旧协议单模型
│  ├─ pretrained/yolo11s.pt   # COCO 预训练起点
│  └─ README.md               # 权重说明与阈值
├─ reports/
│  ├─ results_*.md / metrics_*.json
│  ├─ compare_per_region.md / split_per_region.json
│  ├─ figures/                # PR、散点、误差直方图、样例、混淆矩阵
│  ├─ training_logs/          # 三个模型的 results.csv / 曲线图 / args
│  └─ dual_test_counts.json   # 双模型逐图真值与预测
├─ docs/
│  ├─ index.html              # 项目落地页（可作为 GitHub Pages 首页）
│  ├─ showcase_dual.html      # 双场景交互式展示页
│  ├─ showcase.html           # 旧版单场景展示页
│  ├─ *.pptx                  # 单场景 / 双场景汇报 PPT
│  ├─ samples/                # 缩略示例图
│  └─ ui_options/             # App UI 方案对比（A/B/C）
├─ android/
│  ├─ README.md               # App 使用、构建与签名说明
│  ├─ icon_preview.png
│  └─ PodCountApp/            # Kotlin + Jetpack Compose + ONNX Runtime 源码
├─ data/                      # 运行 scripts/download.py 后生成（未提交）
└─ runs/                      # 训练输出（未提交；摘要日志在 reports/training_logs）
```

---

## 快速开始

### 1. 环境

- Python 3.10+（本项目在 **Python 3.14 / Windows 11** 上开发验证）
- 推荐 NVIDIA GPU（CUDA 12.6）；CPU 也可推理
- 依赖安装：

```bash
git clone https://github.com/lcy-lcarus/yolo11s-soybean-pod.git
cd yolo11s-soybean-pod

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate

# 有 NVIDIA GPU（PyTorch 官方 CUDA 12.6 轮子）：
pip install torch==2.9.1 torchvision --index-url https://download.pytorch.org/whl/cu126
# 或仅 CPU：
# pip install torch==2.9.1 torchvision --index-url https://download.pytorch.org/whl/cpu

pip install -r requirements.txt
```

Windows 也可以直接运行 `scripts\setup_env.bat` 一键建环境（会自动升级 pip 并安装 CUDA 版 torch）。

### 2. 下载数据（约 5.68 GiB）

```bash
python scripts/download.py --workers 16
```

- 默认从 `hf-mirror.com` 下载（国内更稳定），用 `curl` 并发 + 断点续传 + 大小校验；若可直连 Hugging Face，可把 `scripts/download.py` 顶部的 `ENDPOINT` 换成 `https://huggingface.co`。
- 完成后结构为 `data/raw/{annotations.json, metadata.jsonl, images/{chongzhou,renshou}/*.jpg}`。  
  下载脚本是幂等的：中断后重新运行只会补缺失或大小不符的文件。

### 3. 快速试一下（使用随仓库提供的双场景权重）

```bash
# 命令行计数（密植）
python scripts/count.py --source photos \
  --weights weights/pod11s_mizhi_chongzhou_1024_best.pt --conf 0.43

# 或启动图形界面
python app.py
# Windows 也可双击 run_gui.bat，然后在「种植场景」里选择自动切换权重与阈值
```

> `scripts/count.py` 与 `podcount.py` 的默认权重是旧单模型 `weights/best.pt`（阈值 0.25）。  
> **新项目请显式指定双场景权重与对应阈值**，或通过 GUI / Android App 的场景下拉自动切换。

---

## 训练与复现

### 1. 生成双场景 YOLO 数据

```bash
python scripts/prepare.py --per-region --seed 42 --val-frac 0.10 --test-frac 0.10
```

生成 `data/regions/{chongzhou,renshou}/{images,labels}/{train,val,test}`，并更新 `reports/split_per_region.json` 与 `reports/dataset_stats_per_region.md`。

| 产区 | 训练 | 验证 | 测试 |
| --- | ---: | ---: | ---: |
| 崇州 · 密植 | 456 图 / 15,071 框 | 57 图 / 1,863 框 | 57 图 / 1,823 框 |
| 仁寿 · 稀植 | 702 图 / 42,875 框 | 88 图 / 5,576 框 | 88 图 / 5,501 框 |

### 2. 训练两个模型（RTX 4060 8GB 约 1.9 小时）

```bash
# 密植 · 崇州（100 轮，约 31 分钟）
python scripts/train.py --model weights/pretrained/yolo11s.pt \
  --data configs/data_chongzhou.yaml --imgsz 1024 --batch 8 --epochs 100 \
  --workers 8 --name pod11s_mizhi_chongzhou_1024

# 稀植 · 仁寿（最多 100 轮，patience=20 早停，实际 95 轮约 82 分钟）
python scripts/train.py --model weights/pretrained/yolo11s.pt \
  --data configs/data_renshou.yaml --imgsz 1024 --batch 8 --epochs 100 \
  --workers 8 --patience 20 --name pod11s_xizhi_renshou_1024
```

关键超参数：YOLO11s、`imgsz=1024`、`batch=8`、`AdamW`、`lr0=0.001`、`seed=42`、`mosaic=1.0`、`close_mosaic=15`、左右/上下翻转 0.5、`degrees=5`、`scale=0.5`。  
`train.py` 结束时会自动把 `runs/<name>/weights/best.pt` 复制为 `weights/<name>_best.pt`。  
若显存不足，可减小 `--batch`；`--probe` 会自动测当前显卡能跑的最大 batch。

### 3. 评估与对照

`evaluate.py` 会在验证集上按 MAE 选阈值、冻结后报告测试集，并输出散点图、误差直方图、PR 曲线与 Markdown/JSON 报告。

```bash
python scripts/evaluate.py --weights weights/pod11s_mizhi_chongzhou_1024_best.pt \
  --data configs/data_chongzhou.yaml --name mizhi_chongzhou

python scripts/evaluate.py --weights weights/pod11s_xizhi_renshou_1024_best.pt \
  --data configs/data_renshou.yaml --name xizhi_renshou

python scripts/compare_regions.py
```

产出位于 `reports/`：`metrics_*.json`、`results_*.md`、`figures/*`、`compare_per_region.md`。

### 旧协议（可选）

```bash
python scripts/prepare.py --seed 42 --val-frac 0.15
python scripts/train.py --model weights/pretrained/yolo11s.pt --data configs/data.yaml --name pod11s_1024
python scripts/evaluate.py --weights weights/pod11s_1024_best.pt --data configs/data.yaml --name pod11s_1024 --conf 0.25
```

---

## 使用

### 命令行批量计数

```bash
python scripts/count.py --source "D:\photos" \
  --weights weights/pod11s_xizhi_renshou_1024_best.pt --conf 0.31 \
  --out runs/count_renshou
```

输出 `results.csv`（文件名、荚数、平均置信度）与带框的可视化图片。`--device cpu` 可强制用 CPU，`--no-vis` 跳过可视化。

### Gradio 图形界面

```bash
python app.py            # 或 Windows 双击 run_gui.bat
```

- 单张识别：上传图片 → 得到荚数、平均置信度与标注图  
- 批量识别：一次上传多张 → CSV + 打包结果  
- 「种植场景」下拉自动切换密植 / 稀植权重与阈值；`--port`、`--host`、`--share` 可选

### 标注工具（自己造训练数据）

用于**标注新拍的照片**，不会改原始数据集：

```bash
run_annotate.bat                  # Windows：默认读取 photos\ 文件夹
run_annotate.bat "D:\my_photos"   # 或把文件夹拖到 .bat 上
# 或手动：
python scripts/annotate.py --source photos
```

- 启动后模型先预框，再用鼠标人工增、删、拖动、缩放（快捷键：`A/D` 翻页、`F` 适应窗口、`Del` 删除、`Ctrl+Z/Y` 撤销重做、`Ctrl+S` 保存）。
- 标签保存在图片目录同级的 `<目录名>_labels\`（YOLO 格式）；建议先标 100–200 张，故意包含难例。
- 导出为可训练格式（YOLO + COCO `annotations.json`）：

```bash
python scripts/annotate.py --source photos --export datasets/my_pods --val-frac 0.15
```

导出的 `datasets/my_pods/data.yaml` 可直接用于微调：

```bash
python scripts/train.py --model weights/pod11s_mizhi_chongzhou_1024_best.pt \
  --data datasets/my_pods/data.yaml --imgsz 1024 --batch 8 --epochs 60 \
  --lr0 0.0005 --name pods_finetune
```

### ONNX 导出与校验（安卓 / 部署）

```bash
python scripts/export_onnx.py    # 导出两个固定 1024×1024 输入、单类输出的 ONNX
python scripts/verify_onnx.py    # 桌面 ONNX Runtime 与 PyTorch 计数/框一致性校验
```

- ONNX 输入 `images [1,3,1024,1024]`，输出 `output0 [1,5,21504]`（cx, cy, w, h, conf）。
- 安卓用灰度 114 的 letterbox 预处理；桌面校验中 Bitmap 式双线性缩放与 OpenCV 插值在临界框上可能有 1–2 个差异。
- 单类、无分割分支；后处理 NMS IoU=0.7。

---

## 交互式展示页与 PPT

- **[项目落地页](docs/index.html)**（可作为 GitHub Pages 首页）：两产区结果卡片、散点图与全部资源入口。
- **[交互式展示页](docs/showcase_dual.html)**：8 个阶段（取数据 → 读标注 → 分产区切分 → 训练两模型 → 各自定阈值 → 各自验收 → 选场景计数 → 对比与搬走），支持切换产区、播放训练曲线、拖动阈值、从真实测试集抽图、切换场景和迷你标注等。页面仅约 95 KB，内嵌全部真实记录；`?selftest=1` 可运行 9 项自检。
- **[旧版单场景展示页](docs/showcase.html)**：单模型 8 阶段版本。
- **[双场景训练过程 PPT](docs/大豆荚计数模型_双场景训练过程.pptx)**：15 页，原生可编辑图表 + 每页演讲备注，约 0.9 MB。
- **[单场景训练过程 PPT](docs/大豆荚计数模型_训练过程.pptx)**：16 页，约 1.5 MB。
- 重新生成（需本机拥有 `data/` 与 `results.csv`；依赖见 requirements）：

```bash
python scripts/build_showcase_dual.py
python scripts/build_deck_dual.py     # 需要 python-pptx
python scripts/build_deck.py
```

> 若部署到 GitHub Pages，建议源选择 `main` / `docs`；首页为 `docs/index.html`，展示页可直接通过 Pages 链接访问。

---

## 安卓 App

**「菽图同归」** 是基于 Jetpack Compose + ONNX Runtime Android 的原生 App：

| 版本 | 大小 | SHA-256 | 说明 |
| --- | ---: | --- | --- |
| v1.4（最新） | 119,018,031 B | `e8e1d4eb7d38353aa52db39e3756183866721bb281fc1d652063817c71a06147` | 双场景切换、阈值手动调整 + 照片自动校准、编号、预览与历史、CSV 导出 |
| v1.3 | 118,968,879 B | `8cf5cfa238f9d57d6650a8f6f193457d5549b87addd30db52c52e029cf6daaae` | 「菽图同归」命名、批量编号、预览/历史、浅色/深色主题 |

- APK 体积超过 GitHub 单文件 100 MB 限制，**不提交到仓库**，请从 [Releases](https://github.com/lcy-lcarus/yolo11s-soybean-pod/releases/latest) 下载。
- 支持 Android 8.0+（minSdk 26），针对 `arm64-v8a` 设备构建；支持相册多选批量导入。
- 使用说明、源码构建、签名与校验见 [`android/README.md`](android/README.md)。
- 注意：**HarmonyOS NEXT 不再兼容 APK**，App 仅适用于标准 Android 设备或仍支持 APK 的 HarmonyOS 版本。

---

## 数据与许可

- **数据**：YOLOPOD Soyabean Pod Counting Dataset（Project-AgML），**CC BY 4.0**，约 5.68 GiB。  
  本仓库不分发图片；`scripts/download.py` 会从官方镜像下载，使用时请遵守原数据集许可并引用其页面与论文。  
  - 数据集：https://huggingface.co/datasets/Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset
- **代码 / 权重 / 文档**：MIT License（见 [LICENSE](LICENSE)）。
- **预训练模型**：Ultralytics YOLO11s COCO 权重，使用前请遵循 Ultralytics 的许可条款。

---

## 引用

```bibtex
@article{xiang2023yolo,
  title   = {YOLO POD: a fast and accurate multi-task model for dense soybean pod counting},
  author  = {Xiang, Shuai and Wang, Siyu and Xu, Mei and Wang, Wenyan and Liu, Weiguo},
  journal = {Plant Methods},
  year    = {2023},
  volume  = {19},
  number  = {1},
  pages   = {8},
  doi     = {10.1186/s13007-023-00985-4}
}

@misc{project_agml_yolopod,
  title  = {YOLOPOD Soyabean Pod Counting Dataset},
  author = {Project-AgML},
  howpublished = {\url{https://huggingface.co/datasets/Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset}},
  note   = {CC BY 4.0}
}
```

---

<div align="center">
  <sub>本项目用于科研与学习；田间实际使用请结合当地栽培条件与人工复核。</sub>
</div>
