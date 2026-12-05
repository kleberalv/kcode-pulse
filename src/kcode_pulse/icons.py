"""Ícones da bandeja: um anel de bateria em volta do desenho do aparelho.

O estilo segue o Halo Battery (MIT): um trilho discreto, um arco que enche no sentido horário
conforme a carga e o desenho do aparelho no meio. Os desenhos são máscaras prontas para cada
tamanho (Lucide, ISC, recortadas do atlas do Halo), em vez de serem reduzidas de uma imagem
grande, por isso ficam nítidas mesmo em 16 px. Créditos em ``docs/licencas``.

Cores do arco:
- carga normal: a cor da barra de tarefas (branco no tema escuro, preto no claro)
- até 10 pontos acima do nível baixo: âmbar
- no nível baixo: vermelho
- carregando: verde
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .models import DeviceKind

SIZES = (16, 20, 24, 32, 40, 48, 64)
STYLES = ("canto", "aparelho", "porcentagem")  # canto = desenho + porcentagem pequena num canto

RED = (232, 17, 35)
AMBER = (255, 185, 0)
GREEN = (16, 196, 80)
BLUE = (0, 170, 255)
NEUTRAL_OPACITY = 230  # ~90%, como a tinta dos ícones do próprio Windows
OFFLINE_ALPHA = 110

_CANVAS = 256  # o anel é desenhado em 256 px e reduzido por média de área (sem halo do LANCZOS)
_U = _CANVAS / 64  # o desenho usa coordenadas de um ícone de 64 unidades
_RING_RADIUS = 31.5
_RING_WIDTH = 5.0  # ~1,25 px em 16 px, ~2 px em 28 px

_ATLAS = Path(__file__).with_name("assets") / "glyphs.png"
_ATLAS_ROWS = {DeviceKind.HEADSET: 0, DeviceKind.MOUSE: 1, DeviceKind.KEYBOARD: 2, DeviceKind.OTHER: 3}
_FONT_FILES = ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")


def arc_color(percentage: int | None, charging: bool, low: int, ink: tuple = (255, 255, 255)) -> tuple:
    """Verde carregado (50% ou mais), amarelo na metade, vermelho perto de acabar, azul carregando."""
    if charging:
        return BLUE
    if percentage is None:
        return ink
    if percentage <= max(low, 5):
        return RED
    if percentage < 50:
        return AMBER
    return GREEN


@lru_cache(maxsize=1)
def _atlas() -> Image.Image:
    with Image.open(_ATLAS) as img:
        return img.convert("L")


@lru_cache(maxsize=64)
def glyph_mask(kind: DeviceKind, size: int) -> Image.Image:
    """Máscara (modo L) do desenho do aparelho no tamanho exato; tamanhos fora da lista são reduzidos."""
    exact = size if size in SIZES else next((s for s in SIZES if s >= size), SIZES[-1])
    row = _ATLAS_ROWS.get(kind, _ATLAS_ROWS[DeviceKind.OTHER])
    x = sum(s for s in SIZES if s < exact)
    mask = _atlas().crop((x, row * 64, x + exact, row * 64 + exact))
    if exact != size:
        mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    return mask


@lru_cache(maxsize=16)
def _font(px: int) -> ImageFont.ImageFont:
    for name in _FONT_FILES:
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default(px)


def _u(v: float) -> int:
    return int(round(v * _U))


def _draw_number(draw: ImageDraw.ImageDraw, text: str, fill: tuple) -> None:
    """A porcentagem dentro do anel, o maior possível sem encostar nele."""
    max_w, max_h = _u(40), _u(30)
    px = int(max_h * 1.4)
    for _ in range(6):
        font = _font(px)
        x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=font)
        scale = min(max_w / max(x1 - x0, 1), max_h / max(y1 - y0, 1))
        if scale >= 0.98:
            break
        px = max(8, int(px * scale))
    draw.text((_u(32) - (x0 + x1) / 2, _u(32) - (y0 + y1) / 2), text, font=font, fill=fill)


# fonte de pixels 3 x 5 para os números em 16-23 px
_PIXEL_FONT = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    "-": ("000", "000", "111", "000", "000"),
}


def pixel_scale(size: int) -> int:
    """Escala inteira da fonte de pixels: dígitos de ~36% da altura do ícone (2x em 24-32 px)."""
    return max(1, round(size * 0.36 / 5))


def _text_mask(text: str, size: int) -> Image.Image:
    """O número do canto como máscara justa, em pixels inteiros (nítido, sem borrar ao reduzir)."""
    scale = pixel_scale(size)
    w = len(text) * 4 - 1
    m = Image.new("L", (w * scale, 5 * scale), 0)
    d = ImageDraw.Draw(m)
    for i, ch in enumerate(text):
        for y, row in enumerate(_PIXEL_FONT.get(ch, _PIXEL_FONT["-"])):
            for x, bit in enumerate(row):
                if bit == "1":
                    x0, y0 = (i * 4 + x) * scale, y * scale
                    d.rectangle((x0, y0, x0 + scale - 1, y0 + scale - 1), fill=255)
    return m


def _glyph_layer(kind: DeviceKind, variant: str, inner: int) -> Image.Image:
    """O desenho do aparelho como máscara ``inner`` x ``inner`` ocupando o quadro todo."""
    from . import glyphs

    variant = glyphs.normalize(kind, variant)
    if variant != "halo":
        return glyphs.mask(kind, variant, inner)
    # o atlas tem margem para o anel: recorta o desenho e amplia para o quadro
    big = glyph_mask(kind, 64)
    box = big.getbbox() or (0, 0, 64, 64)
    crop = big.crop(box)
    side = max(crop.size)
    square = Image.new("L", (side, side), 0)
    square.paste(crop, ((side - crop.width) // 2, (side - crop.height) // 2))
    return square.resize((inner, inner), Image.Resampling.LANCZOS)


def render_corner(
    kind: DeviceKind,
    percentage: int | None,
    *,
    charging: bool = False,
    online: bool = True,
    size: int = 16,
    dark_taskbar: bool = True,
    low: int = 20,
    glyph: str = "halo",
    corner: str = "direita",
) -> Image.Image:
    """Desenho do aparelho grande + a porcentagem pequena num canto de baixo (com fundo para ler)."""
    ink = (255, 255, 255) if dark_taskbar else (0, 0, 0)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    inner = max(8, round(size * 0.84))
    gm = _glyph_layer(kind, glyph, inner)
    a = round((255 if online else OFFLINE_ALPHA) * NEUTRAL_OPACITY / 255)
    layer = Image.new("RGBA", (inner, inner), ink + (0,))
    layer.putalpha(gm.point(lambda v: round(v * a / 255)))
    gx = 0 if corner != "esquerda" else size - inner
    img.alpha_composite(layer, (gx, 0))

    _draw_badge(img, percentage, charging, online, low, dark_taskbar, corner)
    return img


def _draw_badge(img, percentage, charging, online, low, dark_taskbar, corner) -> None:
    """A porcentagem pequena num canto de baixo, com fundo escuro sólido para ler."""
    size = img.width
    ink = (255, 255, 255) if dark_taskbar else (0, 0, 0)
    bg = (12, 12, 12) if dark_taskbar else (255, 255, 255)
    active = online and percentage is not None
    text = str(percentage) if active else "--"
    tm = _text_mask(text, size)
    pad = 1 if size < 24 else max(1, pixel_scale(size) - 1 + round(size * 0.02))
    bw, bh = tm.width + pad * 2, tm.height + pad * 2
    bx = size - bw if corner != "esquerda" else 0
    by = size - bh
    pill = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle(
        (0, 0, bw - 1, bh - 1), radius=max(1, bh // 4), fill=bg + (255 if active else 140,)
    )
    img.alpha_composite(pill, (bx, by))
    color = arc_color(percentage, charging and online, low, ink) if active or charging else ink
    alpha = 255 if active else OFFLINE_ALPHA
    tl = Image.new("RGBA", tm.size, color + (0,))
    tl.putalpha(tm.point(lambda v: round(v * alpha / 255)))
    img.alpha_composite(tl, (bx + pad, by + pad))


def render(
    kind: DeviceKind,
    percentage: int | None,
    *,
    charging: bool = False,
    online: bool = True,
    size: int = 16,
    dark_taskbar: bool = True,
    low: int = 20,
    style: str = "canto",
    pulse: float = 1.0,
    glyph: str = "halo",
    corner: str = "direita",
    ring: bool | None = None,
    number: bool | None = None,
) -> Image.Image:
    """Um ícone RGBA ``size`` x ``size``.

    ``ring`` (círculo de bateria) e ``number`` (porcentagem no canto) podem ser combinados; sem eles,
    vale o ``style`` antigo ("canto" = só número, "aparelho" = só círculo, "porcentagem" = número no círculo).

    ``style="aparelho"`` mostra o desenho do aparelho (a porcentagem fica na dica do mouse);
    ``style="porcentagem"`` mostra o número no lugar do desenho. ``pulse`` (0 a 1) é o brilho
    do arco, usado na animação de carregando.
    """
    if ring is not None or number is not None:
        ring, number = bool(ring), bool(number)
        if not ring and not number:
            ring = True
        if number and not ring:
            style = "canto"
        else:
            style = "aparelho"
    if style == "canto":
        return render_corner(
            kind,
            percentage,
            charging=charging,
            online=online,
            size=size,
            dark_taskbar=dark_taskbar,
            low=low,
            glyph=glyph,
            corner=corner,
        )
    ink = (255, 255, 255) if dark_taskbar else (0, 0, 0)
    active = online and (percentage is not None or charging)
    alpha = 255 if active else OFFLINE_ALPHA

    img = Image.new("RGBA", (_CANVAS, _CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, w = _RING_RADIUS, _RING_WIDTH
    box = (_u(32 - r), _u(32 - r), _u(32 + r), _u(32 + r))

    # trilho
    draw.ellipse(box, outline=ink + (round((70 if active else 45) * NEUTRAL_OPACITY / 255),), width=_u(w))

    # arco da carga
    if active:
        color = arc_color(percentage, charging, low, ink)
        opacity = NEUTRAL_OPACITY if color == ink else 255
        fill = color + (int(opacity * max(0.0, min(1.0, pulse))),)
        if percentage is None:  # carregando sem saber quanto: quatro traços, nunca um número inventado
            for start in range(-90, 270, 90):
                draw.arc(box, start, start + 45, fill=fill, width=_u(w))
        elif percentage >= 100:
            draw.ellipse(box, outline=fill, width=_u(w))
        elif percentage > 0:
            end = -90 + 360 * max(percentage, 2) / 100
            draw.arc(box, -90, end, fill=fill, width=_u(w))
            rr = r - w / 2  # pontas arredondadas
            for angle in (-90, end):
                t = math.radians(angle)
                x, y = 32 + rr * math.cos(t), 32 + rr * math.sin(t)
                draw.ellipse((_u(x - w / 2), _u(y - w / 2), _u(x + w / 2), _u(y + w / 2)), fill=fill)

    show_number = style == "porcentagem"
    if show_number:
        text = f"{percentage}" if active and percentage is not None else "--"
        col = arc_color(percentage, False, low, ink) if active else ink
        _draw_number(draw, text, col + (round(alpha * NEUTRAL_OPACITY / 255) if col == ink else alpha,))

    # média de área: preserva a espessura de 1 px do anel em 16 px
    img = img.resize((size, size), Image.Resampling.BOX)
    with_badge = bool(ring) and bool(number)

    if not show_number:
        # o desenho ocupa o maior quadrado que cabe dentro do anel (lado ~ diâmetro interno / raiz de 2)
        inner_d = (2 * (_RING_RADIUS - _RING_WIDTH) / 64) * size
        inner = max(6, round(inner_d / math.sqrt(2) * 1.24))
        mask = Image.new("L", (size, size), 0)
        mask.paste(_glyph_layer(kind, glyph, inner), ((size - inner) // 2, (size - inner) // 2))
        layer = Image.new("RGBA", (size, size), ink + (0,))
        a = round(alpha * NEUTRAL_OPACITY / 255)
        layer.putalpha(mask.point(lambda v: round(v * a / 255)))
        img = Image.alpha_composite(img, layer)
    if with_badge:
        _draw_badge(img, percentage, charging, online, low, dark_taskbar, corner)
    return img


def render_gauge(
    text: str,
    fraction: float | None,
    level: str = "ok",
    *,
    size: int = 16,
    dark_taskbar: bool = True,
) -> Image.Image:
    """Ícone de um sensor fixado: o anel vira um medidor (``fraction`` de 0 a 1) e o valor fica no meio.

    ``level`` é "ok" (cor da barra), "warn" (âmbar), "crit" (vermelho) ou "unknown" (apagado).
    """
    ink = (255, 255, 255) if dark_taskbar else (0, 0, 0)
    active = fraction is not None and level != "unknown"
    color = {"warn": AMBER, "crit": RED}.get(level, ink)
    img = Image.new("RGBA", (_CANVAS, _CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, w = _RING_RADIUS, _RING_WIDTH
    box = (_u(32 - r), _u(32 - r), _u(32 + r), _u(32 + r))
    draw.ellipse(box, outline=ink + (round((70 if active else 45) * NEUTRAL_OPACITY / 255),), width=_u(w))
    if active:
        f = max(0.0, min(1.0, fraction))
        fill = color + (NEUTRAL_OPACITY if color == ink else 255,)
        if f >= 1:
            draw.ellipse(box, outline=fill, width=_u(w))
        elif f > 0:
            end = -90 + 360 * max(f, 0.02)
            draw.arc(box, -90, end, fill=fill, width=_u(w))
            rr = r - w / 2
            for angle in (-90, end):
                t = math.radians(angle)
                x, y = 32 + rr * math.cos(t), 32 + rr * math.sin(t)
                draw.ellipse((_u(x - w / 2), _u(y - w / 2), _u(x + w / 2), _u(y + w / 2)), fill=fill)
    alpha = 255 if active else OFFLINE_ALPHA
    _draw_number(draw, text or "--", color + (round(alpha * NEUTRAL_OPACITY / 255) if color == ink else alpha,))
    return img.resize((size, size), Image.Resampling.BOX)


def _sizes(extra: tuple[int, ...]) -> list[int]:
    return sorted(set(SIZES) | {s for s in extra if 8 <= s <= 256}, reverse=True)


def render_gauge_set(
    text: str, fraction: float | None, level: str = "ok", *, extra_sizes: tuple[int, ...] = (), **kwargs
) -> list[Image.Image]:
    return [render_gauge(text, fraction, level, size=s, **kwargs) for s in _sizes(extra_sizes)]


def render_set(
    kind: DeviceKind, percentage: int | None, *, extra_sizes: tuple[int, ...] = (), **kwargs
) -> list[Image.Image]:
    """Todos os tamanhos, do maior para o menor (a ordem que o .ico espera).

    ``extra_sizes`` acrescenta tamanhos fora da lista, como os 28 px da bandeja em 175% de escala.
    """
    return [render(kind, percentage, size=s, **kwargs) for s in _sizes(extra_sizes)]


def save_ico(images: list[Image.Image], path: str | Path) -> None:
    images = sorted(images, key=lambda im: im.width, reverse=True)
    images[0].save(path, format="ICO", sizes=[im.size for im in images], append_images=images[1:])


# --- animação de carregando ---------------------------------------------------
BREATH_FRAMES = 30
BREATH_PERIOD = 3.0  # segundos por ciclo
BREATH_DEPTH = 0.85


def breath_level(phase: float) -> float:
    """Brilho 0..1 do arco numa fase 0..1: uma onda suave que demora mais no claro."""
    k = (0.5 + 0.5 * math.cos(2 * math.pi * phase)) ** 0.7
    return (1 - BREATH_DEPTH) + BREATH_DEPTH * k


# --- prévia -------------------------------------------------------------------
def preview_sheet(dark_taskbar: bool = True, scale: int = 6) -> Image.Image:
    """Imagem com exemplos de cada aparelho e estado, ampliada sem suavizar (como fica na tela)."""
    bg = (32, 32, 32) if dark_taskbar else (243, 243, 243)
    states = [
        (81, False, True),
        (45, False, True),
        (25, False, True),
        (12, False, True),
        (60, True, True),
        (100, False, True),
        (None, False, False),
    ]
    kinds = [DeviceKind.HEADSET, DeviceKind.MOUSE, DeviceKind.KEYBOARD]
    cell = 16 * scale + 12
    rows = [(k, "aparelho") for k in kinds] + [(DeviceKind.MOUSE, "porcentagem")]
    sheet = Image.new("RGB", (cell * len(states) + 12, cell * len(rows) + 12), bg)
    for ri, (kind, style) in enumerate(rows):
        for ci, (pct, charging, online) in enumerate(states):
            icon = render(kind, pct, charging=charging, online=online, size=16, dark_taskbar=dark_taskbar, style=style)
            big = icon.resize((16 * scale, 16 * scale), Image.Resampling.NEAREST)
            sheet.paste(big, (12 + ci * cell, 12 + ri * cell), big)
    return sheet
