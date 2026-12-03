import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

BASE = "/Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU + GATCN/experiments/06_cricengine_v6"
RDIR = os.path.join(BASE, "results")
ODIR = os.path.join(BASE, "presentation_assets_clean")
os.makedirs(ODIR, exist_ok=True)

plt.rcParams["mathtext.fontset"] = "stixsans"
plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]

# Soft Matte Paper + Pastel Palette
INK = "#1E293B"
MUTED = "#475569"
GRID = "#E2E8F0"
SPINE = "#CBD5E1"
WHITE = "#FFFFFF"

S_BLUE = "#4B7AA6"
S_BLUE_BG = "#EBF2F8"
S_TEAL = "#4A8B8C"
S_SAGE = "#458B6D"
S_SAGE_BG = "#EBF5F0"
S_CORAL = "#C87651"
S_CORAL_BG = "#FCF1EB"
S_PEACH = "#DDA084"
S_OCHRE = "#B88B44"
S_OCHRE_BG = "#FAF3E3"
S_LAV = "#7B6FA8"
S_LAV_BG = "#F2EFF9"
S_ROSE = "#B85D66"
S_ROSE_BG = "#FBEFEF"
S_SLATE = "#94A3B8"
S_SLATE_LT = "#CBD5E1"


def _style_ax(ax, grid_axis="y"):
    ax.set_facecolor(WHITE)
    ax.tick_params(colors=MUTED, labelsize=9.8)
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    for sp in ["bottom", "left"]:
        ax.spines[sp].set_color(SPINE)
        ax.spines[sp].set_linewidth(0.9)
    if grid_axis:
        ax.grid(True, axis=grid_axis, color=GRID, linestyle="--", linewidth=0.8)


