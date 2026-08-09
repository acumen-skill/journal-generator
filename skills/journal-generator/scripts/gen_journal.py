#!/usr/bin/env python3
"""Generate a magazine-style photo journal from a user-provided directory."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import random
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    from PIL.PngImagePlugin import PngInfo
except ImportError as exc:  # pragma: no cover - exercised in dependency-free environments
    raise SystemExit(
        "[error] Pillow is required. Install dependencies with: "
        "python3 -m pip install -r requirements.txt"
    ) from exc

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_ENABLED = True
except ImportError:
    HEIF_ENABLED = False


INK = (33, 33, 33)
GRAY = (120, 120, 118)
BORDER = (40, 40, 40)
SHADOW = (50, 50, 50, 55)
BG = (236, 235, 231)
BG_DEEP = (228, 227, 223)
DEFAULT_ACCENT = (46, 74, 61)

FONT_CANDIDATES = {
    "cn": (
        "NotoSansCJK-Regular.ttc",
        "NotoSansSC-Regular.otf",
        "SourceHanSansSC-Regular.otf",
        "PingFang.ttc",
        "Hiragino Sans GB.ttc",
        "Microsoft YaHei UI.ttf",
        "msyh.ttc",
        "WenQuanYi Zen Hei.ttf",
    ),
    "serif": (
        "NotoSerifCJK-Regular.ttc",
        "NotoSerifSC-Regular.otf",
        "SourceHanSerifSC-Regular.otf",
        "Songti.ttc",
        "SimSun.ttc",
        "simsun.ttc",
        "DejaVuSerif.ttf",
    ),
    "en": (
        "Apple Chancery.ttf",
        "Segoe UI.ttf",
        "DejaVuSerif.ttf",
    ),
    "hand": (
        "Bradley Hand Bold.ttf",
        "Comic Sans MS.ttf",
        "DejaVuSans.ttf",
    ),
}


def parse_hex_color(value: str) -> tuple[int, int, int]:
    cleaned = value.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise argparse.ArgumentTypeError("颜色必须是 6 位 HEX，例如 2E4A3D")
    return tuple(int(cleaned[index : index + 2], 16) for index in (0, 2, 4))


def parse_layout(value: str) -> str:
    normalized = value.strip().lower()
    if normalized == "s":
        return "S"
    if normalized == "checklist":
        return "checklist"
    raise argparse.ArgumentTypeError("版式必须是 S 或 checklist")


def font_roots() -> list[Path]:
    roots: list[Path] = []
    custom_roots = os.environ.get("JOURNAL_FONT_DIRS", "")
    roots.extend(Path(item).expanduser() for item in custom_roots.split(os.pathsep) if item)

    if sys.platform == "darwin":
        roots.extend((Path("/System/Library/Fonts"), Path("/Library/Fonts")))
    elif os.name == "nt":
        windows_dir = os.environ.get("WINDIR")
        if windows_dir:
            roots.append(Path(windows_dir) / "Fonts")
    else:
        roots.extend((Path("/usr/share/fonts"), Path("/usr/local/share/fonts")))
        roots.append(Path.home() / ".local" / "share" / "fonts")

    return [root for root in roots if root.is_dir()]


@lru_cache(maxsize=1)
def font_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for root in font_roots():
        try:
            for path in root.rglob("*"):
                if path.suffix.lower() in {".ttf", ".otf", ".ttc"}:
                    index.setdefault(path.name.casefold(), path)
        except OSError:
            continue
    return index


def resolve_font(explicit_path: str | None, family: str) -> Path | None:
    if explicit_path:
        path = Path(explicit_path).expanduser()
        if not path.is_file():
            raise ValueError(f"字体文件不存在: {path}")
        return path

    index = font_index()
    for filename in FONT_CANDIDATES[family]:
        match = index.get(filename.casefold())
        if match:
            return match
    return None


def load_font(path: Path | None, size: int, family: str) -> ImageFont.ImageFont:
    if path:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError as exc:
            print(f"[warn] 字体加载失败 ({path}): {exc}", file=sys.stderr)

    for fallback in ("DejaVuSans.ttf", "DejaVuSerif.ttf"):
        try:
            print(f"[warn] 未找到 {family} 字体，降级为 {fallback}", file=sys.stderr)
            return ImageFont.truetype(fallback, size)
        except OSError:
            continue
    print(f"[warn] 未找到 {family} 字体，使用 Pillow 默认字体", file=sys.stderr)
    return ImageFont.load_default()


def build_fonts(args: argparse.Namespace) -> dict[str, ImageFont.ImageFont]:
    paths = {
        "cn": resolve_font(args.font_cn, "cn"),
        "serif": resolve_font(args.font_serif, "serif"),
        "en": resolve_font(args.font_en, "en"),
        "hand": resolve_font(args.font_hand, "hand"),
    }
    return {
        "title_cn": load_font(paths["serif"], 66, "中文衬线"),
        "title_en": load_font(paths["en"], 23, "英文"),
        "small": load_font(paths["cn"], 19, "中文"),
        "block_t": load_font(paths["cn"], 30, "中文"),
        "body": load_font(paths["cn"], 23, "中文"),
        "tag": load_font(paths["cn"], 19, "中文"),
        "num": load_font(paths["hand"], 24, "手写"),
    }


def add_paper_texture(image: Image.Image, seed: int) -> Image.Image:
    draw = ImageDraw.Draw(image, "RGBA")
    width, height = image.size
    rng = random.Random(seed)
    for _ in range(3000):
        x = rng.randint(0, width - 1)
        y = rng.randint(0, height - 1)
        radius = rng.randint(1, 2)
        shade = rng.choice(
            ((225, 224, 220, 30), (244, 243, 240, 35), (215, 214, 210, 22))
        )
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius), fill=shade
        )
    return image


def make_background(width: int, height: int, seed: int) -> Image.Image:
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        amount = y / height
        color = tuple(
            int(BG[channel] * (1 - amount) + BG_DEEP[channel] * amount)
            for channel in range(3)
        )
        draw.line(((0, y), (width, y)), fill=color)
    return add_paper_texture(image, seed).convert("RGBA")


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255
    )
    return mask


def validate_crop(crop: Any) -> dict[str, float] | list[int] | None:
    if crop is None:
        return None
    if isinstance(crop, dict):
        result = {
            key: float(crop.get(key, default))
            for key, default in (("left", 0), ("top", 0), ("right", 1), ("bottom", 1))
        }
        if not all(0 <= value <= 1 for value in result.values()):
            raise ValueError("相对 crop 的值必须在 0 到 1 之间")
        if result["left"] >= result["right"] or result["top"] >= result["bottom"]:
            raise ValueError("crop 的 left/top 必须小于 right/bottom")
        return result
    if isinstance(crop, list) and len(crop) == 4:
        result = [int(value) for value in crop]
        if result[0] >= result[2] or result[1] >= result[3]:
            raise ValueError("crop 坐标必须满足 x1 < x2 且 y1 < y2")
        return result
    raise ValueError("crop 必须是包含 left/top/right/bottom 的对象或四项数组")


def apply_crop(image: Image.Image, crop: Any) -> Image.Image:
    normalized = validate_crop(crop)
    if normalized is None:
        return image
    width, height = image.size
    if isinstance(normalized, dict):
        box = (
            int(width * normalized["left"]),
            int(height * normalized["top"]),
            int(width * normalized["right"]),
            int(height * normalized["bottom"]),
        )
    else:
        box = tuple(normalized)
    cropped = image.crop(box)
    if cropped.width < 1 or cropped.height < 1:
        raise ValueError("crop 产生了空图片")
    return cropped


def load_photo(
    path: Path,
    target_width: int,
    angle: float = 0,
    crop: Any = None,
) -> tuple[Image.Image, Image.Image]:
    with Image.open(path) as source:
        image = apply_crop(source.convert("RGB"), crop)
    target_height = max(1, int(image.height * target_width / image.width))
    image = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
    width, height = target_width + 6, target_height + 6
    bordered = Image.new("RGBA", (width, height), (*BORDER, 255))
    bordered.paste(image, (3, 3))
    bordered.putalpha(rounded_mask((width, height), 3))

    shadow = Image.new("RGBA", (width + 40, height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (8, 8, width + 31, height + 31), radius=5, fill=SHADOW
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(11))
    return (
        bordered.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC),
        shadow.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC),
    )


def load_photo_card(
    path: Path, target_width: int, target_height: int, crop: Any = None
) -> tuple[Image.Image, Image.Image]:
    with Image.open(path) as source:
        image = apply_crop(source.convert("RGB"), crop)
    scale = max(target_width / image.width, target_height / image.height)
    resized = image.resize(
        (max(1, int(image.width * scale)), max(1, int(image.height * scale))),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - target_width) // 2
    top = (resized.height - target_height) // 2
    image = resized.crop((left, top, left + target_width, top + target_height))

    width, height = target_width + 8, target_height + 8
    bordered = Image.new("RGBA", (width, height), (*BORDER, 255))
    bordered.paste(image, (4, 4))
    bordered.putalpha(rounded_mask((width, height), 8))
    shadow = Image.new("RGBA", (width + 40, height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (8, 8, width + 31, height + 31), radius=10, fill=SHADOW
    )
    return bordered, shadow.filter(ImageFilter.GaussianBlur(11))


def paste_centered(
    canvas: Image.Image, image: Image.Image, shadow: Image.Image, center: tuple[int, int]
) -> None:
    center_x, center_y = center
    canvas.paste(
        shadow,
        (center_x - shadow.width // 2 + 6, center_y - shadow.height // 2 + 6),
        shadow,
    )
    canvas.paste(
        image,
        (center_x - image.width // 2, center_y - image.height // 2),
        image,
    )


def draw_centered(
    draw: ImageDraw.ImageDraw,
    text: str,
    position: tuple[int, int],
    font: ImageFont.ImageFont,
    fill: tuple[int, ...],
) -> None:
    draw.text(position, text, font=font, fill=fill, anchor="mm")


def draw_header(
    draw: ImageDraw.ImageDraw,
    width: int,
    fonts: dict[str, ImageFont.ImageFont],
    metadata: dict[str, str],
    accent: tuple[int, int, int],
) -> None:
    draw.line(((60, 44), (width - 60, 44)), fill=INK, width=2)
    draw.line(((60, 48), (width - 60, 48)), fill=INK, width=1)
    draw.text((60, 58), metadata["header"], font=fonts["small"], fill=GRAY, anchor="lm")
    draw.text(
        (width - 60, 58),
        f'{metadata["date"]}  ·  {metadata["vol"]}',
        font=fonts["small"],
        fill=GRAY,
        anchor="rm",
    )
    draw_centered(draw, metadata["title"], (width // 2, 118), fonts["title_cn"], INK)
    draw_centered(
        draw, metadata["subtitle"], (width // 2, 162), fonts["title_en"], accent
    )
    draw.line(((60, 184), (width - 60, 184)), fill=INK, width=1)


def draw_sun(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    radius = 13
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(*color, 160))
    for angle in range(0, 360, 30):
        radians = math.radians(angle)
        draw.line(
            (
                (x + math.cos(radians) * 17, y + math.sin(radians) * 17),
                (x + math.cos(radians) * 24, y + math.sin(radians) * 24),
            ),
            fill=color,
            width=2,
        )


def draw_waves(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    for index in range(3):
        wave_y = y - 6 + index * 7
        draw.arc((x - 29, wave_y - 5, x + 29, wave_y + 5), 0, 180, fill=color, width=2)


def draw_palm(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    draw.line(((x, y), (x + 5, y - 42)), fill=color, width=3)
    for angle in range(-70, 80, 35):
        radians = math.radians(angle - 90)
        draw.line(
            ((x + 5, y - 42), (x + 5 + math.cos(radians) * 18, y - 42 + math.sin(radians) * 8)),
            fill=color,
            width=2,
        )


def draw_wind(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    points = [(x + offset, y + math.sin(offset / 6) * 6) for offset in range(0, 42, 2)]
    draw.line(points, fill=color, width=2)


def draw_dashed(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    color: tuple[int, int, int],
) -> None:
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1:
        return
    ux, uy = dx / length, dy / length
    position = 0.0
    segment = True
    rng = random.Random(7)
    while position < length:
        segment_length = min(12 if segment else 8, length - position)
        if segment:
            jitter_x, jitter_y = rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2)
            draw.line(
                (
                    (x1 + ux * position + jitter_x, y1 + uy * position + jitter_y),
                    (
                        x1 + ux * (position + segment_length) + jitter_x,
                        y1 + uy * (position + segment_length) + jitter_y,
                    ),
                ),
                fill=color,
                width=2,
            )
        position += segment_length
        segment = not segment


def text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> float:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0]


def wrap_line(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int
) -> list[str]:
    if not text:
        return [""]

    if " " in text.strip():
        lines: list[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}" if current else word
            if current and text_width(draw, candidate, font) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
            if text_width(draw, current, font) > max_width:
                fragments = wrap_line(draw, current.replace(" ", "\u00a0"), font, max_width)
                lines.extend(fragment.replace("\u00a0", " ") for fragment in fragments[:-1])
                current = fragments[-1].replace("\u00a0", " ")
        if current or not lines:
            lines.append(current)
        return lines

    lines: list[str] = []
    current = ""
    for character in text:
        candidate = current + character
        if current and text_width(draw, candidate, font) > max_width:
            lines.append(current.rstrip())
            current = character.lstrip()
        else:
            current = candidate
    if current or not lines:
        lines.append(current.rstrip())
    return lines


def wrapped_body(
    draw: ImageDraw.ImageDraw,
    body: Iterable[str],
    font: ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    result: list[str] = []
    for line in body:
        result.extend(wrap_line(draw, line, font, max_width))
    return result


def font_size(font: ImageFont.ImageFont, default: int) -> int:
    return int(getattr(font, "size", default))


def pretty_name(filename: str) -> str:
    stem = Path(filename).stem
    parts = stem.split("_")
    if parts and parts[0].isdigit():
        parts = parts[1:]
    return " ".join(parts) if parts else stem


def auto_layout(count: int, width: int, height: int) -> tuple[list[tuple[int, int]], list[str], int]:
    top, bottom = 235, height - 70
    band = (bottom - top) / count
    centers: list[tuple[int, int]] = []
    sides: list[str] = []
    for index in range(count):
        side = "L" if index % 2 == 0 else "R"
        centers.append((185 if side == "L" else width - 225, int(top + band * (index + 0.5))))
        sides.append(side)
    target_width = max(140, min(260, int(band * 0.6)))
    return centers, sides, target_width


def draw_s_layout(
    canvas: Image.Image,
    photos: list[dict[str, Any]],
    width: int,
    height: int,
    fonts: dict[str, ImageFont.ImageFont],
    metadata: dict[str, str],
    accent: tuple[int, int, int],
) -> None:
    draw = ImageDraw.Draw(canvas)
    draw_header(draw, width, fonts, metadata, accent)
    centers, sides, target_width = auto_layout(len(photos), width, height)

    for index in range(len(photos) - 1):
        draw_dashed(draw, centers[index], centers[index + 1], accent)
        midpoint = (
            (centers[index][0] + centers[index + 1][0]) // 2,
            (centers[index][1] + centers[index + 1][1]) // 2,
        )
        (draw_waves if index == 0 else draw_palm)(draw, midpoint[0], midpoint[1], accent)

    draw_sun(draw, centers[0][0], centers[0][1] - 200, accent)
    draw_wind(draw, centers[-1][0], centers[-1][1] + 200, accent)

    for index, (photo, center, side) in enumerate(zip(photos, centers, sides), start=1):
        image, shadow = load_photo(
            photo["path"], target_width, angle=photo["angle"], crop=photo.get("crop")
        )
        paste_centered(canvas, image, shadow, center)

        text_x = 370 if side == "L" else 60
        available_width = width - text_x - 60 if side == "L" else center[0] - text_x - target_width // 2
        available_width = max(220, available_width)
        body_lines = wrapped_body(draw, photo["body"], fonts["body"], available_width)
        title_size = font_size(fonts["block_t"], 30)
        body_size = font_size(fonts["body"], 23)
        tag_size = font_size(fonts["tag"], 19)
        block_height = int(title_size * 1.5) + len(body_lines) * int(body_size * 1.5)
        if photo["tag"]:
            block_height += int(tag_size * 1.5) + 10
        y = center[1] - block_height // 2

        title_lines = wrap_line(draw, photo["title"], fonts["block_t"], available_width)
        for title_line in title_lines[:2]:
            draw.text((text_x, y), title_line, font=fonts["block_t"], fill=accent, anchor="lm")
            y += int(title_size * 1.35)
        y += 4
        for body_line in body_lines[:5]:
            draw.text((text_x, y), body_line, font=fonts["body"], fill=INK, anchor="lm")
            y += int(body_size * 1.5)
        if photo["tag"]:
            y += 6
            tag_lines = wrap_line(draw, photo["tag"], fonts["tag"], available_width)
            draw.text((text_x, y), tag_lines[0], font=fonts["tag"], fill=GRAY, anchor="lm")

        offset_x = int(target_width * 0.52) + 12
        offset_y = int(target_width * 0.72) + 8
        number_x = center[0] - offset_x if side == "L" else center[0] + offset_x
        number_y = center[1] - offset_y
        draw.ellipse(
            (number_x - 18, number_y - 18, number_x + 18, number_y + 18),
            fill=BG,
            outline=accent,
            width=3,
        )
        draw_centered(draw, str(index), (number_x, number_y + 1), fonts["num"], accent)

    draw_centered(draw, metadata["footer"], (width // 2, height - 34), fonts["small"], GRAY)


def draw_checklist_layout(
    canvas: Image.Image,
    photos: list[dict[str, Any]],
    width: int,
    height: int,
    fonts: dict[str, ImageFont.ImageFont],
    metadata: dict[str, str],
    accent: tuple[int, int, int],
) -> None:
    draw = ImageDraw.Draw(canvas)
    draw_header(draw, width, fonts, metadata, accent)
    top, bottom = 235, height - 70
    columns = 2
    rows = math.ceil(len(photos) / columns)
    gap = 30
    cell_width = (width - 120 - gap) // columns
    cell_height = (bottom - top - gap * (rows - 1)) // rows
    card_height = max(100, int(cell_height * 0.55))
    card_width = cell_width - 20

    for index, photo in enumerate(photos):
        row, column = divmod(index, columns)
        cell_x = 60 + column * (cell_width + gap)
        cell_y = top + row * (cell_height + gap)
        card, shadow = load_photo_card(
            photo["path"], card_width, card_height, crop=photo.get("crop")
        )
        image_x = cell_x + (cell_width - card.width) // 2
        image_y = cell_y + 8
        canvas.paste(
            shadow,
            (
                image_x - shadow.width // 2 + card.width // 2 + 6,
                image_y - shadow.height // 2 + card.height // 2 + 6,
            ),
            shadow,
        )
        canvas.paste(card, (image_x, image_y), card)

        box_x, box_y, box_size = cell_x + 8, cell_y + card_height + 58, 24
        draw.rectangle(
            (box_x, box_y, box_x + box_size, box_y + box_size), outline=accent, width=3
        )
        draw.line(
            (
                (box_x + 6, box_y + box_size // 2),
                (box_x + 11, box_y + box_size - 5),
                (box_x + box_size - 4, box_y + 5),
            ),
            fill=accent,
            width=3,
        )
        title_width = cell_width - box_size - 34
        title = wrap_line(draw, photo["title"], fonts["block_t"], title_width)[0]
        draw.text(
            (box_x + box_size + 10, box_y + box_size - 3),
            title,
            font=fonts["block_t"],
            fill=accent,
            anchor="lb",
        )
        y = box_y + box_size + 16
        body_lines = wrapped_body(draw, photo["body"], fonts["body"], cell_width - 16)
        body_line_limit = 3 if rows <= 2 else 2
        for body_line in body_lines[:body_line_limit]:
            draw.text((cell_x + 8, y), body_line, font=fonts["body"], fill=INK, anchor="lm")
            y += int(font_size(fonts["body"], 23) * 1.5)
        if photo["tag"]:
            y += 4
            tag = wrap_line(draw, photo["tag"], fonts["tag"], cell_width - 16)[0]
            draw.text((cell_x + 8, y), tag, font=fonts["tag"], fill=GRAY, anchor="lm")

    draw_centered(draw, metadata["footer"], (width // 2, height - 34), fonts["small"], GRAY)


def normalize_body(value: Any, filename: str) -> list[str]:
    if value is None:
        return ["（待补充文案）"]
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value or ["（待补充文案）"]
    raise ValueError(f"{filename} 的 body 必须是字符串或字符串数组")


def safe_photo_path(root: Path, filename: str) -> Path:
    candidate = Path(filename)
    if candidate.is_absolute():
        raise ValueError(f"照片路径不能是绝对路径: {filename}")
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"照片路径不能离开素材目录: {filename}") from exc
    if not resolved.is_file():
        raise ValueError(f"照片文件不存在: {filename}")
    return resolved


def load_config(root: Path, config_path: str | None = None) -> dict[str, Any]:
    path = Path(config_path).expanduser().resolve() if config_path else root / "captions.json"
    if not path.exists():
        if config_path:
            raise ValueError(f"文案配置不存在: {path}")
        print("[info] 未找到 captions.json，使用文件名和占位文案")
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取文案配置: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("文案配置顶层必须是 JSON 对象")
    print(f"[ok] 已读取文案配置: {path}")
    return value


def discover_images(root: Path, output: Path) -> list[Path]:
    extensions = {".jpg", ".jpeg", ".png", ".webp"}
    if HEIF_ENABLED:
        extensions.update({".heic", ".heif"})
    else:
        heif_files = [path for path in root.iterdir() if path.suffix.lower() in {".heic", ".heif"}]
        if heif_files:
            print("[warn] 检测到 HEIC/HEIF；安装 pillow-heif 后才能读取", file=sys.stderr)
    images: list[Path] = []
    for path in root.iterdir():
        if (
            not path.is_file()
            or path.suffix.lower() not in extensions
            or path.resolve() == output.resolve()
        ):
            continue
        if path.suffix.lower() == ".png":
            try:
                with Image.open(path) as image:
                    if image.info.get("journal-generator") == "1":
                        continue
            except OSError:
                pass
        images.append(path)
    return sorted(images, key=lambda path: path.name.casefold())


def build_photos(root: Path, images: list[Path], config: dict[str, Any]) -> list[dict[str, Any]]:
    configured = config.get("photos")
    if configured is not None and not isinstance(configured, list):
        raise ValueError("captions.json 的 photos 必须是数组")
    if configured:
        photos: list[dict[str, Any]] = []
        for index, item in enumerate(configured, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"photos 第 {index} 项必须是对象")
            filename = item.get("file")
            if not isinstance(filename, str) or not filename.strip():
                raise ValueError(f"photos 第 {index} 项缺少有效 file")
            path = safe_photo_path(root, filename)
            photos.append(
                {
                    "path": path,
                    "angle": float(item.get("angle", 0)),
                    "title": str(item.get("title") or pretty_name(filename)),
                    "body": normalize_body(item.get("body"), filename),
                    "tag": str(item.get("tag") or ""),
                    "crop": validate_crop(item.get("crop")),
                }
            )
        return photos
    return [
        {
            "path": path,
            "angle": 0.0,
            "title": pretty_name(path.name),
            "body": ["（待补充文案）"],
            "tag": "",
            "crop": None,
        }
        for path in images
    ]


def parser() -> argparse.ArgumentParser:
    argument_parser = argparse.ArgumentParser(description="生成双版式杂志风照片手账")
    argument_parser.add_argument("--dir", required=True, help="用户提供的素材目录")
    argument_parser.add_argument("--out", help="输出 PNG 路径；默认 <素材目录>/手账.png")
    argument_parser.add_argument(
        "--config", help="Agent 自动生成或用户提供的 JSON 文案配置"
    )
    argument_parser.add_argument("--layout", type=parse_layout, help="S 或 checklist")
    argument_parser.add_argument("--title", help="主标题")
    argument_parser.add_argument("--subtitle", help="装饰性副标题")
    argument_parser.add_argument("--date", help="刊头日期")
    argument_parser.add_argument("--vol", help="期号")
    argument_parser.add_argument("--ratio", choices=("3:4", "9:16"), default="3:4")
    argument_parser.add_argument("--accent", type=parse_hex_color, default=DEFAULT_ACCENT)
    argument_parser.add_argument("--header", help="左上角小字")
    argument_parser.add_argument("--font-cn", help="中文无衬线字体文件")
    argument_parser.add_argument("--font-serif", help="中文衬线字体文件")
    argument_parser.add_argument("--font-en", help="英文字体文件")
    argument_parser.add_argument("--font-hand", help="数字手写字体文件")
    argument_parser.add_argument("--seed", type=int, default=7, help="纹理随机种子")
    return argument_parser


def main() -> int:
    args = parser().parse_args()
    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        print(f"[error] 素材目录不存在: {root}", file=sys.stderr)
        return 2

    output = Path(args.out).expanduser().resolve() if args.out else root / "手账.png"
    try:
        config = load_config(root, args.config)
        images = discover_images(root, output)
        if not images:
            raise ValueError(f"素材目录中没有受支持的图片: {root}")
        photos = build_photos(root, images, config)
        if not photos:
            raise ValueError("没有可用于生成手账的照片")

        layout = args.layout or parse_layout(str(config.get("layout", "S")))
        if len(photos) > (8 if layout == "S" else 6):
            print("[warn] 照片较多，建议减少照片或使用 9:16 比例以避免拥挤", file=sys.stderr)

        vol = args.vol or str(config.get("vol") or "VOL.01")
        metadata = {
            "title": args.title or str(config.get("title") or pretty_name(root.name)),
            "subtitle": args.subtitle or str(config.get("subtitle") or f"JOURNAL {vol}"),
            "date": args.date or str(config.get("date") or dt.date.today().strftime("%Y.%m.%d")),
            "vol": vol,
            "header": args.header or str(config.get("header") or "我的照片手账"),
            "footer": str(
                config.get("footer")
                or ("— 未完待续 —" if layout == "S" else "— 想抄就抄走 —")
            ),
        }
        width, height = (1080, 1440) if args.ratio == "3:4" else (1080, 1920)
        fonts = build_fonts(args)
        canvas = make_background(width, height, args.seed)
        if layout == "checklist":
            draw_checklist_layout(canvas, photos, width, height, fonts, metadata, args.accent)
        else:
            draw_s_layout(canvas, photos, width, height, fonts, metadata, args.accent)

        output.parent.mkdir(parents=True, exist_ok=True)
        png_info = PngInfo()
        png_info.add_text("journal-generator", "1")
        canvas.convert("RGB").save(
            output, format="PNG", optimize=True, pnginfo=png_info
        )
    except (OSError, ValueError, TypeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 2

    print(f"[done] 已保存: {output} ({len(photos)} 张照片, {width}x{height}, 版式={layout})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
