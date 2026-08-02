#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Extract P11^2 from optics output.

This script is used to extract the band-edge optical transition strength
from the output of the optics program. In the current workflow, the AMP
value in the optics output is treated as P11^2.

The script reads NELECT from OUTCAR and determines the VBM band index as

    VBM band = NELECT / 2

It then extracts transitions satisfying

    NV = VBM band
    NC = 1

where NC = 1 corresponds to the first conduction band in the optics output.

Typical usage:

1. Parse an existing optics output file named "matrix":

python post_processing/extract_p11_from_optics.py \
  --case-dirs case1/P2 case2/P2 case3/P2 \
  --matrix-name matrix \
  --out-csv p11_summary.csv

2. Run optics first and then parse its output:

python post_processing/extract_p11_from_optics.py \
  --case-dirs case1/P2 case2/P2 case3/P2 \
  --run-optics \
  --optics-cmd ./optics \
  --matrix-name matrix \
  --out-csv p11_summary.csv

3. Reproduce the original screening behavior and keep only the first matched
   transition for each case:

python post_processing/extract_p11_from_optics.py \
  --case-dirs case1/P2 case2/P2 case3/P2 \
  --matrix-name matrix \
  --max-records-per-case 1 \
  --out-csv p11_summary_first_record.csv

Output columns:

    material
    formula
    nelect
    vbm_band
    nc_index
    E_eV
    P11_squared
    Kx
    Ky
    Kz
    case_dir
