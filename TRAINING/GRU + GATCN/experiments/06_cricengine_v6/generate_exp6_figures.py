import os
import json
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

BASE = "/Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU + GATCN/experiments/06_cricengine_v6"
RDIR = os.path.join(BASE, "results")
plt.style.use("seaborn-v0_8-whitegrid")


def make_fig1_architecture():
    fig, ax = plt.subplots(figsize=(15.5, 7.6), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def box(x, y, w, h, title, body, fc="#EFF6FF", ec="#1D4ED8", tc="#0F172A", title_sz=9.5, body_sz=7.5):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.4", facecolor=fc, edgecolor=ec, linewidth=1.6, zorder=2)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 2.0, title, ha="center", va="top", fontsize=title_sz, fontweight="bold", color=ec, zorder=3)
        ax.text(x + w / 2, y + h - 5.2, body, ha="center", va="top", fontsize=body_sz, color=tc, linespacing=1.28, zorder=3)

    def arrow(x1, y1, x2, y2, label="", color="#334155", rad=0.0, lx=None, ly=None):
        conn = f"arc3,rad={rad}"
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=color, lw=1.7, mutation_scale=13, connectionstyle=conn), zorder=4)
        if label:
            mx = lx if lx is not None else (x1 + x2) / 2
            my = ly if ly is not None else (y1 + y2) / 2 + 1.2
            ax.text(mx, my, label, ha="center", va="center", fontsize=7.0, color=color, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.88), zorder=5)

    ax.text(50, 98, "CricEngine AI (Experiment 6) — End-to-End Two-Stage Zero-Leakage Architecture", ha="center", va="top", fontsize=13.5, fontweight="bold", color="#0B2545")

    # Column 1: Data Sources
    box(1.5, 67, 21.5, 24, "Raw Lake & Audit (14 Tables)",
        "• 4,383,700 Deliveries (excl. 692 SO)\n• 9,085 Matches / 199,704 XI Rows\n• Fixed ODI Phases (0-9/10-39/40-49)\n• Excluded: player_age (92.5% NULL)\n• Reconciled 1,005 non-XI vs 825 reps", fc="#F8FAFC", ec="#475569")
    box(1.5, 37, 21.5, 24, "CA-HBSS Rankings & Rolling",
        "• ASOF (< start_date, 95.14% hit)\n• 3 Pillars: r_bat, r_bowl, r_field\n• Uncertainties: rd_bat/bowl/field, VORP\n• w=10/20 Decayed/Shrunk Trends\n• Venue Park Factor & Opp Quality", fc="#F0FDF4", ec="#15803D")
    box(1.5, 6, 21.5, 24, "ASOF Matchup Graph Edges",
        "• 508,854 Strict Prior H2H Edges\n• m.start_date > pl.start_date\n• h2h_balls, shrunk SR & wkt rate\n• Explicit unseen flag (has_h2h=0)\n• Team A <-> Team B + Self-Loops", fc="#FEFCE8", ec="#A16207")

    # Column 2: Stage 1 Preprocessing + GRU
    box(27.5, 67, 22, 24, "Train-Only Scaling & Sequence",
        "• Fit RobustScaler on year <= train_end\n• Target standard mean/std (<2023)\n• Day-Atomic History Buffer (zero\n  same-day cross-match leak)\n• x_seq: [22 x L=15 x 42] + Fmt Emb(32)", fc="#EFF6FF", ec="#1D4ED8")
    box(27.5, 37, 22, 24, "2-Layer Temporal GRU",
        "• Input: 42 + 32 = 74 dims x 15 steps\n• Hidden: 160 dims, Dropout 0.15\n• 267,840 trainable parameters\n• LayerNorm(160) -> h_temp [22 x 160]\n• Captures trajectory + format tempo", fc="#EEF2FF", ec="#4338CA")
    box(27.5, 11, 22, 21, "Pre-Match Context Fusion",
        "• LayerNorm(41) + Linear(41->41) + ELU\n• Role Emb (6 roles -> 16 dims)\n• Concat: [h_temp || ctx || role] (217)\n• Linear Proj (217 -> 128) + ELU", fc="#F5F3FF", ec="#6D28D9")

    # Column 3: Edge-Aware Bipartite GATCN + Multi-Task Heads
    box(54, 49, 22.5, 42, "Edge-Aware Bipartite GATCN",
        "• Strictly Opposing Team Edges\n  (264 directed edges incl. self-loops)\n• Edge Attr: 7-dim Prior H2H Vector\n• GAT1: 8 heads x 16 = 128 (edge_dim=7)\n  + LayerNorm + ELU\n• GAT2: 1 head -> 128 (edge_dim=7)\n  + LayerNorm\n• Residual Skip: x_proj(217->128)\n• Final Node Emb e_i in R^{22 x 128}", fc="#ECFEFF", ec="#0E7490")
    box(54, 11, 22.5, 32, "Unclipped Linear Heads & Loss",
        "• batting_head (128->64->1): Runs Z\n• bowling_head (128->64->1): Wkts Z\n• rating_head  (128->64->1): Impact Z\n• No Softplus (no neg Z floor)\n• Huber Loss (delta=0.75)\n  L = 1.0*L_run + 8.0*L_wkt + 0.5*L_rat\n• 3-Seed Ensemble Mean & Std (387k)", fc="#FFF1F2", ec="#BE123C")

    # Column 4: Stage 2 Strictly Isolated Selection
    box(80.5, 11, 18, 80, "Stage 2 Selection (MILP)",
        "STRICTLY POST-TRAINING\n(ZERO NEURAL GRADIENTS)\n\n1. Eligibility Pool Filters\n  • Setting A: Active Pool (36)\n  • Setting C: Inj/Retire Filt\n  • Setting B: Series Squad\n\n2. Player Match Equity R_i\n  0.5*(pred_r + 20*pred_w)\n  + 0.5*(rating * 20)\n\n3. Pairwise Synergy S_ij\n  cos(e_i,e_j) + 0.5*LHB\n  + 0.5*PaceSpin\n\n4. SciPy HiGHS MILP\n  McCormick Linearization\n  + BCCI Quotas:\n  -> 15-Man Squad (A & C)\n  -> 11-Man Playing XI (B)", fc="#FFFBEB", ec="#B45309")

    # Clean non-overlapping arrows
    arrow(23, 79, 27.5, 79)
    arrow(38.5, 67, 38.5, 61)
    arrow(38.5, 37, 38.5, 32)
    arrow(23, 49, 27.5, 22, "Pre-Match Ctx", color="#15803D", lx=24.8, ly=34)
    # Route H2H edges cleanly along bottom corridor y=4 -> up into GATCN bottom-left!
    ax.plot([23, 51.8, 51.8], [18, 4.5, 58], color="#A16207", lw=1.7, zorder=4)
    arrow(51.8, 58, 54, 58, "edge_attr (E x 7)", color="#A16207", lx=43, ly=4.8)
    arrow(49.5, 22, 54, 67, "Nodes [22x128]", color="#6D28D9", lx=51.4, ly=43)
    arrow(65.2, 49, 65.2, 43, "e_i [22x128]", color="#0E7490", lx=65.2, ly=46)
    arrow(76.5, 27, 80.5, 50, "R_i, e_i", color="#BE123C", lx=78.5, ly=39)

    plt.tight_layout()
    out = os.path.join(RDIR, "fig1_system_architecture_diagram.png")
    plt.savefig(out, dpi=220)
    plt.close()
    print("Saved", out)


