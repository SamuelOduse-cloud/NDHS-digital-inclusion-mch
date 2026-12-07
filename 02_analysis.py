"""
02_analysis.py  All estimation for the manuscript. Reads data/analytic.pkl, writes out/results.json,
out/*.csv. Figures are drawn by 03_figure.py.
"""
import json
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from lifelines import CoxPHFitter, KaplanMeierFitter
from lifelines.statistics import proportional_hazard_test
from svy import Design, svy_logit, or_table, wald, svy_mean, margins

warnings.filterwarnings("ignore")
np.random.seed(2024)
df = pd.read_pickle("../data/analytic.pkl")
D = Design(df)
R = {"design_df": D.df}

EXP = ["mobile", "internet12", "tv", "radio_hh"]
BASE = ["C(age_cat)", "C(educ, Treatment('None'))", "C(wealth, Treatment('Poorest'))", "C(urban)", "C(state37)",
        "C(relig, Treatment('Islam'))", "C(in_union)", "C(working)", "C(insured)", "C(distance_prob)"]
BASE_NOWEALTH = [c for c in BASE if not c.startswith("C(wealth")]
BASE_REGION = [c if c != "C(state37)" else "C(region6)" for c in BASE]

OUT = {  # outcome: (sample flag, extra covariates, label)
    "anc4": ("s_anc", ["C(parity_cat)"], "Four or more ANC visits"),
    "anc_early": ("s_anc", ["C(parity_cat)"], "First ANC visit in first trimester"),
    "facility": ("s_del", ["C(border_cat)", "C(multiple)"], "Health facility delivery"),
    "sba": ("s_del", ["C(border_cat)", "C(multiple)"], "Skilled birth attendance"),
    "full_basic": ("s_vac", ["C(border_cat)", "C(sex)", "child_age_months"], "Full basic vaccination"),
    "zero_dose": ("s_vac", ["C(border_cat)", "C(sex)", "child_age_months"], "Zero-dose (no DPT1)"),
}
COX_EXTRA = ["C(border_cat)", "C(sex)", "C(multiple)", "C(short_int)"]


def sample(flag):
    return df[df[flag] & df.cc].copy()


# ------------------------------------------------------------------ Table 1 (women-level)
W = sample("s_women")
R["n_women"] = len(W)
t1 = []
chars = [("age_cat", "Maternal age (years)", ["15-19", "20-34", "35-49"]),
         ("educ", "Education", ["None", "Primary", "Secondary", "Higher"]),
         ("wealth", "Wealth quintile", ["Poorest", "Poorer", "Middle", "Richer", "Richest"]),
         ("urban", "Residence", ["Urban", "Rural"]),
         ("region6", "Region", ["North Central", "North East", "North West", "South East", "South South", "South West"]),
         ("relig", "Religion", ["Islam", "Christian", "Other"]),
         ("working", "Employment", ["Working", "Not working"])]
row = {"group": "All women", "level": "", "n": len(W), "pct": 100.0}
for e in EXP:
    row[e] = 100 * svy_mean(W, e, D)[0]
t1.append(row)
for var, lab, levels in chars:
    for lv in levels:
        sub = W[W[var] == lv]
        r = {"group": lab, "level": lv, "n": len(sub), "pct": 100 * np.average(W[var] == lv, weights=W.w)}
        for e in EXP:
            r[e] = 100 * np.average(sub[e], weights=sub.w)
        t1.append(r)
    # design-based test of exposure differences across levels
    for e in EXP:
        res = svy_logit(W, f"{e} ~ C({var})", D)
        terms = [t for t in res["params"].index if t.startswith(f"C({var})")]
        t1[-1][f"p_{e}"] = wald(res, terms)
pd.DataFrame(t1).to_csv("../out/table1.csv", index=False)
R["index_dist_women"] = {int(k): float(v) for k, v in
                         (W.groupby("digital_index").w.sum() / W.w.sum() * 100).items()}
R["internet_ever_women"] = 100 * svy_mean(W, "internet_ever", D)[0]

# ------------------------------------------------------------------ Table 2 (outcome prevalence by exposure)
t2 = []
for y, (flag, extra, lab) in OUT.items():
    d = sample(flag)
    m, se = svy_mean(d, y, D)
    r = {"outcome": lab, "n": len(d), "overall": 100 * m, "lo": 100 * (m - 1.96 * se), "hi": 100 * (m + 1.96 * se)}
    for e in EXP:
        for v in (1, 0):
            r[f"{e}_{v}"] = 100 * np.average(d.loc[d[e] == v, y], weights=d.loc[d[e] == v, "w"])
        res = svy_logit(d, f"{y} ~ {e}", D)
        r[f"p_{e}"] = or_table(res, [e])[e][3]
    t2.append(r)