def render_eq(filename, lines, width=7.2, height=1.15):
    fig, ax = plt.subplots(figsize=(width, height), dpi=300)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")
    ax.axis("off")
    n = len(lines)
    ys = np.linspace(0.72, 0.28, n) if n > 1 else [0.5]
    for y, (txt, col, fsz) in zip(ys, lines):
        ax.text(0.5, y, txt, ha="center", va="center", color=col, fontsize=fsz, transform=ax.transAxes)
    out = os.path.join(ODIR, filename)
    plt.savefig(out, dpi=300, transparent=True, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("Saved", out)


def make_splits_chart():
    splits = ["Train (2001–2022)\n6,090 Matches | 134k Rows", "Validation (2023)\n686 Matches | 15k Rows", "Test (2024–2026)\n2,309 Matches | 50.6k Rows"]
    test_m = np.array([753, 33, 111])
    odi_m = np.array([2115, 195, 297])
    t20_m = np.array([3222, 458, 1901])

    fig, ax = plt.subplots(figsize=(6.8, 4.1), dpi=240)
    fig.patch.set_facecolor(WHITE)
    _style_ax(ax)
    x = np.arange(len(splits))
    w = 0.48
    ax.bar(x, test_m, w, label="Test (897)", color=S_OCHRE, edgecolor=WHITE, linewidth=0.9)
    ax.bar(x, odi_m, w, bottom=test_m, label="ODI (2,607)", color=S_BLUE, edgecolor=WHITE, linewidth=0.9)
    ax.bar(x, t20_m, w, bottom=test_m + odi_m, label="T20 (5,581)", color=S_CORAL, edgecolor=WHITE, linewidth=0.9)

    totals = test_m + odi_m + t20_m
    for i in range(len(x)):
        ax.text(x[i], totals[i] + 150, f"{totals[i]:,}", ha="center", va="bottom", color=INK, fontsize=10.5, fontweight="bold")
        if odi_m[i] > 400:
            ax.text(x[i], test_m[i] + odi_m[i] / 2, f"{odi_m[i]:,}", ha="center", va="center", color=WHITE, fontsize=9.5, fontweight="bold")
        if t20_m[i] > 350:
            ax.text(x[i], test_m[i] + odi_m[i] + t20_m[i] / 2, f"{t20_m[i]:,}", ha="center", va="center", color=WHITE, fontsize=9.5, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(splits, color=INK, fontsize=9.2, fontweight="bold")
    ax.set_ylim(0, 7100)
    ax.set_ylabel("Number of Matches", color=MUTED, fontsize=10, fontweight="bold")
    ax.set_title("Strict Chronological Splits by Format (No Future Leakage)", color=INK, fontsize=11.5, fontweight="bold", pad=10)
    ax.legend(ncol=3, loc="upper right", frameon=True, facecolor="#F8FAFC", edgecolor=SPINE, fontsize=9.0, labelcolor=INK)
    plt.tight_layout(pad=1.0)
    out = os.path.join(ODIR, "splits_chart.png")
    plt.savefig(out, dpi=240, facecolor=WHITE)
    plt.close(fig)
    print("Saved", out)


def make_fig1_clean_architecture():
    fig, ax = plt.subplots(figsize=(15.5, 7.6), dpi=240)
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

    def box(x, y, w, h, title, body, fc, ec, title_sz=10.5, body_sz=8.2):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.4",
                                      facecolor=fc, edgecolor=ec, linewidth=1.4, zorder=2)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 1.8, title, ha="center", va="top", fontsize=title_sz, fontweight="bold", color=ec, zorder=3)
        ax.text(x + w / 2, y + h - 5.5, body, ha="center", va="top", fontsize=body_sz, color=INK, linespacing=1.35, zorder=3)

    def arrow(x1, y1, x2, y2, label="", color=MUTED, rad=0.0, lx=None, ly=None):
        conn = f"arc3,rad={rad}"
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=1.7, mutation_scale=13, connectionstyle=conn), zorder=4)
        if label:
            mx = lx if lx is not None else (x1 + x2) / 2
            my = ly if ly is not None else (y1 + y2) / 2 + 1.2
            ax.text(mx, my, label, ha="center", va="center", fontsize=7.6, color=color, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.25", fc=WHITE, ec="none", alpha=0.92), zorder=5)

    ax.text(50, 98.2, "CricEngine AI — Two-Stage Zero-Leakage Spatio-Temporal Architecture",
            ha="center", va="top", fontsize=14.0, fontweight="bold", color=INK)

    # Col 1: Data & Context Inputs
    box(1.5, 67, 21.5, 24.5, "1. Audited Match Lake",
        "• 4.38M Deliveries (excl. Super Overs)\n• 9,085 Matches | 199,704 XI Rows\n• Corrected ODI/T20/Test Over Phases\n• Excluded Missing Age (92.5% NULL)\n• Reconciled Reserves vs Starters",
        fc="#F8FAFC", ec="#475569")
    box(1.5, 36.5, 21.5, 24.5, "Bayesian Skill & Form Context",
        "• Point-in-Time (< match date, 95.1% hit)\n• 3 Skill Pillars: Bat, Bowl, Field Ratings\n• Uncertainty Deviations (RD) & VORP\n• Exponential & Rolling Form (10/20m)\n• Venue Park Factor & Opp Strength",
        fc=S_SAGE_BG, ec=S_SAGE)
    box(1.5, 6, 21.5, 24.5, "Prior Head-to-Head Matchup Graph",
        "• 508,854 Strict Prior H2H Edges\n• Strictly before match start_date\n• Balls Faced, Shrunk SR & Wicket Rate\n• Explicit Unseen Pair Indicator (=0)\n• Team A <-> Team B + Self-Loops",
        fc=S_OCHRE_BG, ec=S_OCHRE)

    # Col 2: Scaling + GRU + Context Fusion
    box(27.5, 67, 22, 24.5, "2. Train-Only Scaling & Sequence",
        "• RobustScaler fitted on Train only\n• Outlier Clipping [-10, +10]\n• Day-Atomic Buffer (No Same-Day Leak)\n• Hybrid Window L=15 (7 Same-Fmt + 8 Recent)\n• x_seq [22 × 15 × 42] + Format Emb (32)",
        fc=S_BLUE_BG, ec=S_BLUE)
    box(27.5, 36.5, 22, 24.5, "3. Format-Conditioned Temporal GRU",
        "• Input: 42 + 32 = 74 dims × 15 steps\n• 2-Layer GRU (Hidden=160, Drop=0.15)\n• 267,840 Trainable Parameters\n• LayerNorm(160) → h_temp [22 × 160]\n• Learns Player Form + Format Tempo",
        fc=S_LAV_BG, ec=S_LAV)
    box(27.5, 10, 22, 21, "4. Post-GRU Context & Role Fusion",
        "• LayerNorm(41) + Linear(41→41) + ELU\n• Role Embedding (6 Roles → 16 dims)\n• Concat: [h_temp || ctx || role] (217)\n• Linear Projection (217 → 128) + ELU",
        fc=S_LAV_BG, ec=S_LAV)

    # Col 3: Bipartite GATCN + Linear Heads
    box(54, 48, 22.5, 43.5, "5. Edge-Aware Bipartite GATCN",
        "• Opponents Only (Teammates Blocked = 0)\n  (264 Directed Edges incl. Self-Loops)\n• Edge Attr: 7D Prior H2H Vector (m=30)\n• GAT Layer 1: 8 Heads × 16 = 128\n  + LayerNorm + ELU\n• GAT Layer 2: 1 Head → 128 dims\n  + LayerNorm\n• Residual Skip: Proj(217 → 128)\n• Output Node Emb e_i ∈ R^{22 × 128}",
        fc=S_CORAL_BG, ec=S_CORAL)
    box(54, 10, 22.5, 32.5, "6. Unclipped Linear Heads & Loss",
        "• Runs Head (128→64→1): Predicted Runs Z\n• Wickets Head (128→64→1): Wkts Z\n• Impact Head (128→64→1): Rating Z\n• Unclipped Linear Out (No Zero Floor)\n• Huber Loss (δ=0.75, weights 1 : 8 : 0.5)\n• 3-Seed Ensemble Mean ± σ (387k params)",
        fc=S_ROSE_BG, ec=S_ROSE)

    # Col 4: Stage 2 Selection (MILP)
    box(80.5, 10, 18, 81.5, "7. Stage 2 Team Optimizer",
        "STRICTLY POST-TRAINING\n(ZERO NEURAL GRADIENTS)\n\n1. Eligibility Pool Filter\n  • Active National Pool (36)\n  • Injury / Retirement Filtered\n  • Series Touring Squad\n\n2. Player Match Equity (R_i)\n  Combined Runs, Wickets\n  & Composite Impact Score\n\n3. Pairwise Synergy (S_ij)\n  Cosine(e_i, e_j) + LHB/RHB\n  + Pace/Spin Complementarity\n\n4. Constrained MILP Solver\n  HiGHS Exact Linearization\n  • 15-Player Touring Squad\n  • 11-Player Playing XI\n  (WK, Bat, Pace/Spin Quotas)",
        fc=S_OCHRE_BG, ec=S_OCHRE)

    arrow(23, 79, 27.5, 79, color="#475569")
    arrow(38.5, 67, 38.5, 61, color=S_BLUE)
    arrow(38.5, 36.5, 38.5, 31, color=S_LAV)
    arrow(23, 49, 27.5, 21, "Pre-Match Context", color=S_SAGE, lx=24.8, ly=33.5)
    ax.plot([23, 51.8, 51.8], [18, 4.2, 59], color=S_OCHRE, lw=1.7, zorder=4)
    arrow(51.8, 59, 54, 59, "7D Prior H2H Edge Attr (E × 7)", color=S_OCHRE, lx=40, ly=4.5)
    arrow(49.5, 21, 54, 68, "Nodes [22 × 128]", color=S_LAV, lx=51.4, ly=44)
    arrow(65.2, 48, 65.2, 42.5, "e_i [22×128]", color=S_CORAL, lx=65.2, ly=45.3)
    arrow(76.5, 26, 80.5, 50, "R_i, e_i", color=S_ROSE, lx=78.5, ly=38.5)

    plt.tight_layout()
    out = os.path.join(ODIR, "fig1_arch.png")
    plt.savefig(out, dpi=240, facecolor=WHITE)
    plt.close()
    print("Saved", out)


def make_fig2_clean_curves():
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 7.6), dpi=220)
    fig.patch.set_facecolor(WHITE)
    runs = [
        ("FINAL_EXP6_seed_42", "Our Model (Seed 42)", S_BLUE, "-"),
        ("FINAL_EXP6_seed_101", "Our Model (Seed 101)", S_SAGE, "--"),
        ("FINAL_EXP6_seed_2026", "Our Model (Seed 2026)", S_CORAL, ":"),
        ("FINAL_E6_0_baseline_test", "Baseline Model (GRU + Complete GAT)", S_SLATE, "-."),
    ]
    data = {}
    for eid, *_ in runs:
        with open(os.path.join(RDIR, f"{eid}.json")) as f:
            data[eid] = json.load(f)

    for ax in axes.flat:
        _style_ax(ax, grid_axis="both")

    ax = axes[0, 0]
    for eid, lbl, col, ls in runs:
        h = data[eid]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_runs_mae"] for x in h], label=lbl, color=col, linestyle=ls, linewidth=2.1)
    ax.set_title("Validation Runs MAE Across Training Epochs (2023 Val)", fontweight="bold", color=INK)
    ax.set_xlabel("Epoch", color=MUTED); ax.set_ylabel("Runs MAE (Lower = Better)", color=MUTED)
    ax.legend(fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)

    ax = axes[0, 1]
    for eid, lbl, col, ls in runs:
        h = data[eid]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_wkts_mae"] for x in h], label=lbl, color=col, linestyle=ls, linewidth=2.1)
    ax.set_title("Validation Wickets MAE Across Training Epochs (2023 Val)", fontweight="bold", color=INK)
    ax.set_xlabel("Epoch", color=MUTED); ax.set_ylabel("Wickets MAE (Lower = Better)", color=MUTED)
    ax.legend(fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)

    ax = axes[1, 0]
    for eid, lbl, col, ls in runs[:3]:
        h = data[eid]["history"]
        ep = [x["epoch"] for x in h]
        short_lbl = lbl.replace("Our Model ", "Our ")
        ax.plot(ep, [x["train_loss"] for x in h], label=f"{short_lbl} Train", color=col, linestyle="-", alpha=0.55, linewidth=1.7)
        ax.plot(ep, [x["val_loss"] for x in h], label=f"{short_lbl} Val", color=col, linestyle="--", linewidth=2.1)
    ax.set_title("Train vs Validation Huber Loss Convergence", fontweight="bold", color=INK)
    ax.set_xlabel("Epoch", color=MUTED); ax.set_ylabel("Weighted Huber Loss", color=MUTED)
    ax.legend(fontsize=7.6, ncol=2, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)

    ax = axes[1, 1]
    for eid, lbl, col, ls in runs:
        h = data[eid]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_ndcg11"] for x in h], label=lbl, color=col, linestyle=ls, linewidth=2.1)
    ax.set_title("Validation Per-Match Ranking NDCG@11 Across Epochs", fontweight="bold", color=INK)
    ax.set_xlabel("Epoch", color=MUTED); ax.set_ylabel("Match NDCG@11 (Higher = Better)", color=MUTED)
    ax.legend(fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)

    plt.tight_layout(pad=1.2)
    out = os.path.join(ODIR, "fig2_curves.png")
    plt.savefig(out, dpi=220, facecolor=WHITE)
    plt.close(fig)
    print("Saved", out)


