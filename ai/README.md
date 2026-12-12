# TamperVision AI learning pipeline

The first AI component is the IMD2020 data loader in
`ai/data/imd2020_loader.py`. It does not train a model.

For each CSV row, the loader:

1. opens the image;
2. opens the corresponding mask when the image is manipulated;
3. creates an all-zero mask for an authentic image;
4. resizes images with bilinear interpolation;
5. resizes masks with nearest-neighbour interpolation;
6. thresholds masks at 128;
7. converts the image, mask, and label into PyTorch tensors.

The default tensor shapes are:

```text
One image: [3, 256, 256]
One mask:  [1, 256, 256]
One batch of eight images: [8, 3, 256, 256]
One batch of eight masks:  [8, 1, 256, 256]
```

Run the batch inspection from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\inspect_imd2020_loader.py
```

It writes a visual batch preview to `outputs/imd2020_train_batch.png`.

## First classifier

`ai/models/simple_cnn.py` contains the first learning-focused image classifier.
Its data flow is:

```text
[batch, 3, 256, 256]
    -> Conv 3 to 16 + BatchNorm + ReLU + MaxPool
    -> Conv 16 to 32 + BatchNorm + ReLU + MaxPool
    -> Conv 32 to 64 + BatchNorm + ReLU + MaxPool
    -> Conv 64 to 128 + BatchNorm + ReLU + MaxPool
    -> Global average pooling
    -> Dropout
    -> One output logit per image
```

The forward-pass inspection uses a real batch but does not train or save the
model:

```powershell
.\.venv\Scripts\python.exe scripts\inspect_classifier.py
```

The model returns raw logits. Training will use `BCEWithLogitsLoss`; display
probabilities will use `torch.sigmoid`.

## Classifier training loop

`ai/training/classifier_trainer.py` separates reusable training operations from
the command-line script in `scripts/train_classifier.py`.

Training uses a per-sample weighted binary cross-entropy loss. With the current
training split, authentic samples receive more loss weight because there are
fewer of them. Validation never updates the model and reports accuracy,
precision, recall, specificity, balanced accuracy, F1, and confusion counts.
Checkpoint selection uses macro-F1, which averages authentic-class F1 and
manipulated-class F1. This prevents an "always manipulated" model from being
selected merely because manipulated images are more common.

A short functionality test processes only two training and two validation
batches:

```powershell
.\.venv\Scripts\python.exe scripts\train_classifier.py `
  --epochs 1 `
  --batch-size 4 `
  --image-size 128 `
  --max-train-batches 2 `
  --max-validation-batches 2
```

Limited runs write `smoke_*.pt` checkpoints so they cannot be mistaken for a
fully trained model. A normal run writes `best_classifier.pt`,
`last_classifier.pt`, and `training_history.json` under
`outputs/checkpoints/classifier/`.

The training command supports three mutually exclusive balancing strategies:

- `weighted-loss`: ordinary shuffled batches with class-weighted BCE;
- `balanced-sampler`: approximately equal class sampling with ordinary BCE;
- `none`: ordinary shuffled batches and ordinary BCE.

Do not combine weighted loss and balanced sampling in the first experiments;
doing so would make it difficult to understand which change affected results.

## Transfer-learning classifier

`ai/models/mobilenet_classifier.py` uses ImageNet-pretrained
MobileNetV3-Small features. The loader still returns 0..1 tensors; the model
applies the matching ImageNet mean and standard-deviation normalization before
the forward pass.

The initial transfer-learning experiment freezes the feature extractor and
trains only MobileNet's classifier layers. This preserves useful pretrained
features while keeping CPU training manageable. The `--fine-tune-backbone`
option is reserved for a later controlled experiment.

Partial fine-tuning can start from an existing checkpoint while resetting the
optimizer and experiment history:

```powershell
.\.venv\Scripts\python.exe scripts\train_classifier.py `
  --model mobilenet-v3-small `
  --initialize-from outputs\checkpoints\classifier_mobilenet\best_classifier.pt `
  --unfreeze-last-blocks 3 `
  --learning-rate 0.00003
```

