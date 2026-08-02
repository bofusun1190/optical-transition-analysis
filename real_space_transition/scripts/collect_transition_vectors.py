#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Collect channel-resolved complex optical transition matrix elements
from channel_integrals_p_Ex/Ey/Ez.csv files.

This script extracts Re_Mp_opt_raw and Im_Mp_opt_raw for all channels
and all polarization directions. The output CSV can be used to reproduce
complex-plane vector plots such as Figure 5e and Figure S5.

Example:

python scripts/collect_transition_vectors.py \
  --case-dirs \
  outputs_Cs2NaInCl6 \
  outputs_Na3InCl6 \
  outputs_NaInI4 \
  outputs_Cs2In2Br6 \
  --materials \
  Cs2NaInCl6 \
  Na3InCl6 \
  NaInI4 \
  Cs2In2Br6 \
  --out-csv transition_vectors_4cases.csv
"""

import argparse
import csv
import glob
import os
import re
import numpy as np


DIR_TAGS = ["Ex", "Ey", "Ez"]


def detect_material_name(case_dir: str) -> str:
    """
    Infer material name from channel_integrals_p_Iavg_<NAME>.csv.
    If not found, use mp-xxxxx from the path or the directory name.
    """
    iavg = glob.glob(os.path.join(case_dir, "**", "channel_integrals_p_Iavg_*.csv"), recursive=True)

    if iavg:
        base = os.path.basename(iavg[0])
        return base.replace("channel_integrals_p_Iavg_", "").replace(".csv", "")

    m = re.search(r"(mp-\d+)", case_dir)

    if m:
        return m.group(1)

    return os.path.basename(case_dir)


def find_file(case_dir: str, filename: str):
    hits = glob.glob(os.path.join(case_dir, "**", filename), recursive=True)
    return hits[0] if hits else None


def read_gap_from_file(file_path: str):
    """
    Read ΔE(eV) from comment lines if available.
    """
    gap_val = None

    if not file_path or not os.path.isfile(file_path):
        return gap_val

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if "ΔE(eV)=" in line:
                try:
                    gap_val = line.split("ΔE(eV)=")[-1].strip().strip('"').strip()
                    return gap_val
                except Exception:
                    return None

    return gap_val


def parse_channel_integrals_p(file_path: str):
    """
    Parse channel_integrals_p_Ex/Ey/Ez.csv.

    Return:
        gap_eV, rows

    Each row contains:
        channel
        n_grid_points
        Re_Mp_opt_raw
        Im_Mp_opt_raw
        Abs_Mp_opt_raw
    """
    gap_val = read_gap_from_file(file_path)
    rows = []
    header = None
    idx = None

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()

            if not line:
                continue

            if line.startswith("#"):
                continue

            if header is None:
                if line.startswith("channel,") or "channel" in line.split(",")[0]:
                    header = [h.strip() for h in line.split(",")]
                    idx = {k: i for i, k in enumerate(header)}
                continue

            if idx is None:
                continue

            parts = [p.strip() for p in line.split(",")]

            if len(parts) < len(header):
                continue

            required = ["channel", "n_grid_points", "Re_Mp_opt_raw", "Im_Mp_opt_raw"]

            missing = [x for x in required if x not in idx]

            if missing:
                raise RuntimeError(
                    f"Missing columns {missing} in {file_path}. Header = {header}"
                )

            channel = parts[idx["channel"]]
            npts = parts[idx["n_grid_points"]]

            re_opt = float(parts[idx["Re_Mp_opt_raw"]])
            im_opt = float(parts[idx["Im_Mp_opt_raw"]])
            abs_opt = float(np.sqrt(re_opt ** 2 + im_opt ** 2))

            rows.append({
                "channel": channel,
                "n_grid_points": npts,
                "Re_Mp_opt_raw": re_opt,
                "Im_Mp_opt_raw": im_opt,
                "Abs_Mp_opt_raw": abs_opt,
            })

    return gap_val, rows


def main():
    parser = argparse.ArgumentParser(
        description="Collect Re/Im channel-resolved optical transition matrix elements."
    )

    parser.add_argument(
        "--case-dirs",
        nargs="+",
        required=True,
        help="Directories containing channel_integrals_p_Ex/Ey/Ez.csv files.",
    )

    parser.add_argument(
        "--materials",
        nargs="+",
        default=None,
        help="Material names in the same order as --case-dirs. If omitted, names are detected automatically.",
    )

    parser.add_argument(
        "--out-csv",
        default="transition_vectors_summary.csv",
        help="Output CSV file.",
    )

    args = parser.parse_args()

    if args.materials is not None and len(args.materials) != len(args.case_dirs):
        raise RuntimeError(
            "The number of --materials must match the number of --case-dirs."
        )

    all_records = []

    for i, case_dir in enumerate(args.case_dirs):
        material = args.materials[i] if args.materials else detect_material_name(case_dir)

        iavg_fp = find_file(case_dir, "channel_integrals_p_Iavg_*.csv")
        gap = read_gap_from_file(iavg_fp)

        for direction in DIR_TAGS:
            fp = find_file(case_dir, f"channel_integrals_p_{direction}.csv")

            if not fp:
                print(f"[WARN] Missing channel_integrals_p_{direction}.csv under {case_dir}")
                continue

            gap2, rows = parse_channel_integrals_p(fp)

            if gap is None and gap2 is not None:
                gap = gap2

            for r in rows:
                all_records.append({
                    "material": material,
                    "gap_eV": gap if gap is not None else "",
                    "direction": direction,
                    "channel": r["channel"],
                    "Re_Mp_opt_raw": r["Re_Mp_opt_raw"],
                    "Im_Mp_opt_raw": r["Im_Mp_opt_raw"],
                    "Abs_Mp_opt_raw": r["Abs_Mp_opt_raw"],
                    "n_grid_points": r["n_grid_points"],
                    "case_dir": case_dir,
                })

        print(f"[OK] collected {material}")

    fieldnames = [
        "material",
        "gap_eV",
        "direction",
        "channel",
        "Re_Mp_opt_raw",
        "Im_Mp_opt_raw",
        "Abs_Mp_opt_raw",
        "n_grid_points",
        "case_dir",
    ]

    with open(args.out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for rec in all_records:
            writer.writerow(rec)

    print(f"[OK] wrote {args.out_csv}")
    print(f"[OK] total rows: {len(all_records)}")


if __name__ == "__main__":
    main()
