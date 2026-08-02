# Optical transition analysis

This repository provides analysis scripts for band-edge optical transition strength and real-space transition-density decomposition based on first-principles calculations.

It includes scripts for extracting \(P_{11}^{2}\) from optics output, reconstructing real-space optical transition densities from VASP `WAVECAR` files, decomposing transition matrix elements into local structural channels, collecting complex transition vectors, and evaluating phase coherence factors (PCFs).

The workflow was developed for optical-transition analysis in halide materials, but the scripts can be adapted to other semiconductor systems.

---

## Overview

This repository contains two main parts:

1. **Momentum-space optical transition strength analysis**

   The script `post_processing/extract_p11_from_optics.py` extracts the band-edge optical transition strength \(P_{11}^{2}\) from the output of the `optics` program. In this workflow, the `AMP` value in the optics output is treated as \(P_{11}^{2}\).

2. **Real-space optical transition-density and phase-coherence analysis**

   The script `real_space_analysis/run_transition_density.py` reconstructs a pseudo-wavefunction-based real-space optical transition density,

   \[
   \rho_{vc}(\mathbf{r}) =
   \psi_v^*(\mathbf{r})
   (\mathbf{e}\cdot\hat{\mathbf{p}})
   \psi_c(\mathbf{r}),
   \]

   where \(\psi_v\) and \(\psi_c\) are the valence-band and conduction-band wavefunctions, respectively, and \(\mathbf{e}\) is the light-polarization direction.

   The optical transition matrix element is evaluated as

   \[
   M =
   \int \rho_{vc}(\mathbf{r}) d^3r.
   \]

   The transition density can be further decomposed into local structural channels, such as InX\(_6\) octahedra, InX\(_4\) tetrahedra, NaX\(_6\) octahedra, and the remaining REST region.

The phase coherence factor is defined as

\[
\mathrm{PCF} =
\frac{
\left|
\int \rho_{vc}(\mathbf{r}) d^3r
\right|
}{
\int
|\rho_{vc}(\mathbf{r})|
d^3r
}.
\]

A larger PCF indicates stronger phase coherence of the local transition density, whereas a smaller PCF indicates stronger destructive phase interference.

---

## Important note

The reconstructed real-space matrix element is based on plane-wave pseudo-wavefunctions stored in VASP `WAVECAR` files. PAW augmentation contributions are not included.

Therefore, the reconstructed matrix elements are mainly used for real-space decomposition, phase-coherence analysis, and trend comparison, rather than exact numerical reproduction of VASP `LOPTICS` optical matrix elements.

---

## Repository structure

```text
optical-transition-analysis/
│
├── README.md
├── requirements.txt
├── .gitignore
│
├── real_space_analysis/
│   ├── run_transition_density.py
│   └── config_examples/
│       ├── config_Cs2NaInCl6.yaml
│       ├── config_Na3InCl6.yaml
│       ├── config_NaInI4.yaml
│       └── config_Cs2In2Br6.yaml
│
└── post_processing/
    ├── extract_p11_from_optics.py
    ├── collect_transition_vectors.py
    ├── plot_magnitude_heatmap.py
    └── plot_pcf_heatmap.py
```

---

## Requirements

Install the Python dependencies using

```bash
pip install -r requirements.txt
```

The `requirements.txt` file contains

```text
numpy>=1.22
pandas>=1.5
matplotlib>=3.6
pymatgen>=2023.8
PyYAML>=6.0
```

The real-space analysis script also requires `vaspwfc.py` to read VASP `WAVECAR` files.

`vaspwfc.py` is not included in this repository by default. Please make sure that `vaspwfc.py` is available in your Python environment or placed in the same directory as `real_space_analysis/run_transition_density.py`.

You can check whether `vaspwfc.py` is available by running

```bash
python -c "import vaspwfc, inspect; print(vaspwfc.__file__)"
```

If this command prints the path of `vaspwfc.py`, the environment is correctly configured.

Please do not redistribute `vaspwfc.py` unless its license explicitly allows redistribution.

---