def make_fig6_match_example_flow():
    """Visual concrete step-by-step trace of Match 1478904 (Virat Kohli vs Mitchell Starc)."""
    fig, ax = plt.subplots(figsize=(15, 5.8), dpi=220)
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

    def blk(x, y, w, h, title, body, fc="#F8FAFC", ec="#1E40AF"):
        ax.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.5,rounding_size=1.2", fc=fc, ec=ec, lw=1.5))
        ax.text(x + w / 2, y + h - 2.0, title, ha="center", va="top", fontsize=8.8, fontweight="bold", color=ec)
        ax.text(x + w / 2, y + h - 11.5, body, ha="center", va="top", fontsize=7.4, color="#0F172A", linespacing=1.30)

    ax.text(50, 97, "Concrete Worked Trace: Match 1478904 (India vs Australia ODI, 2025-10-19) — Virat Kohli & Mitchell Starc",
            ha="center", va="top", fontsize=12.5, fontweight="bold", color="#0B2545")

    blk(1.5, 10, 22.5, 79, "1. History Tensor x_seq\n[22 x 15 x 42]",
        "Virat Kohli (ba607b88)\nStrictly < 2025-10-19:\n• Last 15 matches (Hybrid:\n  recent all-fmt + ODI)\n• Latest 5 IPL 2025 runs:\n  62, 43, 54, 12, 43\n• Phase batting splits:\n  PP: 13–42r, Mid: 0–33r\n• has_batted=1, has_bowled=0\n• Scaled by Train RobustScaler\n• Concat Format Emb(1=ODI)\n  -> [22 x 15 x 74] -> GRU(160)", fc="#EFF6FF", ec="#1D4ED8")

    blk(26.5, 10, 22.5, 79, "2. Context + 3 Rankings\n[22 x 41] + Role Emb",
        "ASOF Ratings (2025-03-02):\n• pre_r_bat  = 1060.5 (±98.4)\n• pre_r_bowl = 1310.7 (±215.1)\n• pre_r_field = 950.0 (±150.0)\n• pre_vorp = +7.90, form=+0.24\n\nVenue & Opposition:\n• Perth Park Factor = 0.945\n• Opp Bowl Quality & Baselines\n\nMitchell Starc (3fb19989):\n• pre_r_bat = 729.9\n• pre_r_bowl = 1541.2\n-> Fused Node Vector [22x128]", fc="#F0FDF4", ec="#15803D")

    blk(51.5, 10, 23, 79, "3. ASOF Bipartite GATCN\n264 Directed Edges",
        "Team A <-> Team B ONLY\n(Teammates Blocked = 0.0):\n\nPrior H2H Edge (Kohli<-Starc):\n• h2h_balls = 681\n• h2h_runs = 508, wkts = 7\n• shrunk_sr = 75.7, wkt=0.338\n\nTop Attention Into Kohli:\n• NT Ellis (AUS):     0.1450\n• MA Starc (AUS):     0.1418\n• C Connolly (AUS):   0.1273\n• MP Kuhnemann (AUS): 0.1227\n• JR Hazlewood (AUS): 0.0967\n(Actual wicket: Starc caught!)", fc="#ECFEFF", ec="#0E7490")

    blk(77, 10, 21.5, 79, "4. Stage 1 Out & MILP\nPredictions -> Selection",
        "Linear Heads (Exp 6 Seed 42):\n• Kohli Predicted:\n  30.52 runs | -0.01 wkts\n• Starc Predicted:\n  7.77 runs | 0.86 wkts\n  (Actual Starc: 0r, 1 wkt!)\n\nStage 2 Post-Training MILP:\n• Combine R_i + BCCI rules\n  + Synergy S_ij (or 0)\n• Optimize 15-Man Squad\n  (Settings A & C) OR\n  11-Man XI (Setting B)\n• 130 India Matches:\n  ODI XI Agreement: 83.9%\n  Overall Role-MILP: 70.8%", fc="#FFFBEB", ec="#B45309")

    for x_a in [24.2, 49.2, 74.7]:
        ax.annotate("", xy=(x_a + 2.1, 50), xytext=(x_a, 50), arrowprops=dict(arrowstyle="-|>", color="#334155", lw=2.0, mutation_scale=14))

    plt.tight_layout()
    out = os.path.join(RDIR, "fig6_tensor_flow_match1478904.png")
    plt.savefig(out, dpi=220)
    plt.close()
    print("Saved", out)


