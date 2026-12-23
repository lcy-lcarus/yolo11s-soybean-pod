# 分产区数据集统计（各自 80 / 10 / 10）

- 来源: `Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset`
- 划分方式: 每个产区内部独立随机打乱，seed=42, train=80% / val=10% / test=10%
- 说明: Chongzhou 视为密植（分支少），Renshou 视为稀植（分支多）；两个产区各训练一个独立模型

| 产区 | split | 图像 | 标注框 | 均值框/图 | 空标签图 |
|---|---|---|---|---|---|
| chongzhou（密植） | train | 456 | 15071 | 33.05 | 0 |
| chongzhou（密植） | val | 57 | 1863 | 32.68 | 0 |
| chongzhou（密植） | test | 57 | 1823 | 31.98 | 0 |
| renshou（稀植） | train | 702 | 42875 | 61.08 | 0 |
| renshou（稀植） | val | 88 | 5576 | 63.36 | 0 |
| renshou（稀植） | test | 88 | 5501 | 62.51 | 0 |

> 每个产区内部随机切分，train/val/test 互不重叠；完整文件名清单见 `reports/split_per_region.json`。
