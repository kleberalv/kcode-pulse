"""A marca do KCode Pulse: um quadrado escuro arredondado com uma linha de pulso em degradê.

Usada no ícone de status da bandeja, na janela e no atalho do Windows. A mesma forma existe em
SVG (``LOGO_SVG``) para a interface.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

ACCENT_A = (0, 194, 255)  # ciano
ACCENT_B = (43, 227, 139)  # verde
BG_TOP = (28, 33, 42)
BG_BOTTOM = (12, 14, 18)

# linha de pulso num quadro de 64 x 64
PULSE = [(10, 34), (22, 34), (27, 22), (33, 46), (39, 16), (44, 34), (54, 34)]

LOGO_SVG = (
    '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<defs><linearGradient id="kp-bg" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#1c212a"/><stop offset="1" stop-color="#0c0e12"/></linearGradient>'
    '<linearGradient id="kp-ac" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#00c2ff"/><stop offset="1" stop-color="#2be38b"/></linearGradient></defs>'
    '<rect x="2" y="2" width="60" height="60" rx="15" fill="url(#kp-bg)"/>'
    '<rect x="2.5" y="2.5" width="59" height="59" rx="14.5" fill="none" stroke="#ffffff" stroke-opacity=".08"/>'
    '<polyline points="' + " ".join(f"{x},{y}" for x, y in PULSE) + '" fill="none" stroke="url(#kp-ac)" '
    'stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def _lerp(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=True))


def render_logo(size: int) -> Image.Image:
    ss = 8 if size <= 64 else 4
    n = size * ss
    k = n / 64
    # fundo em degradê vertical, recortado no quadrado arredondado
    bg = Image.new("RGBA", (n, n))
    px = ImageDraw.Draw(bg)
    for y in range(n):
        px.line([(0, y), (n, y)], fill=_lerp(BG_TOP, BG_BOTTOM, y / max(n - 1, 1)) + (255,))
    mask = Image.new("L", (n, n), 0)
    inset = 2 * k if size >= 24 else 0.5 * k
    ImageDraw.Draw(mask).rounded_rectangle((inset, inset, n - inset, n - inset), radius=15 * k, fill=255)
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    img.paste(bg, (0, 0), mask)
    # linha de pulso em degradê horizontal (máscara da linha x faixa de cor)
    line = Image.new("L", (n, n), 0)
    width = round((5 if size >= 32 else 7) * k)
    pts = [(x * k, y * k) for x, y in PULSE]
    d = ImageDraw.Draw(line)
    d.line(pts, fill=255, width=width, joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    grad = Image.new("RGBA", (n, n))
    gd = ImageDraw.Draw(grad)
    for x in range(n):
        gd.line([(x, 0), (x, n)], fill=_lerp(ACCENT_A, ACCENT_B, x / max(n - 1, 1)) + (255,))
    img.paste(grad, (0, 0), line)
    return img.resize((size, size), Image.Resampling.LANCZOS)


ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


@lru_cache(maxsize=1)
def app_icon_set() -> tuple[Image.Image, ...]:
    return tuple(render_logo(s) for s in sorted(ICON_SIZES, reverse=True))


def write_app_icon(path: Path) -> Path:
    """Grava o .ico da marca (para o atalho do Windows e a janela)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    images = list(app_icon_set())
    images[0].save(path, format="ICO", sizes=[im.size for im in images], append_images=images[1:])
    return path
