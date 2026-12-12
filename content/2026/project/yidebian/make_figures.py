#!/usr/bin/env python3
"""Draw the three plots in this post from the measurement files in the (private) video-chattie repository.

    uv run --with matplotlib python make_figures.py /path/to/video-chattie

Inputs (paths relative to the repository root):
  fig_capacity.svg  player/DEPLOY-LOG.md, the load-test table under "容量实测" (one run per cell, tests/load_capacity.py)
  fig_exam.svg      player/sft/sft_exam/runs-sft1/tables.json (12-04 session) and runs-rl1/tables.json (12-06 session)
  fig_models.svg    player/_models/blind/combined.json, player/_models/results/lat-*.json,
                    player/_plot/blind/scores144.json, player/_plot/results/lat-e1.json and lat-e9e13.json
The numbers each figure uses are also written to figure_data.json beside this script.
"""
import json, os, re, statistics, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda *p: json.load(open(os.path.join(ROOT, *p)))          # noqa: E731
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#dddddd",
                     "grid.linewidth": 0.6, "svg.fonttype": "path"})
INK, GREYS = "#111111", ["#111111", "#555555", "#888888", "#aaaaaa"]
DATA = {}


# ---------- 1. serving capacity: one RTX PRO 4500, four SGLang configurations ----------
CONF = {"MTP,16 槽(同时 3)": "MTP on, 16 state slots (3 concurrent)",
        "MTP,30 槽,显存 0.95(同时 6)": "MTP on, 30 slots, mem 0.95 (6 concurrent)",
        "不开 MTP,48 槽(同时 9)": "MTP off, 48 slots (9 concurrent)",
        "不开 MTP,72 槽(同时 14)": "MTP off, 72 slots (14 concurrent)"}
rows = {}
for line in open(os.path.join(ROOT, "player/DEPLOY-LOG.md"), encoding="utf-8"):
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    if len(c) == 9 and c[0] in CONF and c[1].isdigit():
        p50 = lambda s: float(s.split("/")[0])                   # noqa: E731  "p50 / p95"
        rows.setdefault(CONF[c[0]], []).append({"visitors": int(c[1]), "req_per_min": float(c[2]),
                                                "E_first_p50_s": p50(c[3]), "T_first_p50_s": p50(c[5]),
                                                "errors": int(c[8])})
assert len(rows) == 4 and all(len(v) == 4 for v in rows.values()), rows
DATA["capacity"] = rows
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.2))
for i, (name, r) in enumerate(rows.items()):
    x = [d["visitors"] for d in r]
    kw = dict(color=GREYS[i], marker="osD^"[i], markersize=7, linewidth=2,
              linestyle=["-", "--", "-.", ":"][i], label=name)
    a.plot(x, [d["req_per_min"] for d in r], **kw)
    b.plot(x, [d["T_first_p50_s"] for d in r], **kw)
for ax in (a, b):
    ax.set_xlabel("simulated visitors pressing without pause")
    ax.set_xticks([4, 8, 16, 24])
a.set_ylabel("visitor requests completed per minute")
a.set_ylim(0, 130)
a.set_title("(a) Throughput", loc="left", fontsize=11)
b.set_ylabel("T answer, median time to first text (s)")
b.set_ylim(0, 25)
b.set_title("(b) Waiting time for a T answer", loc="left", fontsize=11)
a.legend(loc="lower right", fontsize=8.5, frameon=False)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "fig_capacity.svg"))
plt.close(fig)

# ---------- 2. the same exam, two sessions ----------
s1 = J("player/sft/sft_exam/runs-sft1/tables.json")
s2 = J("player/sft/sft_exam/runs-rl1/tables.json")
ARMS = [("Base model", s1["base"], "12-04"), ("After CPT", s1["cpt"], "12-04"),
        ("SFT step 54", s1["s1e4_54"], "12-04"), ("SFT step 54\n(same file)", s2["sft_s54"], "12-06"),
        ("DPO lr 2.5e-6", s2["rl25_s40"], "12-06"), ("DPO lr 5e-6\n(other server)", s2["rl5_s40"], "12-06*"),
        ("DPO lr 5e-6, half\n(other server)", s2["rl5_s20"], "12-06*")]
DATA["exam_T_score_runs"] = {n.replace("\n", " "): {"session": s, "runs": d["T"]["t_score_runs"], "mean": d["T"]["t_score"]}
                             for n, d, s in ARMS}
