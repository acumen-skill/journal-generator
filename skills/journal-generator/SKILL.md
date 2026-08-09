---
name: journal-generator
description: Inspect user-provided photos, automatically write image-grounded literary captions in the user's language, and generate a 3:4 or 9:16 magazine-style journal PNG. Use when the user asks for a multilingual social-media journal, photo collage with captions, S-shaped travel diary, checklist card journal, notebook page, or reusable cover layout.
---

# 照片手账生成器

识别用户提供的照片，使用用户的语言自动生成有克制文学感的标题、描述和标签，再排成杂志风手账 PNG。支持 `S` 形叙事版和 `checklist` 清单卡版。

## 工作流

1. 获取用户提供的素材目录。不要猜测、复用或写入任何开发者本机路径。
2. 按文件名顺序检查每张照片，并先理解整组照片的共同主题、氛围和叙事顺序。文案必须以可见内容为依据，不虚构地点、人物关系、品牌、时间或事件。
3. 确定文案语言：
   - 用户明确指定语言时，始终使用该语言。
   - 用户未指定时，使用当前请求的主要语言；请求过短或语言不明确时，使用本次对话的主要语言。
   - 用户提供已有文案时，保留其语言并以同一语言补齐缺失字段；只有用户要求翻译或重写时才改变语言。
   - 不要自动混用多种语言。只有用户明确要求双语时才生成双语文案。
4. 确定版式：
   - 用户提到“S 形、旅行、日常、叙事、照片流”时，使用 `S`。
   - 用户提到“清单、checklist、好物、攻略、N 个细节、双列卡片”时，使用 `checklist`。
   - 用户没有表达偏好时，简短询问一次；若用户让你自行决定，使用 `S`。
5. 读取 [references/copywriting.md](references/copywriting.md)，按照目标语言和版式长度为整组照片生成刊头信息，并为每张照片生成标题、描述和可选标签。
   - 素材目录存在 `captions.json` 时，保留用户明确提供的字段，只自动补齐缺失内容；用户要求重写时才覆盖。
   - 不存在时，把自动文案配置写入操作系统临时目录。不要在用户素材目录创建 `captions.json`，除非用户明确要求保存或编辑文案。
   - 如果当前 Agent 无法读取图片内容，明确说明限制并询问是否根据文件名生成；不要假装完成了图片识别。
6. 定位本 `SKILL.md` 所在目录，并运行其中的 `scripts/gen_journal.py`。将素材目录作为 `--dir`、临时文案配置作为 `--config`、确定的版式作为 `--layout` 传入。
7. 读取并检查输出图片。确认文件存在、尺寸正确、照片主体裁切合理、目标语言正确、英文没有从单词中间断行、文字没有溢出或明显缺失，再把结果交给用户。

命令模板：

```bash
python3 "<skill-directory>/scripts/gen_journal.py" \
  --dir "<user-provided-image-directory>" \
  --config "<temporary-caption-config.json>" \
  --layout S
```

将 `S` 替换为 `checklist` 即可生成清单卡版。命令行 `--layout` 优先于文案配置顶层的 `layout`；两者都没有时默认为 `S`。

## 输入约定

素材目录可包含 JPG、JPEG、PNG、WebP。安装可选依赖 `pillow-heif` 后也支持 HEIC/HEIF。图片识别、多语言文案创作和语言选择由运行本 Skill 的 Agent 完成，排版脚本本身不调用外部视觉、翻译或文案 API。

`captions.json` 示例：

```json
{
  "title": "海边的一天",
  "subtitle": "A DAY BY THE SEA",
  "date": "2026.08.05",
  "vol": "VOL.01",
  "layout": "S",
  "photos": [
    {
      "file": "01.jpg",
      "angle": 1.5,
      "title": "清晨的风",
      "body": ["海风很轻。", "今天适合慢慢走。"],
      "tag": "#旅行手账",
      "crop": {"left": 0, "top": 0, "right": 1, "bottom": 0.8}
    }
  ]
}
```

只允许 `photos[].file` 指向素材目录内部的文件。脚本会拒绝绝对路径和 `..` 路径穿越。

## 常用参数

- `--out <path>`：指定输出 PNG；默认写入素材目录下的 `手账.png`。
- `--config <path>`：读取 Agent 自动生成或用户提供的 JSON 文案配置；未提供时才检查素材目录下的 `captions.json`。
- `--ratio 3:4|9:16`：指定画布比例，默认 `3:4`。
- `--accent <RRGGBB>`：指定强调色，默认 `2E4A3D`。
- `--title`、`--subtitle`、`--date`、`--vol`、`--header`：覆盖刊头内容。
- `--font-cn`、`--font-serif`、`--font-en`、`--font-hand`：使用用户提供的字体文件。未提供时自动探测系统字体并给出降级警告。
- `--seed <integer>`：控制纸张纹理随机种子，默认 `7`，用于生成可复现结果。

## 失败处理

- 缺少 Pillow 时，告诉用户在其 Python 环境执行 `python3 -m pip install -r <skill-directory>/requirements.txt`，获得同意后再安装。
- 素材目录不存在或没有受支持图片时，停止并报告具体路径问题。
- 字体降级导致中文缺字时，请用户提供可显示中文的 TTF、OTF 或 TTC 字体路径，并通过 `--font-cn` 与 `--font-serif` 重试。
- 无法识别图片内容时，不要编造描述；报告能力限制并询问是否允许按文件名生成。
- 配置文件无效时，不要静默改写用户文件；报告字段和原因。自动生成的临时配置可以修正后重试。
