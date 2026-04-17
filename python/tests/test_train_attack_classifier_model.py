from pathlib import Path
import sys

import numpy as np

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from train_attack_classifier_model import _select_threshold  # noqa: E402


def test_select_threshold_prefers_ood_safe_candidate_with_good_coverage():
    supported_probabilities = np.array(
        [
            [0.92, 0.08],
            [0.88, 0.12],
            [0.10, 0.90],
            [0.15, 0.85],
        ],
        dtype=np.float64,
    )
    supported_labels = np.array([0, 0, 1, 1], dtype=np.int32)
    ood_probabilities = np.array(
        [
            [0.60, 0.40],
            [0.58, 0.42],
            [0.54, 0.46],
        ],
        dtype=np.float64,
    )

    result = _select_threshold(
        supported_probabilities,
        supported_labels,
        ood_probabilities,
        target_accuracy=0.90,
        max_ood_false_family_rate=0.05,
    )

    assert result.threshold > 0.60
    assert result.supported_family_top1_accuracy == 1.0
    assert result.ood_attack_false_family_rate == 0.0
    assert result.high_confidence_coverage >= 0.5
