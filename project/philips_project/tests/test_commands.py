"""Tests for the IQ & light command catalog and AWB safety guards."""

from __future__ import annotations

import pytest

from philips_iq_tool.core.commands import (
    AWB_MODEL_WARNING,
    COMMAND_CATALOG,
    check_command_warning,
    format_iq_ccm_command,
    get_command_by_key,
    parse_iq_ccm_matrix,
)

EXPECTED_KEYS = {
    "iq_status",
    "iq_ae_get",
    "iq_ae_set",
    "iq_ae_weight",
    "iq_ae_dump",
    "iq_exp",
    "iq_gain",
    "iq_color",
    "iq_gamma",
    "iq_awb",
    "iq_ccm",
    "iq_sharpen",
    "iq_bf",
    "iq_enable",
    "iq_reset",
    "iq_ae_set log",
    "camera_light_set",
}


def test_catalog_contains_all_readme_commands() -> None:
    keys = {spec.key for spec in COMMAND_CATALOG}
    assert EXPECTED_KEYS.issubset(keys)
    assert len(COMMAND_CATALOG) == len(EXPECTED_KEYS)


def test_each_command_has_help_and_examples() -> None:
    for spec in COMMAND_CATALOG:
        assert spec.syntax.strip()
        assert spec.description.strip()
        assert len(spec.examples) >= 1
        help_text = spec.format_help_text()
        assert "【指令語法】" in help_text
        assert "【常用範例】" in help_text
        for ex in spec.examples:
            assert ex in help_text


def test_awb_command_includes_model_warning() -> None:
    awb = get_command_by_key("iq_awb")
    assert awb is not None
    assert awb.warning == AWB_MODEL_WARNING
    help_text = awb.format_help_text()
    assert "model = 1" in help_text
    assert "rg_bg.range" in help_text


@pytest.mark.parametrize(
    "cmd",
    [
        "iq_awb model 1",
        "  IQ_AWB   model  1  ",
        "iq_awb model 1 extra",
    ],
)
def test_check_command_warning_flags_awb_model_1(cmd: str) -> None:
    warning = check_command_warning(cmd)
    assert warning is not None
    assert "assert" in warning


@pytest.mark.parametrize(
    "cmd",
    [
        "iq_awb",
        "iq_awb model 0",
        "iq_awb model 2",
        "iq_awb model 3",
        "iq_awb model 10",
        "iq_status",
        "camera_light_set white 50",
    ],
)
def test_check_command_warning_allows_safe_commands(cmd: str) -> None:
    assert check_command_warning(cmd) is None


def test_parse_iq_ccm_matrix_valid_lines() -> None:
    line = "IQ_CCM: hw=ON [[1.000, 0.000, 0.000], [0.000, 1.000, 0.000], [0.000, 0.000, 1.000]]"
    parsed = parse_iq_ccm_matrix(line)
    assert parsed == (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)

    line_neg = (
        "IQ_CCM: hw=OFF [[2.477, -1.383, -0.094], [-0.374, 1.374, 0.001], [-0.154, 0.001, 1.153]]"
    )
    parsed_neg = parse_iq_ccm_matrix(line_neg)
    assert parsed_neg == pytest.approx(
        (2.477, -1.383, -0.094, -0.374, 1.374, 0.001, -0.154, 0.001, 1.153)
    )


def test_parse_iq_ccm_matrix_ignores_unrelated_lines() -> None:
    assert parse_iq_ccm_matrix("IPA status: OK") is None
    assert parse_iq_ccm_matrix("IQ_CCM: hw=ON [[1.0, 0.0]]") is None


def test_format_iq_ccm_command() -> None:
    cmd = format_iq_ccm_command([2.477, -1.383, -0.094, -0.374, 1.374, 0.001, -0.154, 0.001, 1.153])
    assert cmd == "iq_ccm 2.477 -1.383 -0.094 -0.374 1.374 0.001 -0.154 0.001 1.153"

    with pytest.raises(ValueError):
        format_iq_ccm_command([1.0, 2.0])
    with pytest.raises(ValueError):
        format_iq_ccm_command([float("nan")] * 9)
