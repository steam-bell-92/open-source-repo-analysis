# Data folders

- `v1_snapshot/` contains read-only tables exported from the original V1 PBIX.
- `model_snapshot/` contains the date-precision model-ready CSV snapshot used by the current Power BI model.
- `live/` is created only by `scripts/extract_github.py` for an optional hour-precision run. It is git-ignored.

The historical snapshot is public project data, not a live GitHub connection. Do not place credentials in this directory or commit `.env` or token files.
