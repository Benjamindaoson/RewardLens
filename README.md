# RewardLens

视觉证据依赖性评估工具包。

## 项目结构

```
RewardLens/
├── docs/           # 文档（RUNBOOK 等）
├── src/            # 代码
│   └── rewardlens/ # 主要源代码
├── data/           # 数据（需上传至 Hugging Face）
│   ├── raw/        # 原始数据
│   └── processed/  # 处理后数据
├── artifacts/      # 生成物（实验输出、模型权重等）
├── tools/          # 第三方工具（如 Blender）
└── requirements.txt
```

## 数据上传

数据文件请上传至 Hugging Face，而非 GitHub：

```bash
# 安装 huggingface_hub
pip install huggingface_hub

# 上传数据
huggingface-cli upload your-username/rewardlens-data ./data/
```

## 安装

```bash
pip install -r requirements.txt
```

## 使用

详见 [docs/GPU_RUNBOOK.md](docs/GPU_RUNBOOK.md)

## 原始数据位置

原始数据仍保留在 `D:\01_work\local-only-data\RewardLens\` 目录的 `datasets/` 子目录中。
