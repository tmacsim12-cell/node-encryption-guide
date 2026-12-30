#!/usr/bin/env python3
"""
generate_diagram.py — строит учебные схемы луковой маршрутизации (onion routing)
в минималистичном чёрно-белом стиле (без цвета и неона).

Мониторы отправителя и получателя показывают иконку Tor; релеи — серверные стойки.

Запуск:
    python3 code/generate_diagram.py

Результат (папка images/):
    onion-routing-illustration.svg / .png   — обложка-иллюстрация
    onion-routing-diagram.en.svg / .png     — техническая схема (EN)
    onion-routing-diagram.ru.svg / .png     — техническая схема (RU)

Скрипт использует только стандартную библиотеку Python.
PNG экспортируется через rsvg-convert, если он установлен.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
IMAGES.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Палитра: только чёрный, белый и оттенки серого
# ---------------------------------------------------------------------------

BG = "#0a0a0a"
INK = "#f2f2f2"
LIGHT = "#c8c8c8"
GRAY = "#9a9a9a"
MID = "#8a8a8a"
DIM = "#6a6a6a"
FAINT = "#343434"
CARD = "#111111"
CARD_STROKE = "#343434"
GRID = "#1e1e1e"
PANEL = "#121212"

FONT = "Liberation Sans, DejaVu Sans, Arial, sans-serif"
MONO = "Liberation Mono, DejaVu Sans Mono, monospace"

# «Цвета» слоёв заменены тремя оттенками серого + подписями
LAYER_COLORS = {"guard": INK, "middle": LIGHT, "exit": GRAY}
PLAIN = INK


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x: float, y: float, s: str, size: float = 14, fill: str = INK,
        anchor: str = "start", weight: str = "normal",
        opacity: float = 1.0, spacing: float | None = None,
        family: str = FONT) -> str:
    extra = f' letter-spacing="{spacing}"' if spacing is not None else ""
    op = f' opacity="{opacity}"' if opacity < 0.999 else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{extra}{op}>'
            f'{esc(s)}</text>')


# ---------------------------------------------------------------------------
# Общие элементы
# ---------------------------------------------------------------------------

def defs(extra: str = "") -> str:
    return f"""
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#101010"/>
    <stop offset="1" stop-color="{BG}"/>
  </linearGradient>
  <pattern id="dots" width="32" height="32" patternUnits="userSpaceOnUse">
    <circle cx="16" cy="16" r="0.9" fill="{GRID}"/>
  </pattern>
  <linearGradient id="titleGrad" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="{INK}"/>
    <stop offset="60%" stop-color="{INK}"/>
    <stop offset="100%" stop-color="{GRAY}"/>
  </linearGradient>
{extra}
</defs>"""


def background(w: int, h: int, frame_inset: int = 22) -> str:
    out = [f'<rect width="{w}" height="{h}" fill="url(#bg)"/>',
           f'<rect width="{w}" height="{h}" fill="url(#dots)"/>',
           f'<rect x="{frame_inset}" y="{frame_inset}" width="{w - 2 * frame_inset}" '
           f'height="{h - 2 * frame_inset}" rx="18" fill="none" stroke="#282828" stroke-width="1.6"/>']
    for (x, y) in ((frame_inset + 20, frame_inset + 20), (w - frame_inset - 20, frame_inset + 20),
                   (frame_inset + 20, h - frame_inset - 20), (w - frame_inset - 20, h - frame_inset - 20)):
        out.append(f'<path d="M {x - 7} {y} H {x + 7} M {x} {y - 7} V {y + 7}" stroke="#4a4a4a" stroke-width="1.3"/>')
    return "".join(out)


def onion_glyph(cx: float, cy: float, scale: float = 1.0, color: str = INK,
                fill: str = "#0c0c0c") -> str:
    """Иконка лука (Tor) в монохроме."""
    return f'''<g transform="translate({cx:.2f} {cy:.2f}) scale({scale:.3f})" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round">
      <path d="M 0 -22 C 0 -28 2 -32 6 -34" stroke-width="2.4"/>
      <path d="M 6 -34 C 10 -35 12 -32 11 -29 C 8 -29 6 -31 6 -34 Z" fill="{color}" stroke="none" opacity="0.9"/>
      <path d="M 0 -22 C 8 -15 16 -5 16 6 C 16 17 9 24 0 24 C -9 24 -16 17 -16 6 C -16 -5 -8 -15 0 -22 Z" fill="{fill}" stroke-width="2.5"/>
      <path d="M -10.5 0 C -10.5 11 -6 18 0 18 C 6 18 10.5 11 10.5 0" stroke="#cfcfcf" stroke-width="1.6"/>
      <path d="M -5 2 C -5 8 -3 12 0 12 C 3 12 5 8 5 2" stroke="#9a9a9a" stroke-width="1.5"/>
      <path d="M -9 2 C -9 -3 -6 -8 -2 -12" stroke="#7a7a7a" stroke-width="1.4" opacity="0.9"/>
    </g>'''


def tor_monitor(cx: float, cy: float, scale: float = 1.0) -> str:
    """Монитор с иконкой Tor на экране (отправитель / получатель)."""
    s = [f'<g transform="translate({cx:.1f} {cy:.1f}) scale({scale:.3f})">']
    # подставка
    s.append('<rect x="-10" y="40" width="20" height="16" fill="#161616" stroke="#6a6a6a" stroke-width="1.2"/>')
    s.append(f'<rect x="-38" y="55" width="76" height="7" rx="3.5" fill="#161616" stroke="{INK}" stroke-width="1.8"/>')
    # корпус и экран
    s.append(f'<rect x="-76" y="-57" width="152" height="98" rx="9" fill="{PANEL}" stroke="{INK}" stroke-width="2.2"/>')
    s.append('<rect x="-67" y="-48" width="134" height="80" rx="4" fill="#050505" stroke="#2e2e2e" stroke-width="1"/>')
    # иконка Tor и подпись
    s.append(onion_glyph(0, -12, 0.8, INK, "#050505"))
    s.append(txt(0, 22, "tor", 9.5, GRAY, "middle", "bold", spacing=2, family=MONO))
    s.append(f'<circle cx="62" cy="36" r="1.8" fill="{MID}"/>')
    s.append("</g>")
    return "".join(s)


def relay_tower(cx: float, cy: float, index: int, scale: float = 1.0) -> str:
    """Серверная стойка (релей) в линейном стиле."""
    s = [f'<g transform="translate({cx:.1f} {cy:.1f}) scale({scale:.3f})">']
    # крепления
    s.append(f'<rect x="-41" y="-47" width="8" height="12" rx="2" fill="{PANEL}" stroke="{MID}" stroke-width="1.2"/>')
    s.append(f'<rect x="33" y="-47" width="8" height="12" rx="2" fill="{PANEL}" stroke="{MID}" stroke-width="1.2"/>')
    # корпус
    s.append(f'<rect x="-33" y="-57" width="66" height="112" rx="11" fill="{PANEL}" stroke="{INK}" stroke-width="2.2"/>')
    for i in range(3):
        y = -43 + i * 27
        s.append(f'<rect x="-23" y="{y}" width="46" height="19" rx="4" fill="#0c0c0c" stroke="#4d4d4d" stroke-width="1.2"/>')
        led = [INK, LIGHT, GRAY][i]
        s.append(f'<circle cx="-14" cy="{y + 9.5}" r="2.1" fill="{led}"/>')
        s.append(f'<line x1="-6" y1="{y + 6.5}" x2="15" y2="{y + 6.5}" stroke="#6a6a6a" stroke-width="1.4" stroke-linecap="round"/>')
        s.append(f'<line x1="-6" y1="{y + 12}" x2="9" y2="{y + 12}" stroke="#4a4a4a" stroke-width="1.4" stroke-linecap="round"/>')
    s.append('<rect x="-13" y="38" width="26" height="11" rx="2.5" fill="none" stroke="#555" stroke-width="1"/>')
    s.append(txt(0, 46.2, f"0{index}", 7.5, LIGHT, "middle", "bold", spacing=1, family=MONO))
    s.append(f'<rect x="-26" y="55" width="10" height="5" rx="1.5" fill="#161616" stroke="{MID}" stroke-width="1.2"/>')
    s.append(f'<rect x="16" y="55" width="10" height="5" rx="1.5" fill="#161616" stroke="{MID}" stroke-width="1.2"/>')
    s.append("</g>")
    return "".join(s)


def padlock(x: float, y: float, color: str, scale: float = 1.0) -> str:
    """Маленький замок; (x, y) — левый верхний угол тела замка."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({scale:.2f})">'
            f'<rect x="0" y="0" width="7" height="5.4" rx="1" fill="{color}"/>'
            f'<path d="M 1.3 0 v -2.3 a2.2 2.2 0 0 1 4.4 0 v 2.3" fill="none" stroke="{color}" stroke-width="1.3"/>'
            f'</g>')


