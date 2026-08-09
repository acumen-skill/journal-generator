# Journal Generator

[English](README.md) | 简体中文

一个可手动安装到 Codex、Claude Code 和其他 Agent Skills 兼容工具的照片手账 Skill。Agent 会识别照片内容，自动生成有克制文学感的标题、描述和标签，再输出 3:4 或 9:16 PNG。

支持两种版式：

- `S`：左右交替的 S 形照片流，适合旅行、日常和叙事手账。
- `checklist`：双列清单卡，适合好物、攻略和“N 个细节”。

## 效果预览

以下两张图片使用同一组照片和英文文案，直观展示两种版式的区别：

| S-shaped narrative | Checklist cards |
| --- | --- |
| ![S-shaped English coffee and cat journal](previews/journal-s-preview-en.png) | ![English checklist coffee and cat journal](previews/journal-checklist-preview-en.png) |

## 环境要求

- Python 3.9 或更高版本
- Pillow 10 或更高版本
- 可选：`pillow-heif`，用于读取 HEIC/HEIF

安装 Python 依赖：

```bash
python3 -m pip install -r requirements.txt
```

只复制 Skill 目录后，也可以从 Skill 自带的依赖文件安装：

```bash
python3 -m pip install -r "<installed-skill>/requirements.txt"
```

## 手动安装

将 `skills/journal-generator` 整个目录复制到对应位置：

- Codex 个人级：`~/.agents/skills/journal-generator`
- Codex 项目级：`<project>/.agents/skills/journal-generator`
- Claude Code 个人级：`~/.claude/skills/journal-generator`
- Claude Code 项目级：`<project>/.claude/skills/journal-generator`

也可以不安装 Skill，直接运行脚本：

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --layout S
```

图片识别和自动文案由运行 Skill 的 Agent 完成。Python 脚本只负责确定性的排版，不会连接外部视觉或文案服务；直接运行脚本时，可使用已有的 `captions.json`，或通过 `--config <path>` 指定 Agent 生成的 JSON 配置。

## 文案语言

Skill 会自动跟随用户语言：用户明确指定语言时优先使用该语言，否则使用当前请求的主要语言；请求语言不明确时跟随本次对话的主要语言。英文请求会生成自然英文标题、描述和标签，不会把中文句式逐字翻译。只有用户明确要求时才生成双语文案。

直接运行 Python 脚本时不会自动翻译，脚本会原样排版文案配置中的语言。

## 选择版式

生成 S 形版：

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --layout S
```

生成清单卡版：

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --layout checklist
```

还可以在文案配置顶层加入 `"layout": "S"` 或 `"layout": "checklist"`。命令行参数优先；均未指定时默认使用 `S`。

## 自动文案与 captions.json

通过 Skill 使用时，Agent 默认逐张识别图片，自动生成整组刊头、单张标题、描述和标签。自动配置写入临时目录，不会修改用户素材；如果素材目录已有 `captions.json`，则优先保留其中的用户文案并补齐缺失内容。

也可以在照片目录中自行创建 `captions.json`：

```json
{
  "header": "我的照片手账",
  "title": "海边的一天",
  "subtitle": "A DAY BY THE SEA",
  "date": "2026.08.05",
  "vol": "VOL.01",
  "footer": "— 未完待续 —",
  "layout": "S",
  "photos": [
    {
      "file": "01.jpg",
      "angle": 1.5,
      "title": "清晨的风",
      "body": ["海风很轻。", "今天适合慢慢走。"],
      "tag": "#旅行手账"
    }
  ]
}
```

直接运行脚本且不提供文案配置时，脚本按文件名排序照片并使用占位文案。要读取其他位置的配置：

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --config "<generated-caption-config.json>" \
  --layout S
```

## 字体

脚本会自动探测常见中文字体。如果输出出现缺字，可让用户提供字体路径：

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --font-cn "<path-to-a-cjk-font>" \
  --font-serif "<path-to-a-cjk-serif-font>"
```

仓库不包含或复制任何操作系统专有字体。

## 隐私说明

仓库不包含开发者用户名、个人目录、素材路径或运行环境绝对路径。运行时只处理用户明确提供的素材目录和输出位置。`captions.json` 中的照片路径必须位于素材目录内部。

测试图片由测试代码在系统临时目录中合成，不包含用户照片。`previews/` 中的“咖啡与猫”效果图已获素材提供者授权用于本项目公开展示。

## 本地质量门

发布或提交前依次运行：

```bash
python3 scripts/validate.py
python3 scripts/security_scan.py .
python3 -m unittest discover -s tests -v
```

- `validate.py` 检查 Skill 结构、frontmatter、Python/JSON 语法、相对链接和依赖文件一致性。
- `security_scan.py` 离线检查本机路径、常见密钥、危险命令、联网代码、隐藏双向 Unicode 和外部符号链接。
- 测试覆盖 S 型、清单型、3:4、9:16、中英文文案配置、临时配置和路径穿越防护。
- GitHub Actions 在 Linux、macOS 和 Windows 上执行相同质量门。

这些工具不会安装 Skill、删除文件、创建 registry、静默联网或自动更新。完整发布步骤见 [Release Checklist](RELEASE_CHECKLIST.md)。

## 当前发布范围

当前按通用 Agent Skill 方式提供，适合从 GitHub 克隆后手动安装。尚未添加 Codex 或 Claude Code 的 Marketplace 插件包装。

## 许可证

本项目使用 [MIT License](LICENSE)。第三方字体、图片和用户提供的素材仍分别受其各自许可证或版权约束。
