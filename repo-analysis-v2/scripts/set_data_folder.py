#!/usr/bin/env python3
"""Point the Power BI model at your local data folder (edits pbip/.../expressions.tmdl only).
    python scripts/set_data_folder.py            # uses <repo>/data/model_snapshot
    python scripts/set_data_folder.py --live     # uses <repo>/data/model_live
    python scripts/set_data_folder.py --path "D:\\data\\model_live"
Equivalent in Desktop: Transform data > Manage parameters > DataFolder."""
import argparse, glob, os, re
R = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ap = argparse.ArgumentParser(); ap.add_argument("--live", action="store_true"); ap.add_argument("--path")
a = ap.parse_args()
path = a.path or os.path.join(R, "data", "model_live" if a.live else "model_snapshot")
if not os.path.isdir(path): raise SystemExit(f"Folder not found: {path} (run scripts/build_dataset.py first)")
f = glob.glob(os.path.join(R, "pbip", "*.SemanticModel", "definition", "expressions.tmdl"))[0]
t = open(f, encoding="utf-8").read()
t = os.path.abspath(path)
if '"' in t:
    raise SystemExit("Data folder path cannot contain a double quote")
tmdl_path = t.rstrip("\\/") + "\\"
t = open(f, encoding="utf-8").read()
t, n = re.subn(r'expression DataFolder = "[^"]*"',
               lambda _: f'expression DataFolder = "{tmdl_path}"',
               t, count=1)
if n != 1:
    raise SystemExit("Could not find the DataFolder expression in expressions.tmdl")
open(f, "w", encoding="utf-8", newline="\n").write(t); print("DataFolder ->", path)
