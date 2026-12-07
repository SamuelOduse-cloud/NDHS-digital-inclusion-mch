"""03_figure.py  Figure 1: adjusted predicted prevalence of each binary outcome across the digital inclusion index.
Reads out/results.json (fig_margins). No title or figure number inside the image; caption is in the manuscript.
Times New Roman is used when installed; otherwise Liberation Serif (metrically identical)."""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif"],
                     "mathtext.fontset": "stix", "text.color": "black", "axes.labelcolor": "black",
                     "xtick.color": "black", "ytick.color": "black"})
R = json.load(open("../out/results.json"))
labs = {"anc4": "Four or more ANC visits", "anc_early": "First ANC visit in first trimester",
        "facility": "Health facility delivery", "sba": "Skilled birth attendance",
        "full_basic": "Full basic vaccination", "zero_dose": "Zero-dose (no DPT1)"}
styles = [("-", "o"), ("-", "s"), ("--", "^"), ("--", "D"), (":", "v"), (":", "x")]
fig, ax = plt.subplots(figsize=(6.5, 4.4))
for i, (y, lab) in enumerate(labs.items()):
    pts = np.array(R["fig_margins"][y])
    off = (i - 2.5) * 0.045
    ls, mk = styles[i]
    ax.errorbar(pts[:, 0] + off, pts[:, 1], yerr=[pts[:, 1] - pts[:, 2], pts[:, 3] - pts[:, 1]], color="black",
                ls=ls, marker=mk, ms=4.5, lw=1.0, capsize=2, mfc="black" if i % 2 == 0 else "white", label=lab)
ax.set_xticks(range(5))
ax.set_xlabel("Digital inclusion index score", fontsize=11)
ax.set_ylabel("Adjusted predicted prevalence (%)", fontsize=11)
ax.set_ylim(0, 80)
ax.tick_params(labelsize=10)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(fontsize=9.5, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.15))
fig.tight_layout()
fig.savefig("../out/figure1.png", dpi=600)
print("saved")