def make_fig3_clean_ablation_tuning():
    with open(os.path.join(RDIR, "ablation_features_summary.json")) as f: af = json.load(f)
    with open(os.path.join(RDIR, "ablation_h2h_losses_summary.json")) as f: al = json.load(f)
    with open(os.path.join(RDIR, "tuning_summary.json")) as f: ts = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.2), dpi=220)
    fig.patch.set_facecolor(WHITE)
    _style_ax(axes[0]); _style_ax(axes[1])

    items = [
        ("Base\n(15×5)", af["E6_0_baseline_15"]["val_overall"]),
        ("+Skill\nRatings", af["E6_1_plus_ratings_ctx"]["val_overall"]),
        ("+42 Match\nFeatures", af["E6_2_plus_seq42_phases"]["val_overall"]),
        ("+15-Game\nHistory", af["E6_3b_seq15_hybrid"]["val_overall"]),
        ("+H2H\nGraph", al["E6_4_h2h_clean"]["val_overall"]),
        ("+Huber\nLoss", al["E6_5b_huber_fixed"]["val_overall"]),
        ("+Robust\nScaler", al["E6_5c_robust_scaler"]["val_overall"]),
    ]
    x = np.arange(len(items))
    ndcg = [m[1]["match_ndcg_at_11"] for m in items]
    spr = [m[1]["match_rank_spearman"] for m in items]
    w = 0.36
    b1 = axes[0].bar(x - w / 2, ndcg, w, label="Match NDCG@11", color=S_SAGE, edgecolor=WHITE)
    b2 = axes[0].bar(x + w / 2, [0.4 + s for s in spr], w, label="0.40 + Rank Spearman", color=S_BLUE, edgecolor=WHITE)
    axes[0].set_xticks(x); axes[0].set_xticklabels([m[0] for m in items], fontsize=8.8, color=INK, fontweight="bold")
    axes[0].set_ylim(0.54, 0.66)
    axes[0].set_ylabel("Validation Score", color=MUTED, fontweight="bold")
    axes[0].set_title("Controlled Single-Variable Ablation Progression (2023 Val)", fontweight="bold", color=INK)
    axes[0].legend(fontsize=8.5, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)
    for b in b1: axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.002, f"{b.get_height():.3f}", ha="center", fontsize=7.8, color=INK, fontweight="bold")
    for b, s in zip(b2, spr): axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.002, f"{s:.3f}", ha="center", fontsize=7.8, color=INK, fontweight="bold")

    tk = list(ts["results"].keys())
    scores = [ts["results"][k]["composite_score"] for k in tk]
    wkts_mae = [ts["results"][k]["val_overall"]["wkts_mae"] for k in tk]
    clean_lbls = ["LR\n3e-4", "LR\n5e-4", "Drop\n0.10", "Cosine\nLR", "96d\n4 Heads", "Final\n160d/8H", "Std\nScaler"]
    xt = np.arange(len(tk))
    cols = [S_CORAL if k == ts["best_eid"] else S_SLATE for k in tk]
    bars = axes[1].bar(xt, scores, width=0.52, color=cols, edgecolor=WHITE)
    axes[1].set_xticks(xt); axes[1].set_xticklabels(clean_lbls, fontsize=8.8, color=INK, fontweight="bold")
    axes[1].set_ylim(1.220, 1.240)
    axes[1].set_ylabel("Composite Error Score (Lower = Better)", color=MUTED, fontweight="bold")
    axes[1].set_title("Staged Architecture & Hyperparameter Tuning (Best: 160d / 8 Heads)", fontweight="bold", color=INK)
    for b, wm in zip(bars, wkts_mae):
        axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.0004, f"{b.get_height():.4f}\n(w:{wm:.3f})", ha="center", fontsize=7.6, color=INK, fontweight="bold")

    plt.tight_layout(pad=1.2)
    out = os.path.join(ODIR, "fig3_ablation_tuning.png")
    plt.savefig(out, dpi=220, facecolor=WHITE)
    plt.close(fig)
    print("Saved", out)