fig, ax = plt.subplots(figsize=(10, 4.2))
for i, (n, d, s) in enumerate(ARMS):
    runs = d["T"]["t_score_runs"]
    fill = INK if s == "12-04" else "white"
    ax.scatter([i] * len(runs), runs, s=55, facecolor=fill, edgecolor=INK, zorder=3)
    ax.hlines(statistics.mean(runs), i - 0.28, i + 0.28, color=INK, linewidth=2)
ax.axvline(2.5, color="#999999", linewidth=1, linestyle="--")
ax.text(1.0, 74, "session 1 (12-04)", ha="center", fontsize=10)
ax.text(4.5, 74, "session 2 (12-06), retest", ha="center", fontsize=10)
ax.annotate("", xy=(3, 57.0), xytext=(2, 67.0), arrowprops=dict(arrowstyle="->", color="#555555"))
ax.set_xticks(range(len(ARMS)))
ax.set_xticklabels([n for n, _, _ in ARMS], fontsize=9.5)
ax.set_ylabel("T exam score, 60 questions (0–100)")
ax.set_ylim(40, 78)
ax.set_xlim(-0.6, len(ARMS) - 0.4)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "fig_exam.svg"))
plt.close(fig)

# ---------- 3. accuracy vs speed of the plot block, 144 hard lines ----------
comb = J("player/_models/blind/combined.json")
NAMES = {"qwen36": "Qwen3.6-35B-A3B (live)", "gemma26": "Gemma-4-26B-A4B",
         "qwen38": "Qwen3.8-27B", "gemma31": "Gemma-4-31B"}
pts = {}
for k, n in NAMES.items():
    lat = J("player/_models/results", f"lat-{k}.json")
    done = lat["text_done_ms"]["median"] / 1000          # median stored by player/_models/run_models.py
    pts[n] = {"wrong_mean_of_2_rounds": comb[k]["mean"], "round1": comb[k]["pass1"], "round2": comb[k]["pass2"],
              "n": comb[k]["n"], "text_done_median_s": round(done, 3), "presses": len(lat["rows"])}
pre = J("player/_plot/blind/scores144.json")
pre_rows = J("player/_plot/results/lat-e1.json")["rows"] + J("player/_plot/results/lat-e9e13.json")["rows"]
pre_done = statistics.median(r["text_done_ms"] for r in pre_rows if r["arm"] == "pre") / 1000
pts["Shipped: Gemma-4-31B precomputed\n+ Qwen word block (live)"] = {
    "wrong_single_round": pre["pre"]["plot_wrong"], "live_qwen_same_round": pre["qwen36"]["plot_wrong"],
    "n": pre["pre"]["n"], "text_done_median_s": round(pre_done, 3),
    "presses": sum(1 for r in pre_rows if r["arm"] == "pre")}
DATA["models"] = pts
fig, ax = plt.subplots(figsize=(8.5, 4.6))
for i, (n, p) in enumerate(pts.items()):
    shipped = "wrong_single_round" in p
    y = p["wrong_single_round"] if shipped else p["wrong_mean_of_2_rounds"]
    ax.scatter(p["text_done_median_s"], y, s=90, marker="*" if shipped else "o",
               facecolor="white" if shipped else INK, edgecolor=INK, linewidth=1.5, zorder=3)
    if not shipped:
        ax.vlines(p["text_done_median_s"], p["round1"], p["round2"], color="#777777", linewidth=1.5)
    dx, ha = (0.06, "left")
    ax.annotate(n, (p["text_done_median_s"], y), xytext=(8, 4 if not shipped else -14), textcoords="offset points",
                fontsize=9, ha=ha)
q = pts["Qwen3.6-35B-A3B (live)"]
ax.scatter(q["text_done_median_s"], pre["qwen36"]["plot_wrong"], s=60, facecolor="white", edgecolor=INK, zorder=3)
ax.annotate("same Qwen, judged in the ☆ round", (q["text_done_median_s"], pre["qwen36"]["plot_wrong"]),
            xytext=(8, -12), textcoords="offset points", fontsize=8.5, color="#333333")
ax.set_xscale("log")
ax.set_xticks([0.5, 1, 2, 4, 8])
ax.set_xticklabels(["0.5", "1", "2", "4", "8"])
ax.set_xlim(0.35, 16)
ax.set_ylim(0, 32)
ax.set_xlabel("median time until the explanation is fully written (s, log scale)")
ax.set_ylabel("plot blocks judged wrong (of 144 lines)")
fig.tight_layout()
fig.savefig(os.path.join(HERE, "fig_models.svg"))
plt.close(fig)

json.dump(DATA, open(os.path.join(HERE, "figure_data.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(DATA, ensure_ascii=False, indent=1))
