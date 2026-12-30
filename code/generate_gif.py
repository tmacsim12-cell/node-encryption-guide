#!/usr/bin/env python3
"""
generate_gif.py — собирает анимированную GIF-иллюстрацию луковой маршрутизации
в минималистичном чёрно-белом стиле (без цвета и неона).

Кадры рисуются как SVG, растеризуются через rsvg-convert и склеиваются в GIF
через Pillow (PIL).

Запуск:
    python3 code/generate_gif.py
    python3 code/generate_gif.py --preview   # сохранить контрольные кадры в /tmp

Результат:
    images/onion-routing.gif

Зависимости: rsvg-convert, Pillow (pip install pillow).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
GIF_PATH = IMAGES / "onion-routing.gif"

W, H = 1280, 720                 # логический холст (viewBox)
OUT_W = 1200                     # ширина итогового GIF (высота 675)
FPS = 12.5
FRAME_MS = int(1000 / FPS)       # 80 мс

FONT = "Liberation Sans, DejaVu Sans, Arial, sans-serif"
MONO = "Liberation Mono, DejaVu Sans Mono, monospace"

# Палитра: только чёрный, белый и оттенки серого
BG = "#0b0b0b"
INK = "#f2f2f2"
GRAY = "#b5b5b5"
MID = "#8a8a8a"
DIM = "#5a5a5a"
FAINT = "#333333"
LINE = "#2a2a2a"
CARD = "#121212"

XS = [140, 390, 640, 890, 1140]
NAMES = ["ALICE", "GUARD", "MIDDLE", "EXIT", "BOB"]
ROLES = ["SENDER", "RELAY 1 / 3", "RELAY 2 / 3", "RELAY 3 / 3", "RECEIVER"]

ICON_Y = 208
LANE_Y = 462
LABEL_Y = 552

# Тайминг (секунды)
FADE_IN = (0.0, 0.35)
INTRO_END = 0.9
ENC_DONE = 2.1
TRAVELS = [
    (2.1, 3.2, 0, 1),   # Alice  -> Guard
    (4.4, 5.5, 1, 2),   # Guard  -> Middle
    (6.7, 7.8, 2, 3),   # Middle -> Exit
    (9.0, 9.6, 3, 4),   # Exit   -> Bob
]
PEEL_DUR = 0.65
DELIVER_T = 9.6
FADE_OUT = (10.2, 10.6)
DURATION = 10.6

# Слои: порядок отрисовки снаружи внутрь
LAYERS = [
    dict(key="guard", label="for GUARD", appear=1.60, peel_time=3.20,
         w=212, h=144, rx=28, stroke=INK, sw=2.4, text=INK),
    dict(key="middle", label="for MIDDLE", appear=1.30, peel_time=5.50,
         w=160, h=100, rx=21, stroke="#c8c8c8", sw=2.1, text="#d4d4d4"),
    dict(key="exit", label="for EXIT", appear=1.00, peel_time=7.80,
         w=110, h=56, rx=15, stroke="#9a9a9a", sw=1.9, text="#bcbcbc"),
]

PRIMARY = ["3 LAYERS", "2 LAYERS", "1 LAYER", "PLAINTEXT", "DELIVERED"]
PRIMARY_AT = [1.95, 3.85, 6.15, 8.45, 9.65]
SECONDARY = [
    "route: Guard → Middle → Exit",
    "next hop: Middle",
    "next hop: Exit",
    "recipient: Bob",
    "sender seen: Exit",
]

STEPS = ["1 ENCRYPT", "2 GUARD", "3 MIDDLE", "4 EXIT", "5 DELIVER"]
STEP_BOUNDS = [0.0, 2.1, 4.4, 6.7, 9.0, 10.2]

CAPTIONS = [
    ("Alice wants to send a message to Bob — but the network is untrusted.",
     "Алиса хочет отправить сообщение Бобу, но сеть недоверенная."),
    ("Alice wraps the message in three layers — one for each relay.",
     "Алиса заворачивает сообщение в три слоя — по одному для каждого релея."),
    ("Guard peels layer 1 and learns only the next hop: Middle.",
     "Guard снимает слой 1 и узнаёт только следующий шаг: Middle."),
    ("Middle peels layer 2 and learns only the next hop: Exit.",
     "Middle снимает слой 2 и узнаёт только следующий шаг: Exit."),
    ("Exit peels layer 3: it sees the message and Bob — but not Alice.",
     "Exit снимает слой 3: видит сообщение и Боба — но не Алису."),
    ("Bob receives the message. No single relay saw both Alice and Bob.",
     "Боб получает сообщение. Ни один релей не видел Алису и Боба вместе."),
]


# ---------------------------------------------------------------------------
# Математика анимации
# ---------------------------------------------------------------------------

def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def ease_in_out(t: float) -> float:
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp(t)
    s = 1.70158
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x: float, y: float, s: str, size: float = 12, fill: str = INK,
        anchor: str = "start", weight: str = "normal", family: str = MONO,
        spacing: float = 0, opacity: float = 1.0) -> str:
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    op = f' opacity="{opacity:.2f}"' if opacity < 0.999 else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{ls}{op}>'
            f'{esc(s)}</text>')


def onion_glyph(cx: float, cy: float, scale: float = 1.0, color: str = INK) -> str:
    """Иконка лука (Tor) в монохроме; базовая высота ~58 px при scale=1."""
    return f'''<g transform="translate({cx:.2f} {cy:.2f}) scale({scale:.3f})" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round">
      <path d="M 0 -22 C 0 -28 2 -32 6 -34" stroke-width="2.4"/>
      <path d="M 6 -34 C 10 -35 12 -32 11 -29 C 8 -29 6 -31 6 -34 Z" fill="{color}" stroke="none" opacity="0.9"/>
      <path d="M 0 -22 C 8 -15 16 -5 16 6 C 16 17 9 24 0 24 C -9 24 -16 17 -16 6 C -16 -5 -8 -15 0 -22 Z" fill="{BG}" stroke-width="2.5"/>
      <path d="M -10.5 0 C -10.5 11 -6 18 0 18 C 6 18 10.5 11 10.5 0" stroke="#cfcfcf" stroke-width="1.6"/>
      <path d="M -5 2 C -5 8 -3 12 0 12 C 3 12 5 8 5 2" stroke="#9a9a9a" stroke-width="1.5"/>
      <path d="M -9 2 C -9 -3 -6 -8 -2 -12" stroke="#7a7a7a" stroke-width="1.4" opacity="0.9"/>
    </g>'''


def padlock(x: float, y: float, color: str) -> str:
    """Маленький замок; (x, y) — левый верхний угол тела замка."""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="7" height="5.4" rx="1" fill="{color}"/>'
            f'<path d="M {x + 1.3:.1f} {y:.1f} v-2.3 a2.2 2.2 0 0 1 4.4 0 v2.3" fill="none" '
            f'stroke="{color}" stroke-width="1.3"/>')


# ---------------------------------------------------------------------------
# Статические элементы кадра
# ---------------------------------------------------------------------------

def tor_monitor(cx: float, cy: float, pulse: float = 0.0) -> str:
    """Монитор с иконкой Tor на экране."""
    s: list[str] = []
    # подставка
    s.append(f'<rect x="{cx - 10}" y="{cy + 40}" width="20" height="16" fill="#161616" stroke="#6a6a6a" stroke-width="1.2"/>')
    s.append(f'<rect x="{cx - 38}" y="{cy + 55}" width="76" height="7" rx="3.5" fill="#161616" stroke="{INK}" stroke-width="1.8"/>')
    # корпус
    s.append(f'<rect x="{cx - 76}" y="{cy - 57}" width="152" height="98" rx="9" fill="{CARD}" stroke="{INK}" stroke-width="2.2"/>')
    # экран
    s.append(f'<rect x="{cx - 67}" y="{cy - 48}" width="134" height="80" rx="4" fill="#050505" stroke="#2e2e2e" stroke-width="1"/>')
    # иконка Tor + подпись
    s.append(onion_glyph(cx, cy - 12, 0.8, INK))
    s.append(txt(cx, cy + 22, "tor", 9.5, "#9a9a9a", "middle", "bold", MONO, spacing=2))
    # маленький светодиод на рамке
    s.append(f'<circle cx="{cx + 62}" cy="{cy + 36}" r="1.8" fill="{MID if pulse < 0.5 else INK}"/>')
    # пульс при получении
    if pulse > 0:
        grow = 14 * ease_out_cubic(pulse)
        op = (1 - pulse) * 0.9
        s.append(f'<rect x="{cx - 76 - grow:.1f}" y="{cy - 57 - grow:.1f}" width="{152 + 2 * grow:.1f}" '
                 f'height="{98 + 2 * grow:.1f}" rx="{9 + grow:.1f}" fill="none" stroke="{INK}" '
                 f'stroke-width="1.6" opacity="{op:.2f}"/>')
    return "".join(s)


def relay_tower(cx: float, cy: float, index: int) -> str:
    """Серверная стойка (релей) в минималистичном линейном стиле."""
    s: list[str] = []
    # крепления
    for side in (-1, 1):
        x = cx + side * 40 - (6 if side > 0 else 0) - (0 if side > 0 else 0)
        bx = cx - 41 if side < 0 else cx + 33
        s.append(f'<rect x="{bx}" y="{cy - 47}" width="8" height="12" rx="2" fill="{CARD}" stroke="{MID}" stroke-width="1.2"/>')
    # корпус
    s.append(f'<rect x="{cx - 33}" y="{cy - 57}" width="66" height="112" rx="11" fill="{CARD}" stroke="{INK}" stroke-width="2.2"/>')
    # три отсека
    for i in range(3):
        y = cy - 43 + i * 27
        s.append(f'<rect x="{cx - 23}" y="{y}" width="46" height="19" rx="4" fill="#0c0c0c" stroke="#4d4d4d" stroke-width="1.2"/>')
        led = [INK, GRAY, MID][i]
        s.append(f'<circle cx="{cx - 14}" cy="{y + 9.5}" r="2.1" fill="{led}"/>')
        s.append(f'<line x1="{cx - 6}" y1="{y + 6.5}" x2="{cx + 15}" y2="{y + 6.5}" stroke="#6a6a6a" stroke-width="1.4" stroke-linecap="round"/>')
        s.append(f'<line x1="{cx - 6}" y1="{y + 12}" x2="{cx + 9}" y2="{y + 12}" stroke="#4a4a4a" stroke-width="1.4" stroke-linecap="round"/>')
    # табличка с номером
    s.append(f'<rect x="{cx - 13}" y="{cy + 38}" width="26" height="11" rx="2.5" fill="none" stroke="#555" stroke-width="1"/>')
    s.append(txt(cx, cy + 46.2, f"0{index}", 7.5, GRAY, "middle", "bold", MONO, spacing=1))
    # ножки
    s.append(f'<rect x="{cx - 26}" y="{cy + 55}" width="10" height="5" rx="1.5" fill="#161616" stroke="{MID}" stroke-width="1.2"/>')
    s.append(f'<rect x="{cx + 16}" y="{cy + 55}" width="10" height="5" rx="1.5" fill="#161616" stroke="{MID}" stroke-width="1.2"/>')
    return "".join(s)


def brackets(cx: float, cy: float, alpha: float = 0.85) -> str:
    """Уголковые маркеры вокруг активной станции."""
    if alpha <= 0:
        return ""
    x0, x1 = cx - 92, cx + 92
    y0, y1 = cy - 74, cy + 68
    L = 13
    d = (f"M {x0} {y0 + L} V {y0} H {x0 + L} "
         f"M {x1 - L} {y0} H {x1} V {y0 + L} "
         f"M {x1} {y1 - L} V {y1} H {x1 - L} "
         f"M {x0 + L} {y1} H {x0} V {y1 - L}")
    return f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.6" opacity="{alpha:.2f}"/>'


def connector(x_from: float, x_to: float, y: float, active: bool, t: float) -> str:
    """Тонкая линия между станциями; при активной передаче — «бегущий» пунктир."""
    x1, x2 = x_from + 88, x_to - 88
    s: list[str] = []
    s.append(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{FAINT}" stroke-width="1.4"/>')
    # наконечник стрелки
    s.append(f'<path d="M {x2 - 7} {y - 4.5} L {x2} {y} L {x2 - 7} {y + 4.5}" fill="none" stroke="{MID}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
    if active:
        s.append(f'<line x1="{x1}" y1="{y}" x2="{x2 - 4}" y2="{y}" stroke="{INK}" stroke-width="1.8" '
                 f'stroke-dasharray="5 7" stroke-dashoffset="{-t * 46:.1f}" opacity="0.95"/>')
    return "".join(s)


# ---------------------------------------------------------------------------
# Кадр
# ---------------------------------------------------------------------------

def packet_x(t: float) -> tuple[float, int | None]:
    """Возвращает (x пакета, индекс активного перехода или None)."""
    for qi, (t0, t1, a, b) in enumerate(TRAVELS):
        if t0 <= t < t1:
            p = ease_in_out((t - t0) / (t1 - t0))
            return XS[a] + (XS[b] - XS[a]) * p, qi
    # уже доставлен в какую станцию?
    current = 0
    for (t0, t1, a, b) in TRAVELS:
        if t >= t1:
            current = b
    return XS[current], None


def stage_index(t: float) -> int:
    """Активный шаг 0..4 (или 5 — всё завершено)."""
    for i in range(5):
        if t < STEP_BOUNDS[i + 1]:
            return i
    return 5


def caption_index(t: float) -> int:
    if t < INTRO_END:
        return 0
    if t < TRAVELS[0][0]:
        return 1
    if t < TRAVELS[1][0]:
        return 2
    if t < TRAVELS[2][0]:
        return 3
    if t < TRAVELS[3][0]:
        return 4
    return 5


def draw_header() -> str:
    s: list[str] = []
    s.append(txt(56, 60, "ONION ROUTING", 25, INK, "start", "bold", FONT, spacing=3.2))
    s.append(txt(56, 80, "ENCRYPTION THROUGH NODES  ·  ШИФРОВАНИЕ ЧЕРЕЗ УЗЛЫ", 9.6, MID, "start", "normal", MONO, spacing=1.3))
    s.append(txt(1224, 58, "FIG. 01", 12, GRAY, "end", "bold", MONO, spacing=2))
    s.append(txt(1224, 78, "3 LAYERS  ·  3 RELAYS  ·  1 MESSAGE", 9.6, DIM, "end", "normal", MONO, spacing=1.2))
    s.append(f'<line x1="56" y1="96" x2="1224" y2="96" stroke="{LINE}" stroke-width="1.2"/>')
    # мелкая линейка под заголовком
    ticks = "".join(f'M {x} 96 v 4 ' for x in range(56, 1225, 32))
    s.append(f'<path d="{ticks}" stroke="{LINE}" stroke-width="1"/>')
    return "".join(s)


def draw_background() -> str:
    s: list[str] = []
    s.append('<defs><pattern id="dots" width="28" height="28" patternUnits="userSpaceOnUse">'
             '<circle cx="14" cy="14" r="0.85" fill="#1d1d1d"/></pattern></defs>')
    s.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    s.append(f'<rect width="{W}" height="{H}" fill="url(#dots)"/>')
    s.append(f'<rect x="20" y="20" width="{W - 40}" height="{H - 40}" rx="16" fill="none" stroke="#282828" stroke-width="1.5"/>')
    # регистрационные крестики по углам
    for (x, y) in ((40, 40), (W - 40, 40), (40, H - 40), (W - 40, H - 40)):
        s.append(f'<path d="M {x - 6} {y} H {x + 6} M {x} {y - 6} V {y + 6}" stroke="#4a4a4a" stroke-width="1.2"/>')
    return "".join(s)


def draw_stations(t: float, packet_cx: float) -> str:
    s: list[str] = []
    active_st = stage_index(t)
    if active_st > 4:
        active_st = -1

    # соединительные линии
    for qi, (t0, t1, a, b) in enumerate(TRAVELS):
        active = t0 <= t < t1
        s.append(connector(XS[a], XS[b], ICON_Y, active, t))

    # иконки и подписи
    for i, cx in enumerate(XS):
        if i in (0, 4):
            pulse = 0.0
            if i == 4 and DELIVER_T <= t < DELIVER_T + 1.0:
                pulse = clamp((t - DELIVER_T) / 1.0)
            s.append(tor_monitor(cx, ICON_Y, pulse))
        else:
            s.append(relay_tower(cx, ICON_Y, i))
        s.append(txt(cx, 304, NAMES[i], 15, INK if i in (0, 4) else INK, "middle", "bold", FONT, spacing=2.6))
        s.append(txt(cx, 321, ROLES[i], 9.2, MID, "middle", "normal", MONO, spacing=1.4))
        if i == active_st:
            s.append(brackets(cx, ICON_Y, 0.85))

    # подписи состояния под каждой станцией
    for i, cx in enumerate(XS):
        done = t >= PRIMARY_AT[i]
        active = (i == active_st) or (i == 0 and 1.0 <= t < ENC_DONE)
        if done or (i == 0 and t >= 1.95):
            color = INK if active else GRAY
        elif i == 0 and t >= 1.0:
            color = INK
        else:
            color = "#3f3f3f"
        s.append(txt(cx, LABEL_Y, PRIMARY[i], 11.5, color, "middle", "bold", MONO, spacing=1.4))
        if done:
            s.append(txt(cx, LABEL_Y + 17, SECONDARY[i], 9.4, MID, "middle", "normal", MONO, spacing=0.5))
    return "".join(s)


def draw_packet(t: float, cx: float) -> str:
    cy = LANE_Y
    s: list[str] = []

    # пакет «летит»: короткие линии скорости слева
    for (t0, t1, a, b) in TRAVELS:
        if t0 <= t < t1:
            p = (t - t0) / (t1 - t0)
            strength = min(1.0, min(p, 1 - p) * 5)
            if strength > 0.05:
                for dy, ln in ((-30, 16), (0, 24), (30, 16)):
                    s.append(f'<line x1="{cx - 128 - ln * strength:.1f}" y1="{cy + dy}" x2="{cx - 128:.1f}" y2="{cy + dy}" '
                             f'stroke="{MID}" stroke-width="1.6" stroke-linecap="round" opacity="{0.55 * strength:.2f}"/>')
            break

    # слои (снаружи внутрь)
    for layer in LAYERS:
        t_app = layer["appear"]
        t_peel = layer["peel_time"]
        if t < t_app:
            continue
        p_app = clamp((t - t_app) / 0.28)
        if p_app < 1.0:
            scale = 0.72 + 0.28 * ease_out_back(p_app)
            op = clamp(p_app * 2.2)
        else:
            scale, op = 1.0, 1.0
        peeling = False
        if t >= t_peel:
            p_peel = clamp((t - t_peel) / PEEL_DUR)
            if p_peel >= 1.0:
                continue
            peeling = True
            scale = 1.0 + 0.18 * ease_out_cubic(p_peel)
            op = (1.0 - p_peel) ** 1.3

        w, h, rx = layer["w"], layer["h"], layer["rx"]
        x, y = cx - w / 2, cy - h / 2
        g = [f'<g opacity="{op:.3f}" transform="translate({cx:.1f} {cy:.1f}) scale({scale:.4f}) translate({-cx:.1f} {-cy:.1f})">']
        dash = ' stroke-dasharray="4 5"' if peeling else ""
        g.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" rx="{rx}" fill="#141414" '
                 f'fill-opacity="0.92" stroke="{layer["stroke"]}" stroke-width="{layer["sw"]}"{dash}/>')
        # подпись слоя с замочком
        lx, ly = x + 13, y + 10
        g.append(padlock(lx, ly, layer["text"]))
        g.append(txt(lx + 12, ly + 5.2, layer["label"], 8.8, layer["text"], "start", "bold", MONO, spacing=1.1))
        g.append("</g>")
        s.append("".join(g))

    # сообщение (чуть ниже центра, чтобы оставить место для подписи слоя)
    mw, mh = 96, 28
    mcy = cy + 7
    s.append(f'<rect x="{cx - mw / 2:.1f}" y="{mcy - mh / 2:.1f}" width="{mw}" height="{mh}" rx="{mh / 2}" '
             f'fill="#1a1a1a" stroke="{INK}" stroke-width="2"/>')
    s.append(txt(cx, mcy + 4.4, "Hi, Bob!", 11.8, INK, "middle", "bold", MONO, spacing=0.4))

    # пульс доставки у Боба
    if t >= DELIVER_T:
        p = clamp((t - DELIVER_T) / 0.6)
        if p < 1.0:
            grow = 8 + 32 * ease_out_cubic(p)
            op = (1 - p) * 0.85
            s.append(f'<rect x="{cx - mw / 2 - grow:.1f}" y="{mcy - mh / 2 - grow:.1f}" '
                     f'width="{mw + 2 * grow:.1f}" height="{mh + 2 * grow:.1f}" rx="{mh / 2 + grow:.1f}" '
                     f'fill="none" stroke="{INK}" stroke-width="1.6" opacity="{op:.2f}"/>')
        p2 = clamp((t - DELIVER_T - 0.18) / 0.6)
        if 0 < p2 < 1.0:
            grow = 8 + 32 * ease_out_cubic(p2)
            op = (1 - p2) * 0.5
            s.append(f'<rect x="{cx - mw / 2 - grow:.1f}" y="{mcy - mh / 2 - grow:.1f}" '
                     f'width="{mw + 2 * grow:.1f}" height="{mh + 2 * grow:.1f}" rx="{mh / 2 + grow:.1f}" '
                     f'fill="none" stroke="{INK}" stroke-width="1.2" opacity="{op:.2f}"/>')
    return "".join(s)


def draw_footer(t: float) -> str:
    s: list[str] = []
    cur = stage_index(t)
    centers = [400, 520, 640, 760, 880]
    for i, (label, cx) in enumerate(zip(STEPS, centers)):
        if i < cur:
            dc, tc = GRAY, MID
        elif i == cur:
            dc, tc = INK, INK
        else:
            dc, tc = "#3a3a3a", "#4a4a4a"
        s.append(f'<circle cx="{cx}" cy="603" r="2.6" fill="{dc}"/>')
        s.append(txt(cx, 618, label, 9.6, tc, "middle", "bold", MONO, spacing=1.2))

    s.append(f'<line x1="56" y1="634" x2="1224" y2="634" stroke="{LINE}" stroke-width="1.2"/>')
    en, ru = CAPTIONS[caption_index(t)]
    s.append(txt(640, 662, en, 17.5, INK, "middle", "bold", FONT))
    s.append(txt(640, 686, ru, 12.8, MID, "middle", "normal", FONT))
    return "".join(s)


def frame_svg(t: float) -> str:
    cx, _ = packet_x(t)
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        draw_background(),
        draw_header(),
        f'<line x1="70" y1="{LANE_Y}" x2="1210" y2="{LANE_Y}" stroke="{LINE}" stroke-width="1.2" stroke-dasharray="4 7"/>',
    ]
    for x in XS:
        parts.append(f'<circle cx="{x}" cy="{LANE_Y}" r="2" fill="#3a3a3a"/>')
    parts.append(draw_stations(t, cx))
    parts.append(draw_packet(t, cx))
    parts.append(draw_footer(t))

    # затемнение на входе/выходе для бесшовной петли
    fade = 0.0
    if t < FADE_IN[1]:
        fade = 1.0 - clamp(t / (FADE_IN[1] - FADE_IN[0]))
    elif t >= FADE_OUT[0]:
        fade = clamp((t - FADE_OUT[0]) / (FADE_OUT[1] - FADE_OUT[0]))
    if fade > 0:
        parts.append(f'<rect width="{W}" height="{H}" fill="#000000" opacity="{fade:.3f}"/>')
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Растеризация и сборка GIF
# ---------------------------------------------------------------------------

def render_frame(svg: str, rsvg: str, out_png: Path) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
        f.write(svg)
        tmp_svg = Path(f.name)
    try:
        subprocess.run([rsvg, "-w", str(OUT_W), "-o", str(out_png), str(tmp_svg)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        tmp_svg.unlink(missing_ok=True)


def build_gif() -> None:
    rsvg = shutil.which("rsvg-convert")
    if not rsvg:
        raise SystemExit("Нужен rsvg-convert (пакет librsvg).")
    try:
        from PIL import Image
    except ImportError:
        raise SystemExit("Нужна библиотека Pillow: pip install pillow")

    IMAGES.mkdir(exist_ok=True)
    n_frames = int(round(DURATION * FPS))
    print(f"Кадров: {n_frames} ({FPS} fps, {DURATION:.1f} c), размер {OUT_W}x{OUT_W * H // W}")

    frames = []
    gray_palette = bytes([i for i in range(256) for _ in range(3)])
    with tempfile.TemporaryDirectory(prefix="onion-gif-") as td:
        td_path = Path(td)
        for i in range(n_frames):
            t = i / FPS
            png = td_path / f"f{i:04d}.png"
            render_frame(frame_svg(t), rsvg, png)
            im = Image.open(png).convert("L").convert("RGB")  # нормализуем в grayscale
            gray = im.convert("L")
            # фиксированная 256-уровневая серая палитра: без мерцания между кадрами
            p = Image.frombytes("P", gray.size, gray.tobytes())
            p.putpalette(gray_palette)
            frames.append(p)
            if i % 20 == 0:
                print(f"  кадр {i + 1}/{n_frames}…")

    frames[0].save(
        GIF_PATH,
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_MS,
        loop=0,
        optimize=False,
        disposal=1,
    )
    print(f"Готово: {GIF_PATH} ({GIF_PATH.stat().st_size / 1024:.0f} КБ)")


def save_previews() -> None:
    rsvg = shutil.which("rsvg-convert")
    if not rsvg:
        raise SystemExit("Нужен rsvg-convert.")
    out_dir = Path("/tmp/opencode/gif-preview")
    out_dir.mkdir(parents=True, exist_ok=True)
    for t in (0.0, 1.8, 2.7, 3.6, 6.0, 8.2, 9.8, 10.3):
        png = out_dir / f"t{t:04.1f}.png"
        render_frame(frame_svg(t), rsvg, png)
        print("  preview:", png)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        save_previews()
    else:
        build_gif()