def make_fig2_training_curves():
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.2), dpi=200)
    runs = [
        ("FINAL_EXP6_seed_42", "Exp 6 (Seed 42)", "#1D4ED8", "-"),
        ("FINAL_EXP6_seed_101", "Exp 6 (Seed 101)", "#0F766E", "--"),
        ("FINAL_EXP6_seed_2026", "Exp 6 (Seed 2026)", "#7C3AED", ":"),
        ("FINAL_E6_0_baseline_test", "E6.0 Clean Baseline", "#64748B", "-."),
    ]
    data = {}
    for eid, *_ in runs:
        with open(os.path.join(RDIR, f"{eid}.json")) as f:
            data[eid] = json.load(f)

    # Panel A: Val Runs MAE
    ax = axes[0, 0]
    for eid, lbl, col, ls in runs:
        h = data[eid]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_runs_mae"] for x in h], label=lbl, color=col, linestyle=ls, linewidth=2)
    ax.set_title("Validation Runs MAE Across Training Epochs (2023 Val)", fontweight="bold")
    ax.set_xlabel("Epoch"); ax.set_ylabel("Runs MAE (Lower = Better)"); ax.legend(fontsize=8)

    # Panel B: Val Wickets MAE
    ax = axes[0, 1]
    for eid, lbl, col, ls in runs:
        h = data[eid]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_wkts_mae"] for x in h], label=lbl, color=col, linestyle=ls, linewidth=2)
    ax.set_title("Validation Wickets MAE Across Training Epochs (2023 Val)", fontweight="bold")
    ax.set_xlabel("Epoch"); ax.set_ylabel("Wickets MAE (Lower = Better)"); ax.legend(fontsize=8)

    # Panel C: Train vs Val Huber Loss (Exp 6 3 seeds)
    ax = axes[1, 0]
    for eid, lbl, col, ls in runs[:3]:
        h = data[eid]["history"]
        ep = [x["epoch"] for x in h]
        ax.plot(ep, [x["train_loss"] for x in h], label=f"{lbl} Train", color=col, linestyle="-", alpha=0.55, linewidth=1.6)
        ax.plot(ep, [x["val_loss"] for x in h], label=f"{lbl} Val", color=col, linestyle="--", linewidth=2)
    ax.set_title("Train vs Validation Huber Loss (Exp 6 Convergence)", fontweight="bold")
    ax.set_xlabel("Epoch"); ax.set_ylabel("Weighted Huber Loss"); ax.legend(fontsize=7.2, ncol=2)

    # Panel D: Val NDCG@11 Ranking Quality
    ax = axes[1, 1]
    for eid, lbl, col, ls in runs:
        h = data[eid]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_ndcg11"] for x in h], label=lbl, color=col, linestyle=ls, linewidth=2)
    ax.set_title("Validation Per-Match Ranking NDCG@11 Across Epochs", fontweight="bold")
    ax.set_xlabel("Epoch"); ax.set_ylabel("Match NDCG@11 (Higher = Better)"); ax.legend(fontsize=8)

    plt.tight_layout()
    out = os.path.join(RDIR, "fig2_training_validation_curves.png")
    plt.savefig(out, dpi=200)
    plt.close()
    print("Saved", out)


