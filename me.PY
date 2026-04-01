#!/usr/bin/env python3
"""
بوت تلغرام لتصميم واجهات التقارير الجامعية - نسخة مُصلحة مع دعم كامل للخطوط العربية
University Report Cover Page Designer Bot - Full Arabic Font Support
"""

import os
import io
import math
import random
import logging
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import requests

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    ARABIC_SUPPORT = True
except ImportError:
    ARABIC_SUPPORT = False
    logging.warning("arabic_reshaper/python-bidi not installed. Arabic text may not render correctly.")

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, ContextTypes, filters
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = "8752694542:AAHNZsd-ztDmjJ7epj_P3iy08kzXe762RSg"

(SELECT_DEPT, GET_STUDENT_NAME, GET_SUBJECT, GET_DOCTOR, GET_DATE, CONFIRM) = range(6)

DEPARTMENTS = {
    "هندسة مدنية": {
        "primary": (52, 73, 55),
        "secondary": (141, 153, 82),
        "accent": (230, 162, 58),
        "light": (240, 238, 232),
        "bg": (235, 233, 226),
        "en_name": "Civil Engineering",
        "abbr": "CE",
        "icon_shapes": "civil",
        "style": "diagonal_blocks"
    },
    "هندسة كهربائية": {
        "primary": (20, 30, 70),
        "secondary": (0, 120, 210),
        "accent": (255, 200, 0),
        "light": (230, 240, 255),
        "bg": (240, 245, 255),
        "en_name": "Electrical Engineering",
        "abbr": "EE",
        "icon_shapes": "electrical",
        "style": "circuit_dark"
    },
    "هندسة ميكانيكية": {
        "primary": (40, 40, 40),
        "secondary": (180, 60, 30),
        "accent": (255, 160, 0),
        "light": (245, 240, 235),
        "bg": (238, 235, 230),
        "en_name": "Mechanical Engineering",
        "abbr": "ME",
        "icon_shapes": "mechanical",
        "style": "industrial"
    },
    "هندسة حاسبات": {
        "primary": (15, 20, 40),
        "secondary": (0, 180, 150),
        "accent": (120, 80, 255),
        "light": (230, 240, 245),
        "bg": (235, 242, 248),
        "en_name": "Computer Engineering",
        "abbr": "CoE",
        "icon_shapes": "computer",
        "style": "tech_dark"
    },
    "هندسة معمارية": {
        "primary": (90, 70, 50),
        "secondary": (180, 140, 90),
        "accent": (220, 80, 60),
        "light": (250, 245, 235),
        "bg": (248, 243, 233),
        "en_name": "Architectural Engineering",
        "abbr": "AE",
        "icon_shapes": "architectural",
        "style": "blueprint_warm"
    },
    "هندسة كيميائية": {
        "primary": (0, 80, 100),
        "secondary": (0, 160, 170),
        "accent": (180, 220, 50),
        "light": (230, 248, 250),
        "bg": (225, 245, 248),
        "en_name": "Chemical Engineering",
        "abbr": "ChE",
        "icon_shapes": "chemical",
        "style": "molecular"
    },
}

ARABIC_FONT_URLS = {
    "bold":     "https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Bold.ttf",
    "regular":  "https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Regular.ttf",
    "semibold": "https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Bold.ttf",
    "light":    "https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Regular.ttf",
    "extrabold":"https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Bold.ttf",
}

ARABIC_FONT_URLS_ALT = {
    "bold":     "https://github.com/google/fonts/raw/main/ofl/notonaskharabic/NotoNaskhArabic-Bold.ttf",
    "regular":  "https://github.com/google/fonts/raw/main/ofl/notonaskharabic/NotoNaskhArabic-Regular.ttf",
    "semibold": "https://github.com/google/fonts/raw/main/ofl/notonaskharabic/NotoNaskhArabic-Medium.ttf",
    "light":    "https://github.com/google/fonts/raw/main/ofl/notonaskharabic/NotoNaskhArabic-Regular.ttf",
    "extrabold":"https://github.com/google/fonts/raw/main/ofl/notonaskharabic/NotoNaskhArabic-Bold.ttf",
}

