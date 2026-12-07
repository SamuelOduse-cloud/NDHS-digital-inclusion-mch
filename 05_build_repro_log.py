"""05_build_repro_log.py  Writes the reproducibility log (Word) from out/cleaning_log.txt and the analysis settings."""
import json
from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.oxml.ns import qn

doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(1))
for name in ("Normal", "Heading 1", "Heading 2"):
    st = doc.styles[name]
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    st.font.color.rgb = RGBColor(0, 0, 0)
    rpr = st.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), "Times New Roman")
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(a)) is not None:
            del rf.attrib[qn(a)]
    if name != "Normal":
        st.font.bold = True


def p(t, bold=False):
    para = doc.add_paragraph()
    r = para.add_run(t)
    r.bold = bold
    para.paragraph_format.space_after = Pt(4)
    return para


R = json.load(open("../out/results.json"))
doc.add_heading("Reproducibility log: Household digital inclusion and maternal-child health outcomes, Nigeria DHS 2024", 1)

doc.add_heading("1. Inputs", 2)
p("Data file: NDHS_2024_compact.csv (births recode extract, 27,783 rows, 131 columns), saved as data/ndhs2024.csv.")
p("Variable dictionary: NDHS_complete_variable_dictionary_with_domains.csv (compact names mapped to DHS recode variables).")
p("Reference report used for validation: Nigeria Demographic and Health Survey 2024, Final Report FR395 and Summary Report SR294 (DHS Program).")

doc.add_heading("2. Software", 2)
p("Python 3.13.18; pandas 2.3.3; NumPy 2.5.3; statsmodels 0.15.0; SciPy 1.18.1; patsy 1.0.3; lifelines 0.30.3; matplotlib 3.11.2; python-docx 1.2.0. "
  "Random seed 2024 (no stochastic step affects the estimates).")

doc.add_heading("3. Run order", 2)
for s in ["bash scripts/run_all.sh runs, in order:",
          "01_clean.py: integrity checks, recoding of exposures, outcomes and covariates, analytic sample flags; writes data/analytic.pkl and out/cleaning_log.txt.",
          "svy.py: helper module with the design-based (Taylor linearisation) logistic regression, Wald tests, weighted proportions and average adjusted predictions.",
          "02_analysis.py: Table 1, Table 2, mutually adjusted models (Table 3), Cox under-five model, digital inclusion index models and predictions, residence interaction and sensitivity models (Table 4), additional sensitivity analyses, E-values, VIF, proportional hazards tests, weighted Kaplan-Meier risks; writes out/results.json, out/table1.csv, out/table2.csv.",
          "02c_mortality_periods.py: neonatal (logistic) and post-neonatal (Cox, delayed entry at 1 month) models, neonatal model with place of delivery, overall Kaplan-Meier risks; writes out/results_mortality_periods.json.",
          "03_figure.py: Figure 1 (600 dpi PNG, no title or number inside the image).",
          "04_build_manuscript.py: builds the Word manuscript; every number is read from the result files.",
          "05_build_repro_log.py: builds this log."]:
    p(s)

doc.add_heading("4. Data cleaning and preparation steps (as logged by 01_clean.py)", 2)
for line in open("../out/cleaning_log.txt").read().splitlines():
    p(line.strip())

doc.add_heading("5. Survey design and estimation", 2)
for s in [
    "Weight: v005/1,000,000. PSU: v021 (1,375 clusters). Strata: v022 (74 state by residence strata). Design degrees of freedom: %d." % R["design_df"],
    "Logistic models: point estimates from weighted maximum likelihood (statsmodels GLM, binomial, freq_weights = weight). Variance: V = A^-1 M A^-1, A = sum w p(1-p) x x', M = sum over strata of n_h/(n_h-1) times the sum of squared centred PSU score totals. All PSUs of the full sample are retained for subpopulations (zero scores for PSUs with no eligible cases). Inference uses the t distribution with design degrees of freedom.",
    "Validation of the variance code: standard errors agreed closely with statsmodels cluster-adjusted (PSU) sandwich errors; stratified errors were slightly smaller, as expected.",
    "Weighted proportions: ratio estimator with linearised variance. Group differences: design-adjusted Wald F test from a survey logistic model of exposure (or outcome) on the grouping variable.",
    "Cox models: lifelines CoxPHFitter, Efron ties, weights = sample weight, sandwich variance clustered on PSU. Time = months at death or months since birth, plus 0.5. Post-neonatal model: children with time > 1, entry at 1 month.",
    "Average adjusted predictions: mean of predicted probabilities with the index category set for every observation, weighted; delta-method standard errors using the design-based covariance matrix.",
    "E-values: VanderWeele and Ding (2017); odds ratios converted to risk ratios by square root when outcome prevalence > 15%; hazard ratios treated as risk ratios (rare outcome).",
]:
    p(s)

doc.add_heading("6. Model specifications", 2)
for s in [
    "Exposures (mutually adjusted): mobile (v169a), internet12 (v171a, last 12 months), tv (v121), radio_hh (v120). Index = sum of the four (0 to 4).",
    "Core covariates: maternal age group, education (ref none), wealth quintile (ref poorest), residence, state fixed effects (37), religion (ref Islam), union status, working, health insurance, distance to facility a big problem.",
    "ANC outcomes (anc4, anc_early; most recent birth 0-35 months): core + parity group.",
    "Delivery outcomes (facility, sba; all births 0-35 months): core + birth order group + multiple birth.",
    "Vaccination (full_basic, zero_dose; living children 12-23 months): core + birth order group + sex + age in months.",
    "Survival (under-five Cox; neonatal logistic; post-neonatal Cox): core + birth order group + sex + multiple birth + short preceding interval (<24 months).",
    "Effect modification: digital_index x residence product term. Sensitivity: no wealth; region instead of state; internet ever used; card-seen vaccination only; ANC 8+; survival among births 0-35 months; neonatal model with facility delivery added.",
]:
    p(s)

doc.add_heading("7. Validation against the published report", 2)
p("Weighted estimates from this pipeline versus the NDHS 2024 report: ANC 4+ 52.1% (52%); facility delivery 42.8% (43%); skilled birth attendance 45.5% (46%); full basic vaccination 38.2% (39%); "
  "Kaplan-Meier neonatal risk 41 per 1,000 (neonatal mortality rate 41); Kaplan-Meier under-five risk 104 per 1,000 (synthetic cohort rate 110, which uses a different method).")

doc.add_heading("8. Decisions to note", 2)
for s in [
    "The auxiliary midwife variable (m3h) is listed in the dictionary but absent from the compact file, so skilled birth attendance uses doctor or nurse/midwife only.",
    "Preceding birth interval was coded as a binary short-interval indicator because a three-level version with a 'first birth' category was perfectly collinear with birth order.",
    "Pharmacy and patent medicine vendor births were classed as non-facility births.",
    "Table format: standard three-line academic tables were used because no table template file was attached; the builder (make_table in 04_build_manuscript.py) can be changed in one place.",
    "Times New Roman is used in the Word file. The figure was drawn with Liberation Serif, which is metrically identical, because Times New Roman was not installed in the analysis environment; on a machine with Times New Roman, 03_figure.py uses it automatically.",
]:
    p(s)

for para in doc.paragraphs:
    for r in para.runs:
        r.font.color.rgb = RGBColor(0, 0, 0)
        r.font.name = "Times New Roman"
doc.save("../out/Reproducibility_Log.docx")
print("saved")
