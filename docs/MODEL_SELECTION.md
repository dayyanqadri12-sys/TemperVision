# TamperVision model-selection record

This record prevents a validation-only improvement from silently replacing a
model that generalizes better. The web application keeps the frozen v3 models
unless a candidate improves the relevant validation and cross-dataset evidence
without an unacceptable false-positive trade-off.

## Active application models

- Classifier: `classifier_multidataset_v3_forensic`
- Localizer: `segmenter_multidataset_v3_highres320`

The active paths are defined in `backend/app/analysis_service.py`.

## Classifier comparison

| Model | Validation macro-F1 | COVERAGE macro-F1 | Decision |
| --- | ---: | ---: | --- |
| v3 forensic classifier | 0.6695 | 0.4950 | Keep |
| v4 focal-loss classifier | 0.6781 | 0.4768 | Reject |

V4 increased synthetic copy-move recall from 0.42 to 0.51, but its external
macro-F1 fell and it produced more false positives on unfamiliar authentic
images. This is not a reliable overall improvement.

## Localizer comparison

| Model | Validation Dice | Validation authentic FP area | COVERAGE Dice | COVERAGE authentic FP area | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| v3 320px localizer | 0.3549 | 0.0698 | 0.2648 | 0.1171 | Keep |
| v4 320px patch localizer | 0.3492 | 0.0986 | 0.2860 | 0.1413 | Reject |

V4 found somewhat more overlap on COVERAGE, but it regressed on combined
validation and highlighted substantially more pixels in authentic images on
both validation and COVERAGE. The trade-off is not strong enough to replace
the more conservative v3 heatmap model.

## Experiment artifacts

- V3 validation error analysis:
  `outputs/error_analysis/v3_validation/error_analysis.json`
- V4 classifier report:
  `outputs/checkpoints/classifier_v4_hard_focal/coverage_development_evaluation.json`
- V4 classifier error analysis:
  `outputs/error_analysis/v4_hard_classifier_validation/error_analysis.json`
- V4 localizer report:
  `outputs/checkpoints/segmenter_v4_patch320/coverage_development_evaluation.json`
- V4 localizer error analysis:
  `outputs/error_analysis/v4_patch_localizer_validation/error_analysis.json`

## Conclusion

The two v4 experiments are retained as reproducible negative results. They
show that lower training loss or one improved metric is not enough to justify
deployment. The FYP application continues to use v3, and its reports must
describe the output as AI-assisted screening rather than forensic proof.
