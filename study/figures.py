from pathlib import Path
import json
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.6,
        "pdf.fonttype": 42,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": "#657682",
        "text.color": "#142e41",
        "axes.labelcolor": "#213748",
        "xtick.color": "#213748",
        "ytick.color": "#213748",
    }
)
out = Path("figures")
out.mkdir(exist_ok=True)
w = json.load(open("analysis.json"))["winter"]
s = json.load(open("sensitivity.json"))["winter"]
c = w["contrasts"]
base = json.load(open("campus/test-results.json"))["default"]["compare"]
blue = "#11568a"
teal = "#047463"
red = "#af461a"
fig, ax = plt.subplots(figsize=(3.42, 2.01))
ax.axvline(0, c="#8a9ca5", lw=1)
for i, (name, item) in enumerate(
    [
        ("Always Orange", base["fixed"]),
        ("Depth-3 CART", base["tree"]),
        ("Point ETA", c["eta-full"]),
        ("Two-ETA fit", base["eta_fit"]),
        ("Clock only", base["old"]),
        ("Rate match", base["rate_rule"]),
        ("Corrected ETA", s["corrected_full"]),
        ("Summary (29)", c["summary-full"]),
    ]
):
    x = item["seconds"]
    a, b = item["ci"]
    color = blue if i < 2 else (red if a < 0 else teal)
    ax.plot([a, b], [i, i], lw=1.5, color=color)
    ax.plot(x, i, marker="s" if i < 2 else "o", color=color, ms=4.4)
    ax.text(-6, i, name, ha="right", va="center", fontsize=8.15)
    ax.text(88, i, f"{x:.1f}", ha="left", va="center", fontsize=8.15)
ax.set(
    ylim=(7.6, -0.55),
    xlim=(-5, 86),
    yticks=[],
    xticks=[0, 20, 40, 60, 80],
    xlabel="Seconds saved by 65-column model",
)
ax.tick_params(length=2)
fig.subplots_adjust(left=0.305, right=0.884, bottom=0.225, top=0.99)
fig.savefig(out / "contrasts.pdf")
plt.close(fig)
fig, ax = plt.subplots(figsize=(3.4, 1.58))
y = w["example"]
first_green = next(i for i, gap in enumerate(y) if gap <= 0)
markers = [0, first_green, len(y) - 1]
ax.axhline(0, c="#9ca7a9", lw=0.9)
ax.plot(y, color=blue, lw=1.6)
ax.scatter(markers, [y[i] for i in markers], color=[blue, red, teal], s=18, zorder=5)
ax.text(6, 128, f"Start {y[0]:+.1f} s".replace("-", "−"), fontsize=8)
ax.text(114, 47, f"Tree {first_green}", ha="right", color=red)
ax.annotate(
    "",
    xy=(first_green, round(y[first_green])),
    xytext=(91, 45),
    arrowprops=dict(arrowstyle="->", lw=0.8, color=red),
)
ax.text(6, -38, f"Final {y[-1]:+.1f} s".replace("-", "−"), ha="left", color=teal)
ax.set(
    ylim=(-57, 160),
    xlim=(-3, 124),
    yticks=[-50, 0, 50, 100, 150],
    xticks=[0, 30, 60, 90, 120],
    xlabel="Boosting rounds on one snapshot",
    ylabel="G − O (seconds)",
)
ax.tick_params(length=2)
fig.subplots_adjust(left=0.19, right=0.97, bottom=0.28, top=0.96)
fig.savefig(out / "stages.pdf")

# The upper panel compares both rules after the same availability check.
# The lower panel uses all eligible starts as denominator.
plt.close("all")
r = json.load(open("robustness.json"))
g = json.load(open("guard.json"))
m = {
    k: v for split in ["winter", "later", "dec"] for k, v in r[split]["monthly"].items()
}
guard = {
    k: v
    for split in ["winter", "later", "dec"]
    for k, v in g[split].items()
    if k.startswith("2026-")
}
keys = sorted(m)
ix = np.arange(len(keys))
fig, (top, bot) = plt.subplots(
    2, 1, figsize=(3.38, 2.47), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
)
for a in [top, bot]:
    a.axvspan(-0.5, 2.5, color="#e9f1f6", zorder=0)
    a.axvspan(10.5, 11.5, color="#eeeae1", zorder=0)
    a.set_xlim(-0.55, 11.55)
    a.tick_params(length=0, pad=2, labelsize=7)
top.axhline(0, c="#9ba6ab", lw=0.7)
top.plot(
    ix,
    [guard[k][1] for k in keys],
    marker="o",
    color=blue,
    ms=3,
    lw=1.2,
    label="vs. point ETA",
)
top.plot(
    ix,
    [guard[k][2] for k in keys],
    marker="s",
    color=red,
    ms=2.6,
    lw=1,
    ls="--",
    label="vs. 29 columns",
)
top.set(ylim=(-4, 36), yticks=[0, 10, 20, 30], ylabel="Seconds saved")
top.legend(
    fontsize=7.1,
    ncol=2,
    loc="upper center",
    handlelength=1.4,
    columnspacing=1,
    frameon=False,
    borderpad=0.05,
)
bot.bar(ix, [m[k][0] / m[k][1] * 100 for k in keys], color=teal, width=0.68)
bot.set(
    ylim=(0, 105),
    yticks=[0, 50, 100],
    xticks=ix,
    xticklabels=list("JFMAMJJASOND"),
    ylabel="Paired %",
    xlabel="2026 service month",
)
fig.subplots_adjust(left=0.174, right=0.99, top=0.98, bottom=0.17, hspace=0.19)
fig.savefig(out / "months.pdf")