# under-five deaths (weighted proportion of births 0-59 months that died; descriptive only)
d = sample("s_u5")
m, se = svy_mean(d, "dead", D)
r = {"outcome": "Under-five death", "n": len(d), "overall": 100 * m, "lo": 100 * (m - 1.96 * se), "hi": 100 * (m + 1.96 * se)}
for e in EXP:
    for v in (1, 0):
        r[f"{e}_{v}"] = 100 * np.average(d.loc[d[e] == v, "dead"], weights=d.loc[d[e] == v, "w"])
    res = svy_logit(d, f"dead ~ {e}", D)
    r[f"p_{e}"] = or_table(res, [e])[e][3]
t2.append(r)
pd.DataFrame(t2).to_csv("../out/table2.csv", index=False)

# ------------------------------------------------------------------ Main models (Table 3)
def fit_out(y, flag, extra, base=BASE, exp_terms=EXP, data=None):
    d = sample(flag) if data is None else data
    f = f"{y} ~ " + " + ".join(exp_terms + base + extra)
    return svy_logit(d, f, D), d


t3 = {}
crude = {}
models = {}
for y, (flag, extra, lab) in OUT.items():
    res, d = fit_out(y, flag, extra)
    models[y] = res
    t3[y] = {k: list(v) for k, v in or_table(res, EXP).items()}
    t3[y]["n"] = res["n"]
    # crude ORs (single exposure)
    crude[y] = {e: list(or_table(svy_logit(d, f"{y} ~ {e}", D), [e])[e]) for e in EXP}
    # collinearity: VIF among design matrix columns of exposures
R["t3"] = t3
R["crude"] = crude


# Cox model for under-five survival
def cox_fit(d, formula_terms, label="cox"):
    import patsy
    X = patsy.dmatrix(" + ".join(formula_terms), d, return_type="dataframe").drop(columns="Intercept")
    X.columns = [c.replace("[", "_").replace("]", "").replace("(", "_").replace(")", "").replace(",", "").replace("'", "").replace(" ", "").replace(".", "_") for c in X.columns]
    dd = pd.concat([X, d[["time", "dead", "w", "psu"]]], axis=1)
    cph = CoxPHFitter(penalizer=0.0)
    cph.fit(dd, duration_col="time", event_col="dead", weights_col="w", cluster_col="psu", robust=True)
    return cph, dd


du5 = sample("s_u5")
cph, dd = cox_fit(du5, EXP + BASE + COX_EXTRA)
s = cph.summary
t3["u5"] = {e: [s.loc[e, "exp(coef)"], s.loc[e, "exp(coef) lower 95%"], s.loc[e, "exp(coef) upper 95%"], s.loc[e, "p"]] for e in EXP}
t3["u5"]["n"] = len(dd)
t3["u5"]["deaths"] = int(dd.dead.sum())
crude["u5"] = {}
for e in EXP:
    c, _ = cox_fit(du5, [e])
    ss = c.summary
    crude["u5"][e] = [ss.loc[e, "exp(coef)"], ss.loc[e, "exp(coef) lower 95%"], ss.loc[e, "exp(coef) upper 95%"], ss.loc[e, "p"]]
ph = proportional_hazard_test(cph, dd.copy(), time_transform="rank")
R["ph_test"] = {e: float(ph.summary.loc[e, "p"]) for e in EXP}
R["ph_global_note"] = "Schoenfeld residual test, rank time transform"
R["t3"] = t3
R["crude"] = crude

# VIF for exposures (unweighted, on births with complete data)
from statsmodels.stats.outliers_influence import variance_inflation_factor
import patsy
Xv = patsy.dmatrix(" + ".join(EXP + [b for b in BASE if b != "C(state37)"] + ["C(region6)"]), du5, return_type="dataframe")
R["vif"] = {e: float(variance_inflation_factor(Xv.values, list(Xv.columns).index(e))) for e in EXP}

