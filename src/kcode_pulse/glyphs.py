"""Desenhos dos aparelhos para os ícones, desenhados por código (traço no estilo Lucide).

Cada desenho é uma função que recebe um ``ImageDraw`` e a escala (pixels por unidade de um
quadro 24 x 24). Além destes, o desenho ``"halo"`` usa as máscaras prontas do atlas
(``assets/glyphs.png``), que ficam mais nítidas em 16 px.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from PIL import Image, ImageDraw

from .models import DeviceKind

Draw = Callable[[ImageDraw.ImageDraw, float, tuple], None]
STROKE = 2.0  # espessura do traço no quadro 24 x 24


def _w(k: float) -> int:
    return max(1, round(STROKE * k))


def _rr(d, k, x, y, w, h, r, col, fill=None):
    d.rounded_rectangle((x * k, y * k, (x + w) * k, (y + h) * k), radius=r * k, outline=col, width=_w(k), fill=fill)


def _line(d, k, pts, col, width=None):
    width = width or _w(k)
    scaled = [(x * k, y * k) for x, y in pts]
    d.line(scaled, fill=col, width=width, joint="curve")
    r = width / 2
    for x, y in (scaled[0], scaled[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def _arc(d, k, cx, cy, r, start, end, col):
    d.arc(((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k), start, end, fill=col, width=_w(k))


def _dot(d, k, x, y, col, r=1.15):
    d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=col)


def _poly(d, k, pts, col):
    scaled = [(x * k, y * k) for x, y in pts]
    d.line([*scaled, scaled[0]], fill=col, width=_w(k), joint="curve")
    r = _w(k) / 2
    for x, y in scaled:
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


# --- fones -------------------------------------------------------------------
def headset_arco(d, k, col):
    _arc(d, k, 12, 13, 8.5, 180, 360, col)
    _line(d, k, [(3.5, 13), (3.5, 15)], col)
    _line(d, k, [(20.5, 13), (20.5, 15)], col)
    _rr(d, k, 3, 14, 5, 7, 1.8, col)
    _rr(d, k, 16, 14, 5, 7, 1.8, col)


def headset_mic(d, k, col):
    headset_arco(d, k, col)
    _line(d, k, [(5.5, 21), (6.5, 22.5), (10, 22.5)], col)
    _dot(d, k, 11.5, 22.5, col, 1.4)


def headset_gamer(d, k, col):
    _arc(d, k, 12, 12.5, 9, 180, 360, col)
    _arc(d, k, 12, 12.5, 5.5, 200, 340, col)
    _rr(d, k, 2, 12, 6, 9.5, 2.5, col, fill=col)
    _rr(d, k, 16, 12, 6, 9.5, 2.5, col, fill=col)


def headset_earbuds(d, k, col):
    for cx in (7, 17):
        d.ellipse(((cx - 3.6) * k, 4.5 * k, (cx + 3.6) * k, 11.7 * k), outline=col, width=_w(k))
        _line(d, k, [(cx + (1.6 if cx < 12 else -1.6), 11), (cx + (1.6 if cx < 12 else -1.6), 19.5)], col)


# --- mouses ------------------------------------------------------------------
def mouse_classico(d, k, col):
    _rr(d, k, 6, 2.5, 12, 19, 6, col)
    _line(d, k, [(12, 6.5), (12, 10)], col)


def mouse_botoes(d, k, col):
    _rr(d, k, 6, 2.5, 12, 19, 6, col)
    _line(d, k, [(12, 2.8), (12, 10.5)], col)
    _line(d, k, [(6.3, 10.5), (17.7, 10.5)], col)


def mouse_gamer(d, k, col):
    _poly(d, k, [(9, 2.5), (15, 2.5), (18.5, 7), (19, 15), (16, 21.5), (8, 21.5), (5, 15), (5.5, 7)], col)
    _line(d, k, [(12, 3), (12, 9)], col)
    _line(d, k, [(5.6, 11), (5.6, 13.5)], col, width=round(3 * k))


def mouse_ponteiro(d, k, col):
    _poly(d, k, [(6, 3), (6, 19.5), (10.2, 15.6), (13, 21.5), (15.6, 20.3), (12.9, 14.6), (18.5, 14.3)], col)


# --- teclados ----------------------------------------------------------------
def keyboard_teclas(d, k, col):
    _rr(d, k, 2, 5, 20, 14, 2.5, col)
    for y, xs in ((9, (6, 10, 14, 18)), (12.5, (8, 12, 16))):
        for x in xs:
            _dot(d, k, x, y, col)
    _line(d, k, [(7.5, 16), (16.5, 16)], col)


def keyboard_compacto(d, k, col):
    _rr(d, k, 2, 7, 20, 10, 2, col)
    for x in (6, 9.3, 12.6, 15.9):
        _dot(d, k, x, 10.5, col, 1)
    _line(d, k, [(7, 14), (17, 14)], col)
    _dot(d, k, 19, 10.5, col, 1)


def keyboard_wasd(d, k, col):
    for x, y in ((9.5, 4), (3.5, 11.5), (9.5, 11.5), (15.5, 11.5)):
        _rr(d, k, x, y, 5.5, 5.5, 1.4, col)
    _line(d, k, [(5, 20.5), (19, 20.5)], col)


def keyboard_keycap(d, k, col):
    _rr(d, k, 3.5, 3.5, 17, 17, 3.5, col)
    _rr(d, k, 7, 6, 10, 9.5, 2, col)
    _line(d, k, [(4.5, 19), (7.5, 15)], col)
    _line(d, k, [(19.5, 19), (16.5, 15)], col)


def keyboard_numerico(d, k, col):
    _rr(d, k, 1.5, 6, 21, 12, 2, col)
    for x in (5, 8.5, 12):
        _dot(d, k, x, 10, col, 1)
    _line(d, k, [(5, 14), (12, 14)], col)
    _line(d, k, [(15.5, 7), (15.5, 17)], col)
    for y in (10, 14):
        _dot(d, k, 19, y, col, 1)


# --- outros ------------------------------------------------------------------
def other_controle(d, k, col):
    _poly(d, k, [(6, 6.5), (18, 6.5), (21.5, 16), (19.5, 19.5), (15.5, 15.5), (8.5, 15.5), (4.5, 19.5), (2.5, 16)], col)
    _line(d, k, [(8, 9.5), (8, 12.5)], col)
    _line(d, k, [(6.5, 11), (9.5, 11)], col)
    _dot(d, k, 15.5, 10, col, 1)
    _dot(d, k, 17.5, 12, col, 1)


def other_bateria(d, k, col):
    _rr(d, k, 2, 7, 17, 10, 2, col)
    _line(d, k, [(21.5, 10.5), (21.5, 13.5)], col)
    _line(d, k, [(6, 10.5), (6, 13.5)], col)
    _line(d, k, [(9.5, 10.5), (9.5, 13.5)], col)


def other_caixa(d, k, col):
    _rr(d, k, 5, 2.5, 14, 19, 2.5, col)
    d.ellipse((8 * k, 10 * k, 16 * k, 18 * k), outline=col, width=_w(k))
    _dot(d, k, 12, 6.3, col, 1)


# --- catálogo ----------------------------------------------------------------
#: (id, nome) por tipo; o primeiro de cada lista é o padrão
VARIANTS: dict[DeviceKind, list[tuple[str, str]]] = {
    DeviceKind.HEADSET: [
        ("halo", "Fone (padrão)"),
        ("arco", "Fone com arco"),
        ("mic", "Headset com microfone"),
        ("gamer", "Headset gamer"),
        ("earbuds", "Fones intra"),
    ],
    DeviceKind.MOUSE: [
        ("halo", "Mouse (padrão)"),
        ("classico", "Mouse clássico"),
        ("botoes", "Mouse de dois botões"),
        ("gamer", "Mouse gamer"),
        ("ponteiro", "Ponteiro"),
    ],
    DeviceKind.KEYBOARD: [
        ("halo", "Teclado (padrão)"),
        ("teclas", "Teclado completo"),
        ("compacto", "Teclado compacto"),
        ("numerico", "Teclado com numérico"),
        ("wasd", "WASD"),
        ("keycap", "Tecla"),
    ],
    DeviceKind.OTHER: [
        ("halo", "Bluetooth (padrão)"),
        ("controle", "Controle"),
        ("bateria", "Bateria"),
        ("caixa", "Caixa de som"),
    ],
}

_DRAW: dict[tuple[DeviceKind, str], Draw] = {
    (DeviceKind.HEADSET, "arco"): headset_arco,
    (DeviceKind.HEADSET, "mic"): headset_mic,
    (DeviceKind.HEADSET, "gamer"): headset_gamer,
    (DeviceKind.HEADSET, "earbuds"): headset_earbuds,
    (DeviceKind.MOUSE, "classico"): mouse_classico,
    (DeviceKind.MOUSE, "botoes"): mouse_botoes,
    (DeviceKind.MOUSE, "gamer"): mouse_gamer,
    (DeviceKind.MOUSE, "ponteiro"): mouse_ponteiro,
    (DeviceKind.KEYBOARD, "teclas"): keyboard_teclas,
    (DeviceKind.KEYBOARD, "compacto"): keyboard_compacto,
    (DeviceKind.KEYBOARD, "numerico"): keyboard_numerico,
    (DeviceKind.KEYBOARD, "wasd"): keyboard_wasd,
    (DeviceKind.KEYBOARD, "keycap"): keyboard_keycap,
    (DeviceKind.OTHER, "controle"): other_controle,
    (DeviceKind.OTHER, "bateria"): other_bateria,
    (DeviceKind.OTHER, "caixa"): other_caixa,
}


def variant_ids(kind: DeviceKind) -> list[str]:
    return [v for v, _n in VARIANTS.get(kind, VARIANTS[DeviceKind.OTHER])]


def normalize(kind: DeviceKind, variant: str | None) -> str:
    ids = variant_ids(kind)
    return variant if variant in ids else ids[0]


def mask(kind: DeviceKind, variant: str, size: int, box: float = 1.0) -> Image.Image:
    """Máscara (modo L) do desenho, ``size`` x ``size``, ocupando a fração ``box`` do quadro."""
    variant = normalize(kind, variant)
    if variant == "halo":
        from .icons import glyph_mask  # atlas pronto por tamanho

        inner = max(6, round(size * box))
        m = glyph_mask(kind, inner)
        if inner == size:
            return m
        canvas = Image.new("L", (size, size), 0)
        canvas.paste(m, (0, 0))
        return canvas
    ss = 8
    inner = size * box
    n = math.ceil(inner * ss)
    img = Image.new("L", (n, n), 0)
    _DRAW[(kind, variant)](ImageDraw.Draw(img), n / 24, 255)
    small = img.resize((max(1, round(inner)), max(1, round(inner))), Image.Resampling.BOX)
    canvas = Image.new("L", (size, size), 0)
    canvas.paste(small, (0, 0))
    return canvas
