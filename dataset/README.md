# TamperVision dataset preparation

The raw IMD2020 archive and extracted images live under `dataset/raw/`. This
directory is intentionally ignored by Git because the dataset is large and is
downloaded separately.

## Prepared CSV files

The reproducible split files are stored in `dataset/splits/imd2020/`.

| File | Purpose | Groups | Rows |
| --- | --- | ---: | ---: |
| `train.csv` | Data from which the model learns and updates its weights | 290 | 1,703 |
| `validation.csv` | Unseen development data used to compare model settings and choose thresholds | 62 | 351 |
| `test.csv` | Final unseen evaluation data used only after the model design is finished | 62 | 370 |

`test.csv` is the file sometimes informally called the "actual" dataset. The
standard machine-learning name is **test set**. It acts like the final exam and
must not influence training or model selection.

The split uses random seed `42` and groups by the original image. An original,
all of its manipulated versions, and all corresponding masks therefore stay in
the same CSV. This prevents data leakage.

## CSV columns

- `split`: `train`, `validation`, or `test`.
- `group_id`: folder identifying one original-image family.
- `sample_id`: filename stem identifying one sample.
- `image_path`: project-relative path to the input image.
- `mask_path`: ground-truth manipulation mask; blank for authentic images.
- `original_path`: original authentic image belonging to the group.
- `label`: `0` for authentic and `1` for manipulated.
- `label_name`: readable form of the numeric label.

## Reproduce the preparation

Run these commands from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\inspect_imd2020.py
.\.venv\Scripts\python.exe scripts\create_imd2020_splits.py
```

The audit report is written to `dataset/metadata/imd2020_audit.json`. A visual
example is written to `outputs/imd2020_dataset_preview.png`.

Five supplied masks contain soft gray boundary pixels. They are preserved
unchanged. The inspection script uses a threshold of `128` only when it needs a
binary mask for manipulated-area measurement.