Only the final requested feature blocks and the classifier head update. Earlier
frozen blocks remain in evaluation mode.

The probability threshold is tuned only on `validation.csv`:

```powershell
.\.venv\Scripts\python.exe scripts\tune_classifier_threshold.py
```

This writes `threshold_analysis.json` beside the MobileNet checkpoint. The test
split remains untouched until the model and threshold are finalized.
Threshold search evaluates every unique validation probability boundary, so it
covers every distinct classification outcome instead of relying on a coarse
fixed-step grid.

## Current experiment status (3 December 2026)

The original IMD2020 split contains 1,703 training rows: 290 authentic images
and 1,413 manipulated images. That imbalance is the main limitation of the
current classifier.

The best transfer-learning experiment so far is the partially fine-tuned
MobileNetV3-Small checkpoint in
`outputs/checkpoints/classifier_mobilenet_finetuned/`. After validation-only
threshold tuning, it reached macro-F1 0.6024 at threshold 0.31. Authentic-class
F1 was only 0.3238, so this checkpoint is an educational baseline and is not
ready for application use.

The next controlled experiment uses the official 35,000-image IMD2020
authentic collection. The archives must pass exact-size checks, ZIP CRC checks,
safe extraction, and Pillow image verification before any new CSV split is
created. Training, validation, and test paths will remain disjoint, threshold
selection will use validation only, and the test split will stay locked until
the model configuration is frozen.

The verified collection passed with 35,000 images and zero corrupt files. The
first balanced frozen-backbone run selected epoch 1 and threshold 0.56. Its
validation macro-F1 is 0.7453, balanced accuracy is 0.7457, authentic recall is
0.7093, and manipulated recall is 0.7820. This is a major improvement over the
original baseline but remains just below the 0.75 readiness requirement, so
partial fine-tuning is continuing.

The first weighted ensemble (30% frozen checkpoint and 70% three-block
fine-tuned checkpoint) passed validation with macro-F1 0.7523. Its one-time
locked-test result was lower: macro-F1 0.7262, balanced accuracy 0.7273,
authentic recall 0.7890, and manipulated recall 0.6656. The ensemble is
therefore not ready. The test threshold is not being adjusted; the next cycle
targets generalization through more diverse training images and stronger
training-only augmentation.

Cycle two uses a fresh grouped split (seed 20261203) and a fresh ImageNet
MobileNet initialization, so its new holdout has not leaked through earlier
checkpoint weights. A balanced-epoch sampler rotates through 34,852 authentic
training images while using every one of the 1,448 manipulated rows per epoch.
The frozen-backbone checkpoint reached validation macro-F1 0.7676 after exact
threshold tuning, with authentic recall 0.7807 and manipulated recall 0.7546.
The fresh test remains locked while partial fine-tuning continues toward the
stricter 0.78 cycle-two development gate.

A classifier is considered ready only after it performs well for both classes
on unseen data. Accuracy alone is not sufficient; the decision will use
macro-F1, balanced accuracy, authentic recall, manipulated recall, and the full
confusion matrix.

## Balanced training workflow

After the 35,000-image preparation status reports `Completed`, create new CSVs
without changing the original split files:

```powershell
.\.venv\Scripts\python.exe scripts\create_imd2020_balanced_splits.py
```

The output folder is `dataset/splits/imd2020_balanced/`. The script adds only
as many verified authentic images as each split needs, checks that image paths
do not overlap, and writes SHA-256 hashes to `split_summary.json`.