SYSTEM_ARABIC_FONTS = [
    "/usr/share/fonts/truetype/fonts-arabeyes/ae_AlMateen.ttf",
    "/usr/share/fonts/truetype/fonts-arabeyes/ae_Furat.ttf",
    "/usr/share/fonts/truetype/arabeyes/ae_AlMateen.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoNaskhArabic-Regular.otf",
    "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    "/nix/store/*/share/fonts/truetype/amiri/Amiri-Regular.ttf",
]

FONT_CACHE = {}
_font_path_cache = {}


def _find_system_arabic_font() -> str | None:
    import glob
    for pattern in SYSTEM_ARABIC_FONTS:
        if "*" in pattern:
            matches = glob.glob(pattern)
            if matches:
                return matches[0]
        elif os.path.exists(pattern):
            return pattern
    return None


def download_arabic_font(name: str) -> str | None:
    if name in _font_path_cache:
        return _font_path_cache[name]

    os.makedirs("/tmp/fonts_arabic", exist_ok=True)
    amiri_path = f"/tmp/fonts_arabic/amiri_{name}.ttf"
    noto_path = f"/tmp/fonts_arabic/noto_{name}.ttf"

    if os.path.exists(amiri_path):
        _font_path_cache[name] = amiri_path
        return amiri_path
    if os.path.exists(noto_path):
        _font_path_cache[name] = noto_path
        return noto_path

    try:
        r = requests.get(ARABIC_FONT_URLS[name], timeout=20)
        r.raise_for_status()
        if len(r.content) > 50000:
            with open(amiri_path, "wb") as f:
                f.write(r.content)
            logger.info(f"✅ Amiri font downloaded: {name}")
            _font_path_cache[name] = amiri_path
            return amiri_path
    except Exception as e:
        logger.warning(f"⚠️ Amiri font download failed ({name}): {e}")

    try:
        r = requests.get(ARABIC_FONT_URLS_ALT[name], timeout=20)
        r.raise_for_status()
        if len(r.content) > 50000:
            with open(noto_path, "wb") as f:
                f.write(r.content)
            logger.info(f"✅ Noto Naskh Arabic font downloaded: {name}")
            _font_path_cache[name] = noto_path
            return noto_path
    except Exception as e:
        logger.warning(f"⚠️ Noto font download failed ({name}): {e}")

    sys_path = _find_system_arabic_font()
    if sys_path:
        logger.info(f"✅ Using system Arabic font: {sys_path}")
        _font_path_cache[name] = sys_path
        return sys_path

    logger.error(f"❌ No Arabic font found for: {name}")
    _font_path_cache[name] = None
    return None


def get_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    key = f"{name}_{size}"
    if key in FONT_CACHE:
        return FONT_CACHE[key]

    path = download_arabic_font(name)
    if path and os.path.exists(path):
        try:
            font = ImageFont.truetype(path, size)
            FONT_CACHE[key] = font
            return font
        except Exception as e:
            logger.warning(f"⚠️ Failed to load font {path}: {e}")

    for fallback in [
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        if os.path.exists(fallback):
            try:
                font = ImageFont.truetype(fallback, size)
                FONT_CACHE[key] = font
                return font
            except Exception:
                continue

    FONT_CACHE[key] = ImageFont.load_default()
    return FONT_CACHE[key]


def reshape_arabic(text: str) -> str:
    if not ARABIC_SUPPORT:
        return text
    try:
        reshaped = arabic_reshaper.reshape(text)
        bidi_text = get_display(reshaped)
        return bidi_text
    except Exception as e:
        logger.warning(f"Arabic reshape failed: {e}")
        return text


def blend(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def draw_text_centered(draw, text, y, font, color, width, shadow=None):
    text = reshape_arabic(text)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = (width - tw) // 2
    if shadow:
        draw.text((x + shadow[0], y + shadow[1]), text, font=font, fill=shadow[2])
    draw.text((x, y), text, font=font, fill=color)
    return bbox[3] - bbox[1]


def wrap_arabic(text, font, draw, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        test_reshaped = reshape_arabic(test)
        bb = draw.textbbox((0, 0), test_reshaped, font=font)
        if bb[2] - bb[0] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [text]


def draw_text_rtl(draw, text, x_right, y, font, color, shadow_offset=None, shadow_color=None):
    text = reshape_arabic(text)
    if shadow_offset and shadow_color:
        draw.text(
            (x_right + shadow_offset[0], y + shadow_offset[1]),
            text, font=font, fill=shadow_color, anchor="ra"
        )
    draw.text((x_right, y), text, font=font, fill=color, anchor="ra")


def get_text_width(draw, text, font):
    text = reshape_arabic(text)
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0]


def get_text_height(draw, text, font):
    text = reshape_arabic(text)
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[3] - bb[1]


def draw_text_left(draw, text, x, y, font, color, shadow_offset=None, shadow_color=None):
    if shadow_offset and shadow_color:
        draw.text((x + shadow_offset[0], y + shadow_offset[1]), text, font=font, fill=shadow_color)
    draw.text((x, y), text, font=font, fill=color)


def draw_civil_icons(img_layer, dept):
    draw = ImageDraw.Draw(img_layer, "RGBA")
    c1 = (*dept["secondary"], 70)
    c2 = (*dept["accent"], 55)
    c3 = (*dept["primary"], 45)
    draw_ruler(draw, 480, 180, 160, 35, -30, c1, c2)
    draw_gear(draw, 540, 340, 52, 10, c1)
    draw_gear(draw, 490, 400, 32, 8, c2)
    draw_bridge(draw, 397, 370, 160, c3, c2)
    draw_molecule_nodes(draw, 120, 430, c1, 3)
    draw_gear(draw, 80, 250, 35, 7, c2)
    draw_gear(draw, 130, 280, 22, 6, c1)


def draw_ruler(draw, cx, cy, length, height, angle_deg, body_color, mark_color):
    angle = math.radians(angle_deg)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    hw = length / 2
    hh = height / 2
    corners = [
        (cx + (-hw) * cos_a - (-hh) * sin_a, cy + (-hw) * sin_a + (-hh) * cos_a),
        (cx + hw * cos_a - (-hh) * sin_a,    cy + hw * sin_a + (-hh) * cos_a),
        (cx + hw * cos_a - hh * sin_a,        cy + hw * sin_a + hh * cos_a),
        (cx + (-hw) * cos_a - hh * sin_a,    cy + (-hw) * sin_a + hh * cos_a),
    ]
    draw.polygon(corners, outline=body_color, width=2)
    for i in range(1, 9):
        t = -hw + i * (length / 9)
        bx = cx + t * cos_a
        by = cy + t * sin_a
        mark_len = hh * 0.6 if i % 3 != 0 else hh
        draw.line([
            (bx - mark_len * sin_a, by + mark_len * cos_a),
            (bx + mark_len * sin_a, by - mark_len * cos_a)
        ], fill=mark_color, width=1)


def draw_gear(draw, cx, cy, r, teeth, color):
    points = []
    for i in range(teeth * 4):
        angle = (i / (teeth * 4)) * 2 * math.pi
        outer = r if i % 4 < 2 else r * 0.75
        points.append((cx + outer * math.cos(angle), cy + outer * math.sin(angle)))
    draw.polygon(points, outline=color, width=2)
    draw.ellipse([(cx - r * 0.35, cy - r * 0.35), (cx + r * 0.35, cy + r * 0.35)],
                 outline=color, width=2)


def draw_bridge(draw, cx, cy, span, deck_color, truss_color):
    half = span // 2
    deck_y = cy + 20
    draw.line([(cx - half, deck_y), (cx + half, deck_y)], fill=deck_color, width=3)
    h = 40
    for x in [cx - half, cx, cx + half]:
        draw.line([(x, deck_y), (x, deck_y + h)], fill=deck_color, width=3)
    num = 4
    step = span / num
    for i in range(num):
        x1 = cx - half + i * step
        x2 = x1 + step
        xm = (x1 + x2) / 2
        draw.line([(x1, deck_y), (xm, deck_y - 35)], fill=truss_color, width=2)
        draw.line([(xm, deck_y - 35), (x2, deck_y)], fill=truss_color, width=2)


def draw_molecule_nodes(draw, cx, cy, color, n):
    r_ring = 50
    positions = [(cx, cy)]
    for i in range(n):
        angle = (i / n) * 2 * math.pi
        positions.append((cx + r_ring * math.cos(angle), cy + r_ring * math.sin(angle)))
    for i in range(1, len(positions)):
        draw.line([positions[0], positions[i]], fill=color, width=1)
    for px, py in positions:
        rr = 8 if (px, py) == (cx, cy) else 5
        draw.ellipse([(px - rr, py - rr), (px + rr, py + rr)], outline=color, width=2)


def draw_electrical_icons(img_layer, dept):
    draw = ImageDraw.Draw(img_layer, "RGBA")
    c1 = (*dept["secondary"], 65)
    c2 = (*dept["accent"], 55)
    draw_circuit_board(draw, 450, 200, c1, c2)
    draw_circuit_board(draw, 150, 380, c1, c2)
    draw_lightning(draw, 500, 380, 60, c2)
    draw_resistor(draw, 200, 230, c1)


def draw_circuit_board(draw, cx, cy, line_color, node_color):
    segs = [
        (cx, cy, cx + 60, cy), (cx + 60, cy, cx + 60, cy - 40),
        (cx + 60, cy - 40, cx + 100, cy - 40),
        (cx, cy, cx, cy + 50), (cx, cy + 50, cx - 50, cy + 50),
        (cx + 60, cy, cx + 60, cy + 40), (cx + 60, cy + 40, cx + 30, cy + 40),
    ]
    for x1, y1, x2, y2 in segs:
        draw.line([(x1, y1), (x2, y2)], fill=line_color, width=2)
    nodes = [(cx, cy), (cx + 60, cy), (cx, cy + 50), (cx + 100, cy - 40)]
    for nx, ny in nodes:
        draw.ellipse([(nx - 5, ny - 5), (nx + 5, ny + 5)], fill=node_color)


def draw_lightning(draw, cx, cy, size, color):
    pts = [
        (cx + size * 0.2, cy - size * 0.5),
        (cx - size * 0.1, cy),
        (cx + size * 0.15, cy),
        (cx - size * 0.2, cy + size * 0.5),
        (cx + size * 0.05, cy + size * 0.05),
        (cx + size * 0.3, cy + size * 0.05),
    ]
    draw.polygon(pts, outline=color, width=2)


def draw_resistor(draw, cx, cy, color):
    draw.line([(cx - 50, cy), (cx - 20, cy)], fill=color, width=2)
    draw.rectangle([(cx - 20, cy - 12), (cx + 20, cy + 12)], outline=color, width=2)
    draw.line([(cx + 20, cy), (cx + 50, cy)], fill=color, width=2)


def draw_mechanical_icons(img_layer, dept):
    draw = ImageDraw.Draw(img_layer, "RGBA")
    c1 = (*dept["secondary"], 65)
    c2 = (*dept["accent"], 60)
    draw_gear(draw, 520, 250, 75, 12, c1)
    draw_gear(draw, 430, 295, 48, 10, c2)
    draw_gear(draw, 570, 340, 40, 9, c1)
    draw_wrench(draw, 150, 300, c2)
    draw_gear(draw, 100, 420, 45, 9, c1)


def draw_wrench(draw, cx, cy, color):
    draw.line([(cx, cy), (cx + 80, cy + 60)], fill=color, width=6)
    for r in [20, 14]:
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], outline=color, width=2)
    ex, ey = cx + 80, cy + 60
    draw.ellipse([(ex - 14, ey - 14), (ex + 14, ey + 14)], outline=color, width=2)


def draw_computer_icons(img_layer, dept):
    draw = ImageDraw.Draw(img_layer, "RGBA")
    c1 = (*dept["secondary"], 65)
    c2 = (*dept["accent"], 55)
    draw_binary_text(draw, 80, 180, c1)
    draw_binary_text(draw, 500, 420, c1)
    draw_network_nodes(draw, 500, 220, c1, c2)
    draw_monitor(draw, 120, 380, c2)


def draw_binary_text(draw, x, y, color):
    font = get_font("light", 15)
    bits = ["10110101", "01001101", "11010010", "00111010"]
    for i, b in enumerate(bits):
        draw.text((x, y + i * 22), b, font=font, fill=color)


def draw_network_nodes(draw, cx, cy, line_color, node_color):
    nodes = [(cx, cy), (cx - 70, cy - 50), (cx + 70, cy - 40),
             (cx - 50, cy + 60), (cx + 60, cy + 55), (cx, cy - 90)]
    edges = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 5), (2, 5), (1, 2)]
    for i, j in edges:
        draw.line([nodes[i], nodes[j]], fill=line_color, width=1)
    for i, (nx, ny) in enumerate(nodes):
        r = 9 if i == 0 else 6
        draw.ellipse([(nx - r, ny - r), (nx + r, ny + r)], outline=node_color, width=2)


def draw_monitor(draw, cx, cy, color):
    draw.rectangle([(cx - 50, cy - 35), (cx + 50, cy + 30)], outline=color, width=2)
    draw.line([(cx - 20, cy + 30), (cx + 20, cy + 30)], fill=color, width=2)
    draw.line([(cx, cy + 30), (cx, cy + 45)], fill=color, width=2)
    draw.line([(cx - 25, cy + 45), (cx + 25, cy + 45)], fill=color, width=2)
    font = get_font("light", 12)
    draw.text((cx - 20, cy - 15), ">_", font=font, fill=color)


def draw_architectural_icons(img_layer, dept):
    draw = ImageDraw.Draw(img_layer, "RGBA")
    c1 = (*dept["secondary"], 65)
    c2 = (*dept["accent"], 55)
    draw_building(draw, 480, 250, c1, c2)
    draw_arch(draw, 150, 350, 80, c1)
    draw_blueprint_grid(draw, 500, 420, c2)
    draw_triangle_ruler(draw, 120, 220, c1)


def draw_building(draw, cx, cy, wall_color, accent_color):
    floors, floor_h, floor_w = 5, 28, 90
    for f in range(floors):
        y1 = cy - f * floor_h
        y2 = y1 - floor_h + 3
        fw = floor_w - f * 5
        draw.rectangle([(cx - fw // 2, y2), (cx + fw // 2, y1)], outline=wall_color, width=2)
    for f in range(floors - 1):
        y_center = cy - f * floor_h - floor_h // 2
        fw = floor_w - f * 5 - 20
        for wx in [-fw // 3, fw // 3]:
            draw.rectangle([(cx + wx - 7, y_center - 7), (cx + wx + 7, y_center + 7)],
                           outline=accent_color, width=1)


def draw_arch(draw, cx, cy, r, color):
    for angle in range(0, 181, 5):
        a = math.radians(angle)
        x = cx + r * math.cos(math.pi - a)
        y = cy - r * math.sin(a)
        draw.ellipse([(x - 2, y - 2), (x + 2, y + 2)], fill=color)
    draw.line([(cx - r, cy), (cx - r, cy + 40)], fill=color, width=2)
    draw.line([(cx + r, cy), (cx + r, cy + 40)], fill=color, width=2)


def draw_blueprint_grid(draw, cx, cy, color):
    size = 70
    for i in range(5):
        draw.line([(cx, cy + i * 14), (cx + size, cy + i * 14)], fill=color, width=1)
    for i in range(6):
        draw.line([(cx + i * 14, cy), (cx + i * 14, cy + size)], fill=color, width=1)


def draw_triangle_ruler(draw, cx, cy, color):
    pts = [(cx, cy - 60), (cx - 50, cy + 30), (cx + 50, cy + 30)]
    draw.polygon(pts, outline=color, width=2)


def draw_chemical_icons(img_layer, dept):
    draw = ImageDraw.Draw(img_layer, "RGBA")
    c1 = (*dept["secondary"], 65)
    c2 = (*dept["accent"], 55)
    draw_molecule_complex(draw, 480, 240, c1, c2)
    draw_test_tube(draw, 150, 280, c1)
    draw_atom(draw, 120, 440, 45, c2)
    draw_molecule_nodes(draw, 530, 420, c1, 4)


def draw_molecule_complex(draw, cx, cy, line_color, node_color):
    atoms = [(cx, cy), (cx + 60, cy - 40), (cx + 60, cy + 40),
             (cx - 60, cy - 40), (cx - 60, cy + 40), (cx, cy - 70)]
    bonds = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 5), (3, 5), (1, 2)]
    for i, j in bonds:
        draw.line([atoms[i], atoms[j]], fill=line_color, width=2)
    for i, (ax, ay) in enumerate(atoms):
        r = 12 if i == 0 else 8
        draw.ellipse([(ax - r, ay - r), (ax + r, ay + r)], outline=node_color, width=2)


def draw_test_tube(draw, cx, cy, color):
    draw.line([(cx - 15, cy - 50), (cx - 15, cy + 30)], fill=color, width=3)
    draw.line([(cx + 15, cy - 50), (cx + 15, cy + 30)], fill=color, width=3)
    draw.arc([(cx - 15, cy + 15), (cx + 15, cy + 45)], 0, 180, fill=color, width=3)
    liq_color = (*color[:3], max(color[3] - 20, 0)) if len(color) > 3 else color
    draw.rectangle([(cx - 12, cy + 10), (cx + 12, cy + 30)], fill=liq_color)
    draw.line([(cx - 20, cy - 50), (cx + 20, cy - 50)], fill=color, width=3)


def draw_atom(draw, cx, cy, r, color):
    draw.ellipse([(cx - 8, cy - 8), (cx + 8, cy + 8)], fill=color)
    for angle_offset in [0, 60, 120]:
        a = math.radians(angle_offset)
        draw.ellipse([(cx + r * math.cos(a) - 5, cy + r * math.sin(a) - 5),
                      (cx + r * math.cos(a) + 5, cy + r * math.sin(a) + 5)],
                     outline=color, width=2)
        draw.ellipse([(cx - r, cy - r // 2), (cx + r, cy + r // 2)],
                     outline=(*color[:3], 80), width=1)


def draw_civil_background(img, dept):
    draw = ImageDraw.Draw(img, "RGBA")
    W, H = img.size
    p, s, a = dept["primary"], dept["secondary"], dept["accent"]
    pts1 = [(0, 80), (180, 80), (130, 450), (0, 450)]
    draw.polygon(pts1, fill=(*p, 255))
    pts2 = [(30, 120), (200, 120), (160, 480), (30, 480)]
    draw.polygon(pts2, fill=(*s, 200))
    pts3 = [(550, 0), (794, 0), (794, 180), (600, 180)]
    draw.polygon(pts3, fill=(*s, 140))
    draw.rectangle([(180, 185), (560, 205)], fill=(*a, 255))
    draw.rectangle([(0, 450), (220, 465)], fill=(*a, 220))
    draw.rectangle([(550, 400), (794, 415)], fill=(*a, 180))
    draw.ellipse([(370, 75), (385, 90)], fill=(80, 150, 200, 200))
    draw.line([(180, 80), (350, 80)], fill=(*a, 200), width=2)
    for i, (rx, ry) in enumerate([(680, 460), (710, 480), (690, 490)]):
        size = 12 - i * 2
        draw.rectangle([(rx, ry), (rx + size, ry + size)], fill=(*a, 120 - i * 30))
    return img


def draw_electrical_background(img, dept):
    draw = ImageDraw.Draw(img, "RGBA")
    W, H = img.size
    p, s, a = dept["primary"], dept["secondary"], dept["accent"]
    draw.rectangle([(0, 0), (W, 300)], fill=(*p, 200))
    random.seed(99)
    for _ in range(15):
        x1 = random.randint(0, W)
        y1 = random.randint(0, H // 2)
        l = random.randint(40, 120)
        draw.line([(x1, y1), (x1 + l, y1)], fill=(*s, 50), width=1)
        draw.line([(x1 + l, y1), (x1 + l, y1 + l // 2)], fill=(*s, 50), width=1)
    draw.rectangle([(0, 290), (W, 296)], fill=(*a, 220))
    draw.rectangle([(480, 0), (794, 160)], fill=(*s, 100))
    draw.rectangle([(0, 440), (300, 550)], fill=(*s, 80))
    return img


def draw_mechanical_background(img, dept):
    draw = ImageDraw.Draw(img, "RGBA")
    W, H = img.size
    p, s, a = dept["primary"], dept["secondary"], dept["accent"]
    draw.rectangle([(0, 0), (W, 120)], fill=(*p, 240))
    pts = [(0, 100), (200, 100), (170, 320), (0, 320)]
    draw.polygon(pts, fill=(*p, 180))
    pts2 = [(0, 300), (140, 300), (110, 500), (0, 500)]
    draw.polygon(pts2, fill=(*s, 120))
    for y in range(130, 280, 18):
        draw.line([(220, y), (794, y)], fill=(*p, 25), width=1)
    draw.rectangle([(0, 118), (W, 124)], fill=(*a, 230))
    draw.rectangle([(0, 500), (W, 505)], fill=(*a, 180))
    draw.rectangle([(600, 0), (794, 220)], fill=(*s, 80))
    return img


def draw_computer_background(img, dept):
    draw = ImageDraw.Draw(img, "RGBA")
    W, H = img.size
    p, s, a = dept["primary"], dept["secondary"], dept["accent"]
    draw.rectangle([(0, 0), (W, H)], fill=(*p, 60))
    for x in range(0, W, 35):
        draw.line([(x, 0), (x, H)], fill=(*s, 20), width=1)
    for y in range(0, H, 35):
        draw.line([(0, y), (W, y)], fill=(*s, 20), width=1)
    pts1 = [(0, 60), (200, 60), (150, 380), (0, 380)]
    draw.polygon(pts1, fill=(*p, 200))
    pts2 = [(600, 0), (794, 0), (794, 250), (640, 250)]
    draw.polygon(pts2, fill=(*s, 100))
    draw.rectangle([(0, 378), (W, 383)], fill=(*s, 200))
    draw.rectangle([(0, 383), (W, 386)], fill=(*a, 150))
    return img


def draw_architectural_background(img, dept):
    draw = ImageDraw.Draw(img, "RGBA")
    W, H = img.size
    p, s, a = dept["primary"], dept["secondary"], dept["accent"]
    for x in range(0, W, 50):
        draw.line([(x, 0), (x, H)], fill=(*s, 30), width=1)
    for y in range(0, H, 50):
        draw.line([(0, y), (W, y)], fill=(*s, 30), width=1)
    pts1 = [(0, 70), (170, 70), (120, 430), (0, 430)]
    draw.polygon(pts1, fill=(*p, 210))
    pts2 = [(620, 0), (794, 0), (794, 200), (660, 200)]
    draw.polygon(pts2, fill=(*s, 150))
    draw.rectangle([(0, 430), (794, 436)], fill=(*s, 230))
    draw.rectangle([(160, 65), (794, 72)], fill=(*a, 200))
    draw.rectangle([(40, 450), (90, 490)], outline=(*a, 150), width=2)
    draw.rectangle([(55, 460), (105, 500)], outline=(*s, 100), width=1)
    return img


def draw_chemical_background(img, dept):
    draw = ImageDraw.Draw(img, "RGBA")
    W, H = img.size
    p, s, a = dept["primary"], dept["secondary"], dept["accent"]
    pts1 = [(0, 50), (200, 50), (160, 420), (0, 420)]
    draw.polygon(pts1, fill=(*p, 200))
    pts2 = [(580, 0), (794, 0), (794, 280), (630, 280)]
    draw.polygon(pts2, fill=(*s, 130))
    for i in range(8):
        y = 100 + i * 60
        draw.arc([(200, y - 30), (400, y + 30)], 0, 180, fill=(*s, 40), width=2)
    draw.rectangle([(0, 420), (W, 426)], fill=(*a, 220))
    draw.rectangle([(0, 426), (W, 430)], fill=(*s, 180))
    return img


def create_cover_page(student_name: str, subject: str, doctor: str,
                      date: str, dept_name: str) -> io.BytesIO:
    W, H = 794, 1123
    dept = DEPARTMENTS[dept_name]

    bg_img = Image.new("RGBA", (W, H), (*dept["bg"], 255))
    draw_bg = {
        "هندسة مدنية":     draw_civil_background,
        "هندسة كهربائية":  draw_electrical_background,
        "هندسة ميكانيكية": draw_mechanical_background,
        "هندسة حاسبات":    draw_computer_background,
        "هندسة معمارية":   draw_architectural_background,
        "هندسة كيميائية":  draw_chemical_background,
    }.get(dept_name, draw_civil_background)
    bg_img = draw_bg(bg_img, dept)

    icon_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_icon = {
        "هندسة مدنية":     draw_civil_icons,
        "هندسة كهربائية":  draw_electrical_icons,
        "هندسة ميكانيكية": draw_mechanical_icons,
        "هندسة حاسبات":    draw_computer_icons,
        "هندسة معمارية":   draw_architectural_icons,
        "هندسة كيميائية":  draw_chemical_icons,
    }.get(dept_name, draw_civil_icons)
    draw_icon(icon_layer, dept)
    bg_img = Image.alpha_composite(bg_img, icon_layer)

    text_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer, "RGBA")

    p = dept["primary"]
    s = dept["secondary"]
    a = dept["accent"]
    dark = (20, 20, 20)

    card_x1, card_y1 = 40, 480
    card_x2, card_y2 = W - 40, H - 40
    card_w = card_x2 - card_x1
    RIGHT_MARGIN = card_x2 - 30

    for i in range(12, 0, -1):
        alpha = int(60 * (i / 12))
        draw.rectangle(
            [(card_x1 + i, card_y1 + i), (card_x2 + i, card_y2 + i)],
            fill=(0, 0, 0, alpha)
        )

    draw.rectangle([(card_x1, card_y1), (card_x2, card_y2)],
                   fill=(255, 255, 255, 245))

    draw.rectangle([(card_x1, card_y1), (card_x1 + 8, card_y2)],
                   fill=(*a, 255))

    # ─── عنوان "تقرير مادة" ───  تصغير: 30 → 24
    font_label = get_font("regular", 24)
    label_text = "تقرير مادة"
    draw_text_rtl(draw, label_text, RIGHT_MARGIN, card_y1 + 25,
                  font_label, (*s, 180))

    # ─── اسم المادة ───  تصغير: 58 → 46
    font_subject = get_font("bold", 46)
    subject_lines = wrap_arabic(subject, font_subject, draw, card_w - 80)
    sy = card_y1 + 62
    for line in subject_lines:
        reshaped_line = reshape_arabic(line)
        tw = get_text_width(draw, line, font_subject)
        th = get_text_height(draw, line, font_subject)
        draw.text((RIGHT_MARGIN - tw + 2, sy + 2), reshaped_line,
                  font=font_subject, fill=(*p, 30))
        draw.text((RIGHT_MARGIN - tw, sy), reshaped_line,
                  font=font_subject, fill=(*p, 255))
        sy += th + 6

    line_y = sy + 12
    draw.rectangle([(card_x1 + 50, line_y), (card_x2 - 50, line_y + 3)],
                   fill=(*a, 255))
    draw.rectangle([(card_x1 + 50, line_y + 5), (card_x2 - 50, line_y + 6)],
                   fill=(*s, 100))

    # ─── اسم الطالب ───  تصغير: label 28→22, name 60→48
    name_section_y = line_y + 18
    font_name_label = get_font("regular", 22)
    draw_text_rtl(draw, "إعداد الطالب", RIGHT_MARGIN, name_section_y,
                  font_name_label, (*s, 200))

    font_name = get_font("bold", 48)
    name_y = name_section_y + 38
    name_lines = wrap_arabic(student_name, font_name, draw, card_w - 80)
    for line in name_lines:
        reshaped_line = reshape_arabic(line)
        tw = get_text_width(draw, line, font_name)
        th = get_text_height(draw, line, font_name)
        draw.text((RIGHT_MARGIN - tw + 3, name_y + 3), reshaped_line,
                  font=font_name, fill=(*p, 35))
        draw.text((RIGHT_MARGIN - tw, name_y), reshaped_line,
                  font=font_name, fill=(*dark, 255))
        name_y += th + 5

    sep2_y = name_y + 15
    draw.rectangle([(card_x1 + 50, sep2_y), (card_x2 - 50, sep2_y + 2)],
                   fill=(*p, 60))

    # ─── صفوف المعلومات ───  تصغير: label 26→21, val 32→26
    info_y = sep2_y + 15
    info_items = [
        ("الدكتور المشرف", doctor),
        ("التاريخ", date),
    ]
    font_info_lbl = get_font("regular", 21)
    font_info_val = get_font("bold", 26)

    for lbl, val in info_items:
        row_h = 72
        draw.rectangle([(card_x1 + 25, info_y),
                        (card_x2 - 25, info_y + row_h)],
                       fill=(*dept["light"][:3], 120))
        draw.rectangle([(card_x1 + 25, info_y),
                        (card_x1 + 31, info_y + row_h)],
                       fill=(*s, 200))

        lbl_text = lbl + "  :"
        draw_text_rtl(draw, lbl_text, card_x2 - 40, info_y + 7,
                      font_info_lbl, (*s, 210))

        val_lines = wrap_arabic(val, font_info_val, draw, card_w - 100)
        vx_y = info_y + 34
        for vl in val_lines:
            reshaped_vl = reshape_arabic(vl)
            th = get_text_height(draw, vl, font_info_val)
            tw = get_text_width(draw, vl, font_info_val)
            draw.text((RIGHT_MARGIN - 40 - tw, vx_y), reshaped_vl,
                      font=font_info_val, fill=(*dark, 255))
            vx_y += th + 2

        info_y += row_h + 10

    # ─── فوتر القسم ───  تصغير: 28 → 23
    footer_y = card_y2 - 68
    draw.rectangle([(card_x1, footer_y), (card_x2, card_y2)],
                   fill=(*p, 240))
    draw.rectangle([(card_x1, footer_y), (card_x2, footer_y + 4)],
                   fill=(*a, 255))

    font_footer = get_font("bold", 23)
    footer_en = dept["en_name"]
    tw = get_text_width(draw, footer_en, font_footer)
    draw.text(((W - tw) // 2, footer_y + 6), footer_en,
              font=font_footer, fill=(255, 255, 255, 230))

    font_footer_ar = get_font("bold", 23)
    footer_ar_text = f"قسم {dept_name}"
    footer_ar_reshaped = reshape_arabic(footer_ar_text)
    tw = get_text_width(draw, footer_ar_text, font_footer_ar)
    draw.text(((W - tw) // 2, footer_y + 34), footer_ar_reshaped,
              font=font_footer_ar, fill=(*a, 255))

    result = Image.alpha_composite(bg_img, text_layer)
    final = Image.new("RGB", (W, H), (255, 255, 255))
    final.paste(result, mask=result.split()[3])

    buf = io.BytesIO()
    final.save(buf, format="PNG", optimize=True, dpi=(150, 150))
    buf.seek(0)
    return buf


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    depts = "  •  ".join([f"{v['abbr']}" for v in DEPARTMENTS.values()])
    await update.message.reply_text(
        "🎓 *مرحباً بك في بوت واجهات التقارير الجامعية*\n\n"
        "أصمّم لك واجهة تقرير احترافية ومميزة لكل قسم هندسي.\n\n"
        f"الأقسام: `{depts}`\n\n"
        "اضغط /new لبدء تصميم واجهة جديدة.",
        parse_mode="Markdown"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    depts = "\n".join([f"  {v['abbr']} — {k}" for k, v in DEPARTMENTS.items()])
    await update.message.reply_text(
        "📋 *كيفية الاستخدام:*\n\n"
        "1. /new ← بدء تصميم جديد\n"
        "2. اختر القسم\n"
        "3. أدخل اسمك الثلاثي أو الرباعي\n"
        "4. أدخل اسم المادة\n"
        "5. أدخل اسم الدكتور\n"
        "6. اختر التاريخ\n"
        "7. ✅ احصل على الواجهة!\n\n"
        f"*الأقسام المتاحة:*\n{depts}\n\n"
        "/cancel للإلغاء في أي وقت.",
        parse_mode="Markdown"
    )


async def new_cover(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    icons = {"هندسة مدنية": "🏗️", "هندسة كهربائية": "⚡",
             "هندسة ميكانيكية": "⚙️", "هندسة حاسبات": "💻",
             "هندسة معمارية": "🏛️", "هندسة كيميائية": "🧪"}
    for dept_name in DEPARTMENTS:
        keyboard.append([InlineKeyboardButton(
            f"{icons.get(dept_name, '🔬')} {dept_name}",
            callback_data=f"dept:{dept_name}"
        )])
    await update.message.reply_text(
        "🏗️ *اختر القسم الهندسي:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return SELECT_DEPT


async def select_dept(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    dept_name = query.data.replace("dept:", "")
    context.user_data["dept"] = dept_name
    await query.edit_message_text(
        f"✅ القسم: *{dept_name}*\n\n"
        "✍️ أدخل *اسمك الثلاثي أو الرباعي* بالكامل:",
        parse_mode="Markdown"
    )
    return GET_STUDENT_NAME


async def get_student_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if len(name) < 5:
        await update.message.reply_text("⚠️ الاسم قصير. أدخل اسمك الثلاثي كاملاً:")
        return GET_STUDENT_NAME
    context.user_data["student_name"] = name
    await update.message.reply_text(
        f"✅ الاسم: *{name}*\n\n📚 أدخل *اسم المادة الدراسية:*",
        parse_mode="Markdown"
    )
    return GET_SUBJECT


async def get_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subject = update.message.text.strip()
    if len(subject) < 3:
        await update.message.reply_text("⚠️ اسم المادة قصير. أعد المحاولة:")
        return GET_SUBJECT
    context.user_data["subject"] = subject
    await update.message.reply_text(
        f"✅ المادة: *{subject}*\n\n👨‍🏫 أدخل *اسم الدكتور المشرف* (مثال: د. محمد أحمد):",
        parse_mode="Markdown"
    )
    return GET_DOCTOR


async def get_doctor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    doctor = update.message.text.strip()
    if len(doctor) < 4:
        await update.message.reply_text("⚠️ اسم الدكتور قصير. أعد الإدخال:")
        return GET_DOCTOR
    context.user_data["doctor"] = doctor
    today = datetime.now().strftime("%Y/%m/%d")
    keyboard = [
        [InlineKeyboardButton(f"📅 اليوم: {today}", callback_data=f"date:{today}")],
        [InlineKeyboardButton("✏️ إدخال تاريخ يدوياً", callback_data="date:manual")],
    ]
    await update.message.reply_text(
        f"✅ الدكتور: *{doctor}*\n\n📅 اختر *التاريخ:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return GET_DATE


async def get_date_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    val = query.data.replace("date:", "")
    if val == "manual":
        await query.edit_message_text("✏️ أدخل التاريخ (مثال: 2025/06/15):")
        return GET_DATE
    context.user_data["date"] = val
    return await show_confirmation(query.message, context, edit=True)


async def get_date_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["date"] = update.message.text.strip()
    return await show_confirmation(update.message, context, edit=False)


async def show_confirmation(message, context, edit=False):
    d = context.user_data
    summary = (
        f"📋 *مراجعة المعلومات:*\n\n"
        f"🏛️ *القسم:* {d['dept']}\n"
        f"👤 *الاسم:* {d['student_name']}\n"
        f"📚 *المادة:* {d['subject']}\n"
        f"👨‍🏫 *الدكتور:* {d['doctor']}\n"
        f"📅 *التاريخ:* {d['date']}\n\n"
        "هل المعلومات صحيحة؟"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ صحيحة، أنشئ الواجهة!", callback_data="confirm:yes")],
        [InlineKeyboardButton("🔄 إعادة البدء", callback_data="confirm:no")],
    ])
    if edit:
        await message.edit_text(summary, reply_markup=kb, parse_mode="Markdown")
    else:
        await message.reply_text(summary, reply_markup=kb, parse_mode="Markdown")
    return CONFIRM


async def confirm_and_generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "confirm:no":
        await query.edit_message_text("🔄 تم الإلغاء. اضغط /new لبدء من جديد.")
        return ConversationHandler.END

    await query.edit_message_text("⏳ جارٍ إنشاء الواجهة...")
    try:
        d = context.user_data
        buf = create_cover_page(
            student_name=d["student_name"],
            subject=d["subject"],
            doctor=d["doctor"],
            date=d["date"],
            dept_name=d["dept"],
        )
        icons = {"هندسة مدنية": "🏗️", "هندسة كهربائية": "⚡",
                 "هندسة ميكانيكية": "⚙️", "هندسة حاسبات": "💻",
                 "هندسة معمارية": "🏛️", "هندسة كيميائية": "🧪"}
        caption = (
            f"✅ *واجهة تقريرك جاهزة!*\n\n"
            f"{icons.get(d['dept'], '🎓')} *{d['dept']}*\n"
            f"👤 {d['student_name']}\n"
            f"📚 {d['subject']}\n\n"
            "اضغط /new لتصميم واجهة جديدة 🎓"
        )
        await query.message.reply_photo(photo=buf, caption=caption, parse_mode="Markdown")
        await query.message.delete()
    except Exception as e:
        logger.error(f"Generation error: {e}", exc_info=True)
        await query.edit_message_text(f"❌ حدث خطأ: {str(e)}\nحاول مرة أخرى /new")
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ تم الإلغاء. /new للبدء من جديد.",
                                    reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⚠️ اضغط /start للبدء أو /new لتصميم واجهة.")


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    conv = ConversationHandler(
        entry_points=[CommandHandler("new", new_cover)],
        states={
            SELECT_DEPT:      [CallbackQueryHandler(select_dept, pattern="^dept:")],
            GET_STUDENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_student_name)],
            GET_SUBJECT:      [MessageHandler(filters.TEXT & ~filters.COMMAND, get_subject)],
            GET_DOCTOR:       [MessageHandler(filters.TEXT & ~filters.COMMAND, get_doctor)],
            GET_DATE: [
                CallbackQueryHandler(get_date_callback, pattern="^date:"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_date_text),
            ],
            CONFIRM: [CallbackQueryHandler(confirm_and_generate, pattern="^confirm:")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(conv)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown))
    print("🤖 البوت يعمل...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()