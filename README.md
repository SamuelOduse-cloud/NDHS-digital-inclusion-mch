# Household digital inclusion and maternal-child health outcomes in Nigeria (NDHS 2024)

Analysis code for the study "Household digital inclusion, maternal and child health service use, and child survival in Nigeria: evidence from the 2024 Demographic and Health Survey".

The scripts reproduce every number, table and figure in the manuscript from the 2024 Nigeria Demographic and Health Survey (NDHS) births recode.

## Data access

The NDHS data are **not** included in this repository. DHS datasets may only be used for the research project registered with the DHS Program, so they cannot be redistributed here.

To reproduce the analysis:

1. Register at https://dhsprogram.com/data/new-user-registration.cfm and request access to the Nigeria 2024 survey.
2. Download the births recode (KR file) and create the compact extract described in the variable dictionary (one row per birth in the five years before the survey).
3. Save it as `data/ndhs2024.csv`.

## Requirements

Python 3.11 or later. Install the packages with:

```
pip install -r requirements.txt
```

## How to run

From the top folder of this repository:

```
bash scripts/run_all.sh
```

The full run takes about 10 minutes. Steps, in order:

| Script | What it does | Output |
|---|---|---|
| `01_clean.py` | Integrity checks, recoding of exposures, outcomes and covariates, analytic samples | `data/analytic.pkl`, `out/cleaning_log.txt` |
| `svy.py` | Helper module: design-based (Taylor linearisation) logistic regression, Wald tests, weighted proportions, adjusted predictions | (imported by other scripts) |
| `02_analysis.py` | Tables 1 to 4, Cox models, digital inclusion index, interaction and sensitivity analyses, E-values | `out/results.json`, `out/table1.csv`, `out/table2.csv` |
| `02c_mortality_periods.py` | Neonatal and post-neonatal mortality models | `out/results_mortality_periods.json` |
| `03_figure.py` | Figure 1 | `out/figure1.png` |
| `04_build_manuscript.py` | Word manuscript built from the result files | `out/Manuscript_Digital_Inclusion_MCH_Nigeria.docx` |
| `05_build_repro_log.py` | Reproducibility log | `out/Reproducibility_Log.docx` |

The `out/` folder already contains the results from the published run, so the numbers can be checked without the raw data.

## Citation

If you use this code, please cite it using the "Cite this repository" button on GitHub or the DOI shown on the Zenodo record.

## Licence

Code is released under the MIT Licence (see `LICENSE`).
