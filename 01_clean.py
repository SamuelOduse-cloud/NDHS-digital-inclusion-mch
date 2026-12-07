"""
01_clean.py
Data cleaning, curation and preparation for:
Household digital inclusion and maternal-child health outcomes, Nigeria DHS 2023-24.

Input : data/ndhs2024.csv (compact births recode, one row per birth in the 5 years before interview)
Output: data/analytic.pkl (cleaned birth-level file with derived variables)
        out/cleaning_log.txt (step-by-step record with counts)
"""
import sys
import numpy as np
import pandas as pd

IN = sys.argv[1] if len(sys.argv) > 1 else "data/ndhs2024.csv"
LOG = []


def log(msg):
    print(msg)
    LOG.append(msg)


df = pd.read_csv(IN, low_memory=False)
log(f"STEP 0. Raw file loaded: {df.shape[0]} rows (births), {df.shape[1]} columns.")
log(f"        Unique women (mother_id): {df.mother_id.nunique()}; clusters (PSU): {df.psu.nunique()}; strata: {df.stratum.nunique()}.")

# ---------------------------------------------------------------- integrity checks
assert df.record_id.is_unique
dups = df.duplicated(subset=["mother_id", "child_index"]).sum()
log(f"STEP 1. Integrity: record_id unique; duplicate mother_id x child_index pairs = {dups}.")
log(f"        Interview dates: {df.interview_year.min()}-{df.interview_year.max()}, months {sorted(df.interview_month.unique())}.")
chk = (df.child_alive.eq("no") == df.died_under5.eq(1)).mean()
log(f"        Agreement between child_alive=='no' and died_under5==1: {chk:.4f}.")
bad = df.loc[df.child_alive.eq("no") & (df.death_age_months > df.child_age_months)].shape[0]
log(f"        Dead children with age at death > months since birth: {bad}.")

# ---------------------------------------------------------------- design variables
df["w"] = df["weight_raw"] / 1e6
assert np.allclose(df["w"], df["sample_weight"])
log("STEP 2. Survey design: weight w = v005/1,000,000 (identical to sample_weight); PSU = v021; strata = v022 (state x residence).")

# ---------------------------------------------------------------- helpers
def yesno(s, yes=("yes",), no=("no",)):
    out = pd.Series(np.nan, index=s.index)
    out[s.isin(yes)] = 1
    out[s.isin(no)] = 0
    return out


# ---------------------------------------------------------------- exposures
df["mobile"] = yesno(df.mother_mobile)
df["internet12"] = yesno(df.mother_internet, yes=("yes, last 12 months",), no=("never", "yes, before last 12 months"))
df["internet_ever"] = yesno(df.mother_internet, yes=("yes, last 12 months", "yes, before last 12 months"), no=("never",))
df["tv"] = yesno(df.television)       # 'not a de jure resident' -> missing
df["radio_hh"] = yesno(df.radio)
df["digital_index"] = df[["mobile", "internet12", "tv", "radio_hh"]].sum(axis=1, min_count=4)
log("STEP 3. Exposures coded 1/0: mobile (woman owns mobile phone, v169a); internet12 (woman used internet in last 12 months, v171a);")
log("        tv and radio_hh (household owns, v121/v120; 'not a de jure resident' set to missing, n=%d births)." % (df.television == "not a de jure resident").sum())
log("        digital_index = sum of the four exposures (0-4); missing if any component missing.")

# ---------------------------------------------------------------- covariates
df["age_cat"] = pd.cut(df.mother_age, [14, 19, 34, 49], labels=["15-19", "20-34", "35-49"]).astype(str)
df["educ"] = df.mother_education.map({"no education": "None", "primary": "Primary", "secondary": "Secondary", "higher": "Higher"})
df["wealth"] = df.wealth_quintile.map({"poorest": "Poorest", "poorer": "Poorer", "middle": "Middle", "richer": "Richer", "richest": "Richest"})
df["urban"] = df.residence.map({"urban": "Urban", "rural": "Rural"})
df["region6"] = df.region.str.title()
df["state37"] = df.state.str.title()
df["relig"] = df.religion.map({"islam": "Islam", "catholic": "Christian", "other christian": "Christian",
                               "traditionalist": "Other", "other": "Other"})