## Input files

### For \(P_{11}^{2}\) extraction

The script

```text
post_processing/extract_p11_from_optics.py
```

requires optics output files such as

```text
matrix
```

or another user-specified output file from the `optics` program.

It also requires

```text
OUTCAR
```

to read `NELECT` and determine the valence-band index.

The script can optionally read

```text
POSCAR
```

to extract the reduced chemical formula.

### For real-space transition-density analysis

The script

```text
real_space_analysis/run_transition_density.py
```

requires

```text
WAVECAR
POSCAR
```

The `WAVECAR` file is used to read the wavefunctions of the selected valence-band and conduction-band states.

The `POSCAR` file is used to define the crystal structure and construct local real-space structural-channel masks.

Large VASP output files such as `WAVECAR`, `CHGCAR`, `WAVEDER`, `vasprun.xml`, and `OUTCAR` should not be uploaded to GitHub.

---

## Extracting \(P_{11}^{2}\) from optics output

The script

```text
post_processing/extract_p11_from_optics.py
```

extracts the band-edge optical transition strength \(P_{11}^{2}\) from the output of the `optics` program.

The script reads `NELECT` from `OUTCAR` and determines the valence-band index as

```text
VBM band = NELECT / 2
```

It then extracts transitions satisfying

```text
NV = VBM band
NC = 1
```

where `NC = 1` corresponds to the first conduction band in the optics output.

The extracted `AMP` value is treated as \(P_{11}^{2}\).

Example for parsing existing optics output files named `matrix`:

```bash
python post_processing/extract_p11_from_optics.py \
  --case-dirs \
  case1/P2 \
  case2/P2 \
  case3/P2 \
  --matrix-name matrix \
  --out-csv p11_summary.csv
```

Example for running `optics` first and then parsing the output:

```bash
python post_processing/extract_p11_from_optics.py \
  --case-dirs \
  case1/P2 \
  case2/P2 \
  case3/P2 \
  --run-optics \
  --optics-cmd ./optics \
  --matrix-name matrix \
  --out-csv p11_summary.csv
```

To reproduce the original screening behavior of retaining only the first matched transition for each case, use

```bash
python post_processing/extract_p11_from_optics.py \
  --case-dirs \
  case1/P2 \
  case2/P2 \
  case3/P2 \
  --matrix-name matrix \
  --max-records-per-case 1 \
  --out-csv p11_summary_first_record.csv
```

The output CSV contains

```text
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
```

This part of the workflow is used to obtain the \(P_{11}^{2}\) transition-strength data for momentum-space optical-transition analysis.

---

## Running the real-space transition-density analysis

Run the real-space analysis using

```bash
python real_space_analysis/run_transition_density.py --config config.yaml
```

or using one of the example configuration files:

```bash
python real_space_analysis/run_transition_density.py \
  --config real_space_analysis/config_examples/config_NaInI4.yaml
```

---

## Configuration file

All real-space calculation settings are controlled by a YAML configuration file.

Example for NaInI\(_4\):

```yaml
system:
  name: NaInI4
  wavecar: WAVECAR
  poscar: POSCAR
  output_dir: outputs_NaInI4

calculation:
  ikpt: 1
  vbm_band: 96
  cbm_band: 97
  spin: 1
  lgamma: false

  gap_ref_eV: 2.4151
  use_gap_ref_fallback: true

  force_kfrac: null
  kfrac_tol: 1.0e-6

  hbar_factor: 1.0

polarizations:
  Ex: [1.0, 0.0, 0.0]
  Ey: [0.0, 1.0, 0.0]
  Ez: [0.0, 0.0, 1.0]

output:
  write_cubes: true
  write_phase_cube: true
  phase_abs_cutoff: 0.05

mask:
  mode: priority_partition

channels:
  - name: InI4
    center_symbol: In
    ligand_symbol: I
    n_ligand: 4
    r_center_A: 2.0
    r_ligand_A: 1.6

  - name: NaI6
    center_symbol: Na
    ligand_symbol: I
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6
```

---