def make_fig4_clean_test_subgroups():
    with open(os.path.join(RDIR, "final_exp6_evaluation.json")) as f: fe = json.load(f)

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=220)
    fig.patch.set_facecolor(WHITE)
    for ax in axes: _style_ax(ax)

    fmts = ["Test", "ODI", "T20", "Overall"]
    x = np.arange(len(fmts)); w = 0.36

    b_mae = [fe["baseline_e6_0_test"][k]["runs_mae"] for k in fmts]
    e_mae = [fe["final_exp6_3seed_ensemble_test"][k]["runs_mae"] for k in fmts]
    p1 = axes[0].bar(x - w / 2, b_mae, w, label="Baseline Model", color=S_SLATE, edgecolor=WHITE)
    p2 = axes[0].bar(x + w / 2, e_mae, w, label="Our Final Ensemble", color=S_BLUE, edgecolor=WHITE)
    axes[0].set_xticks(x); axes[0].set_xticklabels(fmts, fontweight="bold", color=INK); axes[0].set_ylim(0, 33)
    axes[0].set_ylabel("Runs MAE (Lower = Better)", color=MUTED, fontweight="bold")
    axes[0].set_title("2024–2026 Test Runs MAE by Format", fontweight="bold", color=INK)
    axes[0].legend(fontsize=8.5, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)
    for b in p1: axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5, f"{b.get_height():.2f}", ha="center", fontsize=8.0, color=MUTED)
    for b in p2: axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5, f"{b.get_height():.2f}", ha="center", fontsize=8.0, fontweight="bold", color=INK)

    b_nd = [fe["baseline_e6_0_test"][k]["match_ndcg_at_11"] for k in fmts]
    e_nd = [fe["final_exp6_3seed_ensemble_test"][k]["match_ndcg_at_11"] for k in fmts]
    p3 = axes[1].bar(x - w / 2, b_nd, w, label="Baseline Model", color=S_SLATE_LT, edgecolor=WHITE)
    p4 = axes[1].bar(x + w / 2, e_nd, w, label="Our Final Ensemble", color=S_SAGE, edgecolor=WHITE)
    axes[1].set_xticks(x); axes[1].set_xticklabels(fmts, fontweight="bold", color=INK); axes[1].set_ylim(0.45, 0.76)
    axes[1].set_ylabel("Per-Match NDCG@11 (Higher = Better)", color=MUTED, fontweight="bold")
    axes[1].set_title("2024–2026 Ranking NDCG@11 by Format", fontweight="bold", color=INK)
    axes[1].legend(fontsize=8.5, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)
    for b in p3: axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.005, f"{b.get_height():.3f}", ha="center", fontsize=8.0, color=MUTED)
    for b in p4: axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.005, f"{b.get_height():.3f}", ha="center", fontsize=8.0, fontweight="bold", color=INK)

    sg = fe["player_group_generalization"]
    skeys = [("exp_high_20plus", "Veteran\n20+ (26.2k)"), ("exp_mid_5_to_19", "Mid-Exp\n5-19 (14.7k)"),
             ("exp_low_1_to_4", "Emerging\n1-4 (7.7k)"), ("debutant_0_hist", "Debut\n0 (2.0k)"),
             ("layoff_90plus_days", "90+d Gap\n(7.0k)")]
    xs = np.arange(len(skeys))
    s_rmae = [sg[k[0]]["runs_mae"] for k in skeys]
    s_wmae = [sg[k[0]]["wkts_mae"] * 10.0 for k in skeys]
    p5 = axes[2].bar(xs - w / 2, s_rmae, w, label="Runs MAE", color=S_LAV, edgecolor=WHITE)
    p6 = axes[2].bar(xs + w / 2, s_wmae, w, label="10 × Wickets MAE", color=S_CORAL, edgecolor=WHITE)
    axes[2].set_xticks(xs); axes[2].set_xticklabels([k[1] for k in skeys], fontsize=8.0, fontweight="bold", color=INK)
    axes[2].set_ylim(0, 16)
    axes[2].set_title("Experience Subgroup & Layoff Generalization", fontweight="bold", color=INK)
    axes[2].legend(fontsize=8.5, frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)
    for b in p5: axes[2].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, f"{b.get_height():.1f}", ha="center", fontsize=7.8, color=INK, fontweight="bold")
    for b in p6: axes[2].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, f"{b.get_height()/10:.2f}w", ha="center", fontsize=7.8, color=INK, fontweight="bold")

    plt.tight_layout(pad=1.2)
    out = os.path.join(ODIR, "fig4_test_subgroups.png")
    plt.savefig(out, dpi=220, facecolor=WHITE)
    plt.close(fig)
    print("Saved", out)


