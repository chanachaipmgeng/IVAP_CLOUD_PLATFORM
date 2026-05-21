"""Training run artifact parsing (results.csv)."""

import os

import pytest

from app.services.training_run_artifacts_service import parse_results_csv


def test_parse_results_csv_ultralytics_layout(tmp_path):
    csv_path = tmp_path / "results.csv"
    csv_path.write_text(
        "epoch,train/box_loss,val/box_loss,metrics/mAP50(B)\n"
        "1,1.2,0.9,0.45\n"
        "2,0.8,0.7,0.62\n",
        encoding="utf-8",
    )
    parsed = parse_results_csv(str(csv_path))
    assert parsed is not None
    assert parsed["epochs"] == [1, 2]
    names = {s["key"] for s in parsed["series"]}
    assert "train/box_loss" in names
    assert "val/box_loss" in names
    assert "metrics/mAP50(B)" in names


def test_parse_results_csv_missing_file():
    assert parse_results_csv(os.path.join("nope", "results.csv")) is None


def test_parse_results_csv_strips_inf_for_json(tmp_path):
    """Ultralytics can write inf in val/cls_loss; API must not 500 on JSON encode."""
    csv_path = tmp_path / "results.csv"
    csv_path.write_text(
        "epoch,train/box_loss,val/cls_loss,metrics/mAP50(B)\n"
        "1,1.2,inf,0.45\n"
        "2,0.8,3.1,0.62\n",
        encoding="utf-8",
    )
    parsed = parse_results_csv(str(csv_path))
    assert parsed is not None
    cls_series = next(s for s in parsed["series"] if s["key"] == "val/cls_loss")
    assert cls_series["values"] == [None, 3.1]
