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
            self.drawString(46, 760, "CricEngine AI (Experiment 6): Spatio-Temporal Graph Modeling & Constrained Team Optimization")
            self.drawRightString(566, 760, "Technical Research Report")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(46, 753, 566, 753)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(46, 40, 566, 40)
        self.drawString(46, 28, "CricEngine AI — Multi-Format GRU + Edge-Aware Bipartite GATCN + SciPy HiGHS MILP")
        self.drawRightString(566, 28, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def build_pdf():
    base = os.path.dirname(os.path.abspath(__file__))
    rdir = os.path.join(base, "results")
    with open(os.path.join(rdir, "final_exp6_evaluation.json")) as f:
        fe = json.load(f)
    with open(os.path.join(rdir, "ablation_features_summary.json")) as f:
        af = json.load(f)
    with open(os.path.join(rdir, "ablation_h2h_losses_summary.json")) as f:
        al = json.load(f)
    with open(os.path.join(rdir, "tuning_summary.json")) as f:
        ts = json.load(f)
    with open(os.path.join(rdir, "rolling_validation_summary.json")) as f:
        rv = json.load(f)
    with open(os.path.join(base, "data_v6", "data_audit_v6.json")) as f:
        audit = json.load(f)
    with open(os.path.join(base, "data_v6", "reconciliation_report_v6.json")) as f:
        recon = json.load(f)

    pdf_path = os.path.join(base, "CRICENGINE_AI_EXP6_REPORT.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=46, rightMargin=46, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()

    c_prim = colors.HexColor("#0B2545")
    c_sec = colors.HexColor("#134074")
    c_card = colors.HexColor("#F8FAFC")
    c_bdr = colors.HexColor("#CBD5E1")
    c_tint = colors.HexColor("#EEF4F8")

    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=16.5, leading=20.5, textColor=c_prim, spaceAfter=4)
    sub_s = ParagraphStyle("S", parent=styles["Normal"], fontName="Helvetica", fontSize=9.8, leading=13, textColor=c_sec, spaceAfter=8)
    h1_s = ParagraphStyle("H1", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.8, leading=15, textColor=c_prim, spaceBefore=9, spaceAfter=4, keepWithNext=True)
    h2_s = ParagraphStyle("H2", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=9.6, leading=12.5, textColor=c_sec, spaceBefore=6, spaceAfter=3, keepWithNext=True)
    body_s = ParagraphStyle("B", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, leading=11.8, textColor=colors.HexColor("#111827"), spaceAfter=4.5)
    mono_s = ParagraphStyle("M", parent=styles["Normal"], fontName="Courier", fontSize=7.6, leading=10.5, textColor=colors.HexColor("#0F172A"), backColor=c_card, spaceAfter=4)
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
    story.append(Paragraph("CRICENGINE AI: ZERO-LEAKAGE MULTI-FORMAT SPATIO-TEMPORAL PLAYER RATING & CONSTRAINED TEAM OPTIMIZATION", title_s))
    story.append(Paragraph("<b>Experiment 6 Technical Research Report</b> — 14-Table Audit, Reconciliation, Bayesian CA-HBSS Ratings, Edge-Aware Bipartite GRU+GATCN, Rolling-Origin Validation & 3-Seed Uncertainty Ensemble", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=c_prim, spaceAfter=7))

    ov_b = fe["baseline_e6_0_test"]["Overall"]
    ov_e = fe["final_exp6_3seed_ensemble_test"]["Overall"]
    sel = fe["stage2_selection_benchmark"]["overall"]
    unc = fe["uncertainty_diagnostics"]

    abs_html = f"""
    <b>Abstract:</b> International cricket squad and Playing XI selection demands accurate pre-match forecasts of individual player output (runs scored, wickets taken, and match impact) across three structurally distinct formats (Test, ODI, and T20), followed by combinatorial selection under strict role and availability constraints. Prior iterations of CricEngine AI (Experiments 3–5) utilized only 16 features over a 5-match window (~10% of the available data lake), omitted pre-match Bayesian skill ratings, suffered from missing-age zero-imputation (92.5% NULL) and mislabelled ODI phase boundaries in upstream delivery tags, and ignored historical batter-versus-bowler matchups inside the graph. In <b>Experiment 6</b>, we retain the core two-stage framework—<b>Stage 1</b>: Multi-Format Bipartite GRU + GATCN (387,023 params); <b>Stage 2</b>: strictly post-training SciPy HiGHS MILP—while rebuilding the entire zero-leakage feature store (<i>feature_store_v6</i>) from all 14 DuckDB tables and 4.38M+ deliveries. Across the untouched <b>2024–2026 Test Set (50,647 Starting-XI player-matches, 2,309 fixtures)</b>, our 3-seed Experiment 6 ensemble outperforms the clean Experiment 5 baseline across every format and metric: <b>Runs MAE {ov_b['runs_mae']:.2f} → {ov_e['runs_mae']:.2f}</b> (<b>±10 runs tolerance {ov_b['runs_acc_pm10']:.1f}% → {ov_e['runs_acc_pm10']:.1f}%</b>, Spearman ρ <b>{ov_b['runs_spearman_rho']:.3f} → {ov_e['runs_spearman_rho']:.3f}</b>), <b>Wickets MAE {ov_b['wkts_mae']:.3f} → {ov_e['wkts_mae']:.3f}</b> (r = <b>{ov_e['wkts_pearson_r']:.3f}</b>), and per-match ranking <b>NDCG@11 {ov_b['match_ndcg_at_11']:.3f} → {ov_e['match_ndcg_at_11']:.3f}</b>. Conformal prediction intervals calibrated on 2023 validation (±{unc['conformal_90pct_halfwidth_runs']:.1f} runs) achieve <b>{unc['empirical_test_90pct_coverage_pct']:.2f}%</b> empirical coverage. In Stage 2 across <b>130 Indian National Team fixtures (2024–2026)</b>, injury-filtered 15-player squad agreement improves to <b>{sel['set_c_mean']:.2f}% ± {sel['set_c_std']:.2f}%</b> and role-constrained MILP 11-player Playing XI agreement reaches <b>{sel['set_b_nosyn_mean']:.2f}% ± {sel['set_b_nosyn_std']:.2f}%</b> (ODI: <b>83.6%</b>).
    """
    abs_box = Table([[Paragraph(abs_html, body_s)]], colWidths=[520])
    abs_box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), c_tint), ("BOX", (0, 0), (-1, -1), 1, c_sec), ("PADDING", (0, 0), (-1, -1), 7)]))
    story.append(abs_box)

    story.append(Paragraph("1. Problem Statement & Core Modeling Challenges", h1_s))
    story.append(Paragraph(
        "Selecting an international cricket team involves two coupled yet fundamentally distinct challenges:<br/>"
        "• <b>Stage 1 — Pre-Match Individual Performance Forecasting:</b> Given only historical information strictly prior to match date <i>t</i>, predict how each candidate in a 22-player fixture will perform in that specific match: single-match batting runs <i>y_runs</i>, bowling wickets <i>y_wkts</i>, and composite match impact <i>y_impact</i>. Real cricket scorecards exhibit extreme right-skewness, zero-inflation (tailenders and specialist batters who do not bowl), cross-format distributional shifts (Test averages vs T20 strike rates), non-stationary form/layoffs, and direct batter-vs-bowler matchup asymmetries (e.g., Mitchell Starc's angle vs Virat Kohli).<br/>"
        "• <b>Stage 2 — Combinatorial Team & Squad Optimization:</b> Maximizing predicted individual scores greedily fails tactical balance (e.g., picking 11 batters with no wicketkeeper or pace attack) and ignores candidate pool eligibility (injuries, retirements, rest, bilateral squads). Therefore, neural prediction (Stage 1) must stay mathematically separate from candidate eligibility and Mixed-Integer Linear Programming (MILP, Stage 2).",
        body_s
    ))

    story.append(Paragraph("1.1 Chronological Dataset Splits (Zero Future Leakage)", h2_s))
    split_rows = [
        [Paragraph("<b>Chronological Split</b>", th_s), Paragraph("<b>Period</b>", th_s), Paragraph("<b>Test (Matches / Rows)</b>", th_s), Paragraph("<b>ODI (Matches / Rows)</b>", th_s), Paragraph("<b>T20 (Matches / Rows)</b>", th_s), Paragraph("<b>Total Matches / Rows</b>", th_s), Paragraph("<b>India XI Matches</b>", th_s)],
        [Paragraph("<b>Train</b>", tc_s), Paragraph("2001–2022", tc_s), Paragraph("753 / 16,567", tc_s), Paragraph("2,115 / 46,592", tc_s), Paragraph("3,222 / 70,876", tc_s), Paragraph("6,090 / 134,035", tc_s), Paragraph("840 (184T, 469O, 187T20)", tc_s)],
        [Paragraph("<b>Validation</b>", tc_s), Paragraph("2023", tc_s), Paragraph("33 / 726", tc_s), Paragraph("195 / 4,287", tc_s), Paragraph("458 / 10,009", tc_s), Paragraph("686 / 15,022", tc_s), Paragraph("64 (8T, 34O, 22T20)", tc_s)],
        [Paragraph("<b>Test (Untouched)</b>", tc_s), Paragraph("2024–2026", tc_s), Paragraph("111 / 2,442", tc_s), Paragraph("297 / 6,532", tc_s), Paragraph("1,901 / 41,673", tc_s), Paragraph("2,309 / <b>50,647</b>", tc_s), Paragraph("<b>130</b> (27T, 26O, 77T20)", tc_s)],
        [Paragraph("<b>Archive Total</b>", tc_s), Paragraph("2001–2026", tc_s), Paragraph("897 / 19,735", tc_s), Paragraph("2,607 / 57,411", tc_s), Paragraph("5,581 / 122,558", tc_s), Paragraph("<b>9,085 / 199,704</b>", tc_s), Paragraph("<b>1,034</b>", tc_s)],
    ]
    story.append(mk_tbl(split_rows, [72, 54, 78, 80, 82, 76, 78]))

    # =========================================================================
    # PAGE 2: COMPLETE 14-TABLE AUDIT, RECONCILIATION & LEAKAGE FIXES
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2. Complete 14-Table Database Audit, Integrity Reconciliation & Bug Fixes", h1_s))
    story.append(Paragraph(
        "Before modifying any neural weights, we audited every table in <i>cricengine.duckdb</i> (14 tables) and all external Parquet stores (<i>feature_store_v3b</i>, <i>rating_store_v4</i>, <i>enrichment_v3b</i>, <i>predictive_store_v4c</i>). Collecting a column in the lake does not qualify it as a neural feature; each field is explicitly routed to <b>Stage 1 Sequence</b>, <b>Stage 1 Context/Ratings</b>, <b>Stage 1 Graph Edges</b>, <b>Stage 2 Selection/Eval</b>, or <b>Excluded/Audit</b>.",
        body_s
    ))

    audit_rows = [
        [Paragraph("<b>Table / Store</b>", th_s), Paragraph("<b>Rows × Cols</b>", th_s), Paragraph("<b>Stage / Role in Exp 6</b>", th_s), Paragraph("<b>Exact Utilization & Verified Null/Audit Handling</b>", th_s)],
        [Paragraph("<i>dim_match</i>", tc_s), Paragraph("9,085 × 16", tc_s), Paragraph("Stage 1 Split & Tier", tc_s), Paragraph("<i>match_format, start_date, competition_tier, team_1, team_2</i>.", tc_s)],
        [Paragraph("<i>dim_match_context</i>", tc_s), Paragraph("9,085 × 13", tc_s), Paragraph("Stage 1 Venue + Stage 2 Eval", tc_s), Paragraph("<i>outcome_winner/result</i> strictly kept OUT of model inputs (flags 197 no-results).", tc_s)],
        [Paragraph("<i>dim_player_master</i> + <i>_enriched</i>", tc_s), Paragraph("7,014 × 15", tc_s), Paragraph("ID Map + Role Emb + Stage 2", tc_s), Paragraph("Provides <i>current_role</i> (6 classes); demographic age/hand 92.5–99.6% NULL excluded.", tc_s)],
        [Paragraph("<i>fact_ball_by_ball</i> + <i>fact_innings</i>", tc_s), Paragraph("4,383,700 × 21", tc_s), Paragraph("Stage 1 Seq Phases + GAT H2H", tc_s), Paragraph("Drops 692 super overs; builds <b>format-true over phases</b> + <b>508,854 ASOF H2H edges</b>.", tc_s)],
        [Paragraph("<i>fact_delivery_dismissal</i> + <i>_fielder</i>", tc_s), Paragraph("136,691 / 94,926", tc_s), Paragraph("Stage 1 Bowling/Fielding", tc_s), Paragraph("Separates catches, stumpings, and runouts (7,875 unique vs 11,702 non-sub involvements).", tc_s)],
        [Paragraph("<i>fact_match_participation</i> + <i>_v3b</i>", tc_s), Paragraph("200,709 × 10", tc_s), Paragraph("Stage 1 XI Filter + Stage 2 Squad", tc_s), Paragraph("Reconciles 194,219 + 5,485 inactive XI = <b>199,704 XI</b>; 1,005 non-XI used for squads.", tc_s)],
        [Paragraph("<i>fact_match_replacement</i>", tc_s), Paragraph("825 × 9", tc_s), Paragraph("Stage 1 Exclusion Audit", tc_s), Paragraph("Reconciles 670 Impact + 50 Concussion + 16 non-XI subs + 89 historical XI subs.", tc_s)],
        [Paragraph("<i>feature_store_v3b/player_match</i>", tc_s), Paragraph("200,709 × 51", tc_s), Paragraph("Stage 1 GRU Sequence (42 cols)", tc_s), Paragraph("Expanded from 16 → <b>42</b> features/match; <i>player_age_at_match</i> (92.5% NULL) dropped.", tc_s)],
        [Paragraph("<i>rolling_match</i> & <i>rolling_time</i>", tc_s), Paragraph("602,127 ea.", tc_s), Paragraph("Stage 1 Pre-Match Summaries", tc_s), Paragraph("<i>w=10/20</i> decayed/shrunk trends, <i>90d/365d</i> activity, <i>days_since_last_match</i> + missing masks.", tc_s)],
        [Paragraph("<i>contextual_features</i> + <i>baselines</i>", tc_s), Paragraph("200,709 × 18", tc_s), Paragraph("Stage 1 Pre-Match Context", tc_s), Paragraph("Venue park factor, opp quality indices (bypassed 100%-NULL <i>career_powerplay_*</i> cols).", tc_s)],
        [Paragraph("<i>rating_store_v4/player_rating_history</i>", tc_s), Paragraph("73,039 × 36", tc_s), Paragraph("<b>Stage 1: 3 Ranking Pillars</b>", tc_s), Paragraph("<b><i>r_bat, r_bowl, r_field, rd_*, r_allround, vorp</i></b> via ASOF &lt; start_date (<b>95.14% hit, 0 leak</b>).", tc_s)],
        [Paragraph("<i>fact_pairwise_synergy_matrix</i>", tc_s), Paragraph("0 × 7", tc_s), Paragraph("Empty Schema Placeholder", tc_s), Paragraph("Verified 0 rows in DB; Stage 2 computes <i>S_ij</i> post-training from neural embeddings.", tc_s)],
        [Paragraph("<i>fact_match_official, identity, dq, manifest</i>", tc_s), Paragraph("Audit / Provenance", tc_s), Paragraph("Excluded from Model Inputs", tc_s), Paragraph("Umpires, identity resolution, ETL quality checks, and raw ingestion hashes.", tc_s)],
        [Paragraph("<i>predictive_store_v4c</i>", tc_s), Paragraph("9,708 rows", tc_s), Paragraph("External Benchmark Reference", tc_s), Paragraph("2020–2026 statistical hurdle reference; never leaked into neural training.", tc_s)],
    ]
    story.append(mk_tbl(audit_rows, [118, 62, 108, 232]))
    story.append(Spacer(1, 5))

    story.append(Paragraph("2.1 Four Critical Data Integrity Fixes Discovered During Audit", h2_s))
    fixes_html = f"""
    1. <b>Broken ODI Phase Boundaries Fixed in <i>fact_ball_by_ball</i>:</b> Inspecting over numbers revealed upstream <i>match_phase</i> mislabeled ODI overs <b>16–49</b> (877,015 balls!) as DEATH. Experiment 6 ignores that corrupt tag and derives phases strictly from <i>over_num</i> and format (excluding 692 SUPER_OVER balls): <b>T20</b> (0–5 PP, 6–14 Mid, 15–19 Death), <b>ODI</b> (0–9 PP, 10–39 Mid, 40–49 Death → yielding realistic <b>223,570 / 663,860 / 214,835</b> ODI run totals), and <b>Test</b> (0–19 New Ball, 20–79 Worn Ball, 80+ Old/2nd New Ball).<br/>
    2. <b>ASOF H2H Graph Leakage Catch & Fix:</b> A naive equal-date join on daily H2H pairs would only attach prior H2H stats when two players actually faced each other <i>on target match day</i> (239,805 edges), leaking batting survival / bowling usage. Switching to a strict <b>ASOF JOIN (m.start_date &gt; pl.start_date)</b> attaches all prior historical H2H stats independently of today's delivery events across <b>508,854 opposing edges</b> (7,946 matches), with explicit <i>has_h2h_history = 0</i> for unseen pairs.<br/>
    3. <b>Participation vs Replacement Reconciliation (200,709 / 199,704 / 825):</b> Confirmed DuckDB marks 5,485 non-active starters as BENCH_NOMINATED, which <i>enrichment_v3b</i> resolves to STARTING_XI_INACTIVE (194,219 + 5,485 = 199,704 Starting XI). The 1,005 remaining non-XI rows are 670 IMPACT_PLAYER + 50 CONCUSSION_SUB + 285 BENCH_NOMINATED (16 subbed in, 269 unused reserves). All 73,039 Bayesian rating snapshots verified 0 <i>last_match_date &gt; as_of_date</i> violations.<br/>
    4. <b>Same-Day Double-Header Isolation & Missingness Separation:</b> Across 3,454 same-day player appearances, DuckDB <i>RANGE BETWEEN ... AND INTERVAL '1 day' PRECEDING</i> windows plus day-atomic PyTorch sequence buffering guarantee zero cross-match leakage on the same day. Explicit flags (<i>has_batted_num, has_bowled_num, has_fielded_num, rating_is_debutant, rolling_w10_missing, venue_player_has_history</i>) prevent confusing missing metrics with true zeroes.
    """
    story.append(Paragraph(fixes_html, body_s))

    # =========================================================================
    # PAGE 3: METHODOLOGY — STAGE 1 ARCHITECTURE & PARAMETER DETAILS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3. Methodology — Stage 1: Multi-Format Edge-Aware Bipartite GRU + GATCN", h1_s))

    fig1_p = os.path.join(rdir, "fig1_system_architecture_diagram.png")
    if os.path.exists(fig1_p):
        story.append(Image(fig1_p, width=520, height=255))
        story.append(Paragraph("<i>Figure 1: Complete CricEngine AI Experiment 6 two-stage architecture separating Stage 1 zero-leakage neural training from Stage 2 human-constrained MILP selection.</i>", cap_s))

    story.append(Paragraph("3.1 Exact Mathematical Pipeline & Tensor Shapes", h2_s))
    math_html = """
    <b>1. Strictly Train-Only Preprocessing:</b> For every training fold (<i>year ≤ train_end_year</i>), feature vectors in <i>x_seq</i> (42 dims) and <i>x_ctx</i> (41 dims) are standardized via RobustScaler (median &amp; IQR clipped to [-10, +10]) fitted <i>exclusively on training rows</i>. Target runs and wickets are standardized via empirical training mean (17.40 runs, 0.636 wkts) and std (27.27 runs, 1.182 wkts) so predictions unstandardize identically across all experiments.<br/>
    <b>2. Format-Conditioned Temporal GRU (267,840 params):</b> For player <i>i</i>, we take their chronological hybrid sequence <i>x_seq,i ∈ R^{15×42}</i> (up to 7 same-format + 8 recent all-format prior games strictly &lt; <i>start_date</i>), look up learned format vector <i>e_fmt ∈ R^{32}</i> (3×32 table: Test/ODI/T20), concatenate `[x_{i,t} || e_fmt] ∈ R^{74}` at each timestep, and pass through a 2-layer GRU (hidden dim 160, dropout 0.15) + LayerNorm → <b><i>h_temp,i ∈ R^{160}</i></b>.<br/>
    <b>3. Pre-Match Context, 3 Bayesian Rankings &amp; Role Fusion:</b> Strictly pre-match features <i>x_ctx,i ∈ R^{41}</i> (<i>r_bat, r_bowl, r_field, rd_*, vorp</i>, rolling <i>w=10/20</i> trends, activity <i>90d/365d</i>, venue park factor, opponent quality, player-at-venue history) pass through `LayerNorm(41) → Linear(41→41) → ELU`. Concatenating `role_emb(role_i) ∈ R^{16}` gives `h_node,i ∈ R^{217}`, projected via `Linear(217→128) → ELU` to <b><i>x_i^{(0)} ∈ R^{128}</i></b>.<br/>
    <b>4. Edge-Aware True Bipartite GATCN:</b> Match players form an opponent-only directed bipartite graph (<i>Team A ↔ Team B</i> + explicit self-loops = 264 edges for 22 starters). Every edge `(u → v)` carries `edge_attr ∈ R^7`: `[is_self_loop, has_h2h_history, dir_is_batter_to_bowler, log1p(h2h_balls), h2h_shrunk_sr, h2h_shrunk_dismissal_rate, h2h_prior_reliability]`, where Bayesian pseudo-count smoothing `m = 30` prevents rare 2-ball matchups from overfitting. Two edge-aware `GATConv` layers (GAT1: 8 heads × 16 = 128 dims + ELU; GAT2: 1 head → 128 dims) with residual skip (`217→128`) yield <b><i>e_i ∈ R^{128}</i></b>.<br/>
    <b>5. Unclipped Linear Heads &amp; Huber Multi-Task Objective:</b> Three linear heads (`128→64→ELU→1`, NO Softplus floor!) output standardized runs, wickets, and impact. Loss combines weighted Huber loss (`δ = 0.75`): <b><i>L = 1.0·Huber(runs) + 8.0·Huber(wkts) + 0.5·Huber(impact)</i></b>, trained via AdamW (`lr=5e-4, wd=1e-4`), gradient clipping (`1.0`), and ReduceLROnPlateau.
    """
    story.append(Paragraph(math_html, body_s))

    # =========================================================================
    # PAGE 4: PARAMETER TABLE & MATCH 1478904 CONCRETE TRACE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3.2 Exact Parameter Breakdown (Total = 387,023) & Worked Match 1478904 Trace", h1_s))

    param_rows = [
        [Paragraph("<b>Module / Layer</b>", th_s), Paragraph("<b>Shape / Configuration</b>", th_s), Paragraph("<b>Trainable Params</b>", th_s), Paragraph("<b>Functional Purpose</b>", th_s)],
        [Paragraph("<i>format_emb</i> + <i>role_emb</i>", tc_s), Paragraph("Embedding(3, 32) + Embedding(6, 16)", tc_s), Paragraph("96 + 96 = <b>192</b>", tc_s), Paragraph("Encodes Test/ODI/T20 scoring rules & 6 player roles", tc_s)],
        [Paragraph("<i>gru</i> + <i>gru_norm</i>", tc_s), Paragraph("2-layer GRU (74 → 160) + LN(160)", tc_s), Paragraph("267,840 + 320 = <b>268,160</b>", tc_s), Paragraph("Sequential temporal dynamics across L=15 hybrid matches", tc_s)],
        [Paragraph("<i>ctx_norm</i> + <i>ctx_proj</i>", tc_s), Paragraph("LN(41) + Linear(41 → 41) + ELU", tc_s), Paragraph("82 + 1,722 = <b>1,804</b>", tc_s), Paragraph("Fuses 3 CA-HBSS ranking pillars, rolling trends & venue context", tc_s)],
        [Paragraph("<i>node_proj</i> + <i>res_proj</i>", tc_s), Paragraph("Linear(217 → 128) × 2", tc_s), Paragraph("27,904 × 2 = <b>55,808</b>", tc_s), Paragraph("Aligns fused node vector to 128-dim graph & residual skip", tc_s)],
        [Paragraph("<i>gat1</i> + <i>gat1_norm</i>", tc_s), Paragraph("GATConv(128→16×8, edge_dim=7) + LN", tc_s), Paragraph("17,792 + 256 = <b>18,048</b>", tc_s), Paragraph("Multi-head opponent attention conditioned on prior H2H", tc_s)],
        [Paragraph("<i>gat2</i> + <i>gat2_norm</i>", tc_s), Paragraph("GATConv(128→128×1, edge_dim=7) + LN", tc_s), Paragraph("17,792 + 256 = <b>18,048</b>", tc_s), Paragraph("Second-hop opponent aggregation & node refinement", tc_s)],
        [Paragraph("<i>rating, batting, bowling heads</i>", tc_s), Paragraph("3 × [Linear(128→64)→ELU→Linear(64→1)]", tc_s), Paragraph("3 × 8,321 = <b>24,963</b>", tc_s), Paragraph("Unclipped linear prediction of runs, wickets, and impact", tc_s)],
        [Paragraph("<b>TOTAL MODEL</b>", tc_s), Paragraph("<b>T6_cap160_8heads (Exp 6 Final)</b>", tc_s), Paragraph("<b>387,023 params</b>", tc_s), Paragraph("Compares to 92,979 (Exp 3) and 259,811 (Exp 5)", tc_s)],
    ]
    story.append(mk_tbl(param_rows, [118, 148, 96, 158]))
    story.append(Spacer(1, 6))

    fig6_p = os.path.join(rdir, "fig6_tensor_flow_match1478904.png")
    if os.path.exists(fig6_p):
        story.append(Image(fig6_p, width=520, height=200))
        story.append(Paragraph("<i>Figure 2: Concrete step-by-step data & tensor trace through Match 1478904 (India vs Australia ODI, 2025-10-19) for Virat Kohli and Mitchell Starc.</i>", cap_s))

    story.append(Paragraph("<b>Concrete Comparison on Match 1478904:</b> In Exp 3's complete graph, Kohli's highest GAT1 attention weights came from his own teammates (<i>Washington Sundar</i> 0.1065, <i>AR Patel</i> 0.1051) while opponent bowler <i>MA Starc</i> received 0.0465. In Experiment 6's bipartite ASOF-H2H graph, teammate edges are strictly zeroed out: Kohli's top incoming attention weights come 100% from Australia's bowling unit (<i>NT Ellis</i> <b>0.1450</b>, <i>MA Starc</i> <b>0.1418</b>, <i>C Connolly</i> <b>0.1273</b>, <i>MP Kuhnemann</i> <b>0.1227</b>, <i>JR Hazlewood</i> <b>0.0967</b>). Exp 6 Seed 42 predicts Starc at <b>7.77 runs / 0.86 wickets</b> (actual: 0r / 1w, dismissing Kohli!) and Kohli at <b>30.52 runs / -0.01 wickets</b> (eliminating Softplus positive bias on bowling).", body_s))

    # =========================================================================
    # PAGE 5: STAGE 2 METHODOLOGY & TRAINING CONVERGENCE CURVES
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Methodology — Stage 2: Strictly Post-Training Team Optimization (MILP)", h1_s))
    stage2_html = """
    Stage 2 takes Stage 1 predicted match equity <b><i>R_i = 0.5·(pred_runs_i + 20·pred_wkts_i) + 0.5·(20·pred_impact_i)</i></b> (min-max scaled to [50, 95]) and graph embeddings <i>e_i</i>, and solves a global binary selection program using <b>SciPy HiGHS MILP</b> with <i>zero backpropagation into the neural network</i>:<br/>
    &nbsp;&nbsp;• <b>Pairwise Synergy Matrix:</b> <i>S_{ij} = cos(e_i, e_j) + 0.5·I(LHB_i ≠ RHB_j) + 0.5·I(Pace_i ∧ Spin_j)</i> (tested cleanly at both <i>λ = 0.0</i> role-only MILP and <i>λ = 0.35</i>).<br/>
    &nbsp;&nbsp;• <b>MILP Objective &amp; McCormick Linearization:</b> Binary variables <i>z_i ∈ {0, 1}</i> maximize <b><i>Σ R_i z_i + λ Σ_{i&lt;j} 2 S_{ij} w_{ij}</i></b> where pairwise interaction switches <i>w_{ij} = z_i z_j</i> are linearized exactly by <i>w_{ij} ≤ z_i</i>, <i>w_{ij} ≤ z_j</i>, and <i>w_{ij} ≥ z_i + z_j − 1</i>.<br/>
    &nbsp;&nbsp;• <b>Human-Configured BCCI Tactical Rules:</b> For <b>11-player XIs</b> (Setting B): Σz = 11, WK ≥ 1, Frontline Bowlers ≥ 3, Bowling Options ≥ 5, Batters ≥ 6, Pace ≥ 3 (4 Test), Spin ≥ 2 (1 Test). For <b>15-player Touring Squads</b> (Settings A &amp; C): Σz = 15, WK ≥ 2, Frontline Bowlers ≥ 4 (5 Test), Bowling Options ≥ 7, Batters ≥ 8, Pace ≥ 4 (5 Test), Spin ≥ 3.
    """
    story.append(Paragraph(stage2_html, body_s))

    story.append(Paragraph("5. Training Dynamics & 2023 Validation Curves Across 3 Seeds vs Baseline", h1_s))
    fig2_p = os.path.join(rdir, "fig2_training_validation_curves.png")
    if os.path.exists(fig2_p):
        story.append(Image(fig2_p, width=515, height=312))
        story.append(Paragraph("<i>Figure 3: Epoch-by-epoch convergence on 2023 validation across all 3 Exp 6 seeds (T6_cap160_8heads) vs E6.0 baseline — showing smoother Huber loss decay, consistently lower Runs &amp; Wickets MAE, and a +0.025 jump in Match NDCG@11.</i>", cap_s))

    # =========================================================================
    # PAGE 6: CONTROLLED ABLATION TABLES, HYPERPARAMETER TUNING & ROLLING FOLDS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("6. Controlled Validation Ablations, Staged Tuning & Rolling-Origin Validation", h1_s))

    fig3_p = os.path.join(rdir, "fig3_ablation_and_tuning_charts.png")
    if os.path.exists(fig3_p):
        story.append(Image(fig3_p, width=518, height=186))
        story.append(Paragraph("<i>Figure 4: Step-by-step 2023 validation gains across feature &amp; loss ablations E6.0–E6.5c (left) and staged hyperparameter sweep T1–T7 selecting T6_cap160_8heads (right).</i>", cap_s))

    abl_rows = [
        [Paragraph("<b>Run ID (2023 Validation)</b>", th_s), Paragraph("<b>Params</b>", th_s), Paragraph("<b>Best Ep</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>±10r Acc</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>Wkts r</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s), Paragraph("<b>Rank ρ</b>", th_s)],
    ]
    all_abl = [
        ("E6_0_baseline_15 (Base 15×5)", af["E6_0_baseline_15"]),
        ("E6_1_plus_ratings_ctx (+3 Rankings & Ctx)", af["E6_1_plus_ratings_ctx"]),
        ("E6_2_plus_seq42_phases (+42 Ball-by-Ball)", af["E6_2_plus_seq42_phases"]),
        ("E6_3_seq10_hybrid (L=10 Hybrid History)", af["E6_3_seq10_hybrid"]),
        ("E6_3b_seq15_hybrid (L=15 Hybrid History)", af["E6_3b_seq15_hybrid"]),
        ("E6_4_h2h_clean (+ASOF H2H Edges)", al["E6_4_h2h_clean"]),
        ("E6_5a_huber_uncertainty (Huber+Kendall)", al["E6_5a_huber_uncertainty"]),
        ("E6_5b_huber_fixed (Huber δ=0.75 Fixed)", al["E6_5b_huber_fixed"]),
        ("E6_5c_robust_scaler (RobustScaler)", al["E6_5c_robust_scaler"]),
        ("T6_cap160_8heads (Tuned Winner)", ts["results"]["T6_cap160_8heads"]),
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

    story.append(Paragraph("6.1 Four Rolling-Origin Validation Folds (2019–2022, Strict Per-Fold Scalers)", h2_s))
    roll_rows = [[Paragraph("<b>Fold (Val Year)</b>", th_s), Paragraph("<b>Train End</b>", th_s), Paragraph("<b>Val Rows</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>Runs r</b>", th_s), Paragraph("<b>±10r Acc</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>±0.5w Acc</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s)]]
    for yr in ["2019", "2020", "2021", "2022"]:
        o = rv[yr]
        roll_rows.append([
            Paragraph(f"<b>{yr}</b>", tc_s), Paragraph(f"≤ {int(yr)-1}", tc_s), Paragraph(f"{o['n_rows']:,d}", tc_s),
            Paragraph(f"{o['runs_mae']:.2f}", tc_s), Paragraph(f"{o['runs_pearson_r']:.3f}", tc_s), Paragraph(f"{o['runs_acc_pm10']:.1f}%", tc_s),
            Paragraph(f"{o['wkts_mae']:.3f}", tc_s), Paragraph(f"{o['wkts_acc_pm05']:.1f}%", tc_s), Paragraph(f"{o['match_ndcg_at_11']:.4f}", tc_s),
        ])
    story.append(mk_tbl(roll_rows, [64, 52, 54, 56, 52, 56, 56, 62, 68], bg=c_sec))

    # =========================================================================
    # PAGE 7: UNTOUCHED TEST SET (2024-2026) & UNCERTAINTY CALIBRATION
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("7. Final Untouched 2024–2026 Test Results, Subgroups & Uncertainty Calibration", h1_s))

    fig4_p = os.path.join(rdir, "fig4_test_format_and_subgroups.png")
    if os.path.exists(fig4_p):
        story.append(Image(fig4_p, width=520, height=166))
        story.append(Paragraph("<i>Figure 5: 2024–2026 Test Runs MAE &amp; NDCG@11 by format (left &amp; center) and generalization across player experience &amp; 90+ day injury/layoff cohorts (right).</i>", cap_s))

    t_rows = [[
        Paragraph("<b>Format (N)</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>RMSE</b>", th_s), Paragraph("<b>±5r / ±10r / ±15r</b>", th_s),
        Paragraph("<b>Runs r / ρ</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>Wkts r</b>", th_s), Paragraph("<b>Top-11 %</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s)
    ]]
    for k in ["Test", "ODI", "T20", "Overall"]:
        b = fe["baseline_e6_0_test"][k]
        e = fe["final_exp6_3seed_ensemble_test"][k]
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
    story.append(mk_tbl(t_rows, [62, 58, 38, 86, 56, 56, 54, 56, 54]))
    story.append(Spacer(1, 5))

    sg = fe["player_group_generalization"]
    sub_rows = [[Paragraph("<b>Cohort / Uncertainty Metric</b>", th_s), Paragraph("<b>Test Rows</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>3-Seed Ensemble Std (Runs) / Diagnostic Note</b>", th_s)]]
    for k, lbl in [("exp_high_20plus", "Veteran Players (20+ Prior Ratings)"), ("exp_mid_5_to_19", "Established Players (5–19 Ratings)"), ("exp_low_1_to_4", "Emerging Players (1–4 Ratings)"), ("debutant_0_hist", "Format Debutants (0 Prior Ratings)"), ("layoff_90plus_days", "Returning From ≥ 90-Day Layoff")]:
        d = sg[k]
        sub_rows.append([Paragraph(lbl, tc_s), Paragraph(f"{d['n_rows']:,d}", tc_s), Paragraph(f"{d['runs_mae']:.2f}", tc_s), Paragraph(f"{d['wkts_mae']:.3f}", tc_s), Paragraph(f"Mean 3-Seed σ = {d['mean_ensemble_std_runs']:.3f} runs", tc_s)])
    sub_rows.append([Paragraph("<b>Ensemble & Conformal Calibration</b>", tc_s), Paragraph("50,647", tc_s), Paragraph(f"±{unc['conformal_90pct_halfwidth_runs']:.2f}", tc_s), Paragraph(f"σ_w={unc['mean_3seed_std_wkts']:.3f}", tc_s), Paragraph(f"<b>Spearman(σ, |err|) = {unc['ensemble_std_vs_abs_err_spearman']:.3f}</b> | Empirical 90% Interval Coverage = <b>{unc['empirical_test_90pct_coverage_pct']:.2f}%</b>", tc_s)])
    story.append(mk_tbl(sub_rows, [145, 55, 55, 55, 210], bg=c_sec))

    # =========================================================================
    # PAGE 8: STAGE 2 INDIA BENCHMARK & LIMITATIONS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("8. Stage 2 India Evaluation (130 Matches, 2024–2026) & Key Insights", h1_s))

    fig5_p = os.path.join(rdir, "fig5_match1478904_attention_and_stage2.png")
    if os.path.exists(fig5_p):
        story.append(Image(fig5_p, width=518, height=175))
        story.append(Paragraph("<i>Figure 6: Match 1478904 GAT1 attention shift from teammate-leaked Exp 3 to 100% opponent-focused Exp 6 (left), and Stage 2 India Squad/XI evaluation across 130 fixtures (right).</i>", cap_s))

    s_fmt = fe["stage2_selection_benchmark"]["by_format"]
    sel_rows = [[
        Paragraph("<b>Stage 2 Pool &amp; Selection Strategy</b>", th_s), Paragraph("<b>Overall (Mean ± Std)</b>", th_s),
        Paragraph("<b>Test (27)</b>", th_s), Paragraph("<b>ODI (26)</b>", th_s), Paragraph("<b>T20 (77)</b>", th_s)
    ], [
        Paragraph("<b>Setting A: 15-Man Squad (Active National Pool, 36 players)</b>", tc_s), Paragraph(f"{sel['set_a_mean']:.2f}% ± {sel['set_a_std']:.2f}% (XI Cov {sel['set_a_xi_cov']:.1f}%)", tc_s),
        Paragraph(f"{s_fmt['Test']['set_a_mean']:.1f}% ± {s_fmt['Test']['set_a_std']:.1f}%", tc_s), Paragraph(f"{s_fmt['ODI']['set_a_mean']:.1f}% ± {s_fmt['ODI']['set_a_std']:.1f}%", tc_s), Paragraph(f"{s_fmt['T20']['set_a_mean']:.1f}% ± {s_fmt['T20']['set_a_std']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting C: 15-Man Squad (Injury &amp; Retirement Filtered)</b>", tc_s), Paragraph(f"<b>{sel['set_c_mean']:.2f}% ± {sel['set_c_std']:.2f}%</b> (XI Cov {sel['set_c_xi_cov']:.1f}%)", tc_s),
        Paragraph(f"{s_fmt['Test']['set_c_mean']:.1f}% ± {s_fmt['Test']['set_c_std']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['ODI']['set_c_mean']:.1f}%</b> ± {s_fmt['ODI']['set_c_std']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_c_mean']:.1f}%</b> ± {s_fmt['T20']['set_c_std']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting B: Top-11 Unconstrained (From Touring Squad)</b>", tc_s), Paragraph(f"{sel['set_b_topk_mean']:.2f}% ± {sel['set_b_topk_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['Test']['set_b_topk']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['ODI']['set_b_topk']:.1f}%</b>", tc_s), Paragraph(f"{s_fmt['T20']['set_b_topk']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting B: Role-Constrained MILP (No Synergy, λ=0.0)</b>", tc_s), Paragraph(f"<b>{sel['set_b_nosyn_mean']:.2f}% ± {sel['set_b_nosyn_std']:.2f}%</b>", tc_s),
        Paragraph(f"<b>{s_fmt['Test']['set_b_nosyn']:.1f}%</b>", tc_s), Paragraph(f"{s_fmt['ODI']['set_b_nosyn']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_b_nosyn']:.1f}%</b>", tc_s)
    ], [
        Paragraph("<b>Setting B: Role-MILP + Fixed Synergy (λ=0.35)</b>", tc_s), Paragraph(f"{sel['set_b_syn_mean']:.2f}% ± {sel['set_b_syn_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['Test']['set_b_syn_mean']:.1f}% ± {s_fmt['Test']['set_b_syn_std']:.1f}%", tc_s), Paragraph(f"{s_fmt['ODI']['set_b_syn_mean']:.1f}% ± {s_fmt['ODI']['set_b_syn_std']:.1f}%", tc_s), Paragraph(f"{s_fmt['T20']['set_b_syn_mean']:.1f}% ± {s_fmt['T20']['set_b_syn_std']:.1f}%", tc_s)
    ]]
    story.append(mk_tbl(sel_rows, [190, 128, 66, 68, 68], bg=c_prim))
    story.append(Spacer(1, 6))

    story.append(Paragraph("9. Scientific Conclusions, Limitations & Future Roadmap", h1_s))
    conc_html = """
    • <b>What Actually Drove Experiment 6 Gains:</b> Controlled single-variable ablations prove that adding <b>CA-HBSS Bayesian rating pillars</b> (<i>r_bat, r_bowl, r_field</i>), fixing <b>format-accurate ODI over phases</b>, expanding historical context to <b>L=15 hybrid sequences</b>, embedding strictly pre-match <b>ASOF H2H graph edges</b>, switching to <b>Huber loss (δ=0.75)</b> with train-only <b>RobustScaler</b>, and ensembling 3 seeds consistently improve both point forecasts and match ranking across all three formats.<br/>
    • <b>Separating Stage 2 Heuristic Synergy from MILP Constraints:</b> Enforcing tactical role quotas via MILP (<b>70.77%</b> XI overlap) beats unconstrained Top-11 selection (70.42%), whereas adding an uncalibrated fixed 0.35 synergy weight slightly degrades overlap (70.00%). Synergy weights should be tuned or replaced with data-driven partnership metrics rather than assumed beneficial.<br/>
    • <b>Documented Dataset Boundaries &amp; Next Work:</b> Cricsheet lacks Indian red-ball Ranji/List-A Vijay Hazare ball-by-ball scorecards and global optical tracking speeds/pitch coordinates; global batting handedness/bowling style metadata remain ~93% sparse outside Tier-1/India pools. Future extensions can test Negative Binomial / hurdle distributional output heads for runs &amp; wickets and learn tournament-calibrated synergy coefficients.
    """
    story.append(Paragraph(conc_html, body_s))

    doc.build(story, canvasmaker=ResearchCanvas)
    art_p = "/Users/sunnycheerla/.gemini/antigravity/brain/6a6c5508-c8a2-4b11-9efe-3ca14e4b173f/CRICENGINE_AI_EXP6_REPORT.pdf"
    shutil.copyfile(pdf_path, art_p)
    print(f"Built Research Paper PDF:\n  1. {pdf_path}\n  2. {art_p}")


if __name__ == "__main__":
    build_pdf()