df["in_union"] = df.marital_status.isin(["married", "living with partner"]).map({True: "In union", False: "Not in union"})
df["working"] = df.mother_working.map({"yes": "Working", "no": "Not working"})
df["insured"] = df.health_insurance.map({"yes": "Insured", "no": "Not insured"})
df["distance_prob"] = df.care_distance_barrier.map({"big problem": "Big problem", "not a big problem": "Not a big problem"})
df["parity_cat"] = pd.cut(df.children_ever_born, [0, 1, 3, 5, 30], labels=["1", "2-3", "4-5", "6+"]).astype(str)
df["border_cat"] = pd.cut(df.birth_order, [0, 1, 3, 5, 30], labels=["1", "2-3", "4-5", "6+"]).astype(str)
df["sex"] = df.child_sex.map({"male": "Male", "female": "Female"})
df["multiple"] = np.where(df.multiple_birth.eq("single birth"), "Singleton", "Multiple")
pi = df.preceding_interval_months
df["interval_cat"] = np.select([df.birth_order.eq(1), pi < 24, pi >= 24], ["First birth", "<24 months", "24+ months"], default="Missing")
# binary short interval (first births coded 0; birth order already identifies first births, avoiding collinearity)
df["short_int"] = np.where(pi < 24, "Short", "Not short")
log("STEP 4. Covariates recoded: maternal age (15-19, 20-34, 35-49); education (v106); wealth quintile (v190); residence (v025);")
log("        region (v024) and state (sstate); religion (Islam, Christian, Other); union status (v501); working (v714);")
log("        health insurance (v481); distance to facility a big problem (v467d); parity (v201) and birth order (bord) grouped 1, 2-3, 4-5, 6+;")
log("        child sex (b4); multiple birth (b0); short preceding birth interval (b11 <24 months; first births coded not short).")

# ---------------------------------------------------------------- outcomes
# ANC: most recent live birth in the 3 years before the survey (m-variables asked only for that birth)
anc_n = pd.to_numeric(df.anc_visits.replace({"no antenatal visits": "0", "don't know": np.nan}), errors="coerce")
dk_visits = df.anc_visits.eq("don't know")
df["anc4"] = np.where(df.anc_visits.isna(), np.nan, np.where(anc_n >= 4, 1, 0))   # DK counted as not 4+ (DHS convention)
df["anc8"] = np.where(df.anc_visits.isna(), np.nan, np.where(anc_n >= 8, 1, 0))
fam = pd.to_numeric(df.first_anc_month, errors="coerce")
df["anc_early"] = np.where(df.anc_visits.isna(), np.nan, np.where(fam < 4, 1, 0))  # no ANC / DK timing -> 0
log("STEP 5. ANC outcomes (most recent birth, 0-35 months, n=%d):" % df.anc_visits.notna().sum())
log("        anc4 = 4+ ANC visits (m14); 'don't know' number of visits (n=%d) counted as not 4+ following the Guide to DHS Statistics." % dk_visits.sum())
log("        anc_early = first ANC visit before month 4 of pregnancy (m13); women with no ANC or unknown timing coded 0.")

# Delivery: all live births in the 3 years before the survey
home = ["her home", "other home", "other", "pharmacy", "patent and proprietary medicine vendors (ppmv)"]
df["facility"] = np.where(df.delivery_place.isna(), np.nan, np.where(df.delivery_place.isin(home), 0, 1))
sba_known = df.delivery_doctor.notna()
df["sba"] = np.where(~sba_known, np.nan,
                     np.where(df.delivery_doctor.eq("yes") | df.delivery_nurse_midwife.eq("yes"), 1, 0))
