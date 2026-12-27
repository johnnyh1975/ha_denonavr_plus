"""Tests for avr/models.py."""

from __future__ import annotations

from custom_components.denonavr_plus.avr.models import DeviceInfo, KnownAnswers

X2000 = DeviceInfo(model_name="AVR-X2000")


PSDYNEQ = {"dynamic_eq": "PSDYNEQ ?"}


def _known(**changes: object) -> KnownAnswers:
    data: dict[str, object] = {
        "model": "AVR-X2000",
        "firmware": None,
        "controls": {"dynamic_eq": True, "auto_standby": False},
    }
    data.update(changes)
    known = KnownAnswers.from_dict(data)
    assert known is not None
    return known


def test_answers_cover_the_receiver_they_came_from() -> None:
    assert _known().covers(X2000, {**PSDYNEQ, "auto_standby": "STBY?"})


def test_another_model_or_firmware_is_asked_again() -> None:
    assert not _known(model="AVR-X2600H").covers(X2000, PSDYNEQ)
    assert not _known(firmware="1.0").covers(X2000, PSDYNEQ)


def test_a_control_not_known_then_is_asked_again() -> None:
    """A control added in a later release, also one of a query asked before."""
    assert not _known().covers(X2000, {**PSDYNEQ, "lfc": "PSLFC ?"})
    assert not _known(controls={"trigger_1": True}).covers(X2000, {"trigger_1": "TR?", "trigger_3": "TR?"})


def test_a_round_trip_through_storage() -> None:
    known = _known()
    assert KnownAnswers.from_dict(known.as_dict()) == known


def test_anything_else_in_storage_is_ignored() -> None:
    assert KnownAnswers.from_dict(None) is None
    # As stored up to 2.2: which queries, not which controls.
    assert KnownAnswers.from_dict({"asked": ["TR?"], "answered": ["TR?"]}) is None
    assert KnownAnswers.from_check(None) is None
    assert KnownAnswers.from_check({"queries": []}) is None


def test_the_answers_of_a_capability_check() -> None:
    known = KnownAnswers.from_check(
        {
            "model": "AVR-X2000",
            "firmware": None,
            "queries": {
                "PSDYNEQ ?": {"result": "answered", "lines": ["PSDYNEQ ON"]},
                "STBY?": {"result": "no reply", "lines": []},
            },
        }
    )
    assert known is not None
    assert known.lines == ("PSDYNEQ ON",)
    assert known.covers(X2000, {**PSDYNEQ, "auto_standby": "STBY?"})
    assert not known.covers(X2000, {"lfc": "PSLFC ?"})


def test_the_firmware_names_the_dts_decoder_where_known() -> None:
    from custom_components.denonavr_plus.avr.models import DeviceInfo

    assert DeviceInfo(firmware_version="3.139.174", dts_version="4.30.10.15").firmware_text == (
        "3.139.174 (DTS 4.30.10.15)"
    )
    assert DeviceInfo(firmware_version="3.139.174").firmware_text == "3.139.174"
    assert DeviceInfo(dts_version="4.30.10.15").firmware_text is None


def test_the_interface_level_names_the_generation_on_the_device_card() -> None:
    from custom_components.denonavr_plus.avr.models import DeviceInfo

    assert DeviceInfo(comm_api_version=301).interface_text == "CommApiVers 0301"
    assert DeviceInfo().interface_text is None

