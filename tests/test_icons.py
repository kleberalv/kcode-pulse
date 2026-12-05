import pytest
from PIL import Image

from kcode_pulse.icons import (
    AMBER,
    BLUE,
    GREEN,
    RED,
    SIZES,
    arc_color,
    breath_level,
    glyph_mask,
    preview_sheet,
    render,
    render_gauge,
    render_set,
    save_ico,
)
from kcode_pulse.models import DeviceKind, level_of

WHITE = (255, 255, 255)


def pixels(img):
    data = img.convert("RGBA").tobytes()
    return [tuple(data[i : i + 4]) for i in range(0, len(data), 4)]


@pytest.mark.parametrize("kind", list(DeviceKind))
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("style", ["canto", "aparelho", "porcentagem"])
def test_render_every_kind_size_and_style(kind, size, style):
    img = render(kind, 81, size=size, style=style)
    assert img.size == (size, size)
    assert img.mode == "RGBA"
    assert img.getbbox() is not None


@pytest.mark.parametrize("kind", [DeviceKind.HEADSET, DeviceKind.MOUSE, DeviceKind.KEYBOARD])
def test_glyph_masks_are_exact_per_size(kind):
    for size in SIZES:
        mask = glyph_mask(kind, size)
        assert mask.size == (size, size) and mask.mode == "L"
        assert mask.getextrema()[1] > 200  # traço cheio, não uma redução borrada


def test_arc_colors_follow_level():
    assert arc_color(80, False, 20) == GREEN  # carregado
    assert arc_color(50, False, 20) == GREEN
    assert arc_color(30, False, 20) == AMBER  # na metade
    assert arc_color(20, False, 20) == RED  # perto de acabar
    assert arc_color(12, True, 20) == BLUE  # carregando


def _ring_pixel_colors(img):
    """Cores bem opacas no contorno do ícone (onde fica o anel)."""
    n = img.width
    edge = [(x, 0) for x in range(n)] + [(x, n - 1) for x in range(n)]
    edge += [(0, y) for y in range(n)] + [(n - 1, y) for y in range(n)]
    return {img.getpixel(p)[:3] for p in edge if img.getpixel(p)[3] > 150}


def test_low_battery_ring_is_red_and_charging_green():
    assert RED in _ring_pixel_colors(render(DeviceKind.MOUSE, 100, low=100, size=32, style="aparelho"))
    assert BLUE in _ring_pixel_colors(render(DeviceKind.MOUSE, 100, charging=True, size=32, style="aparelho"))
    assert GREEN in _ring_pixel_colors(render(DeviceKind.MOUSE, 90, size=32, ring=True))


def test_arc_length_follows_percentage():
    def lit(img):
        return sum(1 for p in pixels(img) if p[3] > 150)

    assert lit(render(DeviceKind.OTHER, 90, size=64, style="aparelho")) > lit(
        render(DeviceKind.OTHER, 30, size=64, style="aparelho")
    )


def test_offline_is_dimmed():
    on = render(DeviceKind.HEADSET, 50, size=32)
    off = render(DeviceKind.HEADSET, None, online=False, size=32)
    assert max(p[3] for p in pixels(off)) < max(p[3] for p in pixels(on))


def test_light_taskbar_uses_dark_ink():
    img = render(DeviceKind.KEYBOARD, 100, size=32, dark_taskbar=False, style="aparelho")
    center = img.crop((10, 10, 22, 22))  # o desenho fica no meio; o anel colorido, na borda
    opaque = [p for p in pixels(center) if p[3] > 150]
    assert opaque and all(max(p[:3]) < 60 for p in opaque)


def test_breath_stays_visible():
    levels = [breath_level(i / 30) for i in range(30)]
    assert max(levels) == pytest.approx(1.0) and min(levels) > 0.1


def test_level_of_respects_threshold():
    assert level_of(None) == "unknown"
    assert level_of(20) == "low"
    assert level_of(25, low=30) == "low"
    assert level_of(50) == "ok"


def test_save_ico_contains_every_size(tmp_path):
    path = tmp_path / "t.ico"
    save_ico(render_set(DeviceKind.HEADSET, 60), path)
    with Image.open(path) as ico:
        assert set(SIZES) <= {w for w, _h in ico.info["sizes"]}


def test_preview_sheet():
    sheet = preview_sheet()
    assert sheet.width > 0 and sheet.height > 0


def test_gauge_icon_colors_and_fill():
    ok = render_gauge("62", 0.62, "ok", size=32)
    crit = render_gauge("95", 0.95, "crit", size=32)
    assert ok.size == (32, 32)
    assert RED in {p[:3] for p in pixels(crit) if p[3] > 200}
    off = render_gauge("--", None, "unknown", size=32)
    assert max(p[3] for p in pixels(off)) < max(p[3] for p in pixels(ok))


def test_extra_tray_size_is_drawn_natively():
    sizes = [im.width for im in render_set(DeviceKind.MOUSE, 50, extra_sizes=(28,))]
    assert 28 in sizes and sizes == sorted(sizes, reverse=True)


@pytest.mark.parametrize("size", [16, 24, 28, 32])
def test_corner_badge_shows_number_in_corner(size):
    img = render(DeviceKind.MOUSE, 15, size=size, low=20)  # estilo padrão: canto
    corner = img.crop((size // 2, size * 2 // 3, size, size))
    assert RED in {p[:3] for p in pixels(corner) if p[3] > 200}  # número vermelho no canto direito
    left = render(DeviceKind.MOUSE, 15, size=size, low=20, corner="esquerda").crop((0, size * 2 // 3, size // 2, size))
    assert RED in {p[:3] for p in pixels(left) if p[3] > 200}


def test_corner_charging_is_green_and_offline_dim():
    assert BLUE in {p[:3] for p in pixels(render(DeviceKind.HEADSET, 60, charging=True, size=28)) if p[3] > 200}
    off = render(DeviceKind.HEADSET, None, online=False, size=28)
    on = render(DeviceKind.HEADSET, 60, size=28)
    assert max(p[3] for p in pixels(off)) < max(p[3] for p in pixels(on))


def test_every_glyph_variant_draws():
    from kcode_pulse import glyphs

    for kind, variants in glyphs.VARIANTS.items():
        for vid, _name in variants:
            for size in (16, 28):
                m = glyphs.mask(kind, vid, size)
                assert m.size == (size, size) and m.getbbox() is not None, (kind, vid)
            assert render(kind, 50, size=28, glyph=vid).getbbox() is not None
    assert glyphs.normalize(DeviceKind.MOUSE, "inexistente") == "halo"


def test_ring_number_combinations():
    only_ring = render(DeviceKind.MOUSE, 15, size=28, ring=True, number=False)
    both = render(DeviceKind.MOUSE, 15, size=28, ring=True, number=True)
    only_num = render(DeviceKind.MOUSE, 15, size=28, ring=False, number=True)
    corner = (14, 18, 28, 28)
    assert only_ring.crop(corner).tobytes() != both.crop(corner).tobytes()  # o número aparece no canto
    assert both.tobytes() != only_num.tobytes()  # e o círculo continua
    none = render(DeviceKind.MOUSE, 15, size=28, ring=False, number=False)
    assert none.tobytes() == only_ring.tobytes()  # nenhum dos dois: vale o círculo
