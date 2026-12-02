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
        n = len(self._saved_page_states)
        for st in self._saved_page_states:
            self.__dict__.update(st)
            self.draw_page(n)
            super().showPage()
        super().save()

    def draw_page(self, total_pages):
        self.saveState()
        self.setFont("Helvetica", 8.5)
        self.setFillColor(colors.HexColor("#555555"))
        if self._pageNumber > 1:
            self.drawString(50, 758, "CricEngine AI — Experiment 6 Technical Report")
            self.drawRightString(562, 758, "Zero-Leakage v6 Feature Store & Bipartite GRU+GATCN")
            self.setStrokeColor(colors.HexColor("#CCCCCC"))
            self.line(50, 750, 562, 750)
        self.setStrokeColor(colors.HexColor("#CCCCCC"))
        self.line(50, 42, 562, 42)
        self.drawString(50, 30, "CricEngine AI — Multi-Format GRU + GATCN + MILP")
        self.drawRightString(562, 30, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def build_pdf():
    base = os.path.dirname(os.path.abspath(__file__))
    rdir = os.path.join(base, "results")
    with open(os.path.join(rdir, "final_exp6_evaluation.json")) as f:
        fe = json.load(f)
    with open(os.path.join(base, "data_v6", "data_audit_v6.json")) as f:
        audit = json.load(f)

    pdf_path = os.path.join(base, "CRICENGINE_AI_EXP6_REPORT.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=50, rightMargin=50, topMargin=50, bottomMargin=50)
    styles = getSampleStyleSheet()
    c_prim = colors.HexColor("#0B2545")
    c_sec = colors.HexColor("#134074")
    c_card = colors.HexColor("#F8FAFC")
    c_bdr = colors.HexColor("#CBD5E1")

    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=c_prim, spaceAfter=4)
    sub_s = ParagraphStyle("S", parent=styles["Normal"], fontName="Helvetica", fontSize=10, leading=13, textColor=c_sec, spaceAfter=8)
    h1_s = ParagraphStyle("H1", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=c_prim, spaceBefore=8, spaceAfter=4, keepWithNext=True)
    body_s = ParagraphStyle("B", parent=styles["Normal"], fontName="Helvetica", fontSize=8.6, leading=12, textColor=colors.HexColor("#111111"), spaceAfter=4)
    th_s = ParagraphStyle("TH", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=colors.white)
    tc_s = ParagraphStyle("TC", parent=styles["Normal"], fontName="Helvetica", fontSize=7.8, leading=10, textColor=colors.HexColor("#111111"))
    cap_s = ParagraphStyle("C", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=7.8, leading=10, textColor=colors.HexColor("#444444"), alignment=1, spaceAfter=6)

    def mk_tbl(rows, widths, bg=c_prim):
        t = Table(rows, colWidths=widths)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), bg),
            ("GRID", (0, 0), (-1, -1), 0.5, c_bdr),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_card]),
            ("PADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return t

    story = []
    story.append(Paragraph("CRICENGINE AI — EXPERIMENT 6 TECHNICAL REPORT", title_s))
    story.append(Paragraph("Full 14-Table Zero-Leakage Feature Store, Bayesian Ranking Pillars, ASOF H2H Graph, Rolling Validation & 3-Seed Uncertainty Ensemble", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=c_prim, spaceAfter=8))

    ov_b = fe["baseline_e6_0_test"]["Overall"]
    ov_e = fe["final_exp6_3seed_ensemble_test"]["Overall"]
    sel = fe["stage2_selection_benchmark"]["overall"]
    unc = fe["uncertainty_diagnostics"]

    exec_p = f"""
    <b>Executive Summary:</b> Experiment 6 upgrades the data, preprocessing, loss function, and matchup graph around the preserved <b>Multi-Format Bipartite GRU + GATCN</b> architecture. On the untouched <b>2024–2026 Test Set (50,647 player-matches, 2,309 fixtures)</b>, the 3-seed Experiment 6 Ensemble (387,023 params) improves over the clean Experiment 5 baseline across every metric: <b>Runs MAE {ov_b['runs_mae']:.2f} → {ov_e['runs_mae']:.2f}</b> (<b>±10r accuracy {ov_b['runs_acc_pm10']:.1f}% → {ov_e['runs_acc_pm10']:.1f}%</b>, Spearman <b>{ov_b['runs_spearman_rho']:.3f} → {ov_e['runs_spearman_rho']:.3f}</b>), <b>Wickets MAE {ov_b['wkts_mae']:.3f} → {ov_e['wkts_mae']:.3f}</b> (r = <b>{ov_e['wkts_pearson_r']:.3f}</b>), and per-match ranking <b>NDCG@11 {ov_b['match_ndcg_at_11']:.3f} → {ov_e['match_ndcg_at_11']:.3f}</b>. Empirical 90% conformal coverage is <b>{unc['empirical_test_90pct_coverage_pct']:.1f}%</b> (±{unc['conformal_90pct_halfwidth_runs']:.1f} runs). Across 130 India matches, injury-filtered 15-man squad overlap rises to <b>{sel['set_c_mean']:.2f}% ± {sel['set_c_std']:.2f}%</b> and role-constrained MILP 11-man XI overlap reaches <b>{sel['set_b_nosyn_mean']:.2f}% ± {sel['set_b_nosyn_std']:.2f}%</b> (ODI <b>83.6%</b>).
    """
    box = Table([[Paragraph(exec_p, body_s)]], colWidths=[512])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF4F8")), ("BOX", (0, 0), (-1, -1), 1, c_sec), ("PADDING", (0, 0), (-1, -1), 6)]))
    story.append(box)

    story.append(Paragraph("1. Data Integrity Audits, Fixes & Zero-Leakage Feature Store (v6)", h1_s))
    story.append(Paragraph(
        f"• <b>14-Table Audit & Exclusion of Age:</b> Removed <i>player_age_at_match</i> (92.5% NULL globally). Audited all 200,709 participation rows into <b>199,704 Starting XI</b> rows (194,219 + 5,485 inactive starters resolved by enrichment_v3b) and 1,005 non-XI rows (670 Impact, 50 Concussion, 285 Bench).<br/>"
        f"• <b>ODI Phase Fix:</b> Discovered <i>fact_ball_by_ball.match_phase</i> mislabeled ODI overs 16–49 (877,015 balls) as DEATH. Recomputed format-accurate phases from <i>over_num</i> across 4,383,008 regulation deliveries (excluding 692 SUPER_OVER balls): T20 (0–5/6–14/15–19), ODI (0–9/10–39/40–49 → 223.6k/663.9k/214.8k runs), Test (0–19/20–79/80+).<br/>"
        f"• <b>3 Bayesian Rating Pillars & ASOF H2H Edges:</b> Joined pre-match <i>r_bat, r_bowl, r_field, rd_*, vorp</i> strictly before <i>start_date</i> (<b>{audit['prior_rating_coverage_pct']}%</b> coverage, <b>0</b> future violations) plus <b>{audit['h2h_nonempty_edges']:,d}</b> strict ASOF opposing H2H edges (<i>h2h_balls/runs/wkts</i> independent of match-day deliveries). Strictly train-only scalers and day-atomic sequence buffering prevent all temporal leakage.",
        body_s
    ))

    story.append(Paragraph("2. Final Untouched 2024–2026 Test Performance & Format Breakdown (N = 50,647)", h1_s))
    fmt_rows = [[
        Paragraph("<b>Format (N)</b>", th_s), Paragraph("<b>Runs MAE</b>", th_s), Paragraph("<b>Runs ±10r</b>", th_s),
        Paragraph("<b>Runs r / ρ</b>", th_s), Paragraph("<b>Wkts MAE</b>", th_s), Paragraph("<b>Wkts r</b>", th_s),
        Paragraph("<b>Top-11 %</b>", th_s), Paragraph("<b>NDCG@11</b>", th_s)
    ]]
    for k in ["Test", "ODI", "T20", "Overall"]:
        b = fe["baseline_e6_0_test"][k]
        e = fe["final_exp6_3seed_ensemble_test"][k]
        fmt_rows.append([
            Paragraph(f"<b>{k} ({e['n_rows']:,d})</b>", tc_s),
            Paragraph(f"{b['runs_mae']:.2f} → <b>{e['runs_mae']:.2f}</b>", tc_s),
            Paragraph(f"{b['runs_acc_pm10']:.1f}% → <b>{e['runs_acc_pm10']:.1f}%</b>", tc_s),
            Paragraph(f"<b>{e['runs_pearson_r']:.3f}</b> / {e['runs_spearman_rho']:.3f}", tc_s),
            Paragraph(f"{b['wkts_mae']:.3f} → <b>{e['wkts_mae']:.3f}</b>", tc_s),
            Paragraph(f"{b['wkts_pearson_r']:.3f} → <b>{e['wkts_pearson_r']:.3f}</b>", tc_s),
            Paragraph(f"{b['match_top11_overlap_pct']:.1f}% → <b>{e['match_top11_overlap_pct']:.1f}%</b>", tc_s),
            Paragraph(f"{b['match_ndcg_at_11']:.3f} → <b>{e['match_ndcg_at_11']:.3f}</b>", tc_s),
        ])
    story.append(mk_tbl(fmt_rows, [72, 68, 70, 62, 64, 62, 58, 56], bg=c_prim))
    story.append(Spacer(1, 6))

    fig_p = os.path.join(rdir, "fig_exp6_progression.png")
    if os.path.exists(fig_p):
        story.append(Image(fig_p, width=510, height=154))
        story.append(Paragraph("<i>Figure 1: Controlled 2023 validation ablation progression (left), untouched 2024–2026 test ±10r improvement (center), and rolling-origin generalization across 2019–2026 (right).</i>", cap_s))

    story.append(Paragraph("3. Stage 2 India Selection Benchmark (130 Matches) & Uncertainty Summary", h1_s))
    s_fmt = fe["stage2_selection_benchmark"]["by_format"]
    sel_rows = [[
        Paragraph("<b>Stage 2 Setting / Strategy</b>", th_s), Paragraph("<b>Overall (Mean ± Std)</b>", th_s),
        Paragraph("<b>Test (27)</b>", th_s), Paragraph("<b>ODI (26)</b>", th_s), Paragraph("<b>T20 (77)</b>", th_s)
    ], [
        Paragraph("<b>Setting A: 15-Man Squad (Active Pool)</b>", tc_s), Paragraph(f"{sel['set_a_mean']:.2f}% ± {sel['set_a_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['Test']['set_a_mean']:.1f}%", tc_s), Paragraph(f"{s_fmt['ODI']['set_a_mean']:.1f}%", tc_s), Paragraph(f"{s_fmt['T20']['set_a_mean']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting C: 15-Man Squad (Injury-Filtered)</b>", tc_s), Paragraph(f"<b>{sel['set_c_mean']:.2f}% ± {sel['set_c_std']:.2f}%</b>", tc_s),
        Paragraph(f"{s_fmt['Test']['set_c_mean']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['ODI']['set_c_mean']:.1f}%</b>", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_c_mean']:.1f}%</b>", tc_s)
    ], [
        Paragraph("<b>Setting B: Top-11 Unconstrained (Touring Squad)</b>", tc_s), Paragraph(f"{sel['set_b_topk_mean']:.2f}% ± {sel['set_b_topk_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['Test']['set_b_topk']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['ODI']['set_b_topk']:.1f}%</b>", tc_s), Paragraph(f"{s_fmt['T20']['set_b_topk']:.1f}%", tc_s)
    ], [
        Paragraph("<b>Setting B: Role-Constrained MILP (No Synergy)</b>", tc_s), Paragraph(f"<b>{sel['set_b_nosyn_mean']:.2f}% ± {sel['set_b_nosyn_std']:.2f}%</b>", tc_s),
        Paragraph(f"<b>{s_fmt['Test']['set_b_nosyn']:.1f}%</b>", tc_s), Paragraph(f"{s_fmt['ODI']['set_b_nosyn']:.1f}%", tc_s), Paragraph(f"<b>{s_fmt['T20']['set_b_nosyn']:.1f}%</b>", tc_s)
    ], [
        Paragraph("<b>Setting B: Role-MILP + Fixed Synergy (0.35)</b>", tc_s), Paragraph(f"{sel['set_b_syn_mean']:.2f}% ± {sel['set_b_syn_std']:.2f}%", tc_s),
        Paragraph(f"{s_fmt['Test']['set_b_syn_mean']:.1f}%", tc_s), Paragraph(f"{s_fmt['ODI']['set_b_syn_mean']:.1f}%", tc_s), Paragraph(f"{s_fmt['T20']['set_b_syn_mean']:.1f}%", tc_s)
    ]]
    story.append(mk_tbl(sel_rows, [212, 110, 62, 64, 64], bg=c_sec))

    doc.build(story, canvasmaker=NumberedCanvas)
    art_p = "/Users/sunnycheerla/.gemini/antigravity/brain/6a6c5508-c8a2-4b11-9efe-3ca14e4b173f/CRICENGINE_AI_EXP6_REPORT.pdf"
    shutil.copyfile(pdf_path, art_p)
    print(f"Built PDF:\n  1. {pdf_path}\n  2. {art_p}")


if __name__ == "__main__":
    build_pdf()
