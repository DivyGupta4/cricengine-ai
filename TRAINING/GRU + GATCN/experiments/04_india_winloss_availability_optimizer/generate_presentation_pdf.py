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
            self.drawRightString(558, 755, "Technical Report — Experiment 4")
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
    json_path = os.path.join(results_dir, "winloss_availability_benchmark.json")

    with open(json_path, "r") as f:
        data = json.load(f) if os.path.exists(json_path) else {}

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
    story.append(Paragraph("CRICENGINE AI: NEURAL PLAYER RATING & CONSTRAINED PLAYING XI OPTIMIZER", title_style))
    story.append(Paragraph("<b>Technical Report: Experiment 4 — Win/Loss Stratification & Availability-Constrained Selection</b><br/>Multi-Format GRU + GATCN Spatio-Temporal Graph Architecture & MILP Optimization", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=2, color=c_primary, spaceBefore=2, spaceAfter=8))

    sum_data = data.get("overall_summary", {})
    wl_data = data.get("win_vs_loss_analysis", {})
    fmt_data = data.get("format_summary", {})

    exec_html = f"""
    <b>Executive Summary:</b><br/>
    CricEngine AI predicts single-match batting runs and bowling wickets for every player in a fixture using a Multi-Format GRU + GATCN neural network trained on <b>6,090 international & franchise matches (&lt;2023)</b>, then selects the optimal 11-player Indian team via Mixed-Integer Linear Programming (MILP). Across <b>130 Indian National Team fixtures (2024–2026)</b>, incorporating point-in-time squad availability lifts team agreement from <b>{sum_data.get('unconstrained_mean_agreement', 25.66):.2f}%</b> (unfiltered pool) to <b>{sum_data.get('squad_constrained_mean_agreement', 69.65):.2f}%</b> (<b>~7.7 / 11 players</b>). Stratified within every individual format, model agreement is higher in Indian Wins than Losses (Test: <b>75.5% vs 74.4%</b>, ODI: <b>84.2% vs 83.6%</b>, T20I: <b>63.8% vs 59.4%</b>).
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

    story.append(Paragraph("<b>B. Worked Example of Multi-Format GRU + GATCN (Virat Kohli vs Mitchell Starc in an ODI):</b>", h2_style))
    gru_gat_ex = """
    <b>Step 1 — Trailing History Sequence (x_i):</b> Look up Kohli's last <i>L = 5</i> matches before match day (each match has 16 Z-scored numbers), giving a <b>5 × 16</b> table.<br/>
    <b>Step 2 — Attach Format Tag (e_fmt):</b> Look up the learned 16-number vector for <i>ODI (index=1)</i> and append it to every row of Kohli's table → now <b>5 × 32</b>. This warns the network: "Interpret 45 off 30 balls under ODI rules, not Test or T20."<br/>
    <b>Step 3 — Temporal GRU (h_i):</b> The GRU reads Match 1 → Match 2 → Match 3 → Match 4 → Match 5 in order, updating a 64-number memory vector (forgetting stale form, keeping recent momentum). Output <i>h_Kohli ∈ R^64</i> summarizes Kohli's standalone form.<br/>
    <b>Step 4 — Graph Attention GATCN (α_ij and h'_i):</b> All 22 match players become connected nodes in a graph. GATCN computes an attention score <b>α_(Kohli, Starc)</b> (how strongly Starc's left-arm pace profile interacts with Kohli's form), and mixes opponent/teammate vectors into <b>h'_Kohli = Σ_j α_(Kohli,j) W h_j</b>. Now Kohli's representation knows WHO he is facing today!<br/>
    <b>Step 5 — Output Heads:</b> Two small neural layers read <i>h'_Kohli</i> to predict <b>pred_runs_z</b> and <b>pred_wkts_z</b> for this single match. Note: Although <i>model.py</i> also has a <i>rating_head</i> layer, <i>train_full.py</i> only supervised <i>batting_head</i> and <i>bowling_head</i>; therefore, Experiment 4 scores players using the trained cricket match-equity score <b>Value = pred_runs_raw + 20 × pred_wkts_raw</b> (since 1 wicket ≈ 20 runs).
    """
    story.append(Paragraph(gru_gat_ex, body_style))

    story.append(Paragraph("<b>C. Worked Example of Synergy Matrix S_ij, MILP &amp; McCormick Linearization:</b>", h2_style))
    milp_ex = """
    <b>1. Pairwise Synergy (S_ij):</b> Consider two pairs:<br/>
    &nbsp;&nbsp;• <i>Yashasvi Jaiswal (LHB) + Rohit Sharma (RHB):</i> Neural cosine similarity (0.72) + Left-Right batting bonus (<b>+0.50</b>) = <b>1.22</b>.<br/>
    &nbsp;&nbsp;• <i>Jasprit Bumrah (PACE) + Kuldeep Yadav (SPIN):</i> Neural cosine similarity (0.65) + Pace-Spin attack bonus (<b>+0.50</b>) = <b>1.15</b>.<br/>
    <b>2. MILP Objective &amp; Constraints:</b> Suppose we have 17 squad players (N=17). Each player gets a binary switch <i>z_i ∈ {0, 1}</i> (1 = in XI). We maximize <b>Σ R_i z_i + 0.35 Σ_(i&lt;j) 2 S_ij w_ij</b> subject to: Σ z_i = 11; Keepers ≥ 1; Frontline Bowlers ≥ 3; Bowling Options ≥ 5; Pace ≥ 3 (4 in Tests); Spin ≥ 2 (1 in Tests); Batters/AR/WK ≥ 6.<br/>
    <b>3. Why McCormick Linearization Works (Numerical Proof):</b> We only earn bonus <i>S_(Bumrah, Kuldeep)</i> when BOTH play (<i>w_ij = z_i × z_j</i>). Linear solvers cannot multiply variables, so we add 3 linear rules:<br/>
    &nbsp;&nbsp;• <i>Rule 1: w_ij ≤ z_i</i> &nbsp;&nbsp;|&nbsp;&nbsp; <i>Rule 2: w_ij ≤ z_j</i> &nbsp;&nbsp;|&nbsp;&nbsp; <i>Rule 3: w_ij ≥ z_i + z_j - 1</i><br/>
    <b>Case A (Bumrah=1, Kuldeep=0):</b> Rule 2 forces <i>w_ij ≤ 0</i> → <i>w_ij = 0</i> (no bonus).<br/>
    <b>Case B (Bumrah=1, Kuldeep=1):</b> Rules 1–2 give <i>w_ij ≤ 1</i>, Rule 3 gives <i>w_ij ≥ 1 + 1 - 1 = 1</i> → forces <b>w_ij = 1</b> (synergy bonus earned!).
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
    # 5. CANDIDATE POOL REGIMES & WIN/LOSS BENCHMARK
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("5. India Candidate Pool Regimes &amp; Win/Loss Benchmark (130 Matches)", h1_style))
    story.append(Paragraph(
        "Out of the <b>1,628 Indian cricketers</b> across the full 2001–2026 database (which includes domestic SMAT/IPL and retired players), exactly <b>92 players</b> played for the Indian National Team between 2021 and 2026 (45 in Tests, 60 in ODIs, 70 in T20Is). To evaluate how real-world constraints affect team matching across the <b>130 India test matches (2024–2026)</b>, we compared three candidate pools scored by the trained model's point-in-time match-value (<i>pred_runs + 20 × pred_wkts</i>):",
        body_style
    ))

    regime_rows = [
        [Paragraph("<b>Method / Regime</b>", table_header), Paragraph("<b>How Pool Is Built &amp; Where Stored</b>", table_header), Paragraph("<b>Overall Match %</b>", table_header), Paragraph("<b>Matched (/11)</b>", table_header)],
        [Paragraph("<b>Setting A: Active National Pool (Unfiltered)</b>", table_cell), Paragraph("Top 36 role contenders from the 92 active India-capped players (2021–2026) in <i>india_pool.py</i>. Has no injury or format-retirement knowledge.", table_cell), Paragraph(f"<b>{sum_data.get('unconstrained_mean_agreement', 25.66):.2f}%</b>", table_cell), Paragraph(f"{sum_data.get('unconstrained_mean_agreement', 25.66)/100*11:.1f} / 11", table_cell)],
        [Paragraph("<b>Setting C: Injury &amp; Retirement Filtered</b>", table_cell), Paragraph("Same 36 contenders filtered by <i>is_player_available()</i> in <i>src/india_pool.py</i> (hardcoded BCCI timeline: Shami ankle surgery, Pant recovery, Kohli paternity leave, Hardik Test sabbatical, post-WC24 T20I retirements).", table_cell), Paragraph(f"<b>{sum_data.get('injury_filtered_mean_agreement', 30.70):.2f}%</b>", table_cell), Paragraph(f"{sum_data.get('injury_filtered_mean_agreement', 30.70)/100*11:.1f} / 11", table_cell)],
        [Paragraph("<b>Setting B: Squad-Constrained (FINALIZED)</b>", table_cell), Paragraph("Strictly the <b>~15–18 touring squad players</b> extracted per series from <i>fact_match_participation</i> (±35-day format window). Accounts for bilateral workload rest &amp; youth tours.", table_cell), Paragraph(f"<b>{sum_data.get('squad_constrained_mean_agreement', 69.65):.2f}%</b>", table_cell), Paragraph(f"<b>{sum_data.get('squad_constrained_mean_agreement', 69.65)/100*11:.1f} / 11</b>", table_cell)],
    ]
    story.append(make_table(regime_rows, [118, 240, 74, 72]))
    story.append(Spacer(1, 6))

    why_diff_html = """
    <b>Why Top Players Match Across All 3 Methods, Yet Averages Differ (25.7% vs 30.7% vs 69.7%):</b><br/>
    With trained value scores, India's top stars (Bumrah, Rohit, Kohli, Pant, Kuldeep, Arshdeep) DO consistently appear at the top of Setting A, C, and B! For example, in the 2024 T20 World Cup opener vs Ireland, Setting A already matched <b>6/11</b> starters (Rohit, Kohli, Pant, Bumrah, Siraj, Arshdeep). Why is Setting A's overall average lower (25.7%) than Setting B (69.7%)? Three concrete reasons:<br/>
    &nbsp;&nbsp;1. <b>Cross-format &amp; injury overlap in Setting A:</b> Setting A also picked Shami (injured all 2024), plus white-ball stars (Varun, Chahal, KL Rahul) for Tests. Filtering documented injuries/retirements in Setting C immediately raised Test agreement from 35.7% → <b>41.1%</b> and T20 from 17.5% → <b>23.5%</b>.<br/>
    &nbsp;&nbsp;2. <b>Bilateral Rest &amp; Youngster Rotation:</b> In 2024–2026 bilateral tours (e.g. Zimbabwe/SA T20Is), India rested 6–8 senior stars simultaneously. Only <b>Setting B (Squad-Constrained)</b> knows who actually boarded the plane, jumping agreement to <b>69.65%</b> (<b>84.3%</b> in ODIs, <b>75.4%</b> in Tests).<br/>
    <b>Finalized Method for Win/Loss Analysis:</b> <b>Setting B (Squad-Constrained)</b> is finalized for Win/Loss stratification because it isolates true <i>selection quality</i> from external medical/rest absences.
    """
    story.append(Paragraph(why_diff_html, body_style))

    fmt_rows = [
        [Paragraph("<b>Format</b>", table_header), Paragraph("<b>Matches (W / L / D)</b>", table_header), Paragraph("<b>Setting A (Unfilt.)</b>", table_header), Paragraph("<b>Setting C (Inj. Filt.)</b>", table_header), Paragraph("<b>Setting B: Wins %</b>", table_header), Paragraph("<b>Setting B: Losses %</b>", table_header)],
    ]
    for fmt_name, nr in [("Test", "27 (13W / 11L / 3D)"), ("ODI", "26 (15W / 10L / 1NR)"), ("T20", "77 (56W / 15L / 6NR)")]:
        fd = fmt_data.get(fmt_name, {})
        fmt_rows.append([
            Paragraph(f"<b>{fmt_name}</b>", table_cell),
            Paragraph(nr, table_cell),
            Paragraph(f"{fd.get('unconstrained_pct', 0.0):.1f}%", table_cell),
            Paragraph(f"{fd.get('injury_filtered_pct', 0.0):.1f}%", table_cell),
            Paragraph(f"<b>{fd.get('wins_agreement_pct', 0.0):.1f}%</b>", table_cell),
            Paragraph(f"{fd.get('loss_agreement_pct', 0.0):.1f}%", table_cell),
        ])
    story.append(make_table(fmt_rows, [54, 108, 82, 86, 86, 88], header_bg=c_secondary))
    story.append(Spacer(1, 5))

    story.append(Paragraph(
        "<b>Key Stratified Finding (Simpson's Paradox):</b> Within <b>every single cricket format</b>, agreement is higher in Indian Wins than Losses: Tests (+1.1%), ODIs (+0.6%), and T20Is (+4.4%). Notice that the unstratified aggregate (Wins 69.26% vs Losses 70.71%) appears slightly inverted only because 56 of 84 Wins are T20Is (which have heavier squad rotation ~62.7%), whereas 21 of 36 Losses are Tests/ODIs (~75–84% baseline agreement).",
        body_style
    ))

    # ---------------------------------------------------------
    # PAGE 6: BENCHMARK SCREENSHOT & VISUAL FIGURES
    # ---------------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("6. Empirical Benchmark Console Output &amp; Visualizations", h1_style))

    sc3_path = os.path.join(results_dir, "screenshot3_evaluation_benchmark.png")
    if os.path.exists(sc3_path):
        story.append(Image(sc3_path, width=480, height=225))
        story.append(Paragraph("<i>Terminal execution of evaluate_winloss_availability.py across all 130 India international fixtures (2024–2026).</i>", caption_style))

    fig1_img = os.path.join(results_dir, "fig1_win_vs_loss_agreement.png")
    fig2_img = os.path.join(results_dir, "fig2_availability_regime_jump.png")
    if os.path.exists(fig1_img) and os.path.exists(fig2_img):
        img_table = Table([[Image(fig1_img, width=248, height=145), Image(fig2_img, width=248, height=145)]], colWidths=[252, 252])
        img_table.setStyle(TableStyle([('PADDING', (0, 0), (-1, -1), 2), ('ALIGN', (0, 0), (-1, -1), 'CENTER')]))
        story.append(img_table)
        story.append(Paragraph("<i>Figure 2 &amp; 3: Selection agreement in India Wins vs Losses by format (left) and agreement jump from Unfiltered to Squad-Constrained selection (right).</i>", caption_style))

    story.append(Paragraph("7. IPL Scope &amp; Future Architectural Improvements", h1_style))
    story.append(Paragraph(
        "• <b>IPL Usage:</b> The 1,243 IPL matches (2008–2026) were used during training so the model learns how domestic Indian talent performs against international bowlers. Because IPL XIs allow up to 4 overseas players while Team India is 100% Indian, IPL matches are excluded from the 130-match Indian National Team evaluation.<br/>"
        "• <b>Next Steps:</b> (1) Retrain <i>MultiFormat_GRU_GATCN</i> with <i>rating_head</i> directly supervised and without <i>Softplus()</i> on Z-scored regression heads so zero-wicket predictions are unclipped; (2) add format-specific eligibility masks (Test vs white-ball specialists) to boost Setting A national selection accuracy even without a squad list.",
        body_style
    ))

    doc.build(story, canvasmaker=NumberedCanvas)
    legacy_pdf_path = os.path.join(script_dir, "CRICENGINE_AI_FACULTY_REVIEW_REPORT.pdf")
    shutil.copyfile(pdf_path, legacy_pdf_path)
    print(f"Successfully compiled updated Technical Report PDF to:\n  1. {pdf_path}\n  2. {legacy_pdf_path}")


if __name__ == "__main__":
    build_pdf()