def make_fig5_clean_attn_stage2():
    with open(os.path.join(RDIR, "final_exp6_evaluation.json")) as f: fe = json.load(f)
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.0), dpi=220)
    fig.patch.set_facecolor(WHITE)
    _style_ax(axes[0], grid_axis="x"); _style_ax(axes[1], grid_axis="y")

    opps = ["NT Ellis\n(AUS)", "MA Starc\n(AUS)", "C Connolly\n(AUS)", "MP Kuhnemann\n(AUS)", "JR Hazlewood\n(AUS)", "W Sundar\n(IND Teammate)", "AR Patel\n(IND Teammate)"]
    exp3_a = [0.0841, 0.0465, 0.0777, 0.0618, 0.0806, 0.1065, 0.1051]
    exp6_a = [0.1450, 0.1418, 0.1273, 0.1227, 0.0967, 0.0000, 0.0000]
    y = np.arange(len(opps))[::-1]
    h = 0.36
    axes[0].barh(y - h / 2, exp3_a, h, label="Complete Graph Baseline (Teammate Leak)", color=S_SLATE, edgecolor=WHITE)
    axes[0].barh(y + h / 2, exp6_a, h, label="Bipartite H2H Graph (Opponents Only)", color=S_TEAL, edgecolor=WHITE)
    axes[0].set_yticks(y); axes[0].set_yticklabels(opps, fontsize=8.6, color=INK, fontweight="bold")
    axes[0].set_xlim(0, 0.185)
    axes[0].set_ylim(-0.6, 7.55)
    axes[0].set_xlabel("Mean GAT1 Attention Weight Into Virat Kohli", color=MUTED, fontweight="bold")
    axes[0].set_title("Match 1478904 Attention Shift (Complete vs Bipartite)", fontweight="bold", color=INK)
    axes[0].legend(fontsize=8.2, loc="upper right", frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)
    for yi, v in zip(y, exp6_a):
        axes[0].text(v + 0.003, yi + h / 2, f"{v:.4f}" if v > 0 else "0.0000 (Blocked)",
                     va="center", fontsize=8.0, fontweight="bold", color=INK if v > 0 else S_ROSE)

    sb = fe["stage2_selection_benchmark"]
    cats = ["Active Pool\n15-Squad", "Inj-Filtered\n15-Squad", "Unconstrained\nTop-11 XI", "Role-Constrained\nMILP XI", "MILP + Fixed\nSynergy (.35)"]
    ov_vals = [sb["overall"]["set_a_mean"], sb["overall"]["set_c_mean"], sb["overall"]["set_b_topk_mean"], sb["overall"]["set_b_nosyn_mean"], sb["overall"]["set_b_syn_mean"]]
    odi_vals = [sb["by_format"]["ODI"]["set_a_mean"], sb["by_format"]["ODI"]["set_c_mean"], sb["by_format"]["ODI"]["set_b_topk"], sb["by_format"]["ODI"]["set_b_nosyn"], sb["by_format"]["ODI"]["set_b_syn_mean"]]
    test_vals = [sb["by_format"]["Test"]["set_a_mean"], sb["by_format"]["Test"]["set_c_mean"], sb["by_format"]["Test"]["set_b_topk"], sb["by_format"]["Test"]["set_b_nosyn"], sb["by_format"]["Test"]["set_b_syn_mean"]]
    x = np.arange(len(cats)); w = 0.25
    b1 = axes[1].bar(x - w, test_vals, w, label="Test (N=27)", color=S_OCHRE, edgecolor=WHITE)
    b2 = axes[1].bar(x, odi_vals, w, label="ODI (N=26)", color=S_BLUE, edgecolor=WHITE)
    b3 = axes[1].bar(x + w, ov_vals, w, label="Overall (N=130, incl. 77 T20)", color=S_SAGE, edgecolor=WHITE)
    axes[1].set_xticks(x); axes[1].set_xticklabels(cats, fontsize=8.2, color=INK, fontweight="bold")
    axes[1].set_ylim(0, 102); axes[1].set_ylabel("Actual BCCI Squad / XI Overlap (%)", color=MUTED, fontweight="bold")
    axes[1].set_title("Stage 2 Team Selection Overlap (130 India Matches, 2024–26)", fontweight="bold", color=INK)
    axes[1].legend(fontsize=8.2, loc="upper left", frameon=True, facecolor="#F8FAFC", edgecolor=SPINE)
    for b in b1: axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f}", ha="center", fontsize=6.8, color="#876322", fontweight="bold")
    for b in b2: axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 1.4, f"{b.get_height():.1f}%", ha="center", fontsize=7.0, color=S_BLUE, fontweight="bold")
    for b in b3: axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f}%", ha="center", fontsize=7.0, fontweight="bold", color=INK)

    plt.tight_layout(pad=1.2)
    out = os.path.join(ODIR, "fig5_attn_stage2.png")
    plt.savefig(out, dpi=220, facecolor=WHITE)
    plt.close(fig)
    print("Saved", out)