The unattended experiment runner is:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_balanced_training_pipeline.ps1
```

It keeps Windows awake, waits for the dataset audit, creates the balanced
splits, runs a smoke test, trains a frozen MobileNet baseline, performs partial
fine-tuning, and tunes each threshold using validation data only. It tries a
second fine-tuning depth if necessary. The locked test evaluator runs only when
the best validation result reaches all of these minimums:

- macro-F1 at least 0.75;
- balanced accuracy at least 0.75;
- authentic recall at least 0.70;
- manipulated recall at least 0.70.

Runtime state is written to `outputs/training_pipeline_status.json`, individual
stage logs are under `outputs/logs/balanced_model_pipeline/`, and final test
metrics are written beside the selected checkpoint.

## Ready image classifier (cycle two)

The frozen cross-architecture ensemble is stored under
`outputs/checkpoints/cycle2_cross_arch_ensemble_final/`. Its active members are:

- 40% cycle-two MobileNet five-block checkpoint;
- 50% cycle-two frozen EfficientNet-B0 checkpoint;
- 10% cycle-two EfficientNet-B0 two-block checkpoint.

The selected validation-only decision threshold is `0.48069214820861816`.
Validation macro-F1 is 0.7898 and balanced accuracy is 0.7900. On the fresh,
previously locked 586-image test split, macro-F1 is 0.7560, balanced accuracy is
0.7560, manipulated recall is 0.7645, and authentic recall is 0.7474. This
passes the classifier readiness criteria.

Classify one local image from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\predict_classifier.py `
  --image "C:\path\to\image.jpg"
```

The command returns the binary label, manipulated/authentic scores, selected
threshold, and number of active models. The score is an image-level classifier
output; it is **not** the percentage of pixels edited. Heatmaps, edited-region
masks, manipulation percentage, and report generation require the later
localization/segmentation model and are not claimed by this checkpoint.

## Pixel-level localization work (4 December 2026)

The localization stage uses the IMD2020 manipulated-image masks to learn one
binary value per pixel. `scripts/audit_segmentation_masks.py` verified that all
1,448 training, 269 validation, and 293 test manipulation rows have non-empty
masks. No mask becomes empty at 128 or 256 pixels.

`ai/models/mobilenet_segmenter.py` combines a pretrained MobileNetV3-Small
encoder with a U-Net-style decoder. Training uses balanced authentic and
manipulated samples, training-only forensic augmentation, weighted pixel BCE,
soft Dice loss, validation checkpoint selection, learning-rate reduction, and
early stopping. Threshold selection uses `validation.csv` only and limits the
mean predicted area on authentic images to at most 10%.

The first 128-pixel frozen-encoder baseline selected epoch 7 and threshold
0.50. Validation Dice was 0.2989, IoU was 0.2030, and authentic false-positive
area was 9.26%. Partial tuning of the last four encoder blocks improved mask
precision and calibration but produced only a small tuned Dice gain to 0.3003.
Visual review showed that 128-pixel masks still over-highlighted large objects.

Increasing resolution to 256 pixels improved validation Dice to 0.3446. The
selected model adds a lightweight high-frequency residual branch in
`ai/models/forensic_mobilenet_segmenter.py` and fuses those forensic features
with the RGB encoder at four scales. It selected epoch 2 and threshold 0.45.
Its validation Dice is 0.3476, IoU is 0.2422, pixel recall is 0.5578, and
authentic false-positive area is 6.20%.

The selected checkpoint is under
`outputs/checkpoints/segmenter_forensic_highres256/`. On the 586-row held-out
split it reached Dice 0.3069, IoU 0.2080, pixel precision 0.2943, pixel recall
0.4940, authentic false-positive area 5.72%, and edited-area MAE 8.33
percentage points. A patch-refinement experiment and a residual-only encoder
were both rejected because their validation Dice values, 0.3411 and 0.3249,
were lower. One held-out example was visually inspected during development, so
these test metrics are informative but must not be presented as a completely
untouched final benchmark. A new external holdout is required for the final FYP
evaluation.

`ai/inference/tamper_localizer.py` and
`scripts/predict_tamper_analysis.py` now implement the inference pipeline. The
command combines the ready image classifier with the localization model and
writes `mask.png`, `heatmap.png`, `overlay.png`, and `report.json`. The
locked-test evaluator is `scripts/evaluate_segmenter_test.py` and must not be
used to tune a model or threshold.

Run the complete local analysis from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\predict_tamper_analysis.py `
  --image "C:\path\to\image.jpg"