def onion_capsule(cx: float, cy: float, layers: list[tuple[str, str]], message: str,
                  scale: float = 1.0, plain_color: str = PLAIN) -> str:
    """
    Рисует «луковицу»: вложенные капсулы-слои с замочками и подписями + сообщение.
    layers: [(оттенок, подпись), ...] от внешнего слоя к внутреннему.
    """
    out: list[str] = []
    k = len(layers)
    if k == 0:
        w, h = 218 * scale, 60 * scale
        out.append(f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
                   f'rx="{16 * scale:.1f}" fill="#1a1a1a" stroke="{plain_color}" stroke-width="{2.2 * scale:.1f}"/>')
        out.append(txt(cx, cy + 6 * scale, message, 16 * scale, INK, "middle", "bold"))
        return "".join(out)

    # размеры подобраны так, чтобы подписи слоёв не пересекали рамки
    dims = [(216, 136, 27), (164, 96, 21), (112, 56, 15)]
    for i, (color, label) in enumerate(layers):
        w, h, rx = (d * scale for d in dims[i])
        x, y = cx - w / 2, cy - h / 2
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                   f'rx="{rx:.1f}" fill="#151515" fill-opacity="0.94" stroke="{color}" '
                   f'stroke-width="{(2.5 - 0.2 * i) * scale:.2f}"/>')
        lx, ly = x + 13 * scale, y + 9.5 * scale
        out.append(padlock(lx, ly, color, 0.95 * scale))
        out.append(txt(lx + 11.5 * scale, ly + 5 * scale, label, 9.4 * scale, color,
                       "start", "bold", spacing=0.9, family=MONO))

    # сообщение
    mw, mh = 100 * scale, 30 * scale
    mcy = cy + 8 * scale
    out.append(f'<rect x="{cx - mw / 2:.1f}" y="{mcy - mh / 2:.1f}" width="{mw:.1f}" height="{mh:.1f}" '
               f'rx="{mh / 2:.1f}" fill="#1b1b1b" stroke="{PLAIN}" stroke-width="{2 * scale:.1f}"/>')
    out.append(txt(cx, mcy + 4.6 * scale, message, 12.6 * scale, INK, "middle", "bold", spacing=0.3))
    return "".join(out)


