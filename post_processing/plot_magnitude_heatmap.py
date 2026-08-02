#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Plot |M| heatmaps from channel_integrals_p_Ex/Ey/Ez.csv
and channel_integrals_p_Iavg_<system>.csv files.

This script is intended to reproduce the |M11| heatmap, such as Figure 5f.

Two modes are supported:

1. --target ALL
   Read the whole-cell ALL channel.

2. --target InX
   Automatically read the In-centered polyhedral channel,
   such as InCl6, InI4, or InBr6.

For Ex/Ey/Ez, the script reads Re_Mp_opt_raw and Im_Mp_opt_raw
from channel_integrals_p_Ex.csv, channel_integrals_p_Ey.csv, and
channel_integrals_p_Ez.csv, then calculates

    |Mp_opt_raw| = sqrt(Re_Mp_opt_raw^2 + Im_Mp_opt_raw^2)

For avg, the script reads |Mp_opt_raw|_avg from
channel_integrals_p_Iavg_<system>.csv.

Example:

python scripts/plot_magnitude_heatmap.py \
  --target InX \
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
  --out-prefix magnitude_InX_polyhedra
"""

import argparse
import csv
import glob
import os
import re

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize


DIR_TAGS = ["Ex", "Ey", "Ez"]
COL_ORDER = ["Ex", "Ey", "Ez", "avg"]


def clean_key(s: str) -> str:
    return re.sub(r"\s+", "", str(s).strip().replace("\ufeff", ""))


def robust_read_table(fp: str):
    """
    Read CSV while skipping comment lines beginning with '#'.
    The header line is detected by the presence of a 'channel' column.
    """
    header = None
    rows = []

    with open(fp, "r", encoding="utf-8", errors="ignore", newline="") as f:
        for raw_line in f:
            line = raw_line.strip()

            if not line:
                continue

            if line.startswith("#") or line.startswith('"#'):
                continue

            parts = next(csv.reader([line]))

            if header is None:
                cleaned = [clean_key(x) for x in parts]

                if "channel" in cleaned:
                    header = [x.strip() for x in parts]

                continue

            rows.append([x.strip() for x in parts])

    if header is None:
        raise RuntimeError(f"No header line containing 'channel' found in {fp}")

    return header, rows


def find_col(header, candidates):
    h = [clean_key(x) for x in header]

    for c in candidates:
        c2 = clean_key(c)

        if c2 in h:
            return h.index(c2)

    return None


def find_any(root, pattern):
    hits = glob.glob(os.path.join(root, "**", pattern), recursive=True)
    return hits[0] if hits else None


def detect_material(root):
    fp = find_any(root, "channel_integrals_p_Iavg_*.csv")

    if fp:
        return (
            os.path.basename(fp)
            .replace("channel_integrals_p_Iavg_", "")
            .replace(".csv", "")
        )

    m = re.search(r"(mp-\d+)", root)

    if m:
        return m.group(1)

    return os.path.basename(root.rstrip(os.sep))


def pick_inx_channel(rows, i_ch):
    """
    Automatically select the In-centered polyhedral channel.
    """
    chans = []

    for r in rows:
        if len(r) <= i_ch:
            continue

        ch = str(r[i_ch]).strip()

        if ch:
            chans.append(ch)

    for target in ("InCl6", "InI4", "InBr6"):
        if target in chans:
            return target

    pat = re.compile(r"^In(?:Cl|Br|I|F)\d+$")

    for ch in chans:
        if pat.match(ch):
            return ch

    for ch in chans:
        if ch in ("ALL", "REST"):
            continue

        if ch.startswith(("Na", "Cs", "Rb", "K", "Li")):
            continue

        if ch.startswith("In"):
            return ch

    raise RuntimeError(
        f"Cannot find In-X polyhedral channel. Available channels = {chans}"
    )


def get_channel_from_iavg(iavg_fp: str, target: str):
    """
    Select target channel from the Iavg file.
    """
    header, rows = robust_read_table(iavg_fp)
    i_ch = find_col(header, ["channel"])

    if i_ch is None:
        raise RuntimeError(f"No channel column found in {iavg_fp}")

    if target == "ALL":
        return "ALL"

    if target == "InX":
        return pick_inx_channel(rows, i_ch)

    raise ValueError("target must be 'ALL' or 'InX'.")


def read_direction_magnitude(fp: str, channel: str):
    """
    Read |Mp_opt_raw| for one direction from channel_integrals_p_Ex/Ey/Ez.csv.

    If Abs_Mp_opt_raw is present, use it directly.
    Otherwise calculate sqrt(Re_Mp_opt_raw^2 + Im_Mp_opt_raw^2).
    """
    header, rows = robust_read_table(fp)

    i_ch = find_col(header, ["channel"])

    i_abs = find_col(
        header,
        [
            "Abs_Mp_opt_raw",
            "|Mp_opt_raw|",
            "abs_Mp_opt_raw",
        ],
    )

    i_re = find_col(header, ["Re_Mp_opt_raw"])
    i_im = find_col(header, ["Im_Mp_opt_raw"])

    if i_ch is None:
        raise RuntimeError(f"No channel column found in {fp}")

    if i_abs is None and None in (i_re, i_im):
        raise RuntimeError(
            f"Cannot find Abs_Mp_opt_raw or Re/Im columns in {fp}. Header = {header}"
        )

    for r in rows:
        if len(r) <= i_ch:
            continue

        if str(r[i_ch]).strip() != channel:
            continue

        if i_abs is not None and len(r) > i_abs:
            return float(r[i_abs])

        if len(r) > max(i_re, i_im):
            re_val = float(r[i_re])
            im_val = float(r[i_im])
            return float(np.sqrt(re_val ** 2 + im_val ** 2))

    raise RuntimeError(f"Channel '{channel}' not found in {fp}")


def read_iavg_magnitude(iavg_fp: str, channel: str):
    """
    Read isotropic averaged |Mp_opt_raw| from channel_integrals_p_Iavg_<system>.csv.
    """
    header, rows = robust_read_table(iavg_fp)

    i_ch = find_col(header, ["channel"])

    i_avg = find_col(
        header,
        [
            "|Mp_opt_raw|_avg",
            "|Mp_opt_raw|avg",
            "<|Mp_opt_raw|>",
            "Mp_opt_raw_avg",
            "Abs_Mp_opt_raw_avg",
        ],
    )

    i_sq = find_col(
        header,
        [
            "<|Mp_opt_raw|^2>",
            "<|Mp_opt_raw|2>",
            "mean_abs2_Mp_opt_raw",
        ],
    )

    if i_ch is None:
        raise RuntimeError(f"No channel column found in {iavg_fp}")

    if i_avg is None and i_sq is None:
        raise RuntimeError(
            f"Cannot find |Mp_opt_raw|_avg or <|Mp_opt_raw|^2> in {iavg_fp}. Header = {header}"
        )

    for r in rows:
        if len(r) <= i_ch:
            continue

        if str(r[i_ch]).strip() != channel:
            continue

        if i_avg is not None and len(r) > i_avg:
            return float(r[i_avg])

        if i_sq is not None and len(r) > i_sq:
            return float(np.sqrt(float(r[i_sq])))

    raise RuntimeError(f"Channel '{channel}' not found in {iavg_fp}")


def plot_heatmap(df, out_png, title, cbar_label):
    vals = df.values.astype(float)
    finite = vals[np.isfinite(vals)]
    vmax = float(np.nanmax(finite)) if finite.size else 1.0

    cmap = LinearSegmentedColormap.from_list(
        "blue-blue-red",
        [
            (0.0, "#bfe9ff"),
            (0.5, "#0033cc"),
            (1.0, "#8b0000"),
        ],
    )

    norm = Normalize(vmin=0.0, vmax=vmax, clip=True)

    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    im = ax.imshow(vals, cmap=cmap, norm=norm, aspect="auto")

    ax.set_xticks(range(len(df.columns)))
    ax.set_xticklabels(df.columns)

    ax.set_yticks(range(len(df.index)))
    ax.set_yticklabels(df.index)

    for i in range(vals.shape[0]):
        for j in range(vals.shape[1]):
            v = vals[i, j]
            label = "NA" if not np.isfinite(v) else f"{v:.3g}"
            ax.text(j, i, label, ha="center", va="center", fontsize=9)

    ax.set_title(title)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label(cbar_label)

    plt.tight_layout()
    plt.savefig(out_png, dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(
        description="Plot |M| heatmaps from channel_integrals_p_*.csv files."
    )

    parser.add_argument(
        "--target",
        choices=["ALL", "InX"],
        required=True,
        help="Read the ALL channel or automatically selected In-X polyhedral channel.",
    )

    parser.add_argument(
        "--case-dirs",
        nargs="+",
        required=True,
        help="Directories containing channel_integrals_p_Ex/Ey/Ez.csv and Iavg CSV files.",
    )

    parser.add_argument(
        "--materials",
        nargs="+",
        default=None,
        help="Material names in the same order as --case-dirs.",
    )

    parser.add_argument(
        "--out-prefix",
        default=None,
        help="Output prefix for CSV and PNG files.",
    )

    args = parser.parse_args()

    if args.materials is not None and len(args.materials) != len(args.case_dirs):
        raise RuntimeError(
            "The number of --materials must match the number of --case-dirs."
        )

    out_prefix = args.out_prefix if args.out_prefix else f"magnitude_{args.target}"

    recs = []

    for i, root in enumerate(args.case_dirs):
        material = args.materials[i] if args.materials else detect_material(root)

        iavg_fp = find_any(root, "channel_integrals_p_Iavg_*.csv")

        if not iavg_fp:
            print(
                f"[WARN] {material}: cannot find channel_integrals_p_Iavg_*.csv under {root}"
            )

            recs.append(
                {
                    "material": material,
                    "channel": "",
                    "Ex": np.nan,
                    "Ey": np.nan,
                    "Ez": np.nan,
                    "avg": np.nan,
                    "root": root,
                }
            )

            continue

        try:
            channel = get_channel_from_iavg(iavg_fp, args.target)

            values = {}

            for direction in DIR_TAGS:
                fp = find_any(root, f"channel_integrals_p_{direction}.csv")

                if not fp:
                    print(
                        f"[WARN] {material}: missing channel_integrals_p_{direction}.csv"
                    )
                    values[direction] = np.nan
                    continue

                values[direction] = read_direction_magnitude(fp, channel)

            values["avg"] = read_iavg_magnitude(iavg_fp, channel)

            recs.append(
                {
                    "material": material,
                    "channel": channel,
                    "Ex": values["Ex"],
                    "Ey": values["Ey"],
                    "Ez": values["Ez"],
                    "avg": values["avg"],
                    "root": root,
                }
            )

            print(
                f"[OK] {material}: channel = {channel}, "
                f"Ex = {values['Ex']:.4g}, Ey = {values['Ey']:.4g}, "
                f"Ez = {values['Ez']:.4g}, avg = {values['avg']:.4g}"
            )

        except Exception as exc:
            print(f"[WARN] {material}: failed -> {exc}")

            recs.append(
                {
                    "material": material,
                    "channel": "",
                    "Ex": np.nan,
                    "Ey": np.nan,
                    "Ez": np.nan,
                    "avg": np.nan,
                    "root": root,
                }
            )

    df_all = pd.DataFrame(recs).set_index("material")

    if args.materials:
        mat_order = args.materials
    else:
        mat_order = list(df_all.index)

    df = df_all.reindex(mat_order)[COL_ORDER]

    out_csv = f"{out_prefix}.csv"
    out_png = f"{out_prefix}.png"
    channel_csv = f"{out_prefix}_channels.csv"

    df.to_csv(out_csv)
    print(f"[OK] write {out_csv}")

    df_all.reindex(mat_order)[["channel", "root"]].to_csv(channel_csv)
    print(f"[OK] write {channel_csv}")

    if args.target == "ALL":
        title = "|M|, ALL channel"
    else:
        title = "|M|, In-X polyhedral channel"

    plot_heatmap(
        df=df,
        out_png=out_png,
        title=title,
        cbar_label="|M|",
    )

    print(f"[OK] write {out_png}")


if __name__ == "__main__":
    main()
