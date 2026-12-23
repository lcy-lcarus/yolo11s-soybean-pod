# 数据集统计

- 来源: `Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset`
- 原始标注: 1448 张图 / 72709 个框（丢弃无效框 0 个）
- 类别: {0: 'pod'}
- 划分协议: 原论文协议（Chongzhou 内部 85/15 分层切分，Renshou 全部作为测试集）
- seed=42, val_frac=0.15, cache=off

| split | 图像 | 标注框 | 均值框/图 | 空标签图 | 来源 |
|---|---|---|---|---|---|
| train | 485 | 15900 | 32.78 | 0 | Chongzhou |
| val | 85 | 2857 | 33.61 | 0 | Chongzhou |
| test | 878 | 53952 | 61.45 | 0 | Renshou |

合计写入框数: 72709