```

This localization checkpoint is an experimental FYP prototype, not a
production forensic authority. It usually identifies candidate manipulated
regions and produces usable report artifacts, but it can still highlight
authentic foreground objects. The image-level classifier is ready by the
project's criteria; localization needs more mask data, an external holdout, and
additional architecture work before claiming forensic-grade accuracy.

## External COVERAGE generalization check (4 December 2026)

The official COVERAGE benchmark was added as a strict external holdout through
the 832x832 ForgeryVCR-preprocessed Parquet release. It contains 100 authentic
images, 100 copy-move forgeries, and a supplied pixel mask for every forgery.
The package retains the original provenance and is restricted to
non-commercial research use. The 200 images form 100 complete
authentic/forged pairs; all masks passed dimension and non-empty checks.

Prepare and audit the downloaded package:

```powershell
.\.venv\Scripts\python.exe scripts\prepare_coverage_external_holdout.py
```

Evaluate both frozen components without changing either threshold:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_coverage_external.py
```

The classifier threshold remained `0.48069214820861816`, selected only from the
IMD2020 cycle-two validation split. On COVERAGE, classifier macro-F1 was
0.3866 and balanced accuracy was 0.5000. It correctly rejected 93 of 100
authentic images but detected only 7 of 100 forgeries. This reveals strong
cross-dataset domain shift and overrides the earlier statement that the
classifier is generally ready: it is ready only for the current IMD2020-style
data distribution.

The localization threshold remained `0.45`, also selected only from IMD2020
validation. External manipulated-image Dice was 0.2135, IoU was 0.1414,
pixel precision was 0.3322, pixel recall was 0.2346, and authentic
false-positive area was 7.70%. The model remains conservative on authentic
images but misses many copy-move pixels.

COVERAGE was not used for training, checkpoint selection, or threshold tuning.
It must stay locked while the next model is trained on additional mask-labelled
datasets. The external report is
`outputs/checkpoints/segmenter_forensic_highres256/coverage_external_evaluation.json`.

## Multi-dataset v1 results (5 December 2026)

The first cross-dataset experiment added the Columbia Uncompressed Image
Splicing Dataset without adding COVERAGE to training. Columbia contributed 146
authentic and 144 manipulated training rows plus 37 authentic and 36
manipulated validation rows. Its 180 supplied masks all passed non-empty and
dimension checks. The combined IMD2020-plus-Columbia split has no image or
group overlap between training and validation.

The localizer started from the earlier forensic checkpoint and fine-tuned the
last four encoder blocks. Epoch 2 was selected. At the validation-selected
threshold `0.475`, combined-validation Dice improved to 0.3874 and pixel
recall to 0.6343. On COVERAGE, Dice improved from 0.2135 to 0.2424 and pixel
recall from 0.2346 to 0.3272, but authentic false-positive area increased from
7.70% to 12.43%. The experiment is an improvement in sensitivity, not a ready
localizer.

The classifier fine-tuned four EfficientNet-B0 blocks and selected epoch 9.
Its combined-validation macro-F1 is 0.7740, balanced accuracy is 0.7741,
manipulated recall is 0.7508, and authentic recall is 0.7974. On COVERAGE,
forgery recall improved from 7% to 24% and macro-F1 from 0.3866 to 0.4753,
while authentic recall changed from 93% to 79%. This confirms that additional
data helps, but splicing-focused Columbia data does not solve generalization to
copy-move forgeries.

The selected multi-dataset artifacts are under:

- `outputs/checkpoints/segmenter_multidataset_v1/`
- `outputs/checkpoints/classifier_multidataset_v1_efficientnet4/`

The next experiment must add copy-move-labelled training data while keeping
COVERAGE excluded from training and threshold selection.

## Multi-dataset v2 experiment (started 5 December 2026)

The v2 data pipeline adds two new training sources without placing COVERAGE in
the training or validation data:

- CASIAv1: 1,720 audited images (800 authentic and 920 manipulated) with 920
  non-empty manipulation masks.