## Configuration parameters

### `system`

```yaml
system:
  name: NaInI4
  wavecar: WAVECAR
  poscar: POSCAR
  output_dir: outputs_NaInI4
```

- `name`: system name used in output filenames.
- `wavecar`: path to the VASP `WAVECAR`.
- `poscar`: path to the VASP `POSCAR`.
- `output_dir`: directory where output files are written.

### `calculation`

```yaml
calculation:
  ikpt: 1
  vbm_band: 96
  cbm_band: 97
  spin: 1
  lgamma: false
  gap_ref_eV: 2.4151
  use_gap_ref_fallback: true
  force_kfrac: null
  kfrac_tol: 1.0e-6
  hbar_factor: 1.0
```

- `ikpt`: k-point index, using 1-based indexing.
- `vbm_band`: valence-band index, using 1-based indexing.
- `cbm_band`: conduction-band index, using 1-based indexing.
- `spin`: spin index.
- `lgamma`: whether the `WAVECAR` was generated using Gamma-only mode.
- `gap_ref_eV`: reference band gap used if the eigenvalues cannot be read from `WAVECAR`.
- `use_gap_ref_fallback`: whether to use `gap_ref_eV` as fallback.
- `force_kfrac`: optional k-point vector. Use `null` to read the k point from `WAVECAR`.
- `kfrac_tol`: tolerance for checking the k point.
- `hbar_factor`: common prefactor used in the reconstructed pseudo-wavefunction matrix element. `1.0` is sufficient for PCF and cross-material trend comparison.

### `polarizations`

```yaml
polarizations:
  Ex: [1.0, 0.0, 0.0]
  Ey: [0.0, 1.0, 0.0]
  Ez: [0.0, 0.0, 1.0]
```

These are the Cartesian light-polarization directions.

### `output`

```yaml
output:
  write_cubes: true
  write_phase_cube: true
  phase_abs_cutoff: 0.05
```

- `write_cubes`: whether to output cube files.
- `write_phase_cube`: whether to output phase cube files.
- `phase_abs_cutoff`: phase is shown only where the absolute transition density is larger than `phase_abs_cutoff × max(|rho|)`.

### `mask`

```yaml
mask:
  mode: priority_partition
```

Two mask modes are supported.

#### `priority_partition`

Channels are assigned according to the order listed in the YAML file. Later channels exclude grid points already assigned to earlier channels.

For example,

```yaml
channels:
  - name: InI4
  - name: NaI6
```

means

```text
InI4 first
NaI6 = NaI6_raw excluding InI4
REST = remaining space
```

This mode is recommended for additive spatial decomposition.

#### `independent`

Each channel keeps its raw mask, and different channels may overlap. This mode is useful for testing whether a local structural block contains strong transition density, but the channel contributions should not be directly summed because overlapping regions may be counted more than once.

---

## Channel definitions

Each local channel is defined by a central atom and its nearest-neighbor ligands.

Example:

```yaml
channels:
  - name: InCl6
    center_symbol: In
    ligand_symbol: Cl
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6
```

This defines an InCl\(_6\) octahedral channel using the central In atom and its six nearest Cl ligands.

The channel mask is constructed from real-space regions around the center atom and the selected nearest-neighbor ligands.

The REST region contains the remaining grid points not assigned to the selected local structural channels.

For other materials, the channel names, central atoms, ligand atoms, coordination numbers, and mask radii can be modified in the YAML configuration file.

---

## Example channel settings

### Cs\(_2\)NaInCl\(_6\)

```yaml
channels:
  - name: InCl6
    center_symbol: In
    ligand_symbol: Cl
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6

  - name: NaCl6
    center_symbol: Na
    ligand_symbol: Cl
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6
```

### Na\(_3\)InCl\(_6\)

```yaml
channels:
  - name: InCl6
    center_symbol: In
    ligand_symbol: Cl
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6

  - name: NaCl6
    center_symbol: Na
    ligand_symbol: Cl
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6
```

### NaInI\(_4\)