# ------------------------------------------------------------------ Digital inclusion index
idx = {}
fig_margins = {}
for y, (flag, extra, lab) in OUT.items():
    res, d = fit_out(y, flag, extra, exp_terms=["digital_index"])
    idx[y] = list(or_table(res, ["digital_index"])["digital_index"])
    # categorical index for adjusted predictions
    resc, _ = fit_out(y, flag, extra, exp_terms=["C(digital_index)"])
    cols = [c for c in resc["X"].columns if c.startswith("C(digital_index)")]
    pts = []
    for k in range(5):
        setc = {c: (1.0 if c == f"C(digital_index)[T.{k}.0]" else 0.0) for c in cols}
        m, se = margins(resc, None, setc)
        pts.append([k, 100 * m, 100 * (m - 1.96 * se), 100 * (m + 1.96 * se)])
    fig_margins[y] = pts
    idx[y + "_pcat"] = wald(resc, cols)
cphi, ddi = cox_fit(du5, ["digital_index"] + BASE + COX_EXTRA)
si = cphi.summary
idx["u5"] = [si.loc["digital_index", "exp(coef)"], si.loc["digital_index", "exp(coef) lower 95%"],
             si.loc["digital_index", "exp(coef) upper 95%"], si.loc["digital_index", "p"]]
R["index"] = idx
R["fig_margins"] = fig_margins

# ------------------------------------------------------------------ Effect modification by residence and sensitivity (Table 4)
t4 = {}
for y, (flag, extra, lab) in OUT.items():
    d = sample(flag)
    base_nourb = [b for b in BASE if b != "C(urban)"]
    res = svy_logit(d, f"{y} ~ digital_index*C(urban) + " + " + ".join(base_nourb + extra), D)
    b = res["params"]; V = res["V"]
    it = "digital_index:C(urban)[T.Urban]"
    rural = (b["digital_index"], V.loc["digital_index", "digital_index"])
    g = np.zeros(len(b)); g[list(b.index).index("digital_index")] = 1; g[list(b.index).index(it)] = 1
    urb = (g @ b.values, g @ V.values @ g)
    tcrit = stats.t.ppf(0.975, D.df)
    fmt = lambda est: [np.exp(est[0]), np.exp(est[0] - tcrit * np.sqrt(est[1])), np.exp(est[0] + tcrit * np.sqrt(est[1]))]
    p_int = 2 * stats.t.sf(abs(b[it] / np.sqrt(V.loc[it, it])), D.df)
    # sensitivity: without wealth; region instead of state
    rnw, _ = fit_out(y, flag, extra, base=BASE_NOWEALTH, exp_terms=["digital_index"])
    rreg, _ = fit_out(y, flag, extra, base=BASE_REGION, exp_terms=["digital_index"])
    t4[y] = {"urban": fmt(urb), "rural": fmt(rural), "p_int": p_int,
             "nowealth": list(or_table(rnw, ["digital_index"])["digital_index"]),
             "region": list(or_table(rreg, ["digital_index"])["digital_index"])}
# survival: interaction and sensitivity
du5i = du5.copy(); du5i["idx_urban"] = du5i.digital_index * (du5i.urban == "Urban")
c_int, _ = cox_fit(du5i, ["digital_index", "idx_urban"] + BASE + COX_EXTRA)
si = c_int.summary
vc = c_int.variance_matrix_
bi, bu = si.loc["digital_index", "coef"], si.loc["idx_urban", "coef"]
var_u = vc.loc["digital_index", "digital_index"] + vc.loc["idx_urban", "idx_urban"] + 2 * vc.loc["digital_index", "idx_urban"]
c_nw, _ = cox_fit(du5, ["digital_index"] + BASE_NOWEALTH + COX_EXTRA)
c_rg, _ = cox_fit(du5, ["digital_index"] + BASE_REGION + COX_EXTRA)
g = lambda c: [c.summary.loc["digital_index", "exp(coef)"], c.summary.loc["digital_index", "exp(coef) lower 95%"], c.summary.loc["digital_index", "exp(coef) upper 95%"], c.summary.loc["digital_index", "p"]]
t4["u5"] = {"urban": [np.exp(bi + bu), np.exp(bi + bu - 1.96 * np.sqrt(var_u)), np.exp(bi + bu + 1.96 * np.sqrt(var_u))],
            "rural": [np.exp(bi), si.loc["digital_index", "exp(coef) lower 95%"], si.loc["digital_index", "exp(coef) upper 95%"]],
            "p_int": si.loc["idx_urban", "p"], "nowealth": g(c_nw), "region": g(c_rg)}
R["t4"] = t4

# ------------------------------------------------------------------ Further sensitivity analyses (reported in text)
sens = {}
# (a) internet ever used instead of last 12 months (mutually adjusted models)
for y, (flag, extra, lab) in OUT.items():
    res, _ = fit_out(y, flag, extra, exp_terms=["mobile", "internet_ever", "tv", "radio_hh"])
    sens.setdefault("internet_ever", {})[y] = list(or_table(res, ["internet_ever"])["internet_ever"])
