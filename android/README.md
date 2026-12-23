# 安卓 App：菽图同归（大豆荚计数）

离线手机端计数工具。把训练好的两个 YOLO11s 模型导出成 ONNX，用 Kotlin + Jetpack Compose + ONNX Runtime Android 在手机上直接推理。

<p align="center">
  <img src="icon_preview.png" alt="应用图标" width="130">
</p>

## 下载与安装

**最新安装包：** [GitHub Releases · 菽图同归 v1.4](https://github.com/lcy-lcarus/yolo11s-soybean-pod/releases/latest)

> APK 约 113.5 MB，超过仓库单文件 100 MB 限制，所以通过 Releases 发布，不放在 git 仓库里。

| 版本 | 文件 / 说明 |
| --- | --- |
| v1.4（最新） | `菽图同归-v1.4.apk` · 119,018,031 字节<br>sha256 `e8e1d4eb7d38353aa52db39e3756183866721bb281fc1d652063817c71a06147` |
| v1.3（回退） | `菽图同归-v1.3.apk` · 118,968,879 字节<br>sha256 `8cf5cfa238f9d57d6650a8f6f193457d5549b87addd30db52c52e029cf6daaae` |

- 包名 `com.soybean.podcount`，应用名「菽图同归」，版本 **1.4（versionCode 5）**。
- 最低 Android 8.0（API 26），targetSdk 34，仅包含 `arm64-v8a` 原生库。
- 内置两个 ONNX 模型：密植（崇州）默认阈值 **0.43**，稀植（仁寿）默认阈值 **0.31**；在界面切换场景会自动切换模型与阈值，阈值可在 App 内手动调整或用照片校准并持久化。
- **完全离线**：清单里没有 `INTERNET` / `ACCESS_NETWORK_STATE` 权限，不申请网络与存储权限，图片通过系统文件选择器读取。
- ONNX Runtime Android 1.32.0；arm64 原生库按 16 KB 对齐，兼容 Android 15 的 16 KB 页大小设备。

### 小米 15 Ultra（Android 15 / 骁龙 8 Elite）

1. 把 APK 传到手机（数据线、微信文件传输助手、网盘均可），在文件管理里点开安装。
2. 如提示「未知来源」，按提示允许当前文件管理器/浏览器安装未知应用。
3. 系统安全检测可能提示「此应用未经检测 / 未备案」——因为 APK 是本地签名、未上架应用商店，点「继续安装 / 仍然安装」即可。
4. 安装完成后桌面出现「菽图同归」图标。

### 华为 MatePad 11（务必先看系统版本）

先到 **设置 → 关于平板 → 系统版本** 确认：

- **HarmonyOS 4.x 及更早（基于 Android）**：可以安装 APK。若安装被拦，到 **设置 → 安全 → 更多安全设置**，关闭「纯净模式」，或允许「外部来源应用」安装；然后用文件管理打开 APK 安装。
- **HarmonyOS NEXT（5.x）**：系统不再兼容 Android APK，**这个包装不上**；需要在 DevEco Studio 里另做一版 ArkTS 应用（模型仍可用 ONNX 或转成 MindSpore Lite 格式），或者改在小米手机/其他安卓设备上用。
- 两种系统上都不依赖 Google 服务，App 本身可离线运行。

## 功能与使用

1. 打开 App，在主页选择场景：**密植（崇州）** 或 **稀植（仁寿）**（界面已标出各自当前阈值，默认 0.43 / 0.31）。
2. **编号设置**：填前缀和起始号（默认随场景切换为 `CZ-` / `RS-`，起始号 1），后续按导入顺序为每张图编号，如 `CZ-001`、`CZ-002`；编号**只写入结果列表与 CSV，不改原图文件名**。
3. **阈值与校准（v1.4）**：点场景卡上的阈值胶囊（如 `0.43`），或右上角设置 →「阈值与校准」。
   - **手动调整**：拖动滑块（0.05–0.90，步长 0.01），点「保存阈值」；可随时「恢复默认」。
   - **用照片校准**：选 3–10 张**同一场景**照片（建议 5–10 张，荚数从稀疏到密集都覆盖），逐张填入真实荚数 → 点「开始分析」。每张图只推理一次（保留 conf ≥ 0.05 的候选框），再按 0.01 步长扫描 0.05–0.90；App 按**平均绝对误差（MAE）最小**给出建议阈值（平手时取更接近默认阈值的一档），并显示与默认阈值的对比、平均误差/最大误差/偏差、阈值–误差曲线和逐图真值/预测。可拖动微调后点「采用并保存阈值」；少于 5 张会提示结果可能不稳定。
   - 阈值按「密植 / 稀植」分别保存在本机，重新打开 App 仍生效；结果页、历史记录和 CSV 都记录实际生效的阈值。
4. 点「选择图片 / 批量导入」，从相册/文件里**多选**照片（EXIF 方向会自动摆正）。
5. 「本次任务预览」卡检查待计数图片（缩略图、编号、文件名），可清空重来；点「开始计数」后逐张处理，可随时取消。
6. 结果页：顶部切换多张结果，看大号荚数、编号、平均置信度、带框图片与带编号的列表。
7. 主页「历史记录」卡保留最近 50 次任务（本地存储），点开可看每次的逐张明细；「全部记录」查看列表并清空。
8. 最下方「识别说明」条点开是底部弹层，讲模型/阈值、计数口径、编号与导出、注意事项。
9. 点「导出 CSV」，选择保存位置，得到带 BOM 的 UTF-8 表格，列为：`编号,文件名,场景,阈值,荚数,平均置信度`。
10. 右上角可切换浅色/深色主题；设置里能看到版本、模型说明、阈值入口与清除历史记录。

## 精度与验证

- 桌面端用与安卓端相同的预处理/解码/NMS 算法（ONNX Runtime，cv2 双线性 letterbox 到 1024）复核：8 张测试图与 Ultralytics 跑 ONNX 的计数**完全一致**（崇州 119=29、128=36、129=37；仁寿 MG_0278=32、MG_0282=50、MG_0285=85、IMG_2134=83、IMG_2140=77）。
- 用 JVM + ONNX Runtime Java API 跑与 App 相同的代码路径（阈值 0.31）：`renshou__IMG_2134.jpg` 得 83（真值 84），`IMG_2140.jpg` 得 76（真值 76，Python 桌面 77）——差 1 个来自 Bitmap 双线性缩放与 cv2 的舍入差异，属于临界框的正常波动。
- 手机端缩放实现为 Android Bitmap 双线性插值，计数可能与桌面差 ±1～2 个；正式使用前建议拿几张自己拍的照片和人工数对照。
- **尚未在真机或模拟器上安装运行过**（开发机没有连接设备，也没装模拟器）；已完成的是桌面 ONNX 一致性校验、JVM 同算法验证，以及 APK 的签名/清单/资源/原生库对齐静态校验。v1.4 的阈值调整与照片校准流程同样尚未真机实测；其算法为：每张校准图只推理一次（候选框阈值 0.05），再对 0.05–0.90 共 86 档阈值过滤计数，按 MAE 最小选建议阈值。
- 速度：按骁龙 8 Elite 的 CPU 推理估算每张约 1–3 秒（未实测）；模型输入 1024×1024，100 张照片请耐心等待进度条。

## 从源码构建

需要：**JDK 17**、**Android SDK**（platform-34、build-tools 34.0.0、platform-tools、cmdline-tools）、**Gradle 8.7**。仓库里没有 `.venv`、SDK 或 `local.properties`，需要在本机配置好。

```bash
cd android/PodCountApp

# 1. 放模型：ONNX 已在仓库 weights/ 里，复制并改成 App 读取的短名
mkdir -p app/src/main/assets/models
cp ../../weights/pod11s_mizhi_chongzhou_1024_best.onnx app/src/main/assets/models/mizhi.onnx
cp ../../weights/pod11s_xizhi_renshou_1024_best.onnx app/src/main/assets/models/xizhi.onnx

# 2. 配置 SDK 路径（或设置 ANDROID_HOME 环境变量）
echo "sdk.dir=/path/to/Android/Sdk" > local.properties

# 3. （可选）配置 release 签名；不配置时 release 包用 debug key 签名，仍可安装
cp keystore.properties.example keystore.properties
#   然后编辑 keystore.properties，填你自己的 keystore 与密码（该文件已被 .gitignore 忽略）

# 4. 构建（Linux / macOS / Git Bash）
export JAVA_HOME=/path/to/jdk-17
export ANDROID_HOME=/path/to/Android/Sdk
gradle assembleRelease
```

产物：`app/build/outputs/apk/release/app-release.apk`。

Windows CMD 下把 `export` 换成 `set`，或直接设置系统环境变量。

**签名说明：** 原发布包使用项目私有的 release keystore 签名（证书 SHA-256 `da399c646d0e4ba97238cfbb6dc14c13214e325732b0cbdc94104472db003ae4`），仓库按安全惯例**不包含** `keystore/` 与 `keystore.properties`。自己构建的包签名不同，不能在旧包上覆盖安装，需要先卸载旧版；另外如果要发布到应用商店，请使用你自己的签名密钥。

ONNX 模型由 [`scripts/export_onnx.py`](../scripts/export_onnx.py) 导出（`format=onnx, imgsz=1024, opset=12, simplify=True, half=False`），可用 [`scripts/verify_onnx.py`](../scripts/verify_onnx.py) 在桌面校验。

## 源码结构

`app/src/main/java/com/soybean/podcount/`：

- `Theme.kt`：方案 B「幽林墨绿」配色，深色默认 + 同色系浅色主题（深色主色 `#5FD39A`、背景 `#0B1210`、琥珀强调 `#F0B429`；浅色主色 `#2F8F5F`、背景 `#F2F7F3`）。
- `AppIcons.kt`：自绘 5 个矢量图标（PhotoLibrary / LightMode / DarkMode / Schedule / Info），不引入 material-icons-extended。
- `PodCore.kt`：
  - `Scene`：密植/稀植的 key、标题、阈值、模型资产路径、默认编号前缀（CZ- / RS-）。
  - `formatPodNumber(prefix, startNo, index)`：按导入顺序生成编号（起始号 + 序号，三位补零）。
  - `ImageLoader`：按 URI 解码、EXIF 摆正、限长边 2048（显示用 1600）。
  - `PodDetector`：把模型从 assets 复制到私有目录、建 OrtSession、letterbox 到 1024（灰 114）、NCHW FloatBuffer、推理、直接解 `cx,cy,w,h,conf`、按当前阈值过滤、NMS IoU 0.7；`detectCandidates` 以 0.05 下限返回全部候选框供校准扫描。
  - `PodViewModel`：按场景懒加载模型，串行处理多张图片，支持取消；维护场景、编号前缀/起始号（SharedPreferences 持久化）、本次任务预览队列、最近 50 条历史记录（JSON 持久化）；生成 CSV（BOM + CRLF，含编号与阈值列）；v1.4 新增每场景阈值持久化（`thr_mizhi` / `thr_xizhi`，含来源、样本数、MAE、时间）、`computeCalibrationResult` 阈值扫描与 `startCalibration` 校准任务。
- `MainActivity.kt`：Compose 三屏（主页 / 处理中 / 结果）+ 弹窗/底部弹层。主页含场景两卡（阈值胶囊可点）、编号设置卡、选择图片按钮、本次任务预览卡、历史记录卡、底部固定识别说明条；历史明细、全部预览、全部记录、设置与识别说明弹层；v1.4 新增 `ThresholdSheet`（手动滑块 + 用照片校准向导：选图填真值 → 分析进度 → 建议阈值/MAE 曲线/逐图对比/微调保存）与结果页/历史的阈值显示；文件选择（`OpenMultipleDocuments`）、CSV 导出（`CreateDocument`）。
- 资源：自适应图标（豆荚图形）、`strings.xml`（应用名「菽图同归」）；模型文件在构建前按上面的命令复制到 `assets/models/`。

关于桌面端模型训练、数据集与评估口径，见仓库根目录的 [README](../README.md)。