```yaml
channels:
  - name: InI4
    center_symbol: In
    ligand_symbol: I
    n_ligand: 4
    r_center_A: 2.0
    r_ligand_A: 1.6

  - name: NaI6
    center_symbol: Na
    ligand_symbol: I
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6
```

### Cs\(_2\)In\(_2\)Br\(_6\)

```yaml
channels:
  - name: InBr6
    center_symbol: In
    ligand_symbol: Br
    n_ligand: 6
    r_center_A: 2.0
    r_ligand_A: 1.6
```

---

## Output files from `run_transition_density.py`

For each polarization direction, the script outputs cube files:

```text
overlap_p_Ex_Re_raw.cube
overlap_p_Ex_Re_norm.cube
overlap_p_Ex_Im_raw.cube
overlap_p_Ex_Im_norm.cube
overlap_p_Ex_Abs_raw.cube
overlap_p_Ex_Abs_norm.cube
overlap_p_Ex_Phase_raw.cube
```

The same set of files is generated for `Ey` and `Ez`.

The script also outputs channel-resolved CSV files:

```text
channel_integrals_p_Ex.csv
channel_integrals_p_Ey.csv
channel_integrals_p_Ez.csv
channel_integrals_p_Iavg_<system>.csv
```

---

## Meaning of cube files

### `Abs_raw.cube`

This file contains the absolute value of the real-space optical transition density,

\[
|\rho_{vc}(\mathbf{r})|.
\]

This file is suitable for comparing absolute transition-density magnitudes across different materials when the same absolute isovalue is used.

For manuscript figures requiring direct comparison across materials, use `Abs_raw.cube` files and visualize all materials using the same absolute isovalue.

### `Abs_norm.cube`

This file contains the normalized absolute transition density,

\[
|\rho_{vc}(\mathbf{r})| /
\max(|\rho_{vc}(\mathbf{r})|).
\]

This file is useful for comparing spatial distribution shapes within each individual material, but it should not be used to compare absolute strengths across materials.

### `Re_raw.cube` and `Im_raw.cube`

These files contain the real and imaginary parts of the transition density. They are useful for analyzing the phase structure of the transition density.

### `Phase_raw.cube`

This file contains the phase of the transition density,

\[
\phi(\mathbf{r}) =
\mathrm{atan2}
\left(
\mathrm{Im}[\rho_{vc}(\mathbf{r})],
\mathrm{Re}[\rho_{vc}(\mathbf{r})]
\right).
\]

The phase is shown only where the absolute transition density is larger than the user-defined cutoff.

---

## CSV output

The file

```text
channel_integrals_p_Ex.csv
```

contains channel-resolved matrix elements along the `Ex` polarization direction.

The isotropic average file

```text
channel_integrals_p_Iavg_<system>.csv
```

contains quantities such as

```text
<|Mp_raw|^2>
|Mp_raw|_avg
<|Mp_opt_raw|^2>
|Mp_opt_raw|_avg
<PCF>
PCF(Ex)
PCF(Ey)
PCF(Ez)
```

The matrix-element magnitude describes the net optical transition strength of each channel.

The PCF describes the degree of phase coherence within each channel.

A channel may have a relatively high PCF but still contribute weakly if its absolute transition-density magnitude is small.

---

## Data used for manuscript real-space visualization

For real-space visualization using a common absolute isovalue, use the `Abs_raw.cube` files.

Example:

```text
Cs2NaInCl6: overlap_p_Ex_Abs_raw.cube
Na3InCl6: overlap_p_Ey_Abs_raw.cube
NaInI4: overlap_p_Ex_Abs_raw.cube
Cs2In2Br6: overlap_p_Ex_Abs_raw.cube
```

All materials should be visualized using the same absolute isovalue to allow direct comparison of transition-density magnitudes.

In this visualization scheme, systems with strongly suppressed optical transitions may show nearly absent isosurfaces, which directly reflects their weak absolute transition-density magnitudes under the common visualization threshold.

---

## Post-processing scripts

Three post-processing scripts are provided in the `post_processing/` directory for real-space transition-vector and heatmap analysis.