- Synthetic copy-move v1: 800 training and 100 validation forgeries generated
  deterministically from authentic source images, with exact masks for the
  copied regions.

CASIAv1 was split by connected source groups, so related source/tampered images
cannot cross between training and validation. The synthetic set also keeps its
source images disjoint between the two splits. The resulting
`dataset/splits/multidataset_v2/` manifests contain 38,761 training rows and
1,060 validation rows from IMD2020, Columbia, CASIAv1, and synthetic copy-move
data. Audit checks found no path or group leakage.

To prevent the very large authentic class from dominating each epoch, v2 uses
balanced rotating subsets capped at 1,800 authentic and 1,800 manipulated
samples per epoch. This keeps every epoch practical while exposing the models
to different examples over time. Both v2 models start from the corresponding
v1 weights. The classifier trains the final four EfficientNet-B0 blocks; the
localizer trains the final four MobileNet encoder blocks and its decoder.

The repeatable runners are:

- `scripts/run_multidataset_v2_classifier.ps1`
- `scripts/run_multidataset_v2_localizer.ps1`
- `scripts/run_multidataset_v2_pipeline.ps1`

The pipeline trains the classifier first and the heatmap model second, selects
both thresholds only from v2 validation data, and then performs one frozen
COVERAGE evaluation. Training status is written to
`outputs/multidataset_v2_pipeline_status.json`; full logs are under
`outputs/logs/`. Final v2 results must not be claimed until that run completes.

### Multi-dataset v2 results (6 December 2026)

The complete eight-epoch v2 run selected classifier epoch 6. At the threshold
`0.39774`, chosen on the 1,060-row combined validation split, macro-F1 is
0.6624, manipulated recall is 0.6939, and authentic recall is 0.6314. On
COVERAGE, manipulated recall improved from the v1 result of 24% to 36%, but
authentic recall fell from 79% to 63% and macro-F1 is only 0.4856. The
classifier therefore remains a research prototype and must not be presented as
a dependable forensic detector.

The v2 localizer selected epoch 8 and validation threshold `0.35`. Combined
validation Dice is 0.3520, pixel recall is 0.6024, and authentic false-positive
area is 9.26%. On COVERAGE, Dice is 0.2490 and pixel recall is 0.3362, while
authentic false-positive area increases to 13.75%. This is only a small Dice
improvement over v1 (0.2424) and is not sufficient for a reliable heatmap.

The combined external report is
`outputs/checkpoints/multidataset_v2_coverage_evaluation.json`. Because
COVERAGE results have now influenced multiple experiment choices, COVERAGE is
treated as a development benchmark from this point onward. A different,
untouched dataset must be reserved before any final generalization claim.

The next classifier experiment addresses dataset bias directly: it will use a
source-aware sampler plus an EfficientNet RGB stream fused with a learned
high-frequency residual branch. The next localizer experiment will test higher
input resolution after that classifier experiment is verified.

### Multi-dataset v3 classifier (started 6 December 2026)

The v3 classifier implementation is
`ai/models/forensic_efficientnet_classifier.py`. It combines the normal
EfficientNet RGB representation with a small branch fed by high-pass residuals.
The source-aware sampler in `ai/training/classifier_trainer.py` keeps each epoch
class-balanced and allocates examples using the square root of each source's
size. For the current 3,600-sample epoch this yields 1,800 samples per class,
with minority datasets boosted without giving the smallest source equal weight
to IMD2020.

The v3 smoke run successfully transferred 359 compatible tensors from the v2
checkpoint and completed forward, backward, validation, and checkpoint saving.
The full resumable run is managed by
`scripts/run_multidataset_v3_classifier.ps1`; its status is written to
`outputs/multidataset_v3_classifier_status.json`. The RGB backbone uses learning
rate `5e-6`, while the new forensic branch and classifier head use `1e-4`.
Results remain pending until training, validation threshold selection, and the
COVERAGE development comparison complete.

#### V3 classifier result