def make_fig3_ablations_and_tuning():
    with open(os.path.join(RDIR, "ablation_features_summary.json")) as f: af = json.load(f)
    with open(os.path.join(RDIR, "ablation_h2h_losses_summary.json")) as f: al = json.load(f)
    with open(os.path.join(RDIR, "tuning_summary.json")) as f: ts = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.2), dpi=200)

    # Left: Feature & Loss Ablation Ladder
    items = [
        ("E6.0\nBase15", af["E6_0_baseline_15"]["val_overall"]),
        ("E6.1\n+Ratings", af["E6_1_plus_ratings_ctx"]["val_overall"]),
        ("E6.2\n+Seq42", af["E6_2_plus_seq42_phases"]["val_overall"]),
        ("E6.3b\n+L15Hyb", af["E6_3b_seq15_hybrid"]["val_overall"]),
        ("E6.4\n+ASOF H2H", al["E6_4_h2h_clean"]["val_overall"]),
        ("E6.5b\nHuber", al["E6_5b_huber_fixed"]["val_overall"]),
        ("E6.5c\nRobust", al["E6_5c_robust_scaler"]["val_overall"]),
    ]
    x = np.arange(len(items))
    ndcg = [m[1]["match_ndcg_at_11"] for m in items]
    spr = [m[1]["match_rank_spearman"] for m in items]
    w = 0.36
    b1 = axes[0].bar(x - w/2, ndcg, w, label="Match NDCG@11", color="#0F766E")
    b2 = axes[0].bar(x + w/2, [0.4 + s for s in spr], w, label="0.40 + Rank Spearman", color="#2563EB")
    axes[0].set_xticks(x); axes[0].set_xticklabels([m[0] for m in items], fontsize=8.5)
    axes[0].set_ylim(0.54, 0.66); axes[0].set_title("Controlled Feature & Loss Ablation (2023 Validation)", fontweight="bold")
    axes[0].legend(fontsize=8)
    for b in b1: axes[0].text(b.get_x()+b.get_width()/2, b.get_height()+0.002, f"{b.get_height():.3f}", ha="center", fontsize=7.2)
    for b, s in zip(b2, spr): axes[0].text(b.get_x()+b.get_width()/2, b.get_height()+0.002, f"{s:.3f}", ha="center", fontsize=7.2)

    # Right: Staged Hyperparameter Tuning T1..T7
    tk = list(ts["results"].keys())
    scores = [ts["results"][k]["composite_score"] for k in tk]
    wkts_mae = [ts["results"][k]["val_overall"]["wkts_mae"] for k in tk]
    short = [k.replace("_fixed", "").replace("_drop010", "\ndrop.1").replace("_drop01", "\ndrop.1").replace("_", "\n", 1) for k in tk]
    xt = np.arange(len(tk))
    cols = ["#7C3AED" if k == ts["best_eid"] else "#94A3B8" for k in tk]
    bars = axes[1].bar(xt, scores, width=0.52, color=cols)
    axes[1].set_xticks(xt); axes[1].set_xticklabels(short, fontsize=7.8)
    axes[1].set_ylim(1.220, 1.240)
    axes[1].set_ylabel("Composite Val Score (Lower = Better)")
    axes[1].set_title("Staged Hyperparameter Sweep T1–T7 (Winner: T6_cap160_8heads)", fontweight="bold")
    for b, wm in zip(bars, wkts_mae):
        axes[1].text(b.get_x()+b.get_width()/2, b.get_height()+0.0004, f"{b.get_height():.4f}\n(w:{wm:.3f})", ha="center", fontsize=7.2)

    plt.tight_layout()
    out = os.path.join(RDIR, "fig3_ablation_and_tuning_charts.png")
    plt.savefig(out, dpi=200)
    plt.close()
    print("Saved", out)


