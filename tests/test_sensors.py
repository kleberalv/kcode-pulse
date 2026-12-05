import pytest

from kcode_pulse.sensors import (
    Provider,
    Reading,
    SensorHub,
    cpu_load_from_times,
    pick_cpu_temperature,
)


def test_cpu_load_from_times():
    # kernel inclui o tempo ocioso: 100 de total, 25 ocioso -> 75%
    assert cpu_load_from_times((0, 0, 0), (25, 60, 40)) == pytest.approx(75.0)
    assert cpu_load_from_times((10, 10, 10), (10, 10, 10)) is None


def test_pick_cpu_temperature_prefers_package_and_tctl():
    assert pick_cpu_temperature([("Core #1", 50.0), ("CPU Package", 61.0), ("Core #2", 70.0)]) == 61.0
    assert pick_cpu_temperature([("Core (Tctl/Tdie)", 66.5), ("CCD1 (Tdie)", 60.0)]) == 66.5
    assert pick_cpu_temperature([("Core #1", 50.0), ("Core #2", 57.0), ("Core Distance to TjMax #1", 40.0)]) == 57.0
    assert pick_cpu_temperature([("Core #1", None), ("Core #2", 0.0)]) is None


def test_reading_levels_and_texts():
    r = Reading("gpu.temp", "gpu", "Temperatura", 81.4, "°C", warn=80, crit=88)
    assert r.level() == "warn"
    assert r.text() == "81°C"
    assert r.short_text() == "81"
    assert "Placa de vídeo temperatura: 81°C" == r.tooltip()
    assert Reading("x", "cpu", "Uso", None, "%").level() == "unknown"
    assert Reading("x", "cpu", "Uso", None, "%").short_text() == "--"


def test_reading_short_text_fits_ring():
    assert Reading("f", "fan", "Fan 1", 1240, "RPM").short_text() == "1.2k"
    assert Reading("f", "fan", "Fan 1", 860, "RPM").short_text() == "860"
    assert Reading("r", "ram", "Em uso", 6.12, "GB").short_text() == "6.1"
    assert Reading("v", "gpu", "Memória de vídeo", 9.5, "GB").text() == "9,5 GB"
    assert len(Reading("c", "cpu", "Clock", 4521, "MHz").short_text()) <= 3


class FakeProvider(Provider):
    name = "fake"

    def __init__(self, readings):
        super().__init__()
        self.readings = readings

    def read(self):
        return self.readings


class BrokenProvider(Provider):
    name = "quebrado"

    def read(self):
        raise RuntimeError("boom")


def test_hub_merges_sorts_and_survives_broken_provider():
    fans = FakeProvider([Reading("fan.1", "fan", "Fan 1", 900, "RPM")])
    cpu = FakeProvider([Reading("cpu.load", "cpu", "Uso", 12, "%")])
    hub = SensorHub([fans, BrokenProvider(), cpu])
    seen = []
    hub.subscribe(seen.append)
    snap = hub.poll_once()
    assert [r.id for r in snap.readings] == ["cpu.load", "fan.1"]
    assert seen and seen[0] is snap
    assert snap.by_id()["fan.1"].value == 900
    assert hub.snapshot() is snap


def test_reading_to_dict_has_level_and_text():
    d = Reading("cpu.temp", "cpu", "Temperatura", 92, "°C", warn=80, crit=90).to_dict()
    assert d["level"] == "crit" and d["text"] == "92°C" and d["id"] == "cpu.temp"


def test_metrics_follow_preferred_order():
    from kcode_pulse.sensors import sort_key

    ids = ["gpu.power", "gpu.clock", "gpu.vram", "gpu.load", "gpu.temp", "gpu.fan", "ram.speed", "ram.used", "cpu.load"]
    rs = [Reading(i, i.split(".")[0], "x", 1, "%") for i in ids]
    assert [r.id for r in sorted(rs, key=sort_key)] == [
        "cpu.load",
        "gpu.temp",
        "gpu.load",
        "gpu.fan",
        "gpu.vram",
        "gpu.clock",
        "gpu.power",
        "ram.used",
        "ram.speed",
    ]


def test_new_units_text():
    assert Reading("n", "net", "Download", 3.4, "MB/s").text() == "3,4 MB/s"
    assert Reading("n", "net", "Upload", 0.12, "MB/s").text() == "120 KB/s"
    assert Reading("v", "cpu", "Tensão", 1.256, "V").text() == "1,256 V"
    assert Reading("u", "sys", "Ligado há", 26.5, "h").text() == "1 d 2 h"
    assert Reading("u", "sys", "Ligado há", 5.6, "h").tooltip() == "Ligado há: 5 h 36 min"


def test_drivers_winget_command():
    from kcode_pulse.drivers import WINGET_ID, winget_command

    cmd = winget_command()
    assert cmd[:2] == ["winget", "install"] and WINGET_ID in cmd and "--exact" in cmd
