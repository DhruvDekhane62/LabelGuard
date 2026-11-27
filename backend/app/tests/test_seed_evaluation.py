import os

from app.seed.label_generator import generate_label_png
from app.seed.specs import build_synthetic_specs
from app.services.evaluation.evaluator import evaluate_against_ground_truth


def test_synthetic_label_generator_creates_20_plus_pngs(tmp_path):
    specs = build_synthetic_specs()
    assert len(specs) >= 20

    # Generate first 4 including barcodes and symbols
    for spec in specs[:4]:
        path, text, fields, elements = generate_label_png(
            spec, product_name="Synthetic Test Device", output_dir=str(tmp_path)
        )
        assert os.path.exists(path)
        assert fields["udi_di"] == spec.printed_udi
        assert len(elements) >= 4
        assert "Synthetic" in text


def test_ground_truth_evaluation_achieves_high_precision_and_recall():
    report = evaluate_against_ground_truth(db=None)
    assert report["total_labels_evaluated"] >= 20
    assert report["overall"]["precision"] == 1.0
    assert report["overall"]["recall"] == 1.0
    assert report["overall"]["f1"] == 1.0
    assert report["time_metrics"]["time_saved_pct"] > 50
