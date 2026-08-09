# Journal Generator

English | [简体中文](README.zh-CN.md)

An Agent Skill that turns a set of photos into a polished visual journal. It works with Codex, Claude Code, and other Agent Skills-compatible tools. The Agent understands the images, writes restrained literary captions, and renders a 3:4 or 9:16 PNG.

Two layouts are included:

- `S`: an alternating S-shaped photo flow for travel, daily-life, and narrative journals.
- `checklist`: a two-column card layout for collections, recommendations, guides, and numbered details.

## Preview

The same coffee-and-cat photo set and English copy are used below to show the difference between the layouts:

| S-shaped narrative | Checklist cards |
| --- | --- |
| ![S-shaped English coffee and cat journal](previews/journal-s-preview-en.png) | ![English checklist coffee and cat journal](previews/journal-checklist-preview-en.png) |

## Requirements

- Python 3.9 or later
- Pillow 10 or later
- Optional: `pillow-heif` for HEIC/HEIF input

Install the Python dependencies:

```bash
python3 -m pip install -r requirements.txt
```

If you copy only the Skill directory, install from its bundled requirements file instead:

```bash
python3 -m pip install -r "<installed-skill>/requirements.txt"
```

## Manual installation

Copy the entire `skills/journal-generator` directory to the appropriate location:

- Codex, user-level: `~/.agents/skills/journal-generator`
- Codex, project-level: `<project>/.agents/skills/journal-generator`
- Claude Code, user-level: `~/.claude/skills/journal-generator`
- Claude Code, project-level: `<project>/.claude/skills/journal-generator`

You can also run the renderer without installing the Skill:

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --layout S
```

When used as a Skill, the Agent performs image understanding and copywriting. The Python script only handles deterministic layout and does not connect to an external vision or writing service. When running the script directly, use an existing `captions.json` or pass an Agent-generated JSON file with `--config <path>`.

## Caption language

The Skill automatically follows the user's language. An explicitly requested language takes priority; otherwise it uses the primary language of the current request, then the primary language of the conversation if the request is ambiguous.

English requests produce natural English titles, descriptions, and tags rather than literal translations of Chinese phrasing. Bilingual copy is generated only when explicitly requested.

The Python renderer does not translate text. It lays out the captions exactly as provided in the configuration.

## Choose a layout

Generate the S-shaped layout:

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --layout S
```

Generate the checklist layout:

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --layout checklist
```

You can also set `"layout": "S"` or `"layout": "checklist"` at the top level of the caption configuration. The command-line option takes priority. If neither is provided, the default is `S`.

## Automatic copywriting and captions.json

When the Skill is used, the Agent examines every image and creates a header, title, subtitle, per-photo captions, and tags for the complete set. The generated configuration is written to a temporary directory and does not modify the user's source material. If the source directory already contains `captions.json`, the Agent preserves its user-written copy and fills only missing fields.

You can also create `captions.json` inside the photo directory yourself:

```json
{
  "header": "A Small Photo Journal",
  "title": "Before the Coffee Cools",
  "subtitle": "COFFEE, SUNLIGHT, AND A QUIET CAT",
  "date": "2026.08.05",
  "vol": "VOL.01",
  "footer": "— TO BE CONTINUED —",
  "layout": "S",
  "photos": [
    {
      "file": "01.jpg",
      "angle": 1.5,
      "title": "Morning Light",
      "body": ["Coffee warms the table.", "The day begins without hurry."],
      "tag": "#dailyjournal"
    }
  ]
}
```

When the renderer is run without a caption configuration, it sorts photos by filename and uses placeholder copy. To load a configuration from another location:

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --config "<generated-caption-config.json>" \
  --layout S
```

## Fonts

The script automatically looks for common CJK fonts. If characters are missing from the output, provide font paths explicitly:

```bash
python3 skills/journal-generator/scripts/gen_journal.py \
  --dir "<your-image-directory>" \
  --font-cn "<path-to-a-cjk-font>" \
  --font-serif "<path-to-a-cjk-serif-font>"
```

The repository does not include or copy proprietary operating-system fonts.

## Privacy

The repository contains no developer username, personal directory, source-material path, or absolute path from its development environment. At runtime, it processes only the material directory and output location explicitly provided by the user. Photo paths in `captions.json` must remain inside the material directory.

Tests generate synthetic images in the system temporary directory and do not contain user photos. The coffee-and-cat images in `previews/` are included with the material owner's permission for public project demonstrations.

## Local quality gates

Run these commands before committing or publishing:

```bash
python3 scripts/validate.py
python3 scripts/security_scan.py .
python3 -m unittest discover -s tests -v
```

- `validate.py` checks the Skill structure, frontmatter, Python and JSON syntax, relative links, and dependency-file consistency.
- `security_scan.py` performs an offline scan for local paths, common secrets, dangerous commands, network code, hidden bidirectional Unicode, and external symlinks.
- Tests cover both layouts, 3:4 and 9:16 output, Chinese and English caption configurations, temporary configuration files, and path-traversal protection.
- GitHub Actions runs the same quality gates on Linux, macOS, and Windows.

These tools do not install the Skill, delete files, create a registry, silently access the network, or self-update. See the [Release Checklist](RELEASE_CHECKLIST.md) for the complete publishing process.

## Current release scope

This repository currently distributes a portable Agent Skill for manual installation after cloning from GitHub. Codex and Claude Code marketplace packaging is not included yet.

## License

This project is released under the [MIT License](LICENSE). Third-party fonts, images, and user-provided materials remain subject to their respective licenses and copyright terms.