The v3 run stopped after epoch 8 and selected epoch 4. Validation-threshold
selection raised macro-F1 from v2's 0.6624 to 0.6695, with manipulated recall
0.7296 and authentic recall 0.6081. On the COVERAGE development benchmark,
manipulated recall increased from 36% to 49%, but authentic recall decreased
from 63% to 50%; macro-F1 is 0.4950. The residual branch made the detector less
biased toward predicting authentic, but did not create dependable cross-dataset
separation. The selected checkpoint remains experimental. Its report is
`outputs/checkpoints/classifier_multidataset_v3_forensic/coverage_development_evaluation.json`.

The next classifier iteration should focus on domain-invariant supervision or
patch-level evidence rather than further training of the same whole-image
architecture. Before that iteration, the v3 localizer tests source-aware
training at 320px so small manipulated regions lose less detail during resize.

#### V3 localizer result and FYP model freeze

The 320px source-balanced localizer stopped after epoch 5 and retained epoch 1.
At validation-selected threshold `0.425`, validation Dice is 0.3549, pixel
recall is 0.5495, and authentic false-positive area is 6.98%. On the COVERAGE
development benchmark, Dice improved from v2's 0.2490 to 0.2648 while authentic
false-positive area improved from 13.75% to 11.71%. The external result remains
modest, but v3 is the stronger localizer and is selected for the FYP MVP.

To finish a complete, demonstrable degree project without claiming production
accuracy, the application freezes the v3 classifier and v3 localizer for the
web workflow. Further classifier research is documented as future work rather
than blocking upload, inference, heatmap, history and report functionality.

### Validation error analysis and v4 experiment (7 December 2026)

`scripts/analyze_model_errors.py` evaluates both frozen models without changing
weights or thresholds. It writes a per-image CSV and a JSON report containing
per-dataset metrics plus the strongest false positives, false negatives and
worst heatmaps. The v3 validation analysis processed all 1,060 rows.

The classifier is strongest on Columbia (macro-F1 `0.8899`) and IMD2020
(`0.7540`). CASIAv1 is weaker (`0.5657`) because only 68 of 166 authentic
images were rejected correctly. Synthetic copy-move recall is `0.42`, with 58
of 100 forgeries missed. Localizer Dice is `0.7356` on Columbia, `0.3586` on
IMD2020, `0.3231` on CASIAv1 and `0.2660` on synthetic copy-move.

These results motivate a controlled v4 classifier experiment rather than more
epochs of ordinary BCE. `scripts/train_classifier.py` now supports optional
focal weighting through `--focal-gamma`; its default remains zero so all old
experiments are reproducible. `scripts/run_v4_hard_classifier.ps1` starts from
the frozen v3 checkpoint, uses focal gamma 2 and a lower source temperature,
then retunes the validation threshold and reruns per-dataset and COVERAGE
comparisons. It writes to a new checkpoint directory and cannot overwrite the
deployed v3 model.

#### V4 hard-classifier result

The controlled focal-loss run stopped after epoch 4 and retained epoch 1. Its
validation-selected threshold `0.38825` produced macro-F1 `0.6781`, improving
on v3's `0.6695`; synthetic copy-move recall rose from `0.42` to `0.51`.
However, COVERAGE macro-F1 fell from v3's `0.4950` to `0.4768` because the
model produced more false positives on unfamiliar authentic images. V4 is
therefore recorded as a useful negative result and is not deployed. The web
application continues to use the more general v3 classifier.

#### V4 patch-localizer result

The high-resolution patch run stopped after epoch 4 and retained epoch 1. At
its validation-selected threshold `0.25`, validation Dice is `0.3492` and
authentic false-positive area is `9.86%`. COVERAGE Dice increased from v3's
`0.2648` to `0.2860`, but COVERAGE authentic false-positive area also worsened
from `11.71%` to `14.13%`. Because v4 regresses on combined validation and
produces less conservative heatmaps on authentic images, it is not deployed.
The complete decision is recorded in `docs/MODEL_SELECTION.md`.