# (b) survival restricted to births 0-35 months (closer in time to exposure measurement)
d35 = du5[du5.child_age_months <= 35]
c35, _ = cox_fit(d35, EXP + BASE + COX_EXTRA)
sens["u5_0_35"] = {e: [c35.summary.loc[e, "exp(coef)"], c35.summary.loc[e, "exp(coef) lower 95%"], c35.summary.loc[e, "exp(coef) upper 95%"], c35.summary.loc[e, "p"]] for e in EXP}
sens["u5_0_35_n"] = [len(d35), int(d35.dead.sum())]
# (c) neonatal death among births 1+ month before interview; infant death among births 12+ months
dn = du5[du5.child_age_months >= 1]
rn = svy_logit(dn, "neonatal ~ " + " + ".join(EXP + BASE + COX_EXTRA), D)
sens["neonatal"] = {k: list(v) for k, v in or_table(rn, EXP).items()}
sens["neonatal_n"] = [len(dn), int(dn.neonatal.sum())]
di = du5[du5.child_age_months >= 12]
ri = svy_logit(di, "infant ~ " + " + ".join(EXP + BASE + COX_EXTRA), D)
sens["infant"] = {k: list(v) for k, v in or_table(ri, EXP).items()}
sens["infant_n"] = [len(di), int(di.infant.sum())]
# (d) vaccination among children with a card seen by the interviewer
for y in ["full_basic", "zero_dose"]:
    dc = sample("s_vac"); dc = dc[dc.card_seen == 1]
    res = svy_logit(dc, f"{y} ~ " + " + ".join(EXP + BASE + OUT[y][1]), D)
    sens.setdefault("card_only", {})[y] = {k: list(v) for k, v in or_table(res, EXP).items()}
    sens["card_only_n"] = len(dc)
# (e) ANC8+ (WHO 2016 contact model) as alternative ANC outcome
res, _ = fit_out("anc8", "s_anc", ["C(parity_cat)"])
sens["anc8"] = {k: list(v) for k, v in or_table(res, EXP).items()}
sens["anc8_prev"] = 100 * svy_mean(sample("s_anc"), "anc8", D)[0]
R["sens"] = sens


# ------------------------------------------------------------------ E-values (VanderWeele & Ding 2017)
def evalue(est, lo, hi, common=True, hr=False, prev=None):
    def conv(x):
        if hr:
            # common outcome HR conversion is only needed if outcome >15%; U5 deaths are rare (<15%)
            return x
        return np.sqrt(x) if common else x
    rr, l, h = conv(est), conv(lo), conv(hi)
    if rr < 1:
        rr, l, h = 1 / rr, 1 / h, 1 / l
    e = rr + np.sqrt(rr * (rr - 1))
    ci = 1.0 if l <= 1 else l + np.sqrt(l * (l - 1))
    return [e, ci]


ev = {}
prev = {y: svy_mean(sample(OUT[y][0]), y, D)[0] for y in OUT}
for y in OUT:
    for e in EXP:
        est, lo, hi, p = t3[y][e]
        if p < 0.05:
            ev[f"{y}|{e}"] = evalue(est, lo, hi, common=prev[y] > 0.15)
for e in EXP:
    est, lo, hi, p = t3["u5"][e]
    if p < 0.05:
        ev[f"u5|{e}"] = evalue(est, lo, hi, hr=True)
for y in OUT:
    est, lo, hi, p = idx[y]
    ev[f"{y}|index"] = evalue(est, lo, hi, common=prev[y] > 0.15)
R["evalues"] = ev
R["prev"] = prev

# ------------------------------------------------------------------ Weighted Kaplan-Meier under-five risk by index group (reported in text)
grp = du5.digital_index.clip(upper=3).astype(int)
labs = {0: "0", 1: "1", 2: "2", 3: "3 or 4"}
km_out = {}
for k in range(4):
    d = du5[grp == k]
    km = KaplanMeierFitter().fit(d.time, d.dead, weights=d.w)
    km_out[labs[k]] = float(1 - km.predict(59.5))
R["km_u5_risk"] = km_out

with open("../out/results.json", "w") as f:
    json.dump(R, f, indent=1, default=float)
print(json.dumps({k: R[k] for k in ["t3", "index", "t4", "ph_test", "vif"]}, indent=1, default=lambda x: round(float(x), 3)))