def make_fig4_test_and_subgroups():
    with open(os.path.join(RDIR, "final_exp6_evaluation.json")) as f: fe = json.load(f)
    with open(os.path.join(RDIR, "rolling_validation_summary.json")) as f: rv = json.load(f)

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=200)
    fmts = ["Test", "ODI", "T20", "Overall"]
    x = np.arange(len(fmts)); w = 0.36

    # Panel A: Runs MAE & +-10r Tolerance
    b_mae = [fe["baseline_e6_0_test"][k]["runs_mae"] for k in fmts]
    e_mae = [fe["final_exp6_3seed_ensemble_test"][k]["runs_mae"] for k in fmts]
    p1 = axes[0].bar(x - w/2, b_mae, w, label="E6.0 Clean Baseline", color="#94A3B8")
    p2 = axes[0].bar(x + w/2, e_mae, w, label="Exp 6 Ensemble", color="#1D4ED8")
    axes[0].set_xticks(x); axes[0].set_xticklabels(fmts); axes[0].set_ylim(0, 33)
    axes[0].set_ylabel("Runs MAE (Lower = Better)"); axes[0].set_title("2024–2026 Test Runs MAE by Format", fontweight="bold")
    axes[0].legend(fontsize=8)
    for b in p1: axes[0].text(b.get_x()+b.get_width()/2, b.get_height()+0.5, f"{b.get_height():.2f}", ha="center", fontsize=7.5)
    for b in p2: axes[0].text(b.get_x()+b.get_width()/2, b.get_height()+0.5, f"{b.get_height():.2f}", ha="center", fontsize=7.5, fontweight="bold")

    # Panel B: Match NDCG@11 & Top-11 Overlap across formats
    b_nd = [fe["baseline_e6_0_test"][k]["match_ndcg_at_11"] for k in fmts]
    e_nd = [fe["final_exp6_3seed_ensemble_test"][k]["match_ndcg_at_11"] for k in fmts]
    p3 = axes[1].bar(x - w/2, b_nd, w, label="E6.0 Baseline", color="#CBD5E1")
    p4 = axes[1].bar(x + w/2, e_nd, w, label="Exp 6 Ensemble", color="#0F766E")
    axes[1].set_xticks(x); axes[1].set_xticklabels(fmts); axes[1].set_ylim(0.45, 0.76)
    axes[1].set_ylabel("Per-Match NDCG@11 (Higher = Better)"); axes[1].set_title("2024–2026 Ranking NDCG@11 by Format", fontweight="bold")
    axes[1].legend(fontsize=8)
    for b in p3: axes[1].text(b.get_x()+b.get_width()/2, b.get_height()+0.005, f"{b.get_height():.3f}", ha="center", fontsize=7.5)
    for b in p4: axes[1].text(b.get_x()+b.get_width()/2, b.get_height()+0.005, f"{b.get_height():.3f}", ha="center", fontsize=7.5, fontweight="bold")

    # Panel C: Experience Subgroups + Layoffs
    sg = fe["player_group_generalization"]
    skeys = [("exp_high_20plus", "20+ Hist\n(26.2k)"), ("exp_mid_5_to_19", "5-19 Hist\n(14.7k)"), ("exp_low_1_to_4", "1-4 Hist\n(7.7k)"), ("debutant_0_hist", "Debut\n(2.0k)"), ("layoff_90plus_days", "90+d Gap\n(7.0k)")]
    xs = np.arange(len(skeys))
    s_rmae = [sg[k[0]]["runs_mae"] for k in skeys]
    s_wmae = [sg[k[0]]["wkts_mae"] * 10.0 for k in skeys]
    p5 = axes[2].bar(xs - w/2, s_rmae, w, label="Runs MAE", color="#7C3AED")
    p6 = axes[2].bar(xs + w/2, s_wmae, w, label="10 x Wkts MAE", color="#EA580C")
    axes[2].set_xticks(xs); axes[2].set_xticklabels([k[1] for k in skeys], fontsize=7.8)
    axes[2].set_ylim(0, 16); axes[2].set_title("Subgroup Error & Layoff Generalization", fontweight="bold")
    axes[2].legend(fontsize=8)
    for b in p5: axes[2].text(b.get_x()+b.get_width()/2, b.get_height()+0.3, f"{b.get_height():.1f}", ha="center", fontsize=7.2)
    for b in p6: axes[2].text(b.get_x()+b.get_width()/2, b.get_height()+0.3, f"{b.get_height()/10:.2f}w", ha="center", fontsize=7.2)

    plt.tight_layout()
    out = os.path.join(RDIR, "fig4_test_format_and_subgroups.png")
    plt.savefig(out, dpi=200)
    plt.close()
    print("Saved", out)