```text
post_processing/
├── collect_transition_vectors.py
├── plot_magnitude_heatmap.py
└── plot_pcf_heatmap.py
```

These scripts reproduce the numerical data used for the complex-plane vector plots and heatmaps in the manuscript.

---

## Collecting complex transition vectors

The script

```text
post_processing/collect_transition_vectors.py
```

collects the real and imaginary parts of the channel-resolved optical transition matrix elements from

```text
channel_integrals_p_Ex.csv
channel_integrals_p_Ey.csv
channel_integrals_p_Ez.csv
```

This script is useful for reproducing complex-plane vector plots, such as Figure 5e and Figure S5.

Example:

```bash
python post_processing/collect_transition_vectors.py \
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
```

The output CSV contains

```text
material
gap_eV
direction
channel
Re_Mp_opt_raw
Im_Mp_opt_raw
Abs_Mp_opt_raw
n_grid_points
case_dir
```

---

## Plotting \(|M|\) heatmaps

The script

```text
post_processing/plot_magnitude_heatmap.py
```

plots heatmaps of the optical transition matrix-element magnitude \(|M|\).

This script is useful for reproducing the \(|M_{11}|\) heatmap, such as Figure 5f.

Two plotting modes are supported:

```text
ALL  : use the whole-cell ALL channel
InX  : automatically select the In-centered polyhedral channel, such as InCl6, InI4, or InBr6
```

Example for plotting the In–X polyhedral-channel \(|M|\) heatmap:

```bash
python post_processing/plot_magnitude_heatmap.py \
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
```

Example for plotting the whole-cell ALL-channel \(|M|\) heatmap:

```bash
python post_processing/plot_magnitude_heatmap.py \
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
  --out-prefix magnitude_ALL
```

The script writes both CSV and PNG files, for example:

```text
magnitude_InX_polyhedra.csv
magnitude_InX_polyhedra.png
magnitude_InX_polyhedra_channels.csv
```

The file `magnitude_InX_polyhedra_channels.csv` records which In-centered channel was selected for each material.

---

## Plotting PCF heatmaps

The script

```text
post_processing/plot_pcf_heatmap.py
```

plots heatmaps of the phase coherence factor.

This script is useful for reproducing the PCF heatmap, such as Figure 5g.

Two plotting modes are supported:

```text
ALL  : use the whole-cell ALL channel
InX  : automatically select the In-centered polyhedral channel, such as InCl6, InI4, or InBr6
```

Example for plotting the In–X polyhedral-channel PCF heatmap:

```bash
python post_processing/plot_pcf_heatmap.py \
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
```

Example for plotting the whole-cell ALL-channel PCF heatmap:

```bash
python post_processing/plot_pcf_heatmap.py \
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
```

The script writes both CSV and PNG files, for example:

```text
pcf_InX_polyhedra.csv
pcf_InX_polyhedra.png
pcf_InX_polyhedra_channels.csv
```

The file `pcf_InX_polyhedra_channels.csv` records which In-centered channel was selected for each material.

---

## Suggested `.gitignore`

Large VASP output files and generated cube files should not be uploaded to GitHub.

Suggested `.gitignore`:

```gitignore
WAVECAR
CHGCAR
WAVEDER
vasprun.xml
OUTCAR
PROCAR
EIGENVAL
DOSCAR
IBZKPT
*.cube
outputs*/
__pycache__/
*.pyc
.DS_Store
```

---

## Notes on `vaspwfc.py`

This code imports

```python
from vaspwfc import vaspwfc
```

The file `vaspwfc.py` is required to read VASP `WAVECAR` files.

Please do not redistribute `vaspwfc.py` unless its license explicitly allows redistribution. Instead, users should make sure that `vaspwfc.py` is available in their Python environment or placed in the same directory as `real_space_analysis/run_transition_density.py`.

---

## Citation

If you use this code, please cite the corresponding manuscript.

---

## License

Please specify a license before public release, for example the MIT License or another license selected by the authors.
