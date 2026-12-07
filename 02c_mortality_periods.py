"""02c_mortality_periods.py: Mortality by age period on the mortality association (post-neonatal Cox; neonatal model with place of delivery)."""
import json, numpy as np, pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from svy import Design, svy_logit, or_table
df = pd.read_pickle("../data/analytic.pkl"); D = Design(df)
EXP = ["mobile", "internet12", "tv", "radio_hh"]
BASE = ["C(age_cat)", "C(educ, Treatment('None'))", "C(wealth, Treatment('Poorest'))", "C(urban)", "C(state37)",
        "C(relig, Treatment('Islam'))", "C(in_union)", "C(working)", "C(insured)", "C(distance_prob)"]
COX_EXTRA = ["C(border_cat)", "C(sex)", "C(multiple)", "C(short_int)"]
import patsy
def cox_fit(d, terms):
    X = patsy.dmatrix(" + ".join(terms), d, return_type="dataframe").drop(columns="Intercept")
    X.columns = [f"x{i}" if c not in terms else c for i, c in enumerate(X.columns)]
    dd = pd.concat([X, d[["time", "dead", "w", "psu", "entry"]]], axis=1)
    c = CoxPHFitter().fit(dd, duration_col="time", event_col="dead", weights_col="w", cluster_col="psu", robust=True, entry_col="entry")
    return c
out = {}
u = df[df.cc].copy()
# post-neonatal: children alive at 1 month, delayed entry at 1 month
pn = u[(u.time > 1.0)].copy(); pn["entry"] = 1.0
c = cox_fit(pn, EXP + BASE + COX_EXTRA)
out["postneonatal"] = {e: [c.summary.loc[e, "exp(coef)"], c.summary.loc[e, "exp(coef) lower 95%"], c.summary.loc[e, "exp(coef) upper 95%"], c.summary.loc[e, "p"]] for e in EXP}
out["postneonatal_n"] = [len(pn), int(pn.dead.sum())]
# neonatal death among births 0-35 months (place of delivery known), with and without facility delivery
nb = u[u.s_del & (u.child_age_months >= 1)].copy()
r0 = svy_logit(nb, "neonatal ~ " + " + ".join(EXP + BASE + COX_EXTRA), D)
r1 = svy_logit(nb, "neonatal ~ facility + " + " + ".join(EXP + BASE + COX_EXTRA), D)
out["neo35_nofac"] = {k: list(v) for k, v in or_table(r0, EXP).items()}
out["neo35_fac"] = {k: list(v) for k, v in or_table(r1, EXP + ["facility"]).items()}
out["neo35_n"] = [len(nb), int(nb.neonatal.sum())]
# overall weighted KM under-five risk (comparison with published U5MR)
km = KaplanMeierFitter().fit(u.time, u.dead, weights=u.w)
out["km_overall_u5"] = float(1 - km.predict(59.5)); out["km_overall_nn"] = float(1 - km.predict(1.0))
json.dump(out, open("../out/results_mortality_periods.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=lambda x: round(float(x), 3)))
# digital inclusion index by age period
nn = u[u.child_age_months >= 1]
ri = svy_logit(nn, "neonatal ~ digital_index + " + " + ".join(BASE + COX_EXTRA), D)
out["idx_neonatal"] = list(or_table(ri, ["digital_index"])["digital_index"])
c = cox_fit(pn, ["digital_index"] + BASE + COX_EXTRA)
out["idx_postneonatal"] = [c.summary.loc["digital_index", k] for k in ["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]]
out["neonatal_n_all"] = [len(nn), int(nn.neonatal.sum())]
rn = svy_logit(nn, "neonatal ~ " + " + ".join(EXP + BASE + COX_EXTRA), D)
out["neonatal_all"] = {k: list(v) for k, v in or_table(rn, EXP).items()}
json.dump(out, open("../out/results_mortality_periods.json", "w"), indent=1, default=float)
print(out["idx_neonatal"], out["idx_postneonatal"])
