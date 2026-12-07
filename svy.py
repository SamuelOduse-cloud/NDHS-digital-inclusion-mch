"""
svy.py  Design-based estimation helpers (Taylor series linearisation), written in Python
so the analysis does not depend on external survey packages.

Variance follows the standard stratified, with-replacement PSU estimator used by Stata svy and
R survey: V = A^-1 M A^-1, with M = sum_h n_h/(n_h-1) sum_i (u_hi - ubar_h)(u_hi - ubar_h)'.
Subpopulation analysis keeps every PSU of the full design (PSUs with no subpopulation
members contribute zero scores), as recommended for domain estimation.
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
import patsy
from scipy import stats


class Design:
    def __init__(self, full, psu="psu", strata="stratum"):
        d = full[[psu, strata]].drop_duplicates()
        self.psu_strata = d.set_index(psu)[strata]
        self.n_h = d.groupby(strata).size()
        self.df = len(d) - d[strata].nunique()   # design degrees of freedom
        self.psu = psu
        self.strata = strata

    def meat(self, scores, psu_ids):
        """scores: n x p array of weighted score contributions; psu_ids: length-n psu identifiers."""
        S = pd.DataFrame(scores).groupby(np.asarray(psu_ids)).sum()
        S = S.reindex(self.psu_strata.index, fill_value=0.0)
        h = self.psu_strata.loc[S.index].values
        p = S.shape[1]
        M = np.zeros((p, p))
        for st, idx in S.groupby(h).groups.items():
            u = S.loc[idx].values
            nh = len(u)
            if nh < 2:
                continue
            uc = u - u.mean(axis=0)
            M += nh / (nh - 1) * uc.T @ uc
        return M


def svy_logit(data, formula, design, w="w"):
    y, X = patsy.dmatrices(formula, data, return_type="dataframe", NA_action="drop")
    wt = data.loc[X.index, w].values
    fit = sm.GLM(y, X, family=sm.families.Binomial(), freq_weights=wt).fit()
    b = fit.params.values
    p = fit.fittedvalues.values
    Xv = X.values
    A = (Xv * (wt * p * (1 - p))[:, None]).T @ Xv
    Ainv = np.linalg.inv(A)
    U = Xv * (wt * (y.values.ravel() - p))[:, None]
    M = design.meat(U, data.loc[X.index, design.psu].values)
    V = Ainv @ M @ Ainv
    return {"params": pd.Series(b, index=X.columns), "V": pd.DataFrame(V, index=X.columns, columns=X.columns),
            "X": X, "w": wt, "n": len(y), "df": design.df, "y": y.values.ravel(), "fit": fit}


def or_table(res, terms):
    out = {}
    se = np.sqrt(np.diag(res["V"]))
    se = pd.Series(se, index=res["params"].index)
    t = stats.t.ppf(0.975, res["df"])
    for k in terms:
        b, s = res["params"][k], se[k]
        pval = 2 * stats.t.sf(abs(b / s), res["df"])
        out[k] = (np.exp(b), np.exp(b - t * s), np.exp(b + t * s), pval)
    return out


def wald(res, terms):
    """Design-adjusted Wald F test that all listed coefficients are zero."""
    b = res["params"][terms].values
    V = res["V"].loc[terms, terms].values
    q = len(terms)
    W = b @ np.linalg.solve(V, b)
    F = W / q * (res["df"] - q + 1) / res["df"]
    return stats.f.sf(F, q, res["df"] - q + 1)


def svy_mean(data, var, design, w="w"):
    """Weighted proportion with linearised SE."""
    d = data[[var, w, design.psu]].dropna()
    W = d[w].sum()
    m = (d[w] * d[var]).sum() / W
    z = (d[w] * (d[var] - m) / W).values[:, None]
    V = design.meat(z, d[design.psu].values)
    return m, np.sqrt(V[0, 0])


def margins(res, data_idx_X, set_cols):
    """Average adjusted prediction with column values replaced (set_cols: dict col->value), delta-method SE."""
    X = res["X"].copy()
    for c, v in set_cols.items():
        X[c] = v
    b = res["params"].values
    eta = X.values @ b
    p = 1 / (1 + np.exp(-eta))
    w = res["w"]
    m = np.sum(w * p) / np.sum(w)
    g = (X.values * (w * p * (1 - p))[:, None]).sum(axis=0) / np.sum(w)
    se = np.sqrt(g @ res["V"].values @ g)
    return m, se