log("STEP 6. Delivery outcomes (all births 0-35 months, n=%d):" % df.delivery_place.notna().sum())
log("        facility = delivered in a public, private or faith-based health facility (m15); home, 'other', pharmacy and PPMV coded 0.")
log("        sba = delivery assisted by doctor or nurse/midwife (m3a, m3b). Auxiliary midwife (m3h) not present in the compact file.")

# Vaccination: living children aged 12-23 months (standard DHS age group)
def vac(s):
    return np.where(s.isna(), np.nan,
                    np.where(s.isin(["vaccination date on card", "reported by mother", "vaccination marked on card"]), 1, 0))


for v in ["bcg", "dpt1", "dpt2", "dpt3", "polio1", "polio2", "polio3", "measles1"]:
    df[v + "_v"] = vac(df[v])
df["full_basic"] = df[["bcg_v", "dpt1_v", "dpt2_v", "dpt3_v", "polio1_v", "polio2_v", "polio3_v", "measles1_v"]].min(axis=1, skipna=False)
df["zero_dose"] = 1 - df["dpt1_v"]
df["card_seen"] = df.vaccination_card.eq("yes, seen").astype(float)
vac_age = df.child_alive.eq("yes") & df.child_age_months.between(12, 23)
log("STEP 7. Vaccination (living children 12-23 months, n=%d): card or mother's report counted as vaccinated; 'don't know' counted as not vaccinated (DHS convention)." % vac_age.sum())
log("        full_basic = BCG + 3 doses DPT-containing (pentavalent) + 3 doses polio (excluding birth dose) + measles 1.")
log("        zero_dose = no dose of DPT-containing vaccine (DPT1 = 0).")

# Child survival: all births 0-59 months
df["dead"] = df.child_alive.eq("no").astype(int)
df["time"] = np.where(df.dead == 1, df.death_age_months, df.child_age_months).astype(float)
df["time"] = df["time"] + 0.5      # mid-month convention avoids zero durations; ordering of event times unchanged
df["neonatal"] = df.died_neonatal
df["infant"] = df.died_infant
log("STEP 8. Survival (all births 0-59 months, n=%d): event = death (b5); time = age at death in months (b7) or current age in months (b19);" % len(df))
log("        0.5 month added to all durations (mid-month convention). Deaths observed: %d." % df.dead.sum())
log("        Neonatal death (died_neonatal) analysed among births 1+ months before interview; infant death among births 12+ months before interview.")

# ---------------------------------------------------------------- flags for analytic samples
df["s_anc"] = df.anc_visits.notna()
df["s_del"] = df.delivery_place.notna()
df["s_vac"] = vac_age & df.bcg.notna()
df["s_u5"] = True
df["s_women"] = df.child_index.eq(df.groupby("mother_id").child_index.transform("min"))

covs = ["age_cat", "educ", "wealth", "urban", "state37", "relig", "in_union", "working", "insured", "distance_prob"]
exp4 = ["mobile", "internet12", "tv", "radio_hh"]
miss = df[covs + exp4].isna().sum()
log("STEP 9. Missing values in exposures and core covariates (births):")
for k, v in miss.items():
    if v > 0:
        log(f"        {k}: {v}")
df["cc"] = df[covs + exp4].notna().all(axis=1)
log("        Complete-case births: %d of %d (%.2f%%). Only household assets for non-de jure residents were missing." % (df.cc.sum(), len(df), 100 * df.cc.mean()))
for s in ["s_anc", "s_del", "s_vac", "s_u5", "s_women"]:
    log(f"        Analytic sample {s}: eligible {df[s].sum()}, complete case {(df[s] & df.cc).sum()}")

df.to_pickle("data/analytic.pkl")
with open("out/cleaning_log.txt", "w") as f:
    f.write("\n".join(LOG))
log("Saved data/analytic.pkl and out/cleaning_log.txt")
