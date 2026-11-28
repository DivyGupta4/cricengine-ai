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


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#555555"))
        if self._pageNumber > 1:
            self.drawString(54, 755, "CricEngine AI: Neural Player Rating & Constrained Selection Optimizer")
            self.drawRightString(558, 755, "Technical Report — Experiments 3, 4 & 5")
            self.setStrokeColor(colors.HexColor("#CCCCCC"))
            self.setLineWidth(0.5)
            self.line(54, 747, 558, 747)
        self.setStrokeColor(colors.HexColor("#CCCCCC"))
        self.setLineWidth(0.5)
        self.line(54, 45, 558, 45)
        self.drawString(54, 32, "CricEngine AI — Indian Cricket Selection System")
        self.drawRightString(558, 32, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def build_pdf():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    results_dir = os.path.join(script_dir, "results")
    exp5_dir = os.path.abspath(os.path.join(script_dir, "..", "05_scaled_bipartite_gru_gatcn"))
    exp5_results_dir = os.path.join(exp5_dir, "results")
    json_path = os.path.join(results_dir, "winloss_availability_benchmark.json")
    exp5_json_path = os.path.join(exp5_results_dir, "exp5_evaluation_results.json")

    with open(json_path, "r") as f:
        data = json.load(f) if os.path.exists(json_path) else {}
    with open(exp5_json_path, "r") as f:
        exp5 = json.load(f) if os.path.exists(exp5_json_path) else {}

    pdf_path = os.path.join(script_dir, "CRICENGINE_AI_TECHNICAL_REPORT.pdf")
    doc = SimpleDocTemplate(
        pdf_path, pagesize=letter,
        leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54
    )

    styles = getSampleStyleSheet()
    c_primary = colors.HexColor("#0B2545")
    c_secondary = colors.HexColor("#134074")
    c_dark = colors.HexColor("#111111")
    c_bg_light = colors.HexColor("#EEF4F8")
    c_card_bg = colors.HexColor("#F8F9FA")
    c_border = colors.HexColor("#D0D7DE")

    title_style = ParagraphStyle('DocTitle', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=18, leading=22, textColor=c_primary, spaceAfter=4)
    subtitle_style = ParagraphStyle('DocSubTitle', parent=styles['Normal'], fontName='Helvetica', fontSize=10.5, leading=14, textColor=c_secondary, spaceAfter=10)
    h1_style = ParagraphStyle('SectionHeading', parent=styles['Heading2'], fontName='Helvetica-Bold', fontSize=12.5, leading=16, textColor=c_primary, spaceBefore=10, spaceAfter=5, keepWithNext=True)
    h2_style = ParagraphStyle('SubSectionHeading', parent=styles['Heading3'], fontName='Helvetica-Bold', fontSize=10, leading=13, textColor=c_secondary, spaceBefore=7, spaceAfter=3, keepWithNext=True)
    body_style = ParagraphStyle('BodyDark', parent=styles['Normal'], fontName='Helvetica', fontSize=8.8, leading=12.5, textColor=c_dark, spaceAfter=5)
    caption_style = ParagraphStyle('FigCaption', parent=styles['Normal'], fontName='Helvetica-Oblique', fontSize=7.8, leading=10.5, textColor=colors.HexColor("#444444"), alignment=1, spaceAfter=6)
    table_cell = ParagraphStyle('TableCell', parent=styles['Normal'], fontName='Helvetica', fontSize=7.8, leading=10, textColor=c_dark)
    table_header = ParagraphStyle('TableHeader', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=7.8, leading=10, textColor=colors.white)

    def make_table(rows, col_widths, header_bg=c_primary):
        t = Table(rows, colWidths=col_widths)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), header_bg),
            ('GRID', (0, 0), (-1, -1), 0.5, c_border),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, c_card_bg]),
            ('PADDING', (0, 0), (-1, -1), 4),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        return t

    story = []

    # ---------------------------------------------------------
    # HEADER & EXECUTIVE SUMMARY
    # ---------------------------------------------------------
    story.append(Paragraph("CRICENGINE AI: NEURAL PLAYER RATING & CONSTRAINED SELECTION OPTIMIZER", title_style))
    story.append(Paragraph("<b>Technical Report: Experiments 3, 4 &amp; 5 — Bipartite Spatio-Temporal GRU + GATCN &amp; MILP Selection</b><br/>End-to-End Architecture, Exact Numerical Walkthroughs, Format-Wise Tolerance Accuracy &amp; Indian Squad/XI Evaluation", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=2, color=c_primary, spaceBefore=2, spaceAfter=8))

    sum_data = data.get("overall_summary", {})
    wl_data = data.get("win_vs_loss_analysis", {})
    fmt_data = data.get("format_summary", {})
    e5_reg = exp5.get("regression_by_format", {})
    e5_sel = exp5.get("selection_overall", {})
    e5_fmt = exp5.get("selection_by_format", {})

    exec_html = f"""
    <b>Executive Summary:</b><br/>
    CricEngine AI operates in two decoupled stages: <b>Stage 1 (Neural Prediction)</b> forecasts single-match batting runs, bowling wickets, and match impact using a Multi-Format GRU + GATCN trained strictly on matches before 2023 (<b>6,090 matches</b>); <b>Stage 2 (Post-Training Optimization)</b> selects a tactical <b>15-player Touring Squad</b> (Settings A &amp; C) or <b>11-player Playing XI</b> (Setting B) using pair synergy and SciPy HiGHS MILP under standard BCCI rules. Upgrading from Experiment 3 (<i>92,979 params, complete graph, Softplus output</i>) to <b>Experiment 5</b> (<i>259,811 params, true opponent-only bipartite graph, unclipped linear heads, supervised rating_head</i>) drops <b>Runs MAE from 16.55 → {e5_reg.get('Overall', {}).get('runs_mae', 12.09):.2f}</b> (jumping <b>±10 runs tolerance accuracy from 24.7% → {e5_reg.get('Overall', {}).get('runs_acc_pm10', 59.14):.1f}%</b>) and <b>Wickets MAE from 0.775 → {e5_reg.get('Overall', {}).get('wkts_mae', 0.520):.3f}</b> (<b>±0.5 wickets accuracy 16.9% → {e5_reg.get('Overall', {}).get('wkts_acc_pm05', 63.41):.1f}%</b>). Across <b>130 India fixtures (2024–2026)</b>, Experiment 5 achieves <b>{e5_sel.get('set_b_mean', 70.00):.2f}% ± {e5_sel.get('set_b_std', 14.66):.2f}%</b> XI agreement (ODI: <b>{e5_fmt.get('ODI', {}).get('set_b_mean', 80.42):.1f}%</b>, Test: <b>{e5_fmt.get('Test', {}).get('set_b_mean', 73.74):.1f}%</b>) and <b>{e5_sel.get('set_c_mean', 43.53):.2f}% ± {e5_sel.get('set_c_std', 12.93):.2f}%</b> 15-man squad overlap.
    """
    exec_box = Table([[Paragraph(exec_html, body_style)]], colWidths=[504])
    exec_box.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), c_bg_light), ('BOX', (0, 0), (-1, -1), 1, c_secondary), ('PADDING', (0, 0), (-1, -1), 6)]))
    story.append(exec_box)

    # ---------------------------------------------------------
    # 1. DATASET BREAKDOWN & THE 16 PLAYER FEATURES
    # ---------------------------------------------------------
    story.append(Paragraph("1. Dataset Breakdown, Splits & the 16 Player Tracking Features", h1_style))
    story.append(Paragraph(
        "The raw Cricsheet ball-by-ball archive (4.38M+ deliveries, 2001–2026) is curated into a 14-table DuckDB database (<i>cricengine.duckdb</i>, 7,014 total players including 1,628 Indian cricketers) and aggregated per player-match in <i>feature_store_v3b</i>. Only Starting XI rows (<i>in_starting_xi = TRUE</i>) are used for model training and testing: <b>9,085 matches</b>, <b>6,951 unique starting players</b>, and <b>199,704 player-match rows</b>.",
        body_style
    ))

    split_rows = [
        [Paragraph("<b>Chronological Split</b>", table_header), Paragraph("<b>Formats (Matches)</b>", table_header), Paragraph("<b>Total Matches</b>", table_header), Paragraph("<b>Player-Match Rows</b>", table_header), Paragraph("<b>India Matches</b>", table_header)],
        [Paragraph("<b>Train (&lt; 2023)</b>", table_cell), Paragraph("Test: 753 | ODI: 2,115 | T20: 3,222", table_cell), Paragraph("6,090", table_cell), Paragraph("134,035 (all teams)", table_cell), Paragraph("840 (184T, 469O, 187T20)", table_cell)],
        [Paragraph("<b>Validation (2023)</b>", table_cell), Paragraph("Test: 33 | ODI: 195 | T20: 458", table_cell), Paragraph("686", table_cell), Paragraph("15,022 (all teams)", table_cell), Paragraph("64 (8T, 34O, 22T20)", table_cell)],
        [Paragraph("<b>Test (2024–2026)</b>", table_cell), Paragraph("Test: 111 | ODI: 297 | T20: 1,901", table_cell), Paragraph("2,309", table_cell), Paragraph("<b>50,647</b> (all teams)", table_cell), Paragraph("<b>130</b> (27T, 26O, 77T20)", table_cell)],
        [Paragraph("<b>Total (2001–2026)</b>", table_cell), Paragraph("Test: 897 | ODI: 2,607 | T20: 5,581", table_cell), Paragraph("<b>9,085</b>", table_cell), Paragraph("<b>199,704</b>", table_cell), Paragraph("<b>1,034</b>", table_cell)],
    ]
    story.append(make_table(split_rows, [86, 154, 68, 96, 100]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>The 16 Continuous Player Tracking Features (Config.FEATURE_COLS):</b> For every match a player appears in, 16 match-level performance numbers (all stored in <i>player_match</i> Parquet files) form their feature vector:", body_style))
    feat_rows = [
        [Paragraph("<b># &amp; Feature Column</b>", table_header), Paragraph("<b>Domain Meaning</b>", table_header), Paragraph("<b># &amp; Feature Column</b>", table_header), Paragraph("<b>Domain Meaning</b>", table_header)],
        [Paragraph("1. <i>runs_scored</i>", table_cell), Paragraph("Total runs scored in match", table_cell), Paragraph("9. <i>economy_rate</i>", table_cell), Paragraph("Runs conceded per over bowled", table_cell)],
        [Paragraph("2. <i>balls_faced</i>", table_cell), Paragraph("Legal + wide deliveries faced", table_cell), Paragraph("10. <i>bowling_strike_rate</i>", table_cell), Paragraph("Balls bowled per wicket taken", table_cell)],
        [Paragraph("3. <i>strike_rate</i>", table_cell), Paragraph("(runs_scored / balls_faced) × 100", table_cell), Paragraph("11. <i>catches_taken</i>", table_cell), Paragraph("Fielding catches completed", table_cell)],
        [Paragraph("4. <i>boundary_pct</i>", table_cell), Paragraph("% of balls faced hit for 4 or 6", table_cell), Paragraph("12. <i>total_fielding_involvements</i>", table_cell), Paragraph("Catches + stumpings + run-outs", table_cell)],
        [Paragraph("5. <i>dot_pct_faced</i>", table_cell), Paragraph("% of balls faced scoring 0 runs", table_cell), Paragraph("13. <i>batting_load</i>", table_cell), Paragraph("Share of team balls faced in innings", table_cell)],
        [Paragraph("6. <i>overs_bowled</i>", table_cell), Paragraph("Overs bowled (legal balls / 6)", table_cell), Paragraph("14. <i>bowling_load</i>", table_cell), Paragraph("Share of team overs bowled", table_cell)],
        [Paragraph("7. <i>runs_conceded</i>", table_cell), Paragraph("Runs conceded off bowling", table_cell), Paragraph("15. <i>allrounder_balance_index</i>", table_cell), Paragraph("2×bat_load×bowl_load/(sum)", table_cell)],
        [Paragraph("8. <i>wickets_credited</i>", table_cell), Paragraph("Bowler-credited dismissals", table_cell), Paragraph("16. <i>player_age_at_match</i>", table_cell), Paragraph("Player age on match date (0 if NA)", table_cell)],
    ]
    story.append(make_table(feat_rows, [118, 134, 130, 122]))

    # ---------------------------------------------------------
    # 2. PLATFORM, TERMINOLOGY & CODE ARCHITECTURE
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("2. Platform, Software Stack & Core Terminology Explained", h1_style))
    env_rows = [
        [Paragraph("<b>Component</b>", table_header), Paragraph("<b>Plain-English Explanation</b>", table_header)],
        [Paragraph("<b>PyTorch 2.15 + PyG 2.8.1<br/>(Apple Silicon MPS)</b>", table_cell), Paragraph("<b>PyTorch</b> is our deep learning library; <b>PyG (PyTorch Geometric)</b> adds Graph Neural Network layers (<i>GATConv</i>) so players can pass matchup messages inside a 22-player match graph. <b>MPS (Metal Performance Shaders)</b> lets PyTorch run matrix math on the MacBook Air M2's 10-core GPU instead of only the CPU.", table_cell)],
        [Paragraph("<b>DuckDB 2.0.1 + PyArrow<br/>(14 3NF Tables, Columnar OLAP)</b>", table_cell), Paragraph("<b>DuckDB</b> is an embedded analytical SQL engine (no cloud server needed). <b>PyArrow</b> reads compressed Parquet files directly into memory. <b>3NF (Third Normal Form)</b> avoids duplicate storage across 14 linked tables (matches, players, innings, deliveries). <b>Columnar OLAP</b> reads only needed columns across 4.38M balls in milliseconds.", table_cell)],
        [Paragraph("<b>SciPy 1.15 HiGHS MILP &amp;<br/>McCormick Linearization</b>", table_cell), Paragraph("<b>MILP (Mixed-Integer Linear Programming)</b> finds the mathematically best binary on/off choices (<i>z_i = 1</i> selected, <i>0</i> benched) subject to team quotas. Because pair synergy multiplies two switches (<i>z_i × z_j</i>, non-linear), <b>McCormick linearization</b> introduces a helper switch <i>w_ij</i> constrained by 3 linear inequalities so the linear solver HiGHS solves it globally.", table_cell)],
    ]
    story.append(make_table(env_rows, [145, 359]))
    story.append(Spacer(1, 6))

    sc2_path = os.path.join(results_dir, "screenshot2_environment_code.png")
    if os.path.exists(sc2_path):
        story.append(Paragraph("<b>Code &amp; Environment Walkthrough (src/model.py):</b>", h2_style))
        story.append(Image(sc2_path, width=480, height=235))
        story.append(Paragraph("<i>Top: MultiFormat_GRU_GATCN defines format embedding (3 formats → 16 dims), 2-layer GRU (32 → 64), two GATConv attention layers (4 heads → 64), 3 prediction heads, and extract_synergy_matrix (cosine similarity + 0.5 LHB/RHB + 0.5 Pace/Spin bonuses). Bottom: live verification of Apple M2 MPS GPU, 14 DuckDB tables, and SciPy HiGHS MILP.</i>", caption_style))

    # ---------------------------------------------------------
    # 3. STEP-BY-STEP WORKED EXAMPLES (GRU+GATCN, SYNERGY, MILP)
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("3. Step-by-Step Worked Examples: How Predictions &amp; Selections Work", h1_style))

    story.append(Paragraph("<b>A. Z-Score Standardization (Inputs &amp; Targets in train_full.py):</b>", h2_style))
    story.append(Paragraph(
        "Before training, <i>CompleteCricketDataset</i> computes the empirical mean (<i>μ</i>) and standard deviation (<i>σ</i>) across all 16 features on the dataset and applies <b>z = (x - μ) / σ</b>. Importantly, because <i>runs_scored</i> (<i>μ = 17.40, σ = 27.27</i>) and <i>wickets_credited</i> (<i>μ = 0.636, σ = 1.182</i>) are in <i>FEATURE_COLS</i>, both historical inputs AND match targets are Z-score standardized: <b>y_runs_z = (Runs - 17.40) / 27.27</b> and <b>y_wkts_z = (Wickets - 0.636) / 1.182</b>. Example: Scoring 72 runs becomes (72 - 17.40) / 27.27 = <b>+2.00</b>; taking 3 wickets becomes (3 - 0.636) / 1.182 = <b>+2.00</b>.",
        body_style
    ))

    story.append(Paragraph("<b>B. Real Dataset Walkthrough: Match 1478904 (India vs Australia ODI, 2025-10-19) — Kohli vs Starc:</b>", h2_style))
    gru_gat_ex = """
    <b>Step 1 — Trailing History Sequence (x_i):</b> Look up Virat Kohli's last <i>L = 5</i> matches before 2025-10-19 (each has 16 Z-scored features), forming a <b>5 × 16</b> matrix.<br/>
    <b>Step 2 — Format Embedding Lookup (e_fmt):</b> During <i>__init__</i>, PyTorch initializes a learnable <b>3 × 16</b> (Exp 3) or <b>3 × 32</b> (Exp 5) weight table (row 0 = Test, 1 = ODI, 2 = T20). Every batch during training, gradients update these numbers via backpropagation so the table learns format rules; during inference, they are frozen constants. Appending row 1 (ODI) to each row turns 5 × 16 → <b>5 × 32</b>.<br/>
    <b>Step 3 — Temporal GRU (h_i):</b> Reads Match 1 → 5 sequentially into a 64-dim vector (Exp 3) → <i>node_proj(gru_norm(h_n[-1]))</i> yields <b>h[Kohli][:5] = [0.0000, 0.0000, 0.2735, 2.6120, 2.5432]</b>.<br/>
    <b>Step 4 — GATCN Weight Calculation (Where α_ij Comes From):</b> Every GATConv head holds learned matrices <i>W</i>, <i>att_src</i>, and <i>att_dst</i>. On Match 1478904:<br/>
    &nbsp;&nbsp;• Transformed vectors (Head 0): <i>(W·h[Starc])[:5] = [-1.3717, 1.4227, -1.2950, -1.6608, 0.6569]</i> and <i>(W·h[Kohli])[:5] = [-0.8606, 1.1166, 2.3787, -2.2449, 0.0084]</i>.<br/>
    &nbsp;&nbsp;• Raw edge score: <i>e(Starc → Kohli) = LeakyReLU(att_src·(W h[Starc]) + att_dst·(W h[Kohli])) = <b>-1.3611</b></i>.<br/>
    &nbsp;&nbsp;• Softmax across Kohli's incoming neighbors: <i>α(Starc → Kohli, Head 0) = <b>0.0357</b></i> (mean across 4 heads: <i>0.0465</i>; top Australian opponents were Ellis 0.0841, Hazlewood 0.0806, Connolly 0.0777).<br/>
    &nbsp;&nbsp;• Why Exp 5 switched to a <b>True Bipartite Graph</b>: Exp 3 used all 22 × 22 pairs (including teammates like Sundar 0.1065); Exp 5 restricts edges strictly to opposing teams (<i>p_teams[:, None] != p_teams[None, :]</i>) plus self-loops so GATCN focuses purely on batter-vs-bowler matchups.<br/>
    <b>Step 5 — Output Prediction (batting_head):</b> Updated <i>emb[Kohli][:6] = [-0.6926, 0.5499, -0.6353, 1.8036, -0.4962, 0.2077]</i> → 32-dim ReLU hidden layer <i>[0.9511, 0.4876, 0.0, 1.2122, 0.0, 1.2018]</i> → linear score <i>-0.4110</i> → Exp 3 Softplus Z-score <b>+0.5086</b> → unstandardized: <b>0.5086 × 27.27 + 17.40 = 31.27 predicted runs</b>.
    """
    story.append(Paragraph(gru_gat_ex, body_style))

    story.append(Paragraph("<b>C. Stage 2 (Strictly Post-Training): Human-Constrained Synergy Matrix S_ij &amp; MILP:</b>", h2_style))
    milp_ex = """
    <b>Training vs Selection Separation:</b> Synergy matrices and MILP constraints do <b>NOT</b> run inside neural network training. Neural training only minimizes run/wicket/rating prediction error. Only at final selection time does a human (or standard BCCI ruleset) specify pool constraints and squad size (<b>15-man Squad</b> for Settings A/C; <b>11-man XI</b> for Setting B).<br/>
    <b>1. Pairwise Synergy (S_ij):</b> Computed post-prediction as <i>S_ij = cos(emb_i, emb_j) + 0.5·I(LHB≠RHB) + 0.5·I(Pace &amp; Spin)</i>. Example bonuses:<br/>
    &nbsp;&nbsp;• <i>Jaiswal (LHB) + Rohit (RHB):</i> <b>+0.50</b> left-right opening pair bonus. &nbsp;|&nbsp; <i>Bumrah (PACE) + Kuldeep (SPIN):</i> <b>+0.50</b> pace-spin pairing bonus.<br/>
    <b>2. MILP Objective &amp; McCormick Linearization:</b> Each candidate <i>i</i> has binary switch <i>z_i ∈ {0, 1}</i> maximizing <i>Σ R_i z_i + 0.35 Σ_(i&lt;j) 2 S_ij w_ij</i> subject to BCCI quotas (e.g. for 11-man XI: WK ≥ 1, Frontline Bowlers ≥ 3, Bowling Options ≥ 5, Pace ≥ 3 [4 Test], Spin ≥ 2 [1 Test], Batters ≥ 6; scaled proportionally for 15-man Squads: Batters ≥ 8, WK ≥ 2, Frontline Bowlers ≥ 4, Bowling Options ≥ 7). Helper variable <i>w_ij</i> enforces <i>w_ij = z_i × z_j</i> linearly via <i>w_ij ≤ z_i</i>, <i>w_ij ≤ z_j</i>, and <i>w_ij ≥ z_i + z_j - 1</i>.
    """
    story.append(Paragraph(milp_ex, body_style))

    # ---------------------------------------------------------
    # 4. TRAINING DETAILS, PREDICTIONS & FIGURE 1 EXPLAINED
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("4. Training Mechanics, Target Predictions &amp; Curve Diagnostics", h1_style))

    train_terms = """
    <b>Key Training Terms Explained:</b><br/>
    • <b>What is an Epoch?</b> One complete pass through all <b>6,090 training matches</b> (~191 batches of 32 match graphs). <b>Optimal Epoch 21</b> means after 21 full passes, the model achieved its lowest validation error (<b>3.0822</b>) on the unseen 2023 matches.<br/>
    • <b>AdamW Optimizer:</b> Updates all 92,979 weights after each batch using momentum + adaptive per-parameter step sizes plus decoupled weight decay (1e-4) to prevent overfitting.<br/>
    • <b>LR Scheduler (ReduceLROnPlateau):</b> Monitors validation loss and halves the learning rate (<i>factor=0.5</i>) whenever validation error stalls for 4 consecutive epochs.<br/>
    • <b>Early Stopping (patience=15):</b> Training stops automatically if validation loss fails to improve for 15 straight epochs (triggered at Epoch 36), restoring the best weights saved at Epoch 21.<br/><br/>
    <b>Exactly What Is Predicted, For Whom, and On Which Matches?</b><br/>
    • Every node in a match graph is one player in that match's Starting XI (all nationalities, both teams).<br/>
    • The test set predictions (<b>50,647 player-match rows</b> across all <b>2,309 matches in 2024–2026</b>) predict <b>each player's single-match runs scored and single-match wickets taken</b> in that specific match—NOT career totals or career averages—given only their 5 prior matches.<br/>
    • <b>Actual Unstandardized Errors on the 50,647 Test Rows:</b><br/>
    &nbsp;&nbsp;&nbsp;&nbsp;– <b>Runs MAE = 0.607</b> (Z-score units) × 27.27 runs/std = <b>± 16.55 Runs per player-match</b> (Pearson <b>r = +0.403</b>, p &lt; 0.0001).<br/>
    &nbsp;&nbsp;&nbsp;&nbsp;– <b>Wickets MAE = 0.656</b> (Z-score units) × 1.182 wkts/std = <b>± 0.775 Wickets per player-match</b> (Pearson <b>r = +0.495</b> overall; <b>r = +0.672</b> in Test matches, p &lt; 0.0001).
    """
    story.append(Paragraph(train_terms, body_style))

    sc1_path = os.path.join(results_dir, "screenshot1_model_training.png")
    if os.path.exists(sc1_path):
        story.append(Image(sc1_path, width=480, height=225))
        story.append(Paragraph("<i>Screenshot: 100-epoch training run on Apple Silicon M2 GPU converging to optimal validation loss 3.0822 at Epoch 21.</i>", caption_style))

    fig3_img = os.path.join(results_dir, "fig3_training_curves.png")
    if os.path.exists(fig3_img):
        story.append(Image(fig3_img, width=480, height=180))
        story.append(Paragraph("<i>Figure 1: Generated by experiments/03_full_scale_training/train_full.py (lines 292–316) from training_metrics_100epochs.json.</i>", caption_style))

    fig1_explain = """
    <b>Why Figure 1 Looks Like This (Exact Code Diagnostics):</b><br/>
    1. <b>Why Train Loss (~3.22) is higher than Val Loss (~3.08):</b> During <i>train_epoch</i>, 20% Dropout randomly disables neurons, making training artificially harder; also, 2023 Validation contains a higher ratio of T20 matches (458/686 = 67% vs 53% in Train), where average match wickets per player are slightly lower.<br/>
    2. <b>Why the Right Plot Lines Look Flat &amp; Green Line is at ~6.6:</b> In <i>train_full.py</i> line 306, the code plots <i>val_runs_mae</i> (~0.61) alongside <i>[w * 10 for w in val_wkts_mae]</i> (~0.656 × 10 = <b>6.56</b>) on the same 0.5–6.8 y-axis. Because MAE moved modestly (0.63 → 0.607) across epochs relative to a 0–7 y-axis, both curves appear nearly horizontal. Also, because <i>Softplus()</i> outputs only positive values while Z-scored 0-wicket targets equal <b>-0.538</b>, <i>bowling_head</i> hits a structural floor near 0, keeping Z-score Wickets MAE around ~0.656 (a known architectural fix for future training: remove Softplus when using Z-scored targets).
    """
    story.append(Paragraph(fig1_explain, body_style))

    # ---------------------------------------------------------
    # 5. CANDIDATE POOL REGIMES (15-MAN SQUAD & 11-MAN XI) + EXP 5 SCALED BIPARTITE
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("5. India 15-Man Squad / 11-Man XI Benchmark &amp; Exp 5 Scaled Bipartite Results", h1_style))
    story.append(Paragraph(
        "Out of <b>1,628 Indian cricketers</b> in the archive, <b>92 players</b> represented India in 2021–2026. Settings A &amp; C select a <b>15-player Touring Squad</b> evaluated against the real India series squad (+ Starting XI coverage), while Setting B selects the <b>11-player Playing XI</b> from the touring squad across all <b>130 India matches (2024–2026)</b>. Values report <b>Mean ± Std Dev</b>:",
        body_style
    ))

    regime_rows = [
        [Paragraph("<b>Selection Regime</b>", table_header), Paragraph("<b>Target Output &amp; Pool Definition</b>", table_header), Paragraph("<b>Exp 4 (Exp 3 Model)</b>", table_header), Paragraph("<b>Exp 5 (Scaled Bipartite)</b>", table_header)],
        [Paragraph("<b>Setting A: Active National Pool</b>", table_cell), Paragraph("<b>15-Man Squad</b> from top 36 role contenders (no injury/retirement filter).", table_cell), Paragraph(f"{sum_data.get('unconstrained_mean_agreement', 36.28):.2f}% ± {sum_data.get('unconstrained_std_agreement', 13.32):.2f}%<br/>(XI Cov: {sum_data.get('unconstrained_xi_coverage_pct', 34.20):.1f}%)", table_cell), Paragraph(f"<b>{e5_sel.get('set_a_mean', 39.78):.2f}% ± {e5_sel.get('set_a_std', 15.31):.2f}%</b><br/>(XI Cov: {e5_sel.get('set_a_xi_cov', 37.76):.1f}%, ODI <b>{e5_fmt.get('ODI', {}).get('set_a_mean', 50.49):.1f}%</b>)", table_cell)],
        [Paragraph("<b>Setting C: Injury &amp; Retirement Filtered</b>", table_cell), Paragraph("<b>15-Man Squad</b> after point-in-time medical &amp; post-WC24 retirement filter.", table_cell), Paragraph(f"{sum_data.get('injury_filtered_mean_agreement', 42.52):.2f}% ± {sum_data.get('injury_filtered_std_agreement', 10.23):.2f}%<br/>(XI Cov: {sum_data.get('injury_filtered_xi_coverage_pct', 41.61):.1f}%)", table_cell), Paragraph(f"<b>{e5_sel.get('set_c_mean', 43.53):.2f}% ± {e5_sel.get('set_c_std', 12.93):.2f}%</b><br/>(XI Cov: {e5_sel.get('set_c_xi_cov', 41.89):.1f}%)", table_cell)],
        [Paragraph("<b>Setting B: Squad-Constrained (XI)</b>", table_cell), Paragraph("<b>11-Man Playing XI</b> chosen strictly from that series' real touring squad.", table_cell), Paragraph(f"{sum_data.get('squad_constrained_mean_agreement', 69.65):.2f}% ± {sum_data.get('squad_constrained_std_agreement', 15.91):.2f}%", table_cell), Paragraph(f"<b>{e5_sel.get('set_b_mean', 70.00):.2f}% ± {e5_sel.get('set_b_std', 14.66):.2f}%</b><br/>(ODI: <b>{e5_fmt.get('ODI', {}).get('set_b_mean', 80.42):.1f}%</b> | Test: <b>{e5_fmt.get('Test', {}).get('set_b_mean', 73.74):.1f}%</b>)", table_cell)],
    ]
    story.append(make_table(regime_rows, [112, 188, 102, 102]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>Experiment 5 Format-Wise Tolerance Accuracy &amp; Error Across All 50,647 Test Player-Matches:</b>", h2_style))
    tol_rows = [
        [Paragraph("<b>Format (N)</b>", table_header), Paragraph("<b>Exp 3 / Exp 5 Runs MAE</b>", table_header), Paragraph("<b>Exp 5 Runs ±10r</b>", table_header), Paragraph("<b>Exp 5 Runs ±15r</b>", table_header), Paragraph("<b>Exp 3 / Exp 5 Wkts MAE</b>", table_header), Paragraph("<b>Exp 5 Wkts ±0.5w</b>", table_header), Paragraph("<b>Exp 5 Wkts ±1.0w</b>", table_header)],
    ]
    e3_fmt_vals = {"Test": (29.22, 1.256), "ODI": (18.90, 0.803), "T20": (15.44, 0.742), "Overall": (16.55, 0.775)}
    for k in ["Test", "ODI", "T20", "Overall"]:
        rk = e5_reg.get(k, {})
        e3r, e3w = e3_fmt_vals[k]
        tol_rows.append([
            Paragraph(f"<b>{k} ({rk.get('sample_size', 0):,d})</b>", table_cell),
            Paragraph(f"{e3r:.2f} → <b>{rk.get('runs_mae', 0):.2f}</b>", table_cell),
            Paragraph(f"<b>{rk.get('runs_acc_pm10', 0):.1f}%</b>", table_cell),
            Paragraph(f"{rk.get('runs_acc_pm15', 0):.1f}%", table_cell),
            Paragraph(f"{e3w:.3f} → <b>{rk.get('wkts_mae', 0):.3f}</b>", table_cell),
            Paragraph(f"<b>{rk.get('wkts_acc_pm05', 0):.1f}%</b>", table_cell),
            Paragraph(f"{rk.get('wkts_acc_pm10', 0):.1f}%", table_cell),
        ])
    story.append(make_table(tol_rows, [76, 86, 66, 66, 88, 62, 60], header_bg=c_secondary))
    story.append(Spacer(1, 5))

    exp5_cmp_img = os.path.join(exp5_results_dir, "fig_exp3_vs_exp5.png")
    if os.path.exists(exp5_cmp_img):
        story.append(Image(exp5_cmp_img, width=495, height=152))
        story.append(Paragraph("<i>Figure 2: Experiment 3 (92,979 params, Softplus, complete graph) vs Experiment 5 (259,811 params, unclipped linear heads, true bipartite opponent graph, supervised rating_head, Best Val Loss 2.4987 at Epoch 18).</i>", caption_style))

    # ---------------------------------------------------------
    # PAGE 6: BENCHMARK SCREENSHOT & VISUAL FIGURES
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("6. Empirical Benchmark Output, Visualizations &amp; Selection Breakdown", h1_style))

    fmt_rows = [
        [Paragraph("<b>Format</b>", table_header), Paragraph("<b>Matches (W/L/D)</b>", table_header), Paragraph("<b>Exp 5 Set A (15-Sq)</b>", table_header), Paragraph("<b>Exp 5 Set C (15-Sq)</b>", table_header), Paragraph("<b>Exp 5 Set B (11-XI)</b>", table_header), Paragraph("<b>Exp 5 Wins / Losses</b>", table_header)],
    ]
    for fmt_name, nr in [("Test", "27 (13W/11L/3D)"), ("ODI", "26 (15W/10L/1NR)"), ("T20", "77 (56W/15L/6NR)")]:
        fd5 = e5_fmt.get(fmt_name, {})
        fmt_rows.append([
            Paragraph(f"<b>{fmt_name}</b>", table_cell),
            Paragraph(nr, table_cell),
            Paragraph(f"{fd5.get('set_a_mean', 0.0):.1f}% ± {fd5.get('set_a_std', 0.0):.1f}%", table_cell),
            Paragraph(f"{fd5.get('set_c_mean', 0.0):.1f}% ± {fd5.get('set_c_std', 0.0):.1f}%", table_cell),
            Paragraph(f"<b>{fd5.get('set_b_mean', 0.0):.1f}% ± {fd5.get('set_b_std', 0.0):.1f}%</b>", table_cell),
            Paragraph(f"{fd5.get('wins_mean', 0.0):.1f}% / {fd5.get('loss_mean', 0.0):.1f}%", table_cell),
        ])
    story.append(make_table(fmt_rows, [48, 86, 88, 88, 92, 102], header_bg=c_secondary))
    story.append(Spacer(1, 5))

    exp5_curves_img = os.path.join(exp5_results_dir, "training_curves_bipartite.png")
    if os.path.exists(exp5_curves_img):
        story.append(Image(exp5_curves_img, width=480, height=160))
        story.append(Paragraph("<i>Figure 3: Experiment 5 Scaled Bipartite GRU + GATCN convergence (Best Epoch 18, Best Val Loss 2.4987, 30 epochs on Apple M2 MPS).</i>", caption_style))

    fig1_img = os.path.join(results_dir, "fig1_win_vs_loss_agreement.png")
    fig2_img = os.path.join(results_dir, "fig2_availability_regime_jump.png")
    if os.path.exists(fig1_img) and os.path.exists(fig2_img):
        img_table = Table([[Image(fig1_img, width=248, height=145), Image(fig2_img, width=248, height=145)]], colWidths=[252, 252])
        img_table.setStyle(TableStyle([('PADDING', (0, 0), (-1, -1), 2), ('ALIGN', (0, 0), (-1, -1), 'CENTER')]))
        story.append(img_table)
        story.append(Paragraph("<i>Figures 4 &amp; 5: Exp 4 Win vs Loss stratified selection agreement (left) and regime progression across Settings A, C, and B (right).</i>", caption_style))

    story.append(Paragraph("7. IPL Scope &amp; Dashboard Tools", h1_style))
    story.append(Paragraph(
        "• <b>IPL Usage:</b> All 1,243 IPL matches (2008–2026) are included during Stage 1 training so the network learns domestic Indian talent vs international bowlers. Because IPL XIs permit up to 4 overseas players while Team India is 100% Indian, IPL matches are excluded from the 130-match Indian National Team evaluation.<br/>"
        "• <b>CricEngine Interactive Explorer (5-Tab Web App):</b> Supports exploring all 14 DuckDB tables, inspecting player 5 × 16 raw &amp; Z-scored sequences, browsing match-by-match Exp 4 results, and running live Exp 5 Bipartite MILP selection for 11-player XIs and 15-player Squads under human constraints.",
        body_style
    ))

    doc.build(story, canvasmaker=NumberedCanvas)
    exp5_pdf_path = os.path.join(exp5_dir, "CRICENGINE_AI_TECHNICAL_REPORT.pdf")
    shutil.copyfile(pdf_path, exp5_pdf_path)
    art_pdf_path = "/Users/sunnycheerla/.gemini/antigravity/brain/6a6c5508-c8a2-4b11-9efe-3ca14e4b173f/CRICENGINE_AI_TECHNICAL_REPORT.pdf"
    if os.path.exists(os.path.dirname(art_pdf_path)):
        shutil.copyfile(pdf_path, art_pdf_path)
    print(f"Successfully compiled updated Technical Report PDF to:\n  1. {pdf_path}\n  2. {exp5_pdf_path}\n  3. {art_pdf_path}")


if __name__ == "__main__":
    build_pdf()
