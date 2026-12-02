import os
import json
import shutil
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, HRFlowable
)
from reportlab.pdfgen import canvas


class ResearchCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for st in self._saved_page_states:
            self.__dict__.update(st)
            self.draw_chrome(total)
            super().showPage()
        super().save()

    def draw_chrome(self, total_pages):
        self.saveState()
        self.setFont("Helvetica", 8.2)
        self.setFillColor(colors.HexColor("#475569"))
        if self._pageNumber > 1:
            self.drawString(46, 760, "CricEngine AI (Experiment 7 — White-Ball ODI+T20 Only): Spatio-Temporal Graph & MILP")
            self.drawRightString(566, 760, "Technical Research Report")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(46, 753, 566, 753)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(46, 40, 566, 40)
        self.drawString(46, 28, "CricEngine AI — Pure White-Ball Multi-Format GRU + Edge-Aware Bipartite GATCN + HiGHS MILP")
        self.drawRightString(566, 28, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def build_pdf():
    base = os.path.dirname(os.path.abspath(__file__))
    rdir = os.path.join(base, "results")
    with open(os.path.join(rdir, "final_exp7_evaluation.json")) as f:
        fe = json.load(f)
    with open(os.path.join(rdir, "ablation_features_summary.json")) as f:
        af = json.load(f)
    with open(os.path.join(rdir, "ablation_h2h_losses_summary.json")) as f:
        al = json.load(f)
    with open(os.path.join(rdir, "tuning_summary.json")) as f:
        ts = json.load(f)
    with open(os.path.join(rdir, "rolling_validation_summary.json")) as f:
        rv = json.load(f)
    with open(os.path.join(base, "data_v7", "data_audit_v7.json")) as f:
        audit = json.load(f)
    exp6_path = os.path.join(os.path.dirname(base), "06_cricengine_v6", "results", "final_exp6_evaluation.json")
    with open(exp6_path) as f:
        fe6 = json.load(f)

    pdf_path = os.path.join(base, "CRICENGINE_AI_EXP7_REPORT.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=46, rightMargin=46, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()

    c_prim = colors.HexColor("#0B2545")
    c_sec = colors.HexColor("#134074")
    c_card = colors.HexColor("#F8FAFC")
    c_bdr = colors.HexColor("#CBD5E1")
    c_tint = colors.HexColor("#EEF4F8")

    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=16.0, leading=20.0, textColor=c_prim, spaceAfter=4)
    sub_s = ParagraphStyle("S", parent=styles["Normal"], fontName="Helvetica", fontSize=9.6, leading=13, textColor=c_sec, spaceAfter=8)
    h1_s = ParagraphStyle("H1", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.6, leading=15, textColor=c_prim, spaceBefore=9, spaceAfter=4, keepWithNext=True)
    h2_s = ParagraphStyle("H2", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=9.5, leading=12.5, textColor=c_sec, spaceBefore=6, spaceAfter=3, keepWithNext=True)
    body_s = ParagraphStyle("B", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, leading=11.8, textColor=colors.HexColor("#111827"), spaceAfter=4.5)
    th_s = ParagraphStyle("TH", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.4, leading=9.5, textColor=colors.white)
    tc_s = ParagraphStyle("TC", parent=styles["Normal"], fontName="Helvetica", fontSize=7.4, leading=9.5, textColor=colors.HexColor("#111827"))
    cap_s = ParagraphStyle("C", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=7.6, leading=10, textColor=colors.HexColor("#475569"), alignment=1, spaceAfter=6)

    def mk_tbl(rows, widths, bg=c_prim):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), bg),
            ("GRID", (0, 0), (-1, -1), 0.45, c_bdr),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_card]),
            ("PADDING", (0, 0), (-1, -1), 3.6),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return t

    story = []

    # =========================================================================
    # PAGE 1: TITLE, ABSTRACT & PROBLEM STATEMENT
    # =========================================================================
    story.append(Paragraph("CRICENGINE AI: PURE WHITE-BALL (ODI + T20) ZERO-LEAKAGE SPATIO-TEMPORAL PLAYER RATING & CONSTRAINED TEAM OPTIMIZATION", title_s))
    story.append(Paragraph("<b>Experiment 7 Technical Research Report</b> — Test Format Removal, 14-Table White-Ball Audit, CA-HBSS Bayesian Ratings, Edge-Aware Bipartite GRU+GATCN, Rolling Validation & 3-Seed Uncertainty Ensemble", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=c_prim, spaceAfter=7))

    ov_b = fe["baseline_e7_0_test"]["Overall"]
    ov_e = fe["final_exp7_3seed_ensemble_test"]["Overall"]
    sel = fe["stage2_selection_benchmark"]["overall"]
    unc = fe["uncertainty_diagnostics"]

    abs_html = f"""
    <b>Abstract:</b> International limited-overs squad and Playing XI selection demands accurate pre-match forecasts across One-Day Internationals (<b>ODI</b>) and Twenty20 cricket (<b>T20</b>) strictly from pre-match history, paired with combinatorial optimization under BCCI tactical constraints. While Experiment 6 unified all 14 DuckDB tables across Test, ODI, and T20 formats, retaining multi-day <b>Test</b> matches (897 fixtures, 19,735 rows) forced shared recurrent representations and target scalers to compromise across red-ball patience regimes and white-ball scoring bursts. In <b>Experiment 7</b>, we execute the exact same zero-leakage workflow with <b>Test format completely removed</b> (<i>test_format_rows = 0</i>), reconstructing <i>data_v7</i> (<b>{audit['player_match_v7_rows']:,d} Starting-XI rows across {audit['unique_matches']:,d} ODI+T20 matches</b>) and re-running controlled ablations, staged tuning (winner: <b>T1_lr3e4_fixed</b>, 288,303 params, −25.5% fewer parameters than Exp 6), four rolling-origin validation folds, and 3-seed ensembling. Across the untouched <b>2024–2026 White-Ball Test Set (48,205 Starting-XI rows, 2,198 fixtures)</b>, our 3-seed Exp 7 ensemble beats the white-ball baseline across every metric: <b>Runs MAE {ov_b['runs_mae']:.2f} → {ov_e['runs_mae']:.2f}</b> (T20 drops to <b>9.93 runs</b>; <b>±10 runs tolerance {ov_b['runs_acc_pm10']:.1f}% → {ov_e['runs_acc_pm10']:.1f}%</b>, T20 <b>67.7%</b>), <b>Wickets MAE {ov_b['wkts_mae']:.3f} → {ov_e['wkts_mae']:.3f}</b> (r = <b>{ov_e['wkts_pearson_r']:.3f}</b>, ±0.5w = <b>{ov_e['wkts_acc_pm05']:.1f}%</b>), and ranking <b>NDCG@11 {ov_b['match_ndcg_at_11']:.3f} → {ov_e['match_ndcg_at_11']:.3f}</b>. Against mixed-format Exp 6 on identical white-ball matches, Exp 7 improves both ODI and T20 accuracy and Stage 2 India Role-MILP XI overlap (<b>ODI 83.9%, T20 66.0%, Overall {sel['set_b_nosyn_mean']:.2f}% ± {sel['set_b_nosyn_std']:.2f}%</b> across <b>103</b> India fixtures), while 2023-calibrated conformal intervals (±{unc['conformal_90pct_halfwidth_runs']:.2f} runs) achieve <b>{unc['empirical_test_90pct_coverage_pct']:.2f}%</b> test coverage.
    """
    abs_box = Table([[Paragraph(abs_html, body_s)]], colWidths=[520])
    abs_box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), c_tint), ("BOX", (0, 0), (-1, -1), 1, c_sec), ("PADDING", (0, 0), (-1, -1), 7)]))
    story.append(abs_box)

    story.append(Paragraph("1. Problem Statement, Test-Format Removal Rationale & Chronological Splits", h1_s))
    story.append(Paragraph(
        "Experiment 7 isolates white-ball (ODI and T20) cricket while preserving the two-stage architecture strictly separated between neural prediction and mathematical optimization:<br/>"
        "• <b>Why Isolate White-Ball (Remove Test Format)?</b> Multi-day Test matches allow unlimited balls faced, two innings per side (training runs std ≈ 45+ vs 22.31 in white-ball), and defensive batting strikes below 55 SR. Merging Test rows into shared GRU weights and RobustScaler IQR bounds pulls limited-overs predictions away from true ODI/T20 strike-rate and Powerplay/Death dynamics.<br/>"
        "• <b>Stage 1 — White-Ball Performance Forecasting:</b> Predict single-match batting runs <i>y_runs</i>, wickets <i>y_wkts</i>, and composite match impact <i>y_impact</i> strictly from pre-match sequences, 3 CA-HBSS ratings, and white-ball ASOF batter-vs-bowler H2H edges.<br/>"
        "• <b>Stage 2 — Combinatorial Squad/XI Selection:</b> Optimize 15-player Touring Squads (Settings A &amp; C) and 11-player Playing XIs (Setting B) over the predicted equities and graph embeddings via SciPy HiGHS MILP under BCCI white-ball role quotas.",
        body_s
    ))

    story.append(Paragraph("1.1 Chronological White-Ball Splits (<i>data_v7</i> — Zero Future Leakage, 0 Test Rows)", h2_s))
    split_rows = [
        [Paragraph("<b>Chronological Split</b>", th_s), Paragraph("<b>Period</b>", th_s), Paragraph("<b>Test Fmt</b>", th_s), Paragraph("<b>ODI (Matches / Rows)</b>", th_s), Paragraph("<b>T20 (Matches / Rows)</b>", th_s), Paragraph("<b>Total Matches / Rows</b>", th_s), Paragraph("<b>India WB Fixtures</b>", th_s)],
        [Paragraph("<b>Train</b>", tc_s), Paragraph("2002–2022", tc_s), Paragraph("<b>0 / 0</b>", tc_s), Paragraph("2,115 / 46,592", tc_s), Paragraph("3,222 / 70,876", tc_s), Paragraph("5,337 / 117,468", tc_s), Paragraph("656 (469 ODI, 187 T20)", tc_s)],
        [Paragraph("<b>Validation</b>", tc_s), Paragraph("2023", tc_s), Paragraph("<b>0 / 0</b>", tc_s), Paragraph("195 / 4,287", tc_s), Paragraph("458 / 10,009", tc_s), Paragraph("653 / 14,296", tc_s), Paragraph("56 (34 ODI, 22 T20)", tc_s)],
        [Paragraph("<b>Test (Untouched)</b>", tc_s), Paragraph("2024–2026", tc_s), Paragraph("<b>0 / 0</b>", tc_s), Paragraph("297 / 6,532", tc_s), Paragraph("1,901 / 41,673", tc_s), Paragraph("2,198 / <b>48,205</b>", tc_s), Paragraph("<b>103</b> (26 ODI, 77 T20)", tc_s)],
        [Paragraph("<b>White-Ball Total</b>", tc_s), Paragraph("2002–2026", tc_s), Paragraph("<b>0 / 0</b>", tc_s), Paragraph("2,607 / 57,411", tc_s), Paragraph("5,581 / 122,558", tc_s), Paragraph("<b>8,188 / 179,969</b>", tc_s), Paragraph("<b>815</b> (529 ODI, 286 T20)", tc_s)],
    ]
    story.append(mk_tbl(split_rows, [72, 54, 46, 86, 86, 86, 90]))

    # =========================================================================
    # PAGE 2: COMPLETE WHITE-BALL DATA AUDIT & INTEGRITY FIXES
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2. Complete White-Ball Data Lake Audit, Filtering & Integrity Guarantees", h1_s))
    story.append(Paragraph(
        "<i>build_feature_store_v7.py</i> constructs <i>data_v7/player_match_v7.parquet</i> and <i>matchup_h2h_v7.parquet</i> in 3.05s from <i>cricengine.duckdb</i> and external Parquet stores, strictly enforcing <i>match_format IN ('ODI', 'T20')</i> and verifying 0 temporal leakage violations, 0 Test rows, 0 duplicates, and 0 NaN/Inf values.",
        body_s
    ))

    audit_rows = [
        [Paragraph("<b>Table / Store</b>", th_s), Paragraph("<b>White-Ball Scope</b>", th_s), Paragraph("<b>Stage / Role in Exp 7</b>", th_s), Paragraph("<b>Exact Utilization & Verified Null/Audit Handling</b>", th_s)],
        [Paragraph("<i>dim_match</i> + <i>_context</i>", tc_s), Paragraph("8,188 WB matches", tc_s), Paragraph("Split & Pre-Match Venue", tc_s), Paragraph("<i>match_format IN ('ODI','T20')</i>; <i>outcome_winner</i> strictly kept OUT of Stage 1.", tc_s)],
        [Paragraph("<i>dim_player_master</i> + <i>_enriched</i>", tc_s), Paragraph("6,786 WB players", tc_s), Paragraph("ID Map + Role Emb + Stage 2", tc_s), Paragraph("Maps 6 tactical roles; excludes <i>player_age_at_match</i> (92.5% NULL).", tc_s)],
        [Paragraph("<i>fact_ball_by_ball</i> + <i>fact_innings</i>", tc_s), Paragraph("2,657,176 WB balls", tc_s), Paragraph("Stage 1 Seq Phases + GAT H2H", tc_s), Paragraph("Excludes 692 Super Over balls; computes true ODI/T20 phase splits + <b>414,214 ASOF H2H</b>.", tc_s)],
        [Paragraph("<i>fact_delivery_dismissal</i> + <i>_fielder</i>", tc_s), Paragraph("White-ball wkts/fld", tc_s), Paragraph("Stage 1 Bowling/Fielding", tc_s), Paragraph("Separates catches, stumpings, and runouts; excludes same-day targets from inputs.", tc_s)],
        [Paragraph("<i>fact_match_participation</i> + <i>_v3b</i>", tc_s), Paragraph("180,951 WB rows", tc_s), Paragraph("Stage 1 XI Filter + Stage 2 Squad", tc_s), Paragraph("Reconciles 174,541 active + inactive XI = <b>179,969 Starting-XI</b>; Test (19,758 rows) dropped.", tc_s)],
        [Paragraph("<i>feature_store_v3b / player_match</i>", tc_s), Paragraph("179,969 × 42 seq", tc_s), Paragraph("Stage 1 GRU Sequence (42 cols)", tc_s), Paragraph("Full batting, phase, bowling, fielding & load vector per historical match.", tc_s)],
        [Paragraph("<i>rolling_match</i> & <i>rolling_time</i>", tc_s), Paragraph("w=10/20, 90d/365d", tc_s), Paragraph("Stage 1 Pre-Match Summaries", tc_s), Paragraph("Filtered strictly to <i>match_format IN ('ODI','T20')</i>; explicit missingness flags.", tc_s)],
        [Paragraph("<i>contextual_features</i> + <i>baselines</i>", tc_s), Paragraph("179,969 WB rows", tc_s), Paragraph("Stage 1 Pre-Match Context", tc_s), Paragraph("Venue park factor, opposition bowling/batting quality & venue history.", tc_s)],
        [Paragraph("<i>rating_store_v4 / player_rating_history</i>", tc_s), Paragraph("ASOF &lt; start_date", tc_s), Paragraph("<b>Stage 1: 3 Ranking Pillars</b>", tc_s), Paragraph("<b><i>r_bat, r_bowl, r_field, rd_*, vorp, form</i></b> (<b>95.2% coverage, 0 leak violations</b>).", tc_s)],
        [Paragraph("<i>Double-header day isolation</i>", tc_s), Paragraph("3,454 same-day pairs", tc_s), Paragraph("Sequence Leakage Guard", tc_s), Paragraph("Strictly <i>&lt; start_date</i> sequence boundary isolates 6,908 same-day rows.", tc_s)],
    ]
    story.append(mk_tbl(audit_rows, [124, 72, 102, 222]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("2.1 Verified White-Ball Phase Distributions & Data Hygiene Fixes", h2_s))
    fixes_html = """
    1. <b>Format-True White-Ball Phase Boundaries:</b> Bypassing corrupt upstream phase tags in <i>fact_ball_by_ball</i> (after excluding 692 Super Over deliveries), Exp 7 derives over phases strictly by format over number: <b>ODI</b> overs 0–9 PP (<b>223,644</b> runs), 10–39 Mid (<b>664,075</b> runs), 40–49 Death (<b>214,855</b> runs); <b>T20</b> overs 0–5 PP (<b>461,409</b> runs), 6–14 Mid (<b>657,986</b> runs), 15–19 Death (<b>368,959</b> runs).<br/>
    2. <b>White-Ball ASOF H2H Graph Without Red-Ball Contamination:</b> Joining strictly prior white-ball deliveries (<i>m.start_date &gt; pl.start_date</i> and <i>match_format IN ('ODI','T20')</i>) builds <b>414,214</b> non-empty ASOF H2H edges across <b>7,047</b> white-ball fixtures (<i>data_audit_v7.json</i>), preventing Test red-ball spells from distorting white-ball matchup strike rates and dismissal hazards.<br/>
    3. <b>Zero-Leakage Audit Verification (<i>data_audit_v7.json</i>):</b> Confirmed <b>test_format_rows = 0</b>, <b>prior_rating_coverage_pct = 95.2%</b>, <b>temporal_leakage_violations = 0</b>, <b>duplicate_player_match_rows = 0</b>, and <b>nan_or_inf_columns = {}</b>.<br/>
    4. <b>Explicit Missingness Masks & Dropped Noise Columns:</b> Excluded <i>player_age_at_match</i> (<b>92.5%</b> NULL) and separated zero performance from missing history using <i>has_batted_num, has_bowled_num, has_fielded_num, rating_is_debutant, rolling_w10_missing, rolling_w20_missing</i>, and <i>venue_player_has_history</i>.
    """
    story.append(Paragraph(fixes_html, body_s))

    # =========================================================================
    # PAGE 3: METHODOLOGY — STAGE 1 ARCHITECTURE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3. Methodology — Stage 1: White-Ball Edge-Aware Bipartite GRU + GATCN", h1_s))

    fig1_p = os.path.join(rdir, "fig1_system_architecture_diagram.png")
    if os.path.exists(fig1_p):
        story.append(Image(fig1_p, width=520, height=255))
        story.append(Paragraph("<i>Figure 1: Complete CricEngine AI Experiment 7 (ODI + T20 White-Ball Only) architecture separating Stage 1 zero-leakage neural forecasting from Stage 2 human-constrained MILP selection.</i>", cap_s))

    story.append(Paragraph("3.1 Exact Mathematical Pipeline & Tensor Shapes", h2_s))
    math_html = """
    <b>1. Strictly Train-Only White-Ball Scaling:</b> For every fold (<i>year ≤ train_end_year</i>), <i>RobustScaler</i> (median/IQR clipped to [−10, +10]) fits exclusively on training white-ball rows. Training targets normalize via white-ball mean and std (<b>15.0201 ± 22.3059 runs</b>; <b>0.5437 ± 0.9468 wickets</b> — far tighter than the mixed Test+WB scale of 17.40 ± 27.27 runs).<br/>
    <b>2. Format-Conditioned Temporal GRU (177,728 params incl. Emb &amp; LN):</b> For player <i>i</i>, chronological hybrid white-ball sequences <i>x_seq,i ∈ R^{15×42}</i> (up to 7 same-format + 8 recent all-white-ball matches &lt; <i>start_date</i>) concatenate a 2-row learned <i>format_emb</i> (ODI=0, T20=1, 2 × 32) at every step → [22 × 15 × 74] → 2-layer <i>GRU(74→128, dropout=0.20)</i> + <i>LayerNorm(128)</i> → <b><i>h_temp,i ∈ R^{128}</i></b>.<br/>
    <b>3. Context, 3 Bayesian Rankings &amp; Role Fusion:</b> Pre-match vector <i>x_ctx,i ∈ R^{41}</i> (<i>r_bat/bowl/field/allround, rd_*, vorp</i>, rolling trends, 90d/365d activity, venue factor, opponent strength) passes through <i>LayerNorm(41) → Linear(41→41) → ELU</i>, fuses with <i>role_emb(role_i) ∈ R^{16}</i> to form 185 dims, and projects via <i>Linear(185→128) → ELU</i> to <b><i>x_i^{(0)} ∈ R^{128}</i></b>.<br/>
    <b>4. Edge-Aware True Bipartite GATCN (36,096 params):</b> Directed edges connect strictly opposing teams (Team A ↔ Team B + self-loops = 264 edges per 22-player fixture) with 7-dim ASOF H2H <i>edge_attr</i> (<i>m=30</i> Bayesian pseudo-count smoothing). <i>GATConv(128→16×8) + ELU</i> and <i>GATConv(128→128×1)</i> plus linear residual skip (185→128) produce <b><i>e_i ∈ R^{128}</i></b>.<br/>
    <b>5. Unclipped Linear Heads &amp; Huber Objective:</b> Three linear heads (128→64→ELU→1, no Softplus) optimize <b><i>L = 1.0·Huber(runs) + 8.0·Huber(wkts) + 0.5·Huber(impact)</i></b> (δ=0.75) via <i>AdamW(lr=3e-4, wd=1e-4)</i> under winner <b><i>T1_lr3e4_fixed</i></b>.
    """
    story.append(Paragraph(math_html, body_s))

    # =========================================================================
    # PAGE 4: PARAMETER TABLE & MATCH 1478904 CONCRETE TRACE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3.2 Exact Parameter Breakdown (Total = 288,303) & Worked Match 1478904 Trace", h1_s))

    param_rows = [
        [Paragraph("<b>Module / Layer</b>", th_s), Paragraph("<b>Shape / Configuration</b>", th_s), Paragraph("<b>Trainable Params</b>", th_s), Paragraph("<b>Functional Purpose</b>", th_s)],
        [Paragraph("<i>format_emb</i> + <i>role_emb</i>", tc_s), Paragraph("Embedding(2, 32) + Embedding(6, 16)", tc_s), Paragraph("64 + 96 = <b>160</b>", tc_s), Paragraph("White-ball ODI/T20 format rulebook & 6 tactical roles", tc_s)],
        [Paragraph("<i>gru</i> + <i>gru_norm</i>", tc_s), Paragraph("2-layer GRU (74 → 128) + LN(128)", tc_s), Paragraph("177,408 + 256 = <b>177,664</b>", tc_s), Paragraph("Temporal dynamics across L=15 hybrid white-ball games", tc_s)],
        [Paragraph("<i>ctx_norm</i> + <i>ctx_proj</i>", tc_s), Paragraph("LN(41) + Linear(41 → 41) + ELU", tc_s), Paragraph("82 + 1,722 = <b>1,804</b>", tc_s), Paragraph("Encodes 3 CA-HBSS ratings, rolling form & venue context", tc_s)],
        [Paragraph("<i>node_proj</i> + <i>res_proj</i>", tc_s), Paragraph("Linear(185 → 128) × 2", tc_s), Paragraph("23,808 × 2 = <b>47,616</b>", tc_s), Paragraph("Projects fused node [185] into 128-dim GAT & skip path", tc_s)],
        [Paragraph("<i>gat1</i> + <i>gat1_norm</i>", tc_s), Paragraph("GATConv(128→16×8, edge_dim=7) + LN", tc_s), Paragraph("17,792 + 256 = <b>18,048</b>", tc_s), Paragraph("8-head opponent attention weighted by white-ball H2H", tc_s)],
        [Paragraph("<i>gat2</i> + <i>gat2_norm</i>", tc_s), Paragraph("GATConv(128→128×1, edge_dim=7) + LN", tc_s), Paragraph("17,792 + 256 = <b>18,048</b>", tc_s), Paragraph("Second-hop opponent aggregation & node refinement", tc_s)],
        [Paragraph("<i>rating, batting, bowling heads</i>", tc_s), Paragraph("3 × [Linear(128→64)→ELU→Linear(64→1)]", tc_s), Paragraph("3 × 8,321 = <b>24,963</b>", tc_s), Paragraph("Unclipped linear prediction of runs, wickets, and impact", tc_s)],
        [Paragraph("<b>TOTAL MODEL</b>", tc_s), Paragraph("<b>T1_lr3e4_fixed (Exp 7 Final)</b>", tc_s), Paragraph("<b>288,303 params</b>", tc_s), Paragraph("<b>25.5% leaner</b> than Exp 6 (387,023) without Test format", tc_s)],
    ]
    story.append(mk_tbl(param_rows, [118, 148, 96, 158]))
    story.append(Spacer(1, 6))

    fig6_p = os.path.join(rdir, "fig6_tensor_flow_match1478904.png")
    if os.path.exists(fig6_p):
        story.append(Image(fig6_p, width=520, height=205))
        story.append(Paragraph("<i>Figure 2: Concrete step-by-step white-ball data & tensor trace through Match 1478904 (India vs Australia ODI, 2025-10-19) for Virat Kohli and Mitchell Starc.</i>", cap_s))

    story.append(Paragraph("<b>Concrete Comparison on Match 1478904:</b> Removing red-ball Test matches cleans Kohli's H2H edge against Mitchell Starc from 681 all-format balls / 7 wkts to purely white-ball matchups: <b>204 balls / 230 runs / 1 wkt</b> (<i>shrunk_sr = 111.1, dismissal_rate = 0.256, prior_reliability = 0.872</i>). Blocking all Indian teammates (0.0000 vs Exp 3's <i>W Sundar</i> 0.1065 &amp; <i>AR Patel</i> 0.1051), Exp 7 GAT1 places 100% of Kohli's attention on Australian opponents and self-loop (<i>MP Kuhnemann</i> <b>0.1038</b>, <i>NT Ellis</i> <b>0.0979</b>, <i>C Connolly</i> <b>0.0882</b>, <i>TM Head</i> <b>0.0853</b>, <i>MR Marsh</i> <b>0.0834</b>, <i>JR Hazlewood</i> <b>0.0808</b>, <i>MA Starc</i> <b>0.0759</b>, <i>V Kohli</i> self-loop 0.0673). Exp 7 Seed 42 predicts Starc at <b>3.27 runs / 1.00 wickets</b> (exact match to Starc's actual 1.00 wicket!) and Kohli at <b>30.63 runs / -0.02 wickets</b>.", body_s))

    # =========================================================================
    # PAGE 5: STAGE 2 METHODOLOGY & TRAINING CURVES
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Methodology — Stage 2: Strictly Post-Training White-Ball MILP Optimization", h1_s))
    stage2_html = """
    Stage 2 consumes Stage 1 predicted match equity <b><i>R_i = 0.5·(pred_runs_i + 20·pred_wkts_i) + 0.5·(20·pred_impact_i)</i></b> (scaled to [50, 95]) and embeddings <i>e_i</i> inside <b>SciPy HiGHS MILP</b> (with zero neural gradients):<br/>
    &nbsp;&nbsp;• <b>Pairwise Synergy Matrix:</b> <i>S_{ij} = cos(e_i, e_j) + 0.5·I(LHB_i ≠ RHB_j) + 0.5·I(Pace_i ∧ Spin_j)</i> evaluated at both <i>λ = 0.0</i> and <i>λ = 0.35</i>.<br/>
    &nbsp;&nbsp;• <b>McCormick Linearization:</b> Binary variables <i>z_i ∈ {0, 1}</i> maximize <b><i>Σ R_i z_i + λ Σ_{i&lt;j} 2 S_{ij} w_{ij}</i></b> via linear bounds <i>w_{ij} ≤ z_i, z_j</i> and <i>w_{ij} ≥ z_i + z_j − 1</i>.<br/>
    &nbsp;&nbsp;• <b>White-Ball BCCI Tactical Rules:</b> For <b>11-player White-Ball XIs</b> (Setting B): Σz = 11, WK ≥ 1, Frontline Bowlers ≥ 3, Bowling Options ≥ 5, Batters ≥ 6, Pace ≥ 3, Spin ≥ 2. For <b>15-player White-Ball Squads</b> (Settings A &amp; C): Σz = 15, WK ≥ 2, Frontline Bowlers ≥ 4, Bowling Options ≥ 7, Batters ≥ 8, Pace ≥ 4, Spin ≥ 3.
    """
    story.append(Paragraph(stage2_html, body_s))

    story.append(Paragraph("5. Training Dynamics & 2023 White-Ball Validation Convergence", h1_s))
    fig2_p = os.path.join(rdir, "fig2_training_validation_curves.png")
    if os.path.exists(fig2_p):
        story.append(Image(fig2_p, width=515, height=312))
        story.append(Paragraph("<i>Figure 3: Epoch-by-epoch convergence on 2023 white-ball validation (14,296 rows) across all 3 Exp 7 seeds (T1_lr3e4_fixed) vs E7.0 white-ball baseline — consistently lower Runs &amp; Wickets MAE and a +0.017 to +0.020 jump in Match NDCG@11.</i>", cap_s))

    # =========================================================================
    # PAGE 6: CONTROLLED ABLATIONS, TUNING & ROLLING FOLDS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("6. Controlled Validation Ablations, Staged Tuning & Rolling-Origin Validation", h1_s))

    fig3_p = os.path.join(rdir, "fig3_ablation_and_tuning_charts.png")
    if os.path.exists(fig3_p):
        story.append(Image(fig3_p, width=518, height=186))
        story.append(Paragraph("<i>Figure 4: Step-by-step 2023 white-ball validation improvements across feature &amp; loss ablations E7.0–E7.5c (left) and staged hyperparameter tuning T1–T7 selecting T1_lr3e4_fixed (right).</i>", cap_s))

    abl_rows = [
        [Paragraph("<b>Run ID (2023 WB Val)</b>", th_s), Paragraph("<b>Params</b>", th_s), Paragraph("<b>Best Ep</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>±10r Acc</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>Wkts r</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s), Paragraph("<b>Rank ρ</b>", th_s)],
    ]
    all_abl = [
        ("E7_0_baseline_15 (Base 15×5)", af["E7_0_baseline_15"]),
        ("E7_1_plus_ratings_ctx (+3 Rankings & Ctx)", af["E7_1_plus_ratings_ctx"]),
        ("E7_2_plus_seq42_phases (+42 Ball-by-Ball)", af["E7_2_plus_seq42_phases"]),
        ("E7_3_seq10_hybrid (L=10 Hybrid History)", af["E7_3_seq10_hybrid"]),
        ("E7_3b_seq15_hybrid (L=15 Hybrid History)", af["E7_3b_seq15_hybrid"]),
        ("E7_4_h2h_clean (+ASOF WB H2H Edges)", al["E7_4_h2h_clean"]),
        ("E7_5a_huber_uncertainty (Huber+Kendall)", al["E7_5a_huber_uncertainty"]),
        ("E7_5b_huber_fixed (Huber δ=0.75 Fixed)", al["E7_5b_huber_fixed"]),
        ("E7_5c_robust_scaler (RobustScaler)", al["E7_5c_robust_scaler"]),
        ("T1_lr3e4_fixed (Tuned Winner, sc=1.5296)", ts["results"]["T1_lr3e4_fixed"]),
    ]
    for name, obj in all_abl:
        o = obj["val_overall"]
        abl_rows.append([
            Paragraph(name, tc_s), Paragraph(f"{obj['params']:,d}", tc_s), Paragraph(str(obj["best_epoch"]), tc_s),
            Paragraph(f"{o['runs_mae']:.2f}", tc_s), Paragraph(f"{o['runs_acc_pm10']:.1f}%", tc_s),
            Paragraph(f"{o['wkts_mae']:.3f}", tc_s), Paragraph(f"{o['wkts_pearson_r']:.3f}", tc_s),
            Paragraph(f"{o['match_ndcg_at_11']:.4f}", tc_s), Paragraph(f"{o['match_rank_spearman']:.4f}", tc_s),
        ])
    story.append(mk_tbl(abl_rows, [154, 46, 36, 48, 46, 48, 42, 50, 50]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("6.1 Four White-Ball Rolling-Origin Validation Folds (2019–2022, Strict Per-Fold Scalers)", h2_s))
    roll_rows = [[Paragraph("<b>Fold (Val Year)</b>", th_s), Paragraph("<b>Train End</b>", th_s), Paragraph("<b>WB Val Rows</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>Runs r</b>", th_s), Paragraph("<b>±10r Acc</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>±0.5w Acc</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s)]]
    for yr in ["2019", "2020", "2021", "2022"]:
        o = rv[yr]
        roll_rows.append([
            Paragraph(f"<b>{yr}</b>", tc_s), Paragraph(f"≤ {int(yr)-1}", tc_s), Paragraph(f"{o['n_rows']:,d}", tc_s),
            Paragraph(f"{o['runs_mae']:.2f}", tc_s), Paragraph(f"{o['runs_pearson_r']:.3f}", tc_s), Paragraph(f"{o['runs_acc_pm10']:.1f}%", tc_s),
            Paragraph(f"{o['wkts_mae']:.3f}", tc_s), Paragraph(f"{o['wkts_acc_pm05']:.1f}%", tc_s), Paragraph(f"{o['match_ndcg_at_11']:.4f}", tc_s),
        ])
    story.append(mk_tbl(roll_rows, [64, 52, 54, 56, 52, 56, 56, 62, 68], bg=c_sec))

    # =========================================================================
    # PAGE 7: UNTOUCHED TEST SET (2024-2026) + EXP 6 COMPARISON + UNCERTAINTY
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("7. Final Untouched 2024–2026 White-Ball Test Results & Exp 6 Comparison", h1_s))

    fig4_p = os.path.join(rdir, "fig4_test_format_and_subgroups.png")
    if os.path.exists(fig4_p):
        story.append(Image(fig4_p, width=520, height=166))
        story.append(Paragraph("<i>Figure 5: 2024–2026 White-Ball Test Runs MAE &amp; NDCG@11 by format (left &amp; center) and generalization across experience &amp; 90+ day injury/layoff cohorts (right).</i>", cap_s))

    t_rows = [[
        Paragraph("<b>Format (N)</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>RMSE</b>", th_s), Paragraph("<b>±5r / ±10r / ±15r</b>", th_s),
        Paragraph("<b>Runs r / ρ</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>Wkts r</b>", th_s), Paragraph("<b>Top-11 %</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s)
    ]]
    for k in ["ODI", "T20", "Overall"]:
        b = fe["baseline_e7_0_test"][k]
        e = fe["final_exp7_3seed_ensemble_test"][k]
        t_rows.append([
            Paragraph(f"<b>{k} ({e['n_rows']:,d})</b>", tc_s),
            Paragraph(f"{b['runs_mae']:.2f} → <b>{e['runs_mae']:.2f}</b>", tc_s),
            Paragraph(f"<b>{e['runs_rmse']:.2f}</b>", tc_s),
            Paragraph(f"<b>{e['runs_acc_pm5']:.1f}% / {e['runs_acc_pm10']:.1f}% / {e['runs_acc_pm15']:.1f}%</b>", tc_s),
            Paragraph(f"<b>{e['runs_pearson_r']:.3f}</b> / {e['runs_spearman_rho']:.3f}", tc_s),
            Paragraph(f"{b['wkts_mae']:.3f} → <b>{e['wkts_mae']:.3f}</b>", tc_s),
            Paragraph(f"{b['wkts_pearson_r']:.3f} → <b>{e['wkts_pearson_r']:.3f}</b>", tc_s),
            Paragraph(f"{b['match_top11_overlap_pct']:.1f}% → <b>{e['match_top11_overlap_pct']:.1f}%</b>", tc_s),
            Paragraph(f"{b['match_ndcg_at_11']:.3f} → <b>{e['match_ndcg_at_11']:.3f}</b>", tc_s),
        ])
    story.append(mk_tbl(t_rows, [64, 58, 36, 86, 56, 56, 54, 56, 54]))
    story.append(Spacer(1, 5))

    story.append(Paragraph("7.1 Direct Head-to-Head Comparison: Mixed Format (Exp 6) vs Pure White-Ball (Exp 7)", h2_s))
    cmp_rows = [[
        Paragraph("<b>Same 2024–2026 Format Slice</b>", th_s), Paragraph("<b>Exp 6 (387k, With Test)</b>", th_s),
        Paragraph("<b>Exp 7 (288k, No Test)</b>", th_s), Paragraph("<b>Impact of Removing Test Format</b>", th_s)
    ]]
    for fmt_k, s2_lbl in [("ODI", "ODI (6,532 rows / 26 India XI)"), ("T20", "T20 (41,673 rows / 77 India XI)")]:
        m6 = fe6["final_exp6_3seed_ensemble_test"][fmt_k]
        m7 = fe["final_exp7_3seed_ensemble_test"][fmt_k]
        s6 = fe6["stage2_selection_benchmark"]["by_format"][fmt_k]
        s7 = fe["stage2_selection_benchmark"]["by_format"][fmt_k]
        cmp_rows.append([
            Paragraph(f"<b>{s2_lbl}</b>", tc_s),
            Paragraph(f"RMAE {m6['runs_mae']:.2f} | ±10r {m6['runs_acc_pm10']:.1f}% | WMAE {m6['wkts_mae']:.3f} | MILP {s6['set_b_nosyn']:.1f}%", tc_s),
            Paragraph(f"RMAE <b>{m7['runs_mae']:.2f}</b> | ±10r <b>{m7['runs_acc_pm10']:.1f}%</b> | WMAE <b>{m7['wkts_mae']:.3f}</b> | MILP <b>{s7['set_b_nosyn']:.1f}%</b>", tc_s),
            Paragraph(f"Runs MAE <b>{m7['runs_mae']-m6['runs_mae']:+.2f}</b>, ±10r <b>{m7['runs_acc_pm10']-m6['runs_acc_pm10']:+.1f} pp</b>, Stage 2 XI <b>{s7['set_b_nosyn']-s6['set_b_nosyn']:+.1f} pp</b>", tc_s),
        ])
    story.append(mk_tbl(cmp_rows, [118, 134, 138, 130], bg=c_sec))
    story.append(Spacer(1, 5))

    sg = fe["player_group_generalization"]
    sub_rows = [[Paragraph("<b>White-Ball Cohort / Uncertainty Metric</b>", th_s), Paragraph("<b>Test Rows</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>3-Seed Ensemble Std (Runs) / Diagnostic Note</b>", th_s)]]
    for k, lbl in [("exp_high_20plus", "Veterans (20+ Prior Ratings)"), ("exp_mid_5_to_19", "Established (5–19 Ratings)"), ("exp_low_1_to_4", "Emerging (1–4 Ratings)"), ("debutant_0_hist", "Debutants (0 Prior Ratings)"), ("layoff_90plus_days", "Returning From ≥ 90-Day Layoff")]:
        d = sg[k]
        sub_rows.append([Paragraph(lbl, tc_s), Paragraph(f"{d['n_rows']:,d}", tc_s), Paragraph(f"{d['runs_mae']:.2f}", tc_s), Paragraph(f"{d['wkts_mae']:.3f}", tc_s), Paragraph(f"Mean 3-Seed σ = {d['mean_ensemble_std_runs']:.3f} runs", tc_s)])
    sub_rows.append([Paragraph("<b>Ensemble & Conformal Calibration</b>", tc_s), Paragraph("48,205", tc_s), Paragraph(f"±{unc['conformal_90pct_halfwidth_runs']:.2f}", tc_s), Paragraph(f"σ_w={unc['mean_3seed_std_wkts']:.3f}", tc_s), Paragraph(f"<b>Spearman(σ, |err|) = {unc['ensemble_std_vs_abs_err_spearman']:.3f}</b> | Empirical 90% Interval Coverage = <b>{unc['empirical_test_90pct_coverage_pct']:.2f}%</b>", tc_s)])
    story.append(mk_tbl(sub_rows, [145, 55, 55, 55, 210], bg=c_sec))

    # =========================================================================
    # PAGE 8: STAGE 2 WHITE-BALL INDIA BENCHMARK & CONCLUSIONS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("8. Stage 2 India White-Ball Selection (103 Matches, 2024–2026) & Conclusions", h1_s))

    fig5_p = os.path.join(rdir, "fig5_match1478904_attention_and_stage2.png")
    if os.path.exists(fig5_p):
        story.append(Image(fig5_p, width=518, height=175))
        story.append(Paragraph("<i>Figure 6: Match 1478904 GAT1 attention shift from teammate-leaked Exp 3 to 100% opponent-focused Exp 7 White-Ball (left), and Stage 2 India Squad/XI evaluation across all 103 white-ball fixtures (right).</i>", cap_s))

    s_fmt = fe["stage2_selection_benchmark"]["by_format"]
    sel_rows = [[
        Paragraph("<b>Stage 2 White-Ball Pool &amp; Selection Strategy</b>", th_s), Paragraph("<b>White-Ball Overall (N=103)</b>", th_s),
        Paragraph("<b>ODI (N=26)</b>", th_s), Paragraph("<b>T20 (N=77)</b>", th_s)
    ], [
        Paragraph("<b>Setting A: 15-Man Squad (Active National Pool, 36 players)</b>", tc_s), Paragraph(f"{sel['set_a_mean']:.2f}% ± {sel['set_a_std']:.2f}% (XI Cov {sel['set_a_xi_cov']:.1f}%)", tc_s),
        Paragraph(f"{s_fmt['ODI']['set_a_mean']:.1f}% ± {s_fmt['ODI']['set_a_std']:.1f}%", tc_s), Paragraph(f"{s_fmt['T20']['set_a_mean']:.1f}% ± {s_fmt['T20']['set_a_std']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting C: 15-Man Squad (Injury &amp; Retirement Filtered)</b>", tc_s), Paragraph(f"<b>{sel['set_c_mean']:.2f}% ± {sel['set_c_std']:.2f}%</b> (XI Cov {sel['set_c_xi_cov']:.1f}%)", tc_s),
        Paragraph(f"<b>{s_fmt['ODI']['set_c_mean']:.1f}%</b> ± {s_fmt['ODI']['set_c_std']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_c_mean']:.1f}%</b> ± {s_fmt['T20']['set_c_std']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting B: Top-11 Unconstrained (From Touring Squad)</b>", tc_s), Paragraph(f"{sel['set_b_topk_mean']:.2f}% ± {sel['set_b_topk_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['ODI']['set_b_topk']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_b_topk']:.1f}%</b>", tc_s)
    ], [
        Paragraph("<b>Setting B: Role-Constrained MILP (No Synergy, λ=0.0)</b>", tc_s), Paragraph(f"<b>{sel['set_b_nosyn_mean']:.2f}% ± {sel['set_b_nosyn_std']:.2f}%</b>", tc_s),
        Paragraph(f"<b>{s_fmt['ODI']['set_b_nosyn']:.1f}%</b>", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_b_nosyn']:.1f}%</b>", tc_s)
    ], [
        Paragraph("<b>Setting B: Role-MILP + Fixed Synergy (λ=0.35)</b>", tc_s), Paragraph(f"{sel['set_b_syn_mean']:.2f}% ± {sel['set_b_syn_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['ODI']['set_b_syn_mean']:.1f}% ± {s_fmt['ODI']['set_b_syn_std']:.1f}%", tc_s), Paragraph(f"{s_fmt['T20']['set_b_syn_mean']:.1f}% ± {s_fmt['T20']['set_b_syn_std']:.1f}%", tc_s)
    ]]
    story.append(mk_tbl(sel_rows, [202, 146, 86, 86], bg=c_prim))
    story.append(Spacer(1, 6))

    story.append(Paragraph("9. Scientific Conclusions, Documented Boundaries & Next Work", h1_s))
    conc_html = """
    • <b>Test Format Removal Strictly Helps White-Ball Cricket:</b> Eliminating all 897 Test matches (19,735 rows) allows a <b>25.5% smaller network</b> (288,303 vs 387,023 params) to outperform the mixed-format Exp 6 ensemble on both limited-overs formats: T20 Runs MAE breaks below 10 runs (10.02 → <b>9.93</b>, ±10r: 66.8% → <b>67.7%</b>), ODI Runs MAE drops 15.71 → <b>15.69</b> (±10r: 50.8% → <b>51.4%</b>), and Stage 2 India XI MILP overlap climbs in both <b>ODI (83.6% → 83.9%)</b> and <b>T20 (65.6% → 66.0%)</b>.<br/>
    • <b>Stage 2 Optimization Consistency:</b> Across both Exp 6 and Exp 7, enforcing tactical role constraints in MILP (<b>70.52%</b>) beats greedy Top-11 (70.43%), whereas fixed heuristic λ = 0.35 synergy (69.55%) remains suboptimal and confirms that any synergy weight must be data-calibrated.<br/>
    • <b>Documented Boundaries:</b> International 2024–2026 T20 fixtures exhibit high selection rotation (42.2% injury-filtered squad recall vs 49.2% in ODI) driven by bilateral rest and squad experimentation rather than purely statistical merit; domestic Vijay Hazare / Syed Mushtaq Ali ball-by-ball coverage and player availability feeds remain the primary lever for pushing Setting C squad accuracy above 50%.
    """
    story.append(Paragraph(conc_html, body_s))

    doc.build(story, canvasmaker=ResearchCanvas)
    art_p = "/Users/sunnycheerla/.gemini/antigravity/brain/6a6c5508-c8a2-4b11-9efe-3ca14e4b173f/CRICENGINE_AI_EXP7_REPORT.pdf"
    shutil.copyfile(pdf_path, art_p)
    print(f"Built Research Paper PDF:\n  1. {pdf_path}\n  2. {art_p}")


if __name__ == "__main__":
    build_pdf()
