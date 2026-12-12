# Learning AI model training through TamperVision

## 1. What the two models learn

The classifier answers one image-level question: **is this image likely
authentic or manipulated?** Its output is one logit. A sigmoid converts that
logit into a manipulation probability.

The localizer answers a pixel-level question: **which pixels look suspicious?**
Its output has the same two-dimensional shape as the resized input. A sigmoid
converts every output pixel into a probability map.

## 2. How a training example is represented

The split CSV files contain paths, labels and grouping information. A
manipulated row contains:

- an RGB image;
- label `1`;
- a binary ground-truth mask;
- a group ID that keeps related source images in one split.

An authentic row has label `0` and an all-zero mask. `IMD2020Dataset` reads a
row, opens the image with Pillow, resizes it, converts it to a PyTorch tensor and
applies training-only augmentation.

## 3. Training, validation and test splits

- **Training** updates model weights.
- **Validation** chooses checkpoints and thresholds.
- **Test/external** estimates performance on unseen data.

Related source and tampered images must never cross splits. Otherwise the model
can memorize a scene and produce misleadingly high accuracy. COVERAGE was used
as a development benchmark; a different untouched dataset is required for a
formal final generalization claim.

## 4. One classifier training step

Conceptually, `scripts/train_classifier.py` repeats:

```python
logits = model(images)
loss = binary_cross_entropy_with_logits(logits, labels)
optimizer.zero_grad()
loss.backward()
optimizer.step()
```

`loss.backward()` calculates how every trainable parameter contributed to the
error. `optimizer.step()` changes those parameters slightly to reduce future
error. An epoch means the sampler has produced one complete training sequence.

## 5. Class and source balancing

IMD2020 contains far more authentic rows than manipulated rows. Training on raw
counts would encourage a model to predict authentic most of the time.

The source-balanced epoch sampler uses 1,800 examples per class. Inside each
class, allocation follows the square root of each dataset size. This boosts
CASIA, Columbia and synthetic copy-move evidence without letting the smallest
dataset dominate through extreme repetition.

## 6. The v3 classifier

`ForensicEfficientNetTamperClassifier` has two streams:

```text
RGB image -> EfficientNet semantic features ----\
                                                +-> fused classifier -> logit
image - local blur -> forensic residual branch -/
```

EfficientNet recognizes normal visual content. The residual branch receives
high-frequency information where compression differences, pasted boundaries
and texture inconsistencies may be easier to see. The existing RGB weights use
a small learning rate; the new residual branch and classification head use a
larger learning rate.

## 7. Localizer loss

The localizer combines weighted binary cross-entropy and soft Dice loss:

```text
total loss = 0.5 * pixel BCE + 0.5 * Dice loss
```

Weighted BCE makes manipulated pixels more important because most pixels are
background. Dice measures overlap between predicted and true edited regions and
helps with small masks.

## 8. Checkpoints, validation and early stopping

Every epoch saves `last_*.pt`, which supports resuming an interrupted run. A
separate `best_*.pt` is replaced only when the validation score improves.

The learning-rate scheduler halves the rate after a plateau. Early stopping
ends training after repeated non-improvement, preventing wasted time and severe
overfitting. The selected v3 localizer stopped at epoch 5 but retained epoch 1,
because later epochs did not improve validation localization score.

## 9. Threshold selection

Probabilities are not verdicts until compared with a threshold. `0.5` is not
automatically optimal. TamperVision selects:

- classifier threshold that maximizes validation macro-F1;
- localizer threshold that maximizes validation Dice while limiting false
  positive area on authentic images.

Test data never selects thresholds.

## 10. Reading the metrics

- **Recall**: fraction of manipulated images/pixels found.
- **Specificity**: fraction of authentic images correctly rejected.
- **Precision**: fraction of manipulation predictions that were correct.
- **Macro-F1**: equal average of authentic and manipulated F1.
- **Dice**: overlap between predicted and true masks.
- **IoU**: intersection divided by union of predicted and true masks.
- **Authentic false-positive area**: average authentic pixels incorrectly
  highlighted.

Accuracy alone is dangerous with imbalanced data. Always inspect recall,
specificity, confusion counts and external performance.

## 11. What the experiments taught us

The model scores much better on mixed validation than on COVERAGE. That is
domain shift: cameras, resizing, compression and manipulation tools differ
between datasets. Adding copy-move data and residual features increased
forgery recall, but also increased false positives. Higher-resolution
localization improved external Dice from `0.2490` to `0.2648` and reduced
authentic false-positive area.

The correct conclusion is not that the model is perfectly accurate. The FYP
demonstrates a complete, reproducible AI engineering workflow and reports its
limitations honestly.

## 12. How to reproduce training

The exact experiment runners are:

```powershell
.\scripts\run_multidataset_v3_classifier.ps1
.\scripts\run_multidataset_v3_localizer.ps1
```

Read these in order:

1. `ai/data/imd2020_loader.py`
2. `ai/training/classifier_trainer.py`
3. `scripts/train_classifier.py`
4. `ai/models/forensic_efficientnet_classifier.py`
5. `ai/training/segmentation_trainer.py`
6. `scripts/train_segmenter.py`
7. `ai/inference/ensemble_classifier.py`
8. `ai/inference/tamper_localizer.py`

For each file, trace one image from CSV row to tensor, model output, loss,
checkpoint and final API response. That is the full learning path from data to
deployed AI.
