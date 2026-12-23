# 模型权重

所有模型均为 **YOLO11s 单类检测器（类别 0 = `pod`）**，输入 1024×1024。  
模型文件由本项目在 [YOLOPOD 数据集](https://huggingface.co/datasets/Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset) 上训练/导出，权重按 MIT 许可提供；数据集本身为 CC BY 4.0，未随仓库分发。

## 推荐：双场景模型（新协议）

| 场景 | PyTorch 权重 | ONNX（桌面 / 安卓） | 默认阈值 | 适用种植场景 |
| --- | --- | --- | --- | --- |
| 密植 · Chongzhou | `pod11s_mizhi_chongzhou_1024_best.pt` | `pod11s_mizhi_chongzhou_1024_best.onnx` | **0.43** | 崇州，茎秆分枝少，单图约 33 荚 |
| 稀植 · Renshou | `pod11s_xizhi_renshou_1024_best.pt` | `pod11s_xizhi_renshou_1024_best.onnx` | **0.31** | 仁寿，茎秆分枝多，单图约 61 荚 |

> 场景名称沿用项目约定（「密植」= 崇州 / 分枝少，「稀植」= 仁寿 / 分枝多），不要按字面理解成田间株距。

两个模型都从 COCO 预训练的 `yolo11s.pt` **独立**起训，训练集各用本产区的 80%，验证集 10%，测试集 10%（seed 42）。训练/评估细节见 [`reports/compare_per_region.md`](../reports/compare_per_region.md)。

- `.pt` 可直接用于 Ultralytics / 本项目 `PodCounter` / `scripts/count.py` / `app.py` / 标注工具。
- `.onnx` 为固定输入 `1×3×1024×1024`、输出 `1×5×21504`（cx, cy, w, h, conf），用于桌面 ONNX Runtime 与安卓 App。
- 安卓 App 里的 `assets/models/mizhi.onnx`、`xizhi.onnx` 就是这两个 ONNX 复制并改短名后的文件。

## 历史：单场景模型（旧协议）

| 文件 | 说明 | 阈值 |
| --- | --- | --- |
| `best.pt` | 旧版单模型：Chongzhou 570 张按 85/15 切分训练/验证，Renshou 878 张整产区测试 | 0.25 |

它仍然保留用于复现旧协议结果（`reports/metrics_pod11s_1024.json`、`reports/results_pod11s_1024.md`），也是 `podcount.py` 的默认权重、`scripts/count.py` 未指定 `--weights` 时的默认值。**新项目建议显式使用双场景权重并匹配各自阈值**：

```bash
# 密植 / 崇州
python scripts/count.py --source photos --weights weights/pod11s_mizhi_chongzhou_1024_best.pt --conf 0.43
# 稀植 / 仁寿
python scripts/count.py --source photos --weights weights/pod11s_xizhi_renshou_1024_best.pt --conf 0.31
```

## 预训练起点

`pretrained/yolo11s.pt` 是 Ultralytics 官方 COCO 预训练 YOLO11s，仅作为本项目的训练起点（不是大豆荚模型）。训练命令使用它可避免在线下载：

```bash
python scripts/train.py --model weights/pretrained/yolo11s.pt --data configs/data_chongzhou.yaml --name my_run
```

## 从 PyTorch 重新导出 ONNX

```bash
python scripts/export_onnx.py
# 然后可选：桌面一致性校验
python scripts/verify_onnx.py
```

## 权重校验（sha256）

```text
pod11s_mizhi_chongzhou_1024_best.pt    (19,247,633 B)
pod11s_xizhi_renshou_1024_best.pt      (19,246,929 B)
pod11s_mizhi_chongzhou_1024_best.onnx  (38,189,941 B)
pod11s_xizhi_renshou_1024_best.onnx    (38,189,939 B)
```

> 具体哈希以 `sha256sum weights/*.pt weights/*.onnx` 输出为准（训练在不同硬件/软件版本上可能有极微小差异；ONNX 导出是可复现的）。
