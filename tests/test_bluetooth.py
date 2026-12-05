import json

from kcode_pulse.bluetooth import device_id, guess_kind, parse_output
from kcode_pulse.ghub import DeviceRegistry
from kcode_pulse.models import Device, DeviceKind, format_hours


def test_guess_kind():
    assert guess_kind("WH-1000XM5") == DeviceKind.HEADSET
    assert guess_kind("Galaxy Buds2 Pro") == DeviceKind.HEADSET
    assert guess_kind("MX Master 3S") == DeviceKind.MOUSE
    assert guess_kind("MX Keys Mini") == DeviceKind.KEYBOARD
    assert guess_kind("Xbox Wireless Controller") == DeviceKind.OTHER


def test_parse_single_object_and_list():
    one = json.dumps({"name": "WH-1000XM5", "id": "BTHENUM\\X", "battery": 70, "status": "OK"})
    devs = parse_output(one)
    assert len(devs) == 1 and devs[0].percentage == 70 and devs[0].online
    assert devs[0].extra["source"] == "bluetooth" and devs[0].device_id == device_id("BTHENUM\\X")

    many = json.dumps(
        [
            {"name": "WH-1000XM5", "id": "BTHENUM\\A", "battery": 70, "status": "Unknown"},
            {"name": "WH-1000XM5", "id": "BTHLE\\B", "battery": 70, "status": "OK"},  # mesmo aparelho, outro nó
            {"name": "Controle", "id": "BTHLE\\C", "battery": "x"},
        ]
    )
    devs = parse_output(many)
    assert [d.name for d in devs] == ["WH-1000XM5"] and devs[0].online
    assert parse_output("") == [] and parse_output("não é json") == []


def test_sources_do_not_overwrite_each_other():
    reg = DeviceRegistry()
    reg.set_devices([Device("dev1", "G522", DeviceKind.HEADSET)], source="ghub")
    reg.update_battery("dev1", 60, False, 82.7)
    bt = parse_output(json.dumps({"name": "WH-1000XM5", "id": "BT1", "battery": 40, "status": "OK"}))
    reg.set_devices(bt, source="bluetooth")
    assert {d.name for d in reg.snapshot()} == {"G522", "WH-1000XM5"}
    reg.set_devices([Device("dev1", "G522", DeviceKind.HEADSET)], source="ghub")  # lista nova do G HUB
    g = next(d for d in reg.snapshot() if d.device_id == "dev1")
    assert g.percentage == 60 and g.hours_left == 82.7  # manteve a leitura
    assert any(d.name == "WH-1000XM5" for d in reg.snapshot())
    reg.set_devices([], source="bluetooth")
    assert [d.name for d in reg.snapshot()] == ["G522"]
    reg.mark_all_offline(source="ghub")
    assert reg.snapshot()[0].online is False


def test_hours_left_text():
    assert format_hours(82.7) == "3 dias"
    assert format_hours(30) == "30 h"
    assert format_hours(0.5) == "30 min"
    assert format_hours(1000) == "30+ dias"
    d = Device("d", "G915", DeviceKind.KEYBOARD, 81, hours_left=30)
    assert d.tooltip() == "G915 — 81% (≈ 30 h)"


def test_short_names():
    from kcode_pulse.models import short_name

    assert short_name("G915 X Lightspeed TKL Wireless RGB Mechanical Gaming Keyboard") == "G915 X Lightspeed TKL"
    assert short_name("G502 X PLUS Wireless Gaming Mouse") == "G502 X PLUS"
    assert short_name("G522 Gaming Headset") == "G522"
    assert short_name("Mouse") == "Mouse"