"""

import argparse
import csv
import os
import re
import subprocess
from pathlib import Path

try:
    from pymatgen.core import Structure
except Exception:
    Structure = None


def read_nelect(outcar_path: Path) -> int:
    """
    Read NELECT from OUTCAR.

    Parameters
    ----------
    outcar_path : Path
        Path to OUTCAR.

    Returns
    -------
    int
        Number of electrons.
    """
    if not outcar_path.is_file():
        raise FileNotFoundError(f"OUTCAR not found: {outcar_path}")

    nelect = None

    with open(outcar_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if "NELECT" not in line:
                continue

            m = re.search(r"NELECT\s*=\s*([0-9.]+)", line)

            if m:
                nelect = int(float(m.group(1)))

    if nelect is None:
        raise RuntimeError(f"Failed to extract NELECT from {outcar_path}")

    return nelect


def find_outcar(case_dir: Path) -> Path:
    """
    Find OUTCAR in the case directory or its parent directory.

    This supports the common workflow:

        case_dir = .../2-optical/P2
        OUTCAR   = .../2-optical/OUTCAR
    """
    candidates = [
        case_dir / "OUTCAR",
        case_dir.parent / "OUTCAR",
    ]

    for fp in candidates:
        if fp.is_file():
            return fp

    raise FileNotFoundError(
        f"OUTCAR not found in {case_dir} or {case_dir.parent}"
    )


def get_formula(poscar_path: Path) -> str:
    """
    Read reduced formula from POSCAR if pymatgen is available.
    """
    if not poscar_path.is_file():
        return ""

    if Structure is None:
        return ""

    try:
        structure = Structure.from_file(str(poscar_path))
        return structure.composition.reduced_formula
    except Exception:
        return ""


def detect_material(case_dir: Path) -> str:
    """
    Detect material name from path.

    If an mp-id appears in the path, it is used.
    Otherwise, the final directory name is used.
    """
    for part in case_dir.parts:
        if part.startswith("mp-"):
            return part

    return case_dir.name


def run_optics(case_dir: Path, optics_cmd: str, matrix_name: str) -> Path:
    """
    Run optics and write stdout to matrix_name.

    Parameters
    ----------
    case_dir : Path
        Directory where optics is executed.
    optics_cmd : str
        Command used to run optics.
    matrix_name : str
        Output file name.

    Returns
    -------
    Path
        Path to the generated optics output file.
    """
    matrix_path = case_dir / matrix_name

    with open(matrix_path, "w", encoding="utf-8") as fout:
        ret = subprocess.run(
            optics_cmd,
            shell=True,
            cwd=str(case_dir),
            stdout=fout,
            stderr=subprocess.PIPE,
            text=True,
        )

    if ret.returncode != 0:
        raise RuntimeError(
            f"optics command failed in {case_dir}\n"
            f"Command: {optics_cmd}\n"
            f"stderr:\n{ret.stderr}"
        )

    return matrix_path


def read_and_merge_optics_lines(matrix_path: Path, skip_first_n: int = 3):
    """
    Read optics output and reproduce the original text-processing logic.

    Original shell workflow:

        sed -i '1,3d' matrix
        awk NF matrix > matrix1
        awk '{tmp=$0; getline; print tmp"\\t"$0}' matrix1 > matrix2

    This function does the same thing without modifying the original file.

    Parameters
    ----------
    matrix_path : Path
        Path to optics output file.
    skip_first_n : int
        Number of initial lines to skip.

    Returns
    -------
    list[str]
        Merged two-line records.
    """
    if not matrix_path.is_file():
        raise FileNotFoundError(f"Matrix file not found: {matrix_path}")

    with open(matrix_path, "r", encoding="utf-8", errors="ignore") as f:
        lines = [line.strip() for line in f]

    lines = lines[skip_first_n:]
    lines = [line for line in lines if line]

    merged = []

    i = 0
    while i < len(lines):
        if i + 1 < len(lines):
            merged.append(lines[i] + "\t" + lines[i + 1])
        else:
            merged.append(lines[i])
        i += 2

    return merged


def parse_records(merged_lines, vbm_band: int, nc_index: int):
    """
    Extract E, AMP, and k point from merged optics records.

    Parameters
    ----------
    merged_lines : list[str]
        Merged optics records.
    vbm_band : int
        VBM band index.
    nc_index : int
        Conduction-band index in optics output.

    Returns
    -------
    list[dict]
        Extracted records. AMP is stored as P11_squared.
    """
    records = []

    pattern_nv_nc = re.compile(
        r"NV\s*=\s*([0-9]+)\s+NC\s*=\s*([0-9]+)"
    )

    pattern_e = re.compile(
        r"E\s*=\s*([-+0-9.Ee]+)"
    )

    pattern_amp = re.compile(
        r"AMP\s*=\s*([-+0-9.Ee]+)"
    )

    pattern_k = re.compile(
        r"K\s*=\s*"
        r"([-+0-9.Ee]+)\s*,\s*"
        r"([-+0-9.Ee]+)\s*,\s*"
        r"([-+0-9.Ee]+)"
    )

    for line in merged_lines:
        m_nv_nc = pattern_nv_nc.search(line)

        if not m_nv_nc:
            continue

        nv = int(m_nv_nc.group(1))
        nc = int(m_nv_nc.group(2))

        if nv != vbm_band or nc != nc_index:
            continue

        m_e = pattern_e.search(line)
        m_amp = pattern_amp.search(line)
        m_k = pattern_k.search(line)

        if not (m_e and m_amp and m_k):
            continue

        E_eV = float(m_e.group(1))
        P11_squared = float(m_amp.group(1))

        kx = float(m_k.group(1))
        ky = float(m_k.group(2))
        kz = float(m_k.group(3))

        records.append(
            {
                "E_eV": E_eV,
                "P11_squared": P11_squared,
                "Kx": kx,
                "Ky": ky,
                "Kz": kz,
            }
        )

    return records


def main():
    parser = argparse.ArgumentParser(
        description="Extract P11^2 from optics output."
    )

    parser.add_argument(
        "--case-dirs",
        nargs="+",
        required=True,
        help="Case directories containing OUTCAR and optics output files.",
    )

    parser.add_argument(
        "--materials",
        nargs="+",
        default=None,
        help=(
            "Optional material names in the same order as --case-dirs. "
            "If omitted, mp-id or directory name is used."
        ),
    )

    parser.add_argument(
        "--matrix-name",
        default="matrix",
        help=(
            "Name of the optics output file to parse. "
            "Default: matrix."
        ),
    )

    parser.add_argument(
        "--run-optics",
        action="store_true",
        help="Run optics before parsing.",
    )

    parser.add_argument(
        "--optics-cmd",
        default="./optics",
        help=(
            "Command used to run optics when --run-optics is set. "
            "Default: ./optics."
        ),
    )

    parser.add_argument(
        "--nc-index",
        type=int,
        default=1,
        help=(
            "Conduction-band index in optics output. "
            "Default: 1."
        ),
    )

    parser.add_argument(
        "--skip-first-n",
        type=int,
        default=3,
        help=(
            "Number of initial header lines to skip in optics output. "
            "Default: 3."
        ),
    )

    parser.add_argument(
        "--max-records-per-case",
        type=int,
        default=0,
        help=(
            "Maximum number of matched records written for each case. "
            "Use 0 to write all records. "
            "Use 1 to reproduce the original screening workflow."
        ),
    )

    parser.add_argument(
        "--out-csv",
        default="p11_summary.csv",
        help="Output CSV file.",
    )

    args = parser.parse_args()

    if args.materials is not None and len(args.materials) != len(args.case_dirs):
        raise RuntimeError(
            "The number of --materials must match the number of --case-dirs."
        )

    all_records = []

    for i, case_dir_str in enumerate(args.case_dirs):
        case_dir = Path(case_dir_str).resolve()

        material = (
            args.materials[i]
            if args.materials is not None
            else detect_material(case_dir)
        )

        print(f"[INFO] Processing {material}: {case_dir}")

        try:
            outcar = find_outcar(case_dir)
            nelect = read_nelect(outcar)
            vbm_band = nelect // 2

            formula = get_formula(case_dir / "POSCAR")

            if args.run_optics:
                matrix_path = run_optics(
                    case_dir=case_dir,
                    optics_cmd=args.optics_cmd,
                    matrix_name=args.matrix_name,
                )
            else:
                matrix_path = case_dir / args.matrix_name

            merged_lines = read_and_merge_optics_lines(
                matrix_path=matrix_path,
                skip_first_n=args.skip_first_n,
            )

            records = parse_records(
                merged_lines=merged_lines,
                vbm_band=vbm_band,
                nc_index=args.nc_index,
            )

            if args.max_records_per_case and args.max_records_per_case > 0:
                records = records[: args.max_records_per_case]

            for rec in records:
                all_records.append(
                    {
                        "material": material,
                        "formula": formula,
                        "nelect": nelect,
                        "vbm_band": vbm_band,
                        "nc_index": args.nc_index,
                        "E_eV": rec["E_eV"],
                        "P11_squared": rec["P11_squared"],
                        "Kx": rec["Kx"],
                        "Ky": rec["Ky"],
                        "Kz": rec["Kz"],
                        "case_dir": str(case_dir),
                    }
                )

            print(f"[OK] {material}: extracted {len(records)} records")

        except Exception as exc:
            print(f"[WARN] {material}: failed -> {exc}")

            all_records.append(
                {
                    "material": material,
                    "formula": "",
                    "nelect": "",
                    "vbm_band": "",
                    "nc_index": args.nc_index,
                    "E_eV": "",
                    "P11_squared": "",
                    "Kx": "",
                    "Ky": "",
                    "Kz": "",
                    "case_dir": str(case_dir),
                }
            )

    fieldnames = [
        "material",
        "formula",
        "nelect",
        "vbm_band",
        "nc_index",
        "E_eV",
        "P11_squared",
        "Kx",
        "Ky",
        "Kz",
        "case_dir",
    ]

    with open(args.out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for rec in all_records:
            writer.writerow(rec)

    print(f"[OK] wrote {args.out_csv}")
    print(f"[OK] total records: {len(all_records)}")


if __name__ == "__main__":
    main()
