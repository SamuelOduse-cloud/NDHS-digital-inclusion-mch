#!/bin/bash
# Reproduces every number, table and figure in the manuscript from the raw NDHS compact file.
# Usage: from the project root (containing data/, scripts/, out/):  bash scripts/run_all.sh
set -e
python3 -I scripts/01_clean.py data/ndhs2024.csv      # cleaning and derived variables -> data/analytic.pkl
cd scripts
python3 02_analysis.py           # descriptives, main models, index, interaction, sensitivity -> out/results.json
python3 02c_mortality_periods.py # neonatal / post-neonatal models -> out/results_mortality_periods.json
python3 03_figure.py             # Figure 1 -> out/figure1.png
python3 04_build_manuscript.py   # Word manuscript -> out/Manuscript_Digital_Inclusion_MCH_Nigeria.docx
python3 05_build_repro_log.py      # reproducibility log -> out/Reproducibility_Log.docx
