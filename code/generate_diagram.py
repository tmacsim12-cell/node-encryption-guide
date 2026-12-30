#!/usr/bin/env python3
"""
generate_diagram.py — строит учебные схемы луковой маршрутизации (onion routing)
в формате SVG и, если установлен rsvg-convert, конвертирует их в PNG.

Запуск:
    python3 code/generate_diagram.py

Результат (папка images/):
    onion-routing-diagram.en.svg / .png   — техническая схема (EN)
    onion-routing-diagram.ru.svg / .png   — техническая схема (RU)
    onion-routing-illustration.svg / .png — обложка-иллюстрация

Скрипт использует только стандартную библиотеку Python.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
IMAGES.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Палитра
# ---------------------------------------------------------------------------

BG0, BG1, BG2 = "#070c18", "#0c1428", "#111c36"
TEXT = "#e8eefb"
MUTED = "#8fa2c4"
DIM = "#5d6f92"
CYAN = "#22d3ee"     # слой Guard
VIOLET = "#a78bfa"   # слой Middle
ORANGE = "#fb923c"   # слой Exit
BLUE = "#60a5fa"     # Alice
GREEN = "#34d399"    # Bob / открытый текст
AMBER = "#fbbf24"
CARD = "#101a31"
CARD_STROKE = "#223152"
FONT = "Liberation Sans, DejaVu Sans, Arial, sans-serif"

LAYER_COLORS = {"guard": CYAN, "middle": VIOLET, "exit": ORANGE}


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x: float, y: float, s: str, size: float = 14, fill: str = TEXT,
        anchor: str = "start", weight: str = "normal",
        opacity: float = 1.0, spacing: float | None = None) -> str:
    extra = f' letter-spacing="{spacing}"' if spacing is not None else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" opacity="{opacity}"'
            f'{extra}>{esc(s)}</text>')


# ---------------------------------------------------------------------------
# Общие элементы
# ---------------------------------------------------------------------------

def defs(extra: str = "") -> str:
    return f"""
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{BG1}"/>
    <stop offset="1" stop-color="{BG0}"/>
  </linearGradient>
  <radialGradient id="glowCyan" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.35"/>
    <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glowViolet" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.35"/>
    <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glowOrange" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0.35"/>
    <stop offset="100%" stop-color="{ORANGE}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glowBlue" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{BLUE}" stop-opacity="0.32"/>
    <stop offset="100%" stop-color="{BLUE}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glowGreen" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{GREEN}" stop-opacity="0.32"/>
    <stop offset="100%" stop-color="{GREEN}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="titleGrad" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="{CYAN}"/>
    <stop offset="50%" stop-color="{VIOLET}"/>
    <stop offset="100%" stop-color="{ORANGE}"/>
  </linearGradient>
  <filter id="soft" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="7"/>
  </filter>
{extra}
</defs>"""


def background(w: int, h: int) -> str:
    dots = []
    for gx in range(40, w, 40):
        for gy in range(40, h, 40):
            dots.append(f'<circle cx="{gx}" cy="{gy}" r="0.9" fill="#2a3a5f" opacity="0.35"/>')
    return (f'<rect width="{w}" height="{h}" fill="url(#bg)"/>'
            + "".join(dots)
            + f'<rect x="0" y="0" width="{w}" height="{h}" fill="none" stroke="{CARD_STROKE}" stroke-width="2"/>')


def relay_icon(cx: float, cy: float, color: str, glow_id: str, scale: float = 1.0) -> str:
    """Иконка серверной стойки (релей)."""
    w, h = 76 * scale, 94 * scale
    x, y = cx - w / 2, cy - h / 2
    out = [f'<ellipse cx="{cx}" cy="{cy}" rx="{120 * scale}" ry="{95 * scale}" fill="url(#{glow_id})"/>']
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{13 * scale}" '
               f'fill="#0c1730" stroke="{color}" stroke-width="{2.4 * scale}"/>')
    for i in range(3):
        sy = y + (14 + i * 25) * scale
        out.append(f'<rect x="{x + 10 * scale}" y="{sy}" width="{w - 20 * scale}" '
                   f'height="{16 * scale}" rx="{5 * scale}" fill="{color}" fill-opacity="0.14" '
                   f'stroke="{color}" stroke-opacity="0.55" stroke-width="{1.1 * scale}"/>')
        out.append(f'<circle cx="{x + 20 * scale}" cy="{sy + 8 * scale}" r="{2.8 * scale}" fill="{color}"/>')
        out.append(f'<rect x="{x + 29 * scale}" y="{sy + 5.5 * scale}" width="{(w - 46 * scale)}" '
                   f'height="{5 * scale}" rx="{2.5 * scale}" fill="{color}" opacity="0.45"/>')
    # «ножки» стойки
    out.append(f'<rect x="{cx - 20 * scale}" y="{y + h}" width="{40 * scale}" height="{5 * scale}" rx="2" fill="{color}" opacity="0.6"/>')
    return "".join(out)


def laptop_icon(cx: float, cy: float, color: str, glow_id: str, scale: float = 1.0) -> str:
    """Иконка ноутбука (отправитель / получатель)."""
    sw, sh = 112 * scale, 72 * scale
    x, y = cx - sw / 2, cy - sh / 2 - 6 * scale
    out = [f'<ellipse cx="{cx}" cy="{cy}" rx="{115 * scale}" ry="{90 * scale}" fill="url(#{glow_id})"/>']
    out.append(f'<rect x="{x}" y="{y}" width="{sw}" height="{sh}" rx="{8 * scale}" '
               f'fill="#0c1730" stroke="{color}" stroke-width="{2.4 * scale}"/>')
    out.append(f'<rect x="{x + 8 * scale}" y="{y + 8 * scale}" width="{sw - 16 * scale}" '
               f'height="{sh - 16 * scale}" rx="{4 * scale}" fill="{color}" fill-opacity="0.10"/>')
    # строчки «кода» на экране
    for i, frac in enumerate((0.55, 0.75, 0.4)):
        ly = y + (20 + i * 13) * scale
        out.append(f'<rect x="{x + 15 * scale}" y="{ly}" width="{(sw - 30 * scale) * frac}" '
                   f'height="{5 * scale}" rx="2.5" fill="{color}" opacity="0.55"/>')
    # клавиатура
    out.append(f'<rect x="{cx - 72 * scale}" y="{y + sh + 4 * scale}" width="{144 * scale}" '
               f'height="{11 * scale}" rx="{5 * scale}" fill="#152340" stroke="{color}" '
               f'stroke-width="{2 * scale}"/>')
    return "".join(out)


def onion_capsule(cx: float, cy: float, layers: list[tuple[str, str]], message: str,
                  scale: float = 1.0, plain_color: str = GREEN) -> str:
    """
    Рисует «луковицу»: вложенные капсулы-слои (снаружи внутрь) и сообщение в центре.
    layers: [(цвет, подпись), ...] от внешнего слоя к внутреннему.
    """
    out: list[str] = []
    k = len(layers)
    if k == 0:
        w, h = 214 * scale, 58 * scale
        out.append(f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
                   f'rx="{16 * scale:.1f}" fill="{plain_color}" fill-opacity="0.14" stroke="{plain_color}" '
                   f'stroke-width="{2.2 * scale:.1f}"/>')
        out.append(txt(cx, cy + 5 * scale, message, 15.5 * scale, "#d1fae5", "middle", "bold"))
        return "".join(out)

    for i, (color, label) in enumerate(layers):
        w = (250 - 50 * i) * scale
        h = (150 - 38 * i) * scale
        x, y = cx - w / 2, cy - h / 2
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                   f'rx="{(22 - 3 * i) * scale:.1f}" fill="{color}" fill-opacity="0.10" '
                   f'stroke="{color}" stroke-width="{2.6 * scale:.1f}"/>')
        out.append(txt(x + 13 * scale, y + 17 * scale, label, 11.5 * scale, color,
                       "start", "bold", spacing=0.4))

    # Внутренняя «таблетка» с сообщением
    inner_w = (250 - 50 * (k - 1)) * scale
    inner_h = (150 - 38 * (k - 1)) * scale
    mw = max(inner_w - 48 * scale, 96 * scale)
    mh = max(min(inner_h - 58 * scale, 44 * scale), 30 * scale)
    mw = min(mw, inner_w - 40 * scale)
    mcy = cy + (11 if k >= 2 else 12) * scale
    out.append(f'<rect x="{cx - mw / 2:.1f}" y="{mcy - mh / 2:.1f}" width="{mw:.1f}" height="{mh:.1f}" '
               f'rx="{mh / 2:.1f}" fill="{plain_color}" fill-opacity="0.16" stroke="{plain_color}" '
               f'stroke-width="{1.8 * scale:.1f}"/>')
    out.append(txt(cx, mcy + 4.6 * scale, message, 12.5 * scale, "#d1fae5", "middle", "bold"))
    return "".join(out)


def arrow(x1: float, y1: float, x2: float, y2: float, color: str = MUTED,
          width: float = 2.2, dash: str | None = None) -> str:
    """Стрелка с наконечником (рисуем вручную, без marker — надёжнее в rsvg)."""
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    head = 11
    hx, hy = x2, y2
    bx, by = x2 - head * math.cos(ang), y2 - head * math.sin(ang)
    px, py = -math.sin(ang), math.cos(ang)
    l1 = (bx + px * 6, by + py * 6)
    l2 = (bx - px * 6, by - py * 6)
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round"{d}/>'
            f'<polygon points="{hx:.1f},{hy:.1f} {l1[0]:.1f},{l1[1]:.1f} {l2[0]:.1f},{l2[1]:.1f}" fill="{color}"/>')


# ---------------------------------------------------------------------------
# Техническая схема (EN / RU)
# ---------------------------------------------------------------------------

def technical_diagram(lang: str) -> str:
    W, H = 1600, 1070
    en = lang == "en"
    centers = [186, 493, 800, 1107, 1414]
    card_w, card_top, card_bot = 292, 264, 652

    if en:
        title = "Onion routing: how encryption travels through nodes"
        subtitle = ("Each relay peels exactly one layer of encryption, learns only the next hop, "
                    "and forwards the rest.")
        msg = "Hi, Bob!"
        layer_labels = {"guard": "for Guard", "middle": "for Middle", "exit": "for Exit"}
        stages = [
            dict(name="ALICE", role="SENDER", color=BLUE, kind="laptop", layers=["guard", "middle", "exit"],
                 lines=["Wraps message in 3 layers:", "Guard → Middle → Exit", "Knows: full route + message",
                        "Relays see only one hop each"]),
            dict(name="GUARD", role="RELAY 1 / 3", color=CYAN, kind="relay", layers=["middle", "exit"],
                 lines=["Peels outer layer (cyan)", "Learns: next hop = Middle", "Knows: previous = Alice",
                        "Hides: Exit, Bob, message"]),
            dict(name="MIDDLE", role="RELAY 2 / 3", color=VIOLET, kind="relay", layers=["exit"],
                 lines=["Peels layer 2 (violet)", "Learns: next hop = Exit", "Knows: previous = Guard",
                        "Hides: Alice, Bob, message"]),
            dict(name="EXIT", role="RELAY 3 / 3", color=ORANGE, kind="relay", layers=[],
                 lines=["Peels final layer (orange)", "Sees: «Hi, Bob!» + Bob", "Knows: previous = Middle",
                        "Hides: Alice"]),
            dict(name="BOB", role="RECEIVER", color=GREEN, kind="laptop", layers=[],
                 lines=["Gets «Hi, Bob!» from Exit", "Thinks sender = Exit", "Alice stays hidden"]),
        ]
        box_titles = ["Packet on the wire", "Who knows what", "Why it works"]
        box_a = [
            ("chips", [("ephemeral key · 32 B", "#38bdf8"), ("nonce · 12 B", AMBER),
                       ("inner layer + 16 B tag", VIOLET)]),
            ("text", "One relay receives this whole block, removes its own layer and forwards the rest.", MUTED),
            ("nested", None),
            ("text", "Nested structure (outside → inside):", DIM),
        ]
        box_b_rows = [
            (CYAN, "Guard", "prev Alice → next Middle", "does NOT know: Exit, Bob, message"),
            (VIOLET, "Middle", "prev Guard → next Exit", "does NOT know: Alice, Bob, message"),
            (ORANGE, "Exit", "prev Middle → next Bob", "sees message; does NOT know: Alice"),
        ]
        box_b_footer = "No single relay sees both Alice and Bob."
        box_c = [
            "Each layer is addressed to one relay.",
            "Only that relay's private key (X25519) opens it.",
            "ChaCha20-Poly1305 (AEAD) detects tampering.",
            "A relay learns only: prev hop, next hop, its layer.",
            "Real Tor adds certificates, 3-hop circuits, guards.",
        ]
        legend = [("cyan = Guard's layer", CYAN), ("violet = Middle's layer", VIOLET),
                  ("orange = Exit's layer", ORANGE), ("green = plaintext", GREEN)]
    else:
        title = "Луковая маршрутизация: как шифрование идёт через узлы"
        subtitle = ("Каждый релей снимает ровно один слой шифрования, узнаёт только следующий шаг "
                    "и передаёт остаток дальше.")
        msg = "Привет, Боб!"
        layer_labels = {"guard": "для Guard", "middle": "для Middle", "exit": "для Exit"}
        stages = [
            dict(name="ALICE", role="ОТПРАВИТЕЛЬ", color=BLUE, kind="laptop", layers=["guard", "middle", "exit"],
                 lines=["Оборачивает текст в 3 слоя:", "Guard → Middle → Exit", "Знает: маршрут и текст",
                        "Релеи видят только шаг"]),
            dict(name="GUARD", role="РЕЛЕЙ 1 / 3", color=CYAN, kind="relay", layers=["middle", "exit"],
                 lines=["Снимает слой Guard (cyan)", "Узнаёт: дальше → Middle", "Знает: пришло от Alice",
                        "Скрыто: Exit, Bob, текст"]),
            dict(name="MIDDLE", role="РЕЛЕЙ 2 / 3", color=VIOLET, kind="relay", layers=["exit"],
                 lines=["Снимает слой Middle (violet)", "Узнаёт: дальше → Exit", "Знает: пришло от Guard",
                        "Скрыто: Alice, Bob, текст"]),
            dict(name="EXIT", role="РЕЛЕЙ 3 / 3", color=ORANGE, kind="relay", layers=[],
                 lines=["Снимает слой Exit (orange)", "Видит: «Привет, Боб!» и Bob", "Знает: пришло от Middle",
                        "Скрыто: Alice"]),
            dict(name="BOB", role="ПОЛУЧАТЕЛЬ", color=GREEN, kind="laptop", layers=[],
                 lines=["Получает текст от Exit", "Думает, что отправил Exit", "Alice остаётся скрытой"]),
        ]
        box_titles = ["Пакет в сети", "Кто что знает", "Почему это работает"]
        box_a = [
            ("chips", [("одноразовый ключ · 32 Б", "#38bdf8"), ("nonce · 12 Б", AMBER),
                       ("вложенный слой + тег 16 Б", VIOLET)]),
            ("text", "Релей получает весь этот блок, снимает свой слой и передаёт остаток дальше.", MUTED),
            ("nested", None),
            ("text", "Вложенность (снаружи → внутрь):", DIM),
        ]
        box_b_rows = [
            (CYAN, "Guard", "было: Alice → дальше: Middle", "не знает: Exit, Bob, текст"),
            (VIOLET, "Middle", "было: Guard → дальше: Exit", "не знает: Alice, Bob, текст"),
            (ORANGE, "Exit", "было: Middle → дальше: Bob", "видит текст; не знает: Alice"),
        ]
        box_b_footer = "Ни один релей не видит Alice и Bob одновременно."
        box_c = [
            "Каждый слой адресован одному релею.",
            "Открыть его может только приватный ключ (X25519).",
            "ChaCha20-Poly1305 (AEAD) замечает подмену.",
            "Релей узнаёт лишь: откуда, куда, свой слой.",
            "В настоящем Tor есть сертификаты и guard-узлы.",
        ]
        legend = [("cyan = слой Guard", CYAN), ("violet = слой Middle", VIOLET),
                  ("orange = слой Exit", ORANGE), ("green = открытый текст", GREEN)]

    p: list[str] = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="{FONT}">')
    p.append(defs())
    p.append(background(W, H))

    # Заголовок
    p.append(txt(40, 60, title, 31, TEXT, "start", "bold"))
    p.append(txt(40, 90, subtitle, 15, MUTED))

    # Легенда справа вверху
    lx = 1100
    for i, (label, color) in enumerate(legend):
        col = i % 2
        row = i // 2
        x = lx + col * 245
        y = 52 + row * 24
        p.append(f'<circle cx="{x}" cy="{y - 4}" r="5" fill="{color}"/>')
        p.append(txt(x + 12, y, label, 12.5, MUTED))

    # Иконки и стрелки
    icon_y = 186
    glow_map = {"guard": ("glowCyan", CYAN), "middle": ("glowViolet", VIOLET),
                "exit": ("glowOrange", ORANGE), "alice": ("glowBlue", BLUE), "bob": ("glowGreen", GREEN)}
    colors5 = [BLUE, CYAN, VIOLET, ORANGE, GREEN]
    for i, cx in enumerate(centers):
        if i in (0, 4):
            gid = "glowBlue" if i == 0 else "glowGreen"
            p.append(laptop_icon(cx, icon_y, colors5[i], gid, 1.0))
        else:
            gid = ["glowCyan", "glowViolet", "glowOrange"][i - 1]
            p.append(relay_icon(cx, icon_y, colors5[i], gid, 1.0))
        if i < 4:
            arrow(cx + 78, icon_y, centers[i + 1] - 78, icon_y, "#3f5580", 2.4)
            # точка «пакета» на стрелке
            mx = (cx + 78 + centers[i + 1] - 78) / 2
            p.append(f'<circle cx="{mx}" cy="{icon_y}" r="4" fill="{colors5[i]}" opacity="0.9"/>')

    # Карточки стадий
    for i, (cx, st) in enumerate(zip(centers, stages)):
        x = cx - card_w / 2
        color = st["color"]
        p.append(f'<rect x="{x}" y="{card_top}" width="{card_w}" height="{card_bot - card_top}" rx="18" '
                 f'fill="{CARD}" fill-opacity="0.92" stroke="{CARD_STROKE}" stroke-width="1.5"/>')
        p.append(f'<rect x="{x + 18}" y="{card_top}" width="{card_w - 36}" height="4" rx="2" fill="{color}"/>')
        p.append(txt(x + 18, card_top + 32, st["name"], 16, color, "start", "bold", spacing=1.0))
        p.append(txt(x + card_w - 18, card_top + 32, st["role"], 11, DIM, "end", "bold", spacing=1.2))

        layers = [(LAYER_COLORS[key], layer_labels[key]) for key in st["layers"]]
        p.append(onion_capsule(cx, 432, layers, msg, 0.95))

        ly = 558
        for line in st["lines"]:
            p.append(f'<circle cx="{x + 22}" cy="{ly - 4}" r="2.4" fill="{color}"/>')
            p.append(txt(x + 32, ly, line, 12.6, TEXT if "Knows" in line or "Знает" in line else "#c7d4ec"))
            ly += 22

    # Нижние информационные блоки
    by0, by1 = 676, 1020
    bw = 493
    bx = [40, 553, 1066]
    for j in range(3):
        p.append(f'<rect x="{bx[j]}" y="{by0}" width="{bw}" height="{by1 - by0}" rx="18" '
                 f'fill="{CARD}" fill-opacity="0.85" stroke="{CARD_STROKE}" stroke-width="1.5"/>')
        p.append(txt(bx[j] + 22, by0 + 34, box_titles[j], 16.5, TEXT, "start", "bold"))
        p.append(f'<line x1="{bx[j] + 22}" y1="{by0 + 48}" x2="{bx[j] + bw - 22}" y2="{by0 + 48}" '
                 f'stroke="{CARD_STROKE}" stroke-width="1.2"/>')

    # Блок A: строение пакета
    x0 = bx[0] + 22
    y = by0 + 78
    chips_x = x0
    chip_y = y
    for label, color in box_a[0][1]:
        cw = 10 + len(label) * 6.3 + 12
        if chips_x + cw > bx[0] + bw - 20:
            chips_x = x0
            chip_y += 32
        p.append(f'<rect x="{chips_x:.1f}" y="{chip_y - 16}" width="{cw:.1f}" height="25" rx="8" '
                 f'fill="{color}" fill-opacity="0.12" stroke="{color}" stroke-width="1.3"/>')
        p.append(txt(chips_x + 11, chip_y + 1, label, 11.5, color, "start", "bold"))
        chips_x += cw + 8
    y = chip_y + 34
    # текст описания (возможно, в две строки)
    desc = box_a[1][1]
    if len(desc) > 64:
        cut = desc.rfind(" ", 0, 62)
        p.append(txt(x0, y, desc[:cut], 12.6, MUTED))
        p.append(txt(x0, y + 19, desc[cut + 1:], 12.6, MUTED))
        y += 36
    else:
        p.append(txt(x0, y, desc, 12.6, MUTED))
        y += 20
    # вложенная структура
    y += 12
    segs = [("G(", CYAN), ("M(", VIOLET), ("E(", ORANGE), (" message ", GREEN),
            (")", ORANGE), (")", VIOLET), (")", CYAN)]
    spans = "".join(f'<tspan fill="{c}">{esc(s)}</tspan>' for s, c in segs)
    p.append(f'<text x="{x0 + 4}" y="{y}" font-size="19" font-weight="bold" '
             f'font-family="Liberation Mono, DejaVu Sans Mono, monospace">{spans}</text>')
    y += 26
    p.append(txt(x0, y, box_a[3][1], 12, DIM))

    # Блок B: кто что знает
    x0 = bx[1] + 22
    y = by0 + 82
    for color, name, flow, hides in box_b_rows:
        p.append(f'<circle cx="{x0 + 4}" cy="{y - 4}" r="5" fill="{color}"/>')
        p.append(txt(x0 + 16, y, name, 13.5, color, "start", "bold"))
        p.append(txt(x0 + 86, y, flow, 12.4, TEXT))
        p.append(txt(x0 + 16, y + 18, hides, 11.8, MUTED))
        y += 50
    p.append(f'<line x1="{bx[1] + 22}" y1="{y - 14}" x2="{bx[1] + bw - 22}" y2="{y - 14}" '
             f'stroke="{CARD_STROKE}" stroke-width="1.2"/>')
    p.append(txt(bx[1] + 22, y + 12, box_b_footer, 13, GREEN, "start", "bold"))

    # Блок C: почему работает
    x0 = bx[2] + 22
    y = by0 + 82
    for line in box_c:
        p.append(f'<circle cx="{x0 + 4}" cy="{y - 4}" r="2.8" fill="{VIOLET}"/>')
        if len(line) > 56:
            cut = line.rfind(" ", 0, 54)
            p.append(txt(x0 + 16, y, line[:cut], 12.4, "#c7d4ec"))
            p.append(txt(x0 + 16, y + 18, line[cut + 1:], 12.4, "#c7d4ec"))
            y += 40
        else:
            p.append(txt(x0 + 16, y, line, 12.4, "#c7d4ec"))
            y += 28

    p.append("</svg>")
    return "".join(p)


# ---------------------------------------------------------------------------
# Обложка-иллюстрация
# ---------------------------------------------------------------------------

def cover_illustration() -> str:
    W, H = 1600, 900
    centers = [186, 493, 800, 1107, 1414]
    p: list[str] = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="{FONT}">')
    p.append(defs(f'''
  <radialGradient id="halo" cx="50%" cy="42%" r="55%">
    <stop offset="0%" stop-color="#1b2b52" stop-opacity="0.9"/>
    <stop offset="100%" stop-color="{BG0}" stop-opacity="0"/>
  </radialGradient>'''))
    p.append(background(W, H))
    p.append(f'<rect width="{W}" height="{H}" fill="url(#halo)"/>')
    # декоративные кольца «лука» на фоне
    for r, op in ((330, 0.10), (430, 0.07), (530, 0.05), (630, 0.035)):
        p.append(f'<circle cx="800" cy="470" r="{r}" fill="none" stroke="{VIOLET if r == 330 else "#3b4f7c"}" '
                 f'stroke-width="2" opacity="{op}"/>')

    # Заголовок
    p.append(txt(800, 92, "ONION ROUTING", 62, "url(#titleGrad)", "middle", "bold", spacing=6))
    p.append(txt(800, 130, "How encrypted data travels through relay nodes — one layer per node", 18, "#a9bce0", "middle"))
    p.append(txt(800, 158, "Шифрование через узлы: каждый релей снимает только свой слой", 15, DIM, "middle"))

    icon_y = 300
    names = [("ALICE", "sender", BLUE, "glowBlue", "laptop"),
             ("GUARD", "relay 1 / 3", CYAN, "glowCyan", "relay"),
             ("MIDDLE", "relay 2 / 3", VIOLET, "glowViolet", "relay"),
             ("EXIT", "relay 3 / 3", ORANGE, "glowOrange", "relay"),
             ("BOB", "receiver", GREEN, "glowGreen", "laptop")]
    for i, (cx, (name, role, color, gid, kind)) in enumerate(zip(centers, names)):
        if kind == "laptop":
            p.append(laptop_icon(cx, icon_y, color, gid, 1.0))
        else:
            p.append(relay_icon(cx, icon_y, color, gid, 1.0))
        p.append(txt(cx, 398, name, 20, color, "middle", "bold", spacing=1.5))
        p.append(txt(cx, 419, role.upper(), 11.5, DIM, "middle", "bold", spacing=1.4))
        if i < 4:
            arrow(cx + 78, icon_y, centers[i + 1] - 78, icon_y, "#42588a", 2.6)

    # «Луковицы» под станциями
    msg = "Hi, Bob!"
    layer_keys = [["guard", "middle", "exit"], ["middle", "exit"], ["exit"], [], []]
    caps_y = 585
    cap_scale = 1.12
    under = ["3 layers · 3 слоя", "2 layers · 2 слоя", "1 layer · 1 слой",
             "plaintext · открытый текст", "delivered · доставлено"]
    for i, cx in enumerate(centers):
        layers = [(LAYER_COLORS[k], "for " + k.capitalize()) for k in layer_keys[i]]
        p.append(onion_capsule(cx, caps_y, layers, msg, cap_scale))
        p.append(txt(cx, 745, under[i], 14.5, MUTED, "middle"))
        if i < 4:
            # маленькие стрелки между луковицами
            ax1 = cx + 165 * cap_scale
            ax2 = centers[i + 1] - 165 * cap_scale
            if ax2 - ax1 > 12:
                arrow(ax1, caps_y, ax2, caps_y, "#42588a", 2.0)

    # Нижняя плашка с главной мыслью
    p.append(f'<rect x="230" y="790" width="1140" height="62" rx="18" fill="{CARD}" fill-opacity="0.9" '
             f'stroke="{CARD_STROKE}" stroke-width="1.5"/>')
    p.append(txt(800, 816, "Each relay peels exactly one layer and learns only the next hop.", 16.5, TEXT, "middle", "bold"))
    p.append(txt(800, 838, "Каждый релей снимает ровно один слой и узнаёт только следующий шаг.", 13.5, MUTED, "middle"))

    # Подпись-технологии
    p.append(txt(800, 880, "X25519 key exchange  ·  ChaCha20-Poly1305 AEAD  ·  layered encryption  ·  educational model",
                 11.5, DIM, "middle", spacing=0.4))
    p.append("</svg>")
    return "".join(p)


# ---------------------------------------------------------------------------
# Сборка
# ---------------------------------------------------------------------------

def render_png(svg_path: Path, png_path: Path, width: int) -> bool:
    tool = shutil.which("rsvg-convert")
    if not tool:
        print(f"  ! rsvg-convert не найден — пропускаю {png_path.name} (SVG готов)")
        return False
    subprocess.run([tool, "-w", str(width), "-o", str(png_path), str(svg_path)], check=True)
    return True


def main() -> None:
    jobs = [
        ("onion-routing-diagram.en.svg", technical_diagram("en"), 2000),
        ("onion-routing-diagram.ru.svg", technical_diagram("ru"), 2000),
        ("onion-routing-illustration.svg", cover_illustration(), 2000),
    ]
    for svg_name, svg, png_width in jobs:
        svg_path = IMAGES / svg_name
        svg_path.write_text(svg, encoding="utf-8")
        png_path = svg_path.with_suffix(".png")
        ok = render_png(svg_path, png_path, png_width)
        print(f"  + {svg_name}" + (f" -> {png_path.name}" if ok else ""))


if __name__ == "__main__":
    print("Генерация схем в", IMAGES)
    main()
