# PaperWriter · 纸迹

面向桌面写字机的本地软件项目。首个可运行模块 **PaperFont** 从纸笔扫描件学习字形变化，沿用参考 GFont 的运笔顺序和抬笔分段，输出单线汉字字库。

**当前状态**　已实现采集、训练、验证和文件导出。桌面排版、串口下发、断点续写仍处于设计阶段，尚未通过真机测试。

[上位机设计](docs/design.md) · [版本与验收](docs/roadmap.md) · [训练指南](paperfont/README.md) · [两页采集表](output/pdf/PaperFont_A4.pdf) · [单页采集表](output/pdf/PaperFont_A4_100.pdf)

## 一次作业怎样完成

```mermaid
flowchart LR
    S["A4 手写采集"] --> F["PaperFont 训练"]
    G["参考轨迹与标准骨架"] --> F
    F --> L["GFont V3"]
    L --> T["排版与字形选择"]
    D["文档或 SVG"] --> T
    T --> P["毫米坐标的笔迹序列"]
    P --> V["预览与边界检查"]
    V --> M["运动规划"]
    M --> A["设备适配器"]
    A --> H["写字机"]
```

先生成字库。后续排版和设备控制将共用一份笔迹序列，让同一份文档可以在模拟器和不同写字机上重复执行。

## 快速开始

目前以 Windows 为目标平台。安装 Python、PyTorch、NumPy、SciPy、Pillow 和 OpenCV。重制空白 PDF 另需 ReportLab。界面字体使用微软雅黑。运行以下命令可以先检查基本功能，无需个人样本或写字机。

```powershell
python -m unittest discover -s tests
```

完整训练还需自备有权使用的参考字库、标准骨架和纸稿，详细格式见[训练指南](paperfont/README.md)。从项目根目录运行下列命令。

```powershell
python paperfont/train.py --check
python paperfont/train.py
```

训练结果在 `build/paperfont/`。先查看 `validation.png` 对比参考与原稿，再查看 `preview.png` 确认导出的实际轨迹。字库仅含 GB2312 的 6763 个汉字，暂不含英文和标点。

## 已验证的范围

在一组 99 字的纸稿上，用 80 字拟合、19 字评估。参考轨迹的平均几何误差为 3.907，训练后为 3.466。19 字中有 13 字改善。随后将全部 99 字用于最终拟合，6763 个条目通过坐标和分段回读。[历史记录](paperfont/baseline/report.json)来自一次本机运行，不能代表其他笔迹、设备精度或全部汉字的相似度。

## 数据边界

仓库提供程序、空白表格和数值报告，不提供个人纸稿、训练权重、参考字库或生成字体。生成结果仍保留参考字体的轨迹特征。分发前请核对所用字体及数据的许可。坐标转换辅助程序保留 [kdraw-gfont-tools 的 MIT 许可](github-repos/kdraw-gfont-tools/LICENSE)。