def make_fig5_match1478904_and_stage2():
    with open(os.path.join(RDIR, "final_exp6_evaluation.json")) as f: fe = json.load(f)
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 4.9), dpi=200)

    # Left: Match 1478904 Incoming Attention into V Kohli (Exp 3 Complete vs Exp 6 Bipartite)
    opps = ["NT Ellis\n(AUS)", "MA Starc\n(AUS)", "C Connolly\n(AUS)", "MP Kuhnemann\n(AUS)", "JR Hazlewood\n(AUS)", "W Sundar\n(IND Teammate)", "AR Patel\n(IND Teammate)"]
    exp3_a = [0.0841, 0.0465, 0.0777, 0.0618, 0.0806, 0.1065, 0.1051]
    exp6_a = [0.1450, 0.1418, 0.1273, 0.1227, 0.0967, 0.0000, 0.0000]
    y = np.arange(len(opps))[::-1]
    h = 0.36
    axes[0].barh(y - h/2, exp3_a, h, label="Exp 3 Complete Graph (Teammate Leakage)", color="#94A3B8")
    axes[0].barh(y + h/2, exp6_a, h, label="Exp 6 Bipartite + H2H Edges (Opponents Only)", color="#0E7490")
    axes[0].set_yticks(y); axes[0].set_yticklabels(opps, fontsize=8.2)
    axes[0].set_xlim(0, 0.18); axes[0].set_xlabel("Mean GAT1 Attention Weight (α_ij) Into Virat Kohli")
    axes[0].set_title("Match 1478904 GAT1 Attention: Exp 3 vs Exp 6 Bipartite", fontweight="bold")
    axes[0].legend(fontsize=7.6, loc="center right")
    for yi, v in zip(y, exp6_a):
        axes[0].text(v + 0.003, yi + h/2, f"{v:.4f}" if v > 0 else "0.0000 (Blocked)", va="center", fontsize=7.5, fontweight="bold")

    # Right: Stage 2 130 India Matches
    sb = fe["stage2_selection_benchmark"]
    cats = ["Set A\n15-Squad", "Set C\n15-Squad (Inj)", "Set B\nTop-11 Unc.", "Set B\nRole-MILP (0)", "Set B\nMILP+Syn (.35)"]
    ov_vals = [sb["overall"]["set_a_mean"], sb["overall"]["set_c_mean"], sb["overall"]["set_b_topk_mean"], sb["overall"]["set_b_nosyn_mean"], sb["overall"]["set_b_syn_mean"]]
    odi_vals = [sb["by_format"]["ODI"]["set_a_mean"], sb["by_format"]["ODI"]["set_c_mean"], sb["by_format"]["ODI"]["set_b_topk"], sb["by_format"]["ODI"]["set_b_nosyn"], sb["by_format"]["ODI"]["set_b_syn_mean"]]
    test_vals = [sb["by_format"]["Test"]["set_a_mean"], sb["by_format"]["Test"]["set_c_mean"], sb["by_format"]["Test"]["set_b_topk"], sb["by_format"]["Test"]["set_b_nosyn"], sb["by_format"]["Test"]["set_b_syn_mean"]]
    x = np.arange(len(cats)); w = 0.25
    b1 = axes[1].bar(x - w, test_vals, w, label="Test (N=27)", color="#B45309")
    b2 = axes[1].bar(x, odi_vals, w, label="ODI (N=26)", color="#1D4ED8")
    b3 = axes[1].bar(x + w, ov_vals, w, label="Overall (N=130)", color="#0F766E")
    axes[1].set_xticks(x); axes[1].set_xticklabels(cats, fontsize=8)
    axes[1].set_ylim(0, 96); axes[1].set_ylabel("Real India Squad / XI Agreement (%)")
    axes[1].set_title("Stage 2 India Selection Benchmark (130 Matches, 2024–2026)", fontweight="bold")
    axes[1].legend(fontsize=8)
    for b in b2: axes[1].text(b.get_x()+b.get_width()/2, b.get_height()+1, f"{b.get_height():.1f}%", ha="center", fontsize=6.8)
    for b in b3: axes[1].text(b.get_x()+b.get_width()/2, b.get_height()+1, f"{b.get_height():.1f}%", ha="center", fontsize=6.8, fontweight="bold")

    plt.tight_layout()
    out = os.path.join(RDIR, "fig5_match1478904_attention_and_stage2.png")
    plt.savefig(out, dpi=200)
    plt.close()
    print("Saved", out)


if __name__ == "__main__":
    make_fig1_architecture()
    make_fig2_training_curves()
    make_fig3_ablations_and_tuning()
    make_fig4_test_and_subgroups()
    make_fig5_match1478904_and_stage2()
    make_fig6_match_example_flow()
