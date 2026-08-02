#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Plot PCF heatmaps from channel_integrals_p_Iavg_<system>.csv files.

This script supports two modes:

1. --target ALL
   Read the whole-cell ALL channel.

2. --target InX
   Automatically read the In-centered polyhedral channel,
   such as InCl6, InI4, or InBr6.

The script supports both old column names:
    <cancel>, cancel(Ex), cancel(Ey), cancel(Ez)

and new column names:
    <PCF>, PCF(Ex), PCF(Ey), PCF(Ez)

Example for In-X polyhedral channels:

python scripts/plot_pcf_heatmap.py \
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
  --out-prefix pcf_InX_polyhedra

Example for ALL channel:

python scripts/plot_pcf_heatmap.py \
  --target ALL \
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
  --out-prefix pcf_ALL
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


COL_ORDER = ["Ex", "Ey", "Ez", "avg"]


def clean_key(s: str) -> str:
    """Normalize a CSV header key."""
    return re.sub(r"\s+", "", str(s).strip().replace("\ufeff", ""))


def robust_read_table(fp: str):
    """
    Read a CSV file while skipping comment lines.

    Comment lines beginning with '#' are ignored.
    The header line is detected by the presence of a 'channel' column.

    Returns
    -------
    header : list[str]
        CSV header.
    rows : list[list[str]]
        Data rows.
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
    """
    Find the first matching column index from a list of possible names.
    """
    h = [clean_key(x) for x in header]

    for c in candidates:
        c2 = clean_key(c)

        if c2 in h:
            return h.index(c2)

    return None


def find_any(root, pattern):
    """
    Recursively find the first file matching pattern under root.
    """
    hits = glob.glob(os.path.join(root, "**", pattern), recursive=True)
    return hits[0] if hits else None


def detect_material(root):
    """
    Prefer detecting material name from channel_integrals_p_Iavg_<NAME>.csv.
    Otherwise, use mp-xxxxx from path or the final directory name.
    """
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

    Priority:
    1. Exact match: InCl6, InI4, InBr6
    2. General pattern: In + halide + coordination number
    3. First non-ALL/non-REST channel starting with In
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

        if ch.startswith("Na"):
            continue

        if ch.startswith("Cs"):
            continue

        if ch.startswith("Rb"):
            continue

        if ch.startswith("K"):
            continue

        if ch.startswith("Li"):
            continue

        if ch.startswith("In"):
            return ch

    raise RuntimeError(
        f"Cannot find In-X polyhedral channel. Available channels = {chans}"
    )


def read_pcf_from_iavg(iavg_fp: str, target: str):
    """
    Read PCF values from channel_integrals_p_Iavg_<system>.csv.

    Parameters
    ----------
    iavg_fp : str
        Path to channel_integrals_p_Iavg_<system>.csv.

    target : str
        'ALL' or 'InX'.

    Returns
    -------
    want_channel : str
        Selected channel name.

    values : dict
        Dictionary containing avg, Ex, Ey, Ez.
    """
    header, rows = robust_read_table(iavg_fp)

    i_ch = find_col(header, ["channel"])

    i_avg = find_col(
        header,
        [
            "<PCF>",
            "PCF",
            "<pcf>",
            "pcf",
            "<phase_coherence_factor>",
            "phase_coherence_factor",
            "<cancel>",
            "cancel",
            "<cancel >",
        ],
    )

    i_ex = find_col(
        header,
        [
            "PCF(Ex)",
            "pcf(Ex)",
            "PCF(E100)",
            "pcf(E100)",
            "cancel(Ex)",
            "cancel(Ex )",
            "cancel(E100)",
        ],
    )

    i_ey = find_col(
        header,
        [
            "PCF(Ey)",
            "pcf(Ey)",
            "PCF(E010)",
            "pcf(E010)",
            "cancel(Ey)",
            "cancel(Ey )",
            "cancel(E010)",
        ],
    )

    i_ez = find_col(
        header,
        [
            "PCF(Ez)",
            "pcf(Ez)",
            "PCF(E001)",
            "pcf(E001)",
            "cancel(Ez)",
            "cancel(Ez )",
            "cancel(E001)",
        ],
    )

    if None in (i_ch, i_avg, i_ex, i_ey, i_ez):
        raise RuntimeError(
            f"Missing PCF/cancel columns in {iavg_fp}. Header = {header}"
        )

    if target == "ALL":
        want_channel = "ALL"
    elif target == "InX":
        want_channel = pick_inx_channel(rows, i_ch)
    else:
        raise ValueError("target must be 'ALL' or 'InX'.")

    for r in rows:
        if len(r) <= max(i_ch, i_avg, i_ex, i_ey, i_ez):
            continue

        channel = str(r[i_ch]).strip()

        if channel == want_channel:
            return want_channel, {
                "avg": float(r[i_avg]),
                "Ex": float(r[i_ex]),
                "Ey": float(r[i_ey]),
                "Ez": float(r[i_ez]),
            }

    raise RuntimeError(f"Channel '{want_channel}' not found in {iavg_fp}")


def plot_heatmap(df, out_png, title, cbar_label):
    """
    Plot and save a PCF heatmap.
    """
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
        description=(
            "Plot PCF heatmaps from channel_integrals_p_Iavg_<system>.csv files."
        )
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
        help="Directories containing channel_integrals_p_Iavg_<system>.csv files.",
    )

    parser.add_argument(
        "--materials",
        nargs="+",
        default=None,
        help=(
            "Material names in the same order as --case-dirs. "
            "If omitted, names are detected automatically."
        ),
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

    out_prefix = args.out_prefix if args.out_prefix else f"pcf_{args.target}"

    recs = []

    for i, root in enumerate(args.case_dirs):
        material = args.materials[i] if args.materials else detect_material(root)
        iavg_fp = find_any(root, "channel_integrals_p_Iavg_*.csv")

        if not iavg_fp:
            print(
                f"[WARN] {material}: cannot find "
                f"channel_integrals_p_Iavg_*.csv under {root}"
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
            channel, d = read_pcf_from_iavg(iavg_fp, target=args.target)

            recs.append(
                {
                    "material": material,
                    "channel": channel,
                    "Ex": d["Ex"],
                    "Ey": d["Ey"],
                    "Ez": d["Ez"],
                    "avg": d["avg"],
                    "root": root,
                }
            )

            print(
                f"[OK] {material}: channel = {channel}, "
                f"file = {os.path.basename(iavg_fp)}"
            )

        except Exception as exc:
            print(f"[WARN] {material}: failed to parse {iavg_fp} -> {exc}")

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
        title = "Phase coherence factor, ALL channel"
    else:
        title = "Phase coherence factor, In-X polyhedral channel"

    plot_heatmap(
        df=df,
        out_png=out_png,
        title=title,
        cbar_label="PCF",
    )

    print(f"[OK] write {out_png}")


if __name__ == "__main__":
    main()