def arrow(x1: float, y1: float, x2: float, y2: float, color: str = MID,
          width: float = 2.0, dash: str | None = None) -> str:
    """Тонкая стрелка с наконечником."""
    ang = math.atan2(y2 - y1, x2 - x1)
    head = 11
    bx, by = x2 - head * math.cos(ang), y2 - head * math.sin(ang)
    px, py = -math.sin(ang), math.cos(ang)
    l1 = (bx + px * 5.5, by + py * 5.5)
    l2 = (bx - px * 5.5, by - py * 5.5)
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round"{d}/>'
            f'<path d="M {l1[0]:.1f} {l1[1]:.1f} L {x2:.1f} {y2:.1f} L {l2[0]:.1f} {l2[1]:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>')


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
        layer_labels = {"guard": "for GUARD", "middle": "for MIDDLE", "exit": "for EXIT"}
        stages = [
            dict(name="ALICE", tag="SENDER", color=INK, kind="monitor", layers=["guard", "middle", "exit"],
                 lines=["Wraps message in 3 layers:", "Guard → Middle → Exit", "Knows: full route + message",
                        "Relays see only one hop each"]),
            dict(name="GUARD", tag="RELAY 1 / 3", color=INK, kind="relay", layers=["middle", "exit"],
                 lines=["Peels outer layer (layer 1)", "Learns: next hop = Middle", "Knows: previous = Alice",
                        "Hides: Exit, Bob, message"]),
            dict(name="MIDDLE", tag="RELAY 2 / 3", color=LIGHT, kind="relay", layers=["exit"],
                 lines=["Peels layer 2 (middle)", "Learns: next hop = Exit", "Knows: previous = Guard",
                        "Hides: Alice, Bob, message"]),
            dict(name="EXIT", tag="RELAY 3 / 3", color=GRAY, kind="relay", layers=[],
                 lines=["Peels final layer (layer 3)", "Sees: «Hi, Bob!» + Bob", "Knows: previous = Middle",
                        "Hides: Alice"]),
            dict(name="BOB", tag="RECEIVER", color=INK, kind="monitor", layers=[],
                 lines=["Gets «Hi, Bob!» from Exit", "Thinks sender = Exit", "Alice stays hidden"]),
        ]
        box_titles = ["Packet on the wire", "Who knows what", "Why it works"]
        chips = [("ephemeral key · 32 B", INK), ("nonce · 12 B", LIGHT), ("inner layer + 16 B tag", GRAY)]
        wire_desc = "One relay receives this whole block, removes its own layer and forwards the rest."
        nested_caption = "Nested structure (outside → inside):"
        nested_msg = " message "
        box_b_rows = [
            (INK, "Guard", "prev Alice → next Middle", "does NOT know: Exit, Bob, message"),
            (LIGHT, "Middle", "prev Guard → next Exit", "does NOT know: Alice, Bob, message"),
            (GRAY, "Exit", "prev Middle → next Bob", "sees message; does NOT know: Alice"),
        ]
        box_b_footer = "No single relay sees both Alice and Bob."
        box_c = [
            "Each layer is addressed to one relay.",
            "Only that relay's private key (X25519) opens it.",
            "ChaCha20-Poly1305 (AEAD) detects tampering.",
            "A relay learns only: prev hop, next hop, its layer.",
            "Real Tor adds certificates, 3-hop circuits, guards.",
        ]
        legend = [("layer 1 = Guard", INK), ("layer 2 = Middle", LIGHT),
                  ("layer 3 = Exit", GRAY), ("outline = plaintext", INK)]
        roles = ["SENDER", "RELAY 1/3", "RELAY 2/3", "RELAY 3/3", "RECEIVER"]
    else:
        title = "Луковая маршрутизация: как шифрование идёт через узлы"
        subtitle = ("Каждый релей снимает ровно один слой шифрования, узнаёт только следующий шаг "
                    "и передаёт остаток дальше.")
        msg = "Привет, Боб!"
        layer_labels = {"guard": "для GUARD", "middle": "для MIDDLE", "exit": "для EXIT"}
        stages = [
            dict(name="ALICE", tag="ОТПРАВИТЕЛЬ", color=INK, kind="monitor", layers=["guard", "middle", "exit"],
                 lines=["Оборачивает текст в 3 слоя:", "Guard → Middle → Exit", "Знает: маршрут и текст",
                        "Релеи видят только шаг"]),
            dict(name="GUARD", tag="РЕЛЕЙ 1 / 3", color=INK, kind="relay", layers=["middle", "exit"],
                 lines=["Снимает слой 1 (внешний)", "Узнаёт: дальше → Middle", "Знает: пришло от Alice",
                        "Скрыто: Exit, Bob, текст"]),
            dict(name="MIDDLE", tag="РЕЛЕЙ 2 / 3", color=LIGHT, kind="relay", layers=["exit"],
                 lines=["Снимает слой 2 (средний)", "Узнаёт: дальше → Exit", "Знает: пришло от Guard",
                        "Скрыто: Alice, Bob, текст"]),
            dict(name="EXIT", tag="РЕЛЕЙ 3 / 3", color=GRAY, kind="relay", layers=[],
                 lines=["Снимает слой 3 (последний)", "Видит: «Привет, Боб!» и Bob", "Знает: пришло от Middle",
                        "Скрыто: Alice"]),
            dict(name="BOB", tag="ПОЛУЧАТЕЛЬ", color=INK, kind="monitor", layers=[],
                 lines=["Получает текст от Exit", "Думает, что отправил Exit", "Alice остаётся скрытой"]),
        ]
        box_titles = ["Пакет в сети", "Кто что знает", "Почему это работает"]
        chips = [("одноразовый ключ · 32 Б", INK), ("nonce · 12 Б", LIGHT), ("вложенный слой + тег 16 Б", GRAY)]
        wire_desc = "Релей получает весь этот блок, снимает свой слой и передаёт остаток дальше."
        nested_caption = "Вложенность (снаружи → внутрь):"
        nested_msg = " сообщение "
        box_b_rows = [
            (INK, "Guard", "было: Alice → дальше: Middle", "не знает: Exit, Bob, текст"),
            (LIGHT, "Middle", "было: Guard → дальше: Exit", "не знает: Alice, Bob, текст"),
            (GRAY, "Exit", "было: Middle → дальше: Bob", "видит текст; не знает: Alice"),
        ]
        box_b_footer = "Ни один релей не видит Alice и Bob одновременно."
        box_c = [
            "Каждый слой адресован одному релею.",
            "Открыть его может только приватный ключ (X25519).",
            "ChaCha20-Poly1305 (AEAD) замечает подмену.",
            "Релей узнаёт лишь: откуда, куда, свой слой.",
            "В настоящем Tor есть сертификаты и guard-узлы.",
        ]
        legend = [("слой 1 = Guard", INK), ("слой 2 = Middle", LIGHT),
                  ("слой 3 = Exit", GRAY), ("контур = открытый текст", INK)]
        roles = ["ОТПРАВИТЕЛЬ", "РЕЛЕЙ 1/3", "РЕЛЕЙ 2/3", "РЕЛЕЙ 3/3", "ПОЛУЧАТЕЛЬ"]

    p: list[str] = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    p.append(defs())
    p.append(background(W, H))
    p.append(f'<rect x="56" y="56" width="6" height="32" fill="{INK}"/>')
    p.append(txt(76, 62, title, 30, INK, "start", "bold"))
    p.append(txt(76, 90, subtitle, 14.5, MID))

    # Легенда справа вверху
    lx = 1100
    for i, (label, color) in enumerate(legend):
        col = i % 2
        row = i // 2
        x = lx + col * 245
        y = 50 + row * 24
        if "plaintext" in label or "открытый" in label:
            p.append(f'<rect x="{x - 6}" y="{y - 11}" width="12" height="10" rx="3" fill="#1a1a1a" stroke="{color}" stroke-width="1.6"/>')
        else:
            p.append(f'<line x1="{x - 10}" y1="{y - 5}" x2="{x + 10}" y2="{y - 5}" stroke="{color}" stroke-width="2.4"/>')
        p.append(txt(x + 18, y, label, 12.5, MID))

    # Иконки и стрелки
    icon_y = 186
    for i, cx in enumerate(centers):
        if i in (0, 4):
            p.append(tor_monitor(cx, icon_y, 1.0))
        else:
            p.append(relay_tower(cx, icon_y, i, 1.0))
        if i < 4:
            p.append(arrow(cx + 88, icon_y, centers[i + 1] - 88, icon_y, FAINT, 1.6))
            mx = (cx + centers[i + 1]) / 2
            p.append(f'<circle cx="{mx}" cy="{icon_y}" r="2.6" fill="{MID}"/>')

    # Карточки стадий
    for i, (cx, st) in enumerate(zip(centers, stages)):
        x = cx - card_w / 2
        color = st["color"]
        p.append(f'<rect x="{x}" y="{card_top}" width="{card_w}" height="{card_bot - card_top}" rx="18" '
                 f'fill="{CARD}" fill-opacity="0.94" stroke="{CARD_STROKE}" stroke-width="1.5"/>')
        p.append(f'<rect x="{x + 18}" y="{card_top}" width="{card_w - 36}" height="3" rx="1.5" fill="{color}"/>')
        p.append(txt(x + 18, card_top + 32, st["name"], 16, INK, "start", "bold", spacing=1.2))
        p.append(f'<rect x="{x + card_w - 18 - 10 - len(st["tag"]) * 6.6}" y="{card_top + 20}" width="{10 + len(st["tag"]) * 6.6}" '
                 f'height="18" rx="9" fill="none" stroke="#3f3f3f" stroke-width="1"/>')
        p.append(txt(x + card_w - 23, card_top + 32, st["tag"], 9.2, MID, "end", "bold", spacing=1.0, family=MONO))

        layers = [(LAYER_COLORS[key], layer_labels[key]) for key in st["layers"]]
        p.append(onion_capsule(cx, 434, layers, msg, 0.92))

        ly = 560
        for line in st["lines"]:
            p.append(f'<line x1="{x + 20}" y1="{ly - 4}" x2="{x + 26}" y2="{ly - 4}" stroke="{color}" stroke-width="2.4" stroke-linecap="round"/>')
            p.append(txt(x + 34, ly, line, 12.4, "#c7c7c7"))
            ly += 22

    # Нижние информационные блоки
    by0, by1 = 676, 1020
    bw = 493
    bx = [40, 553, 1066]
    for j in range(3):
        p.append(f'<rect x="{bx[j]}" y="{by0}" width="{bw}" height="{by1 - by0}" rx="18" '
                 f'fill="{CARD}" fill-opacity="0.9" stroke="{CARD_STROKE}" stroke-width="1.5"/>')
        p.append(txt(bx[j] + 22, by0 + 34, box_titles[j], 16.5, INK, "start", "bold"))
        p.append(f'<line x1="{bx[j] + 22}" y1="{by0 + 48}" x2="{bx[j] + bw - 22}" y2="{by0 + 48}" '
                 f'stroke="{CARD_STROKE}" stroke-width="1.2"/>')

    # Блок A: строение пакета
    x0 = bx[0] + 22
    y = by0 + 78
    chips_x, chip_y = x0, y
    for label, color in chips:
        cw = 24 + len(label) * 6.95
        if chips_x + cw > bx[0] + bw - 20:
            chips_x = x0
            chip_y += 34
        p.append(f'<rect x="{chips_x:.1f}" y="{chip_y - 16}" width="{cw:.1f}" height="26" rx="8" '
                 f'fill="#161616" stroke="{color}" stroke-width="1.3"/>')
        p.append(txt(chips_x + 11, chip_y + 1, label, 11.5, color, "start", "bold", family=MONO))
        chips_x += cw + 8
    y = chip_y + 34
    if len(wire_desc) > 64:
        cut = wire_desc.rfind(" ", 0, 62)
        p.append(txt(x0, y, wire_desc[:cut], 12.6, MID))
        p.append(txt(x0, y + 19, wire_desc[cut + 1:], 12.6, MID))
        y += 36
    else:
        p.append(txt(x0, y, wire_desc, 12.6, MID))
        y += 20
    y += 14
    segs = [("G(", INK), ("M(", LIGHT), ("E(", GRAY), (nested_msg, INK),
            (")", GRAY), (")", LIGHT), (")", INK)]
    spans = "".join(f'<tspan fill="{c}">{esc(s)}</tspan>' for s, c in segs)
    p.append(f'<text x="{x0 + 4}" y="{y}" font-size="19" font-weight="bold" '
             f'font-family="{MONO}">{spans}</text>')
    y += 28
    p.append(txt(x0, y, nested_caption, 12, DIM))

    # Блок B: кто что знает
    x0 = bx[1] + 22
    y = by0 + 82
    for color, name, flow, hides in box_b_rows:
        p.append(f'<rect x="{x0 - 4}" y="{y - 10}" width="10" height="10" rx="3" fill="none" stroke="{color}" stroke-width="1.8"/>')
        p.append(txt(x0 + 16, y, name, 13.5, INK, "start", "bold"))
        p.append(txt(x0 + 86, y, flow, 12.4, "#c7c7c7"))
        p.append(txt(x0 + 16, y + 18, hides, 11.8, MID))
        y += 50
    p.append(f'<line x1="{bx[1] + 22}" y1="{y - 14}" x2="{bx[1] + bw - 22}" y2="{y - 14}" '
             f'stroke="{CARD_STROKE}" stroke-width="1.2"/>')
    p.append(txt(bx[1] + 22, y + 12, box_b_footer, 13, INK, "start", "bold"))

    # Блок C: почему работает
    x0 = bx[2] + 22
    y = by0 + 82
    for line in box_c:
        p.append(f'<circle cx="{x0 + 4}" cy="{y - 4}" r="2.4" fill="{GRAY}"/>')
        if len(line) > 56:
            cut = line.rfind(" ", 0, 54)
            p.append(txt(x0 + 16, y, line[:cut], 12.4, "#c7c7c7"))
            p.append(txt(x0 + 16, y + 18, line[cut + 1:], 12.4, "#c7c7c7"))
            y += 40
        else:
            p.append(txt(x0 + 16, y, line, 12.4, "#c7c7c7"))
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
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    p.append(defs())
    p.append(background(W, H))

    # Заголовок
    p.append(f'<line x1="56" y1="50" x2="56" y2="104" stroke="{INK}" stroke-width="5"/>')
    p.append(txt(76, 84, "ONION ROUTING", 56, "url(#titleGrad)", "start", "bold", spacing=5))
    p.append(txt(1544, 72, "FIG. 01", 15, MID, "end", "bold", spacing=2.5, family=MONO))
    p.append(txt(1544, 94, "3 LAYERS · 3 RELAYS · 1 MESSAGE", 11.5, DIM, "end", "normal", spacing=1.4, family=MONO))
    p.append(txt(80, 126, "How encrypted data travels through relay nodes — one layer per node", 18, LIGHT))
    p.append(txt(80, 151, "Шифрование через узлы: каждый релей снимает только свой слой", 14.5, MID))
    p.append(f'<line x1="56" y1="172" x2="1544" y2="172" stroke="{FAINT}" stroke-width="1.2"/>')
    ticks = "".join(f'M {x} 172 v 5 ' for x in range(56, 1545, 32))
    p.append(f'<path d="{ticks}" stroke="{FAINT}" stroke-width="1"/>')

    icon_y = 300
    names = [("ALICE", "SENDER", "monitor", 0),
             ("GUARD", "RELAY 1 / 3", "relay", 1),
             ("MIDDLE", "RELAY 2 / 3", "relay", 2),
             ("EXIT", "RELAY 3 / 3", "relay", 3),
             ("BOB", "RECEIVER", "monitor", 0)]
    for i, (cx, (name, role, kind, idx)) in enumerate(zip(centers, names)):
        if kind == "monitor":
            p.append(tor_monitor(cx, icon_y, 1.0))
        else:
            p.append(relay_tower(cx, icon_y, idx, 1.0))
        p.append(txt(cx, 398, name, 20, INK, "middle", "bold", spacing=2.8))
        p.append(txt(cx, 418, role, 11, MID, "middle", "normal", spacing=1.6, family=MONO))
        if i < 4:
            p.append(arrow(cx + 88, icon_y, centers[i + 1] - 88, icon_y, FAINT, 1.6))
            mx = (cx + centers[i + 1]) / 2
            p.append(f'<circle cx="{mx}" cy="{icon_y}" r="2.6" fill="{MID}"/>')

    # «Луковицы» под станциями
    msg = "Hi, Bob!"
    layer_keys = [["guard", "middle", "exit"], ["middle", "exit"], ["exit"], [], []]
    caps_y = 592
    cap_scale = 1.02
    under = ["3 layers · 3 слоя", "2 layers · 2 слоя", "1 layer · 1 слой",
             "plaintext · открытый текст", "delivered · доставлено"]
    labels_map = {"guard": "for GUARD", "middle": "for MIDDLE", "exit": "for EXIT"}
    for i, cx in enumerate(centers):
        layers = [(LAYER_COLORS[k], labels_map[k]) for k in layer_keys[i]]
        p.append(onion_capsule(cx, caps_y, layers, msg, cap_scale))
        p.append(txt(cx, 736, under[i], 14, MID, "middle", "normal"))

    # Нижняя плашка с главной мыслью
    p.append(f'<rect x="170" y="766" width="1260" height="64" rx="14" fill="{CARD}" stroke="{CARD_STROKE}" stroke-width="1.5"/>')
    p.append(txt(800, 792, "Each relay peels exactly one layer and learns only the next hop.", 17, INK, "middle", "bold"))
    p.append(txt(800, 814, "Каждый релей снимает ровно один слой и узнаёт только следующий шаг.", 13.5, MID, "middle", "normal"))
    p.append(txt(800, 858, "X25519 key exchange  ·  ChaCha20-Poly1305 AEAD  ·  layered encryption  ·  educational model",
                 11.5, DIM, "middle", "normal", spacing=0.5, family=MONO))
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