def make_fig6_clean_trace():
    fig, ax = plt.subplots(figsize=(15, 5.6), dpi=220)
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

    def blk(x, y, w, h, title, body, fc, ec):
        ax.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.5,rounding_size=1.2", fc=fc, ec=ec, lw=1.4))
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=9.8, fontweight="bold", color=ec)
        ax.text(x + w / 2, y + h - 13.0, body, ha="center", va="top", fontsize=8.1, color=INK, linespacing=1.34)

    ax.text(50, 97, "Worked Real-Match Trace: India vs Australia ODI (2025-10-19) — Virat Kohli & Mitchell Starc",
            ha="center", va="top", fontsize=13.0, fontweight="bold", color=INK)

    blk(1.5, 8, 22.5, 81, "1. History Tensor\n[22 × 15 × 42]",
        "Virat Kohli (Strictly < Match Day)\n• Last 15 matches (Hybrid:\n  recent all-fmt + same-fmt ODI)\n• Latest 5 IPL 2025 runs:\n  62, 43, 54, 12, 43\n• Phase batting splits:\n  PP: 13–42r, Mid: 0–33r\n• Missing masks: batted=1, bowled=0\n• Train-fitted RobustScaler\n• Concat Format Emb (ODI)\n  → [22 × 15 × 74] → GRU(160)", fc=S_BLUE_BG, ec=S_BLUE)

    blk(26.5, 8, 22.5, 81, "2. Context & Skill Pillars\n[22 × 41] + Role Emb",
        "Point-in-Time Skill Ratings:\n• Bat Rating  = 1060.5 (±98.4)\n• Bowl Rating = 1310.7 (±215.1)\n• Field Rating = 950.0 (±150.0)\n• VORP = +7.90, form = +0.24\n\nVenue & Opposition:\n• Perth Park Factor = 0.945\n• Opp Bowling Quality Index\n\nMitchell Starc Pre-Match:\n• Bat = 729.9 | Bowl = 1541.2\n→ Fused Node Vector [22×128]", fc=S_SAGE_BG, ec=S_SAGE)

    blk(51.5, 8, 23, 81, "3. Bipartite H2H GAT\n264 Directed Edges",
        "Opponents Only Graph\n(Teammate Edges Blocked = 0.0):\n\nPrior H2H Edge (Kohli ← Starc):\n• Balls Faced = 681\n• Runs = 508, Wickets = 7\n• Shrunk SR = 75.7, Wkt = 0.338\n\nTop Incoming Attention → Kohli:\n• NT Ellis (AUS):     0.1450\n• MA Starc (AUS):     0.1418\n• C Connolly (AUS):   0.1273\n• MP Kuhnemann (AUS): 0.1227\n• JR Hazlewood (AUS): 0.0967\n(Actual wicket: Starc caught!)", fc=S_CORAL_BG, ec=S_CORAL)

    blk(77, 8, 21.5, 81, "4. Forecasts & Optimal XI\nLinear Out → MILP",
        "Single-Seed Neural Outputs:\n• Kohli Predicted:\n  30.52 runs | -0.01 wkts\n• Starc Predicted:\n  7.77 runs | 0.86 wkts\n  (Actual Starc: 0r, 1 wkt!)\n\nPost-Training Selection Solver:\n• Combines Equity R_i + Role Rules\n• Optimizes 15-Man Touring Squad\n  OR 11-Player Starting XI\n• 130 Untouched India Fixtures:\n  ODI XI Agreement: 83.6%\n  Test: 73.1% | Overall: 70.8%", fc=S_OCHRE_BG, ec=S_OCHRE)

    for x_a in [24.2, 49.2, 74.7]:
        ax.annotate("", xy=(x_a + 2.1, 49), xytext=(x_a, 49),
                    arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=2.0, mutation_scale=14))

    plt.tight_layout()
    out = os.path.join(ODIR, "fig6_match_trace.png")
    plt.savefig(out, dpi=220, facecolor=WHITE)
    plt.close(fig)
    print("Saved", out)


if __name__ == "__main__":
    make_splits_chart()
    make_fig1_clean_architecture()
    make_fig2_clean_curves()
    make_fig3_clean_ablation_tuning()
    make_fig4_clean_test_subgroups()
    make_fig5_clean_attn_stage2()
    make_fig6_clean_trace()

    render_eq("eq_base_loss.png", [
        (r"$\mathcal{L}_{\mathrm{base}} = 1.0\,\mathcal{L}_{\mathrm{SL1}}(\hat{r}, r) + 10.0\,\mathcal{L}_{\mathrm{SL1}}(\hat{w}, w) + 0.5\,\mathcal{L}_{\mathrm{SL1}}(\hat{v}, v)$", S_BLUE, 15.5),
        (r"$\mathrm{SmoothL1Loss\ (\beta = 1.0),\quad StandardScaler\ (\mu, \sigma)\ \ across\ all\ formats}$", MUTED, 11.2),
    ], width=7.2, height=1.15)

    render_eq("eq_bipartite_gat.png", [
        (r"$\alpha_{ij}^{(k)} = \mathrm{softmax}_{j \in \mathcal{N}_{\mathrm{opp}}(i) \cup \{i\}}\!\left(\mathrm{LeakyReLU}\!\left(\mathbf{a}_k^\top [\mathbf{W}_k \mathbf{h}_i \,\|\, \mathbf{W}_k \mathbf{h}_j \,\|\, \mathbf{W}_{e,k}\mathbf{e}_{ij}^{\mathrm{H2H}}]\right)\right)$", "#A65433", 13.0),
        (r"$\mathcal{E}_{\mathrm{bipartite}} = \{(u \to v): \mathrm{team}(u) \neq \mathrm{team}(v)\} \cup \{(u \to u)\} \quad (\mathbf{e}_{ij}^{\mathrm{H2H}} \in \mathbb{R}^7,\ m=30\ \mathrm{smoothing})$", MUTED, 10.5),
    ], width=7.6, height=1.15)

    render_eq("eq_huber_loss.png", [
        (r"$\mathcal{L}_{\mathrm{ours}} = 1.0\,\mathcal{H}_{0.75}(\hat{r}, r) + 8.0\,\mathcal{H}_{0.75}(\hat{w}, w) + 0.5\,\mathcal{H}_{0.75}(\hat{v}, v)$", "#A65433", 15.0),
        (r"$\mathrm{RobustScaler\ (Med/IQR\ clip}\ [-10,10])\quad|\quad \mathrm{PI}_{90} = \hat{r}_i \pm 29.76\ (91.17\%\ \mathrm{cov})$", MUTED, 10.8),
    ], width=6.4, height=1.12)

    render_eq("eq_milp.png", [
        (r"$\max_{z_i \in \{0,1\}} \sum_{i} R_i z_i + \lambda \sum_{i<j} 2 S_{ij} w_{ij} \quad \mathrm{s.t.}\ \ w_{ij} \leq z_i,\ w_{ij} \leq z_j,\ w_{ij} \geq z_i+z_j-1$", "#876322", 13.0),
        (r"$\sum z_i = 11\ (\mathrm{XI})\ \mathrm{or}\ 15\ (\mathrm{Squad}),\quad \mathrm{WK} \geq 1,\ \mathrm{Bat} \geq 6,\ \mathrm{Bowl\ Opts} \geq 5,\ \mathrm{Pace} \geq 3,\ \mathrm{Spin} \geq 2$", MUTED, 10.2),
    ], width=7.6, height=1.12)

    render_eq("eq_sota1_ce.png", [
        (r"$\mathcal{L}_{\mathrm{CE}} = -\sum_{c \in \{\mathrm{Win}, \mathrm{Loss}\}} y_c \log\!\left(\mathrm{Softmax}(\mathrm{Pool}(\mathbf{H}_{\mathrm{GAT/GCN}}))_c\right)$", S_BLUE, 13.8),
        (r"$\mathrm{Node\ Feat\ Forecast:}\ \mathbf{h}_{i,t} = \mathrm{GRU}(\mathbf{x}_{i, 1:t}) \quad\rightarrow\quad \mathrm{Graph\ Accuracy\ (NBA):}\ 76.9\%$", MUTED, 10.8),
    ], width=7.4, height=1.12)

    render_eq("eq_sota2_rl.png", [
        (r"$\mathcal{L}_{\mathrm{DQN}} = \mathbb{E}\!\left[\left(r + \gamma \max_{a'} Q(s', a'; \theta^-) - Q(s, a; \theta)\right)^2\right]$", "#A65433", 13.2),
        (r"$\mathcal{L}_{\mathrm{PPO}} = \mathbb{E}\!\left[\min\!\left(r_t(\theta)\hat{A}_t,\ \mathrm{clip}(r_t(\theta), 1-\epsilon, 1+\epsilon)\hat{A}_t\right) - c_1 L^{\mathrm{VF}} + c_2 S[\pi_\theta]\right]$", "#356594", 12.2),
    ], width=7.6, height=1.18)
