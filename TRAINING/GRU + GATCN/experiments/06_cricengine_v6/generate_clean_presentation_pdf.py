import os
import shutil
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle

BASE = "/Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU + GATCN/experiments/06_cricengine_v6"
ADIR = os.path.join(BASE, "presentation_assets_clean")
OUT_PDF = os.path.join(BASE, "CricEngine_AI_Presentation.pdf")
ART_PDF = "/Users/sunnycheerla/.gemini/antigravity/brain/6a6c5508-c8a2-4b11-9efe-3ca14e4b173f/CricEngine_AI_Presentation.pdf"

W_IN, H_IN = 13.333, 7.5
W, H = W_IN * 72.0, H_IN * 72.0  # Exact 16:9

# Soft Cloud Ivory + Matte Pastels (Zero Neon)
C_BG       = colors.HexColor("#F6F7FB")
C_SURFACE  = colors.HexColor("#FFFFFF")
C_SURFACE2 = colors.HexColor("#EEF2F7")
C_BORDER   = colors.HexColor("#D8E0EB")
C_WHITE    = colors.HexColor("#FFFFFF")
C_INK      = colors.HexColor("#1E293B")
C_MUTED    = colors.HexColor("#475569")
C_DIM      = colors.HexColor("#64748B")

C_BLUE     = colors.HexColor("#4B7AA6")
C_BLUE_DK  = colors.HexColor("#356594")
C_BLUE_BG  = colors.HexColor("#EBF2F8")
C_BLUE_BD  = colors.HexColor("#C0D4E6")

C_CORAL    = colors.HexColor("#C87651")
C_CORAL_DK = colors.HexColor("#A65433")
C_CORAL_BG = colors.HexColor("#FCF1EB")
C_CORAL_BD = colors.HexColor("#EAC7B6")

C_SAGE     = colors.HexColor("#458B6D")
C_SAGE_DK  = colors.HexColor("#306D54")
C_SAGE_BG  = colors.HexColor("#EBF5F0")
C_SAGE_BD  = colors.HexColor("#B8D9C9")

C_ROSE     = colors.HexColor("#B85D66")
C_ROSE_DK  = colors.HexColor("#9A434C")
C_ROSE_BG  = colors.HexColor("#FBEFEF")
C_ROSE_BD  = colors.HexColor("#E5BEC2")

C_OCHRE    = colors.HexColor("#A97F38")
C_OCHRE_DK = colors.HexColor("#876322")
C_OCHRE_BG = colors.HexColor("#FAF3E3")
C_OCHRE_BD = colors.HexColor("#E2CEAA")

SECTIONS = ["1. Introduction (30s)", "2. Dataset (30s)", "3. Baseline (2m)", "4. Innovations & Results (4m)"]


def pxy(x_in, y_in, w_in, h_in):
    return x_in * 72.0, H - (y_in + h_in) * 72.0, w_in * 72.0, h_in * 72.0


def set_bg(c, col=C_BG):
    c.setFillColor(col)
    c.rect(0, 0, W, H, fill=1, stroke=0)


def draw_box(c, x_in, y_in, w_in, h_in, fc=C_SURFACE, ec=C_BORDER, lw=0.95, radius=8):
    x, y, w, h = pxy(x_in, y_in, w_in, h_in)
    c.saveState()
    c.setFillColor(fc)
    if ec is not None:
        c.setStrokeColor(ec); c.setLineWidth(lw)
    else:
        c.setStrokeColor(fc); c.setLineWidth(0)
    if radius > 0:
        c.roundRect(x, y, w, h, radius, fill=1, stroke=1 if ec is not None else 0)
    else:
        c.rect(x, y, w, h, fill=1, stroke=1 if ec is not None else 0)
    c.restoreState()


def draw_para(c, x_in, y_in, w_in, h_in, html, sz=14.0, color=C_INK, bold=False, italic=False, align=0, valign="TOP", leading_mult=1.30):
    x, y, w, h = pxy(x_in, y_in, w_in, h_in)
    font = "Helvetica-BoldOblique" if (bold and italic) else ("Helvetica-Bold" if bold else ("Helvetica-Oblique" if italic else "Helvetica"))
    st = ParagraphStyle("P", fontName=font, fontSize=sz, leading=sz * leading_mult, textColor=color, alignment=align)
    p = Paragraph(html.replace("\n", "<br/>"), st)
    pw, ph = p.wrap(w, h)
    if valign == "MIDDLE":
        dy = max(0, (h - ph) / 2.0)
    elif valign == "BOTTOM":
        dy = 0
    else:
        dy = max(0, h - ph)
    p.drawOn(c, x, y + dy)


def draw_badge(c, x_in, y_in, w_in, h_in, text, fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=9.6, radius=5):
    draw_box(c, x_in, y_in, w_in, h_in, fc=fc, ec=ec, lw=0.85 if ec else 0, radius=radius)
    draw_para(c, x_in + 0.03, y_in, w_in - 0.06, h_in, f"<b>{text}</b>", sz=sz, color=tc, align=1, valign="MIDDLE")


def draw_card(c, x_in, y_in, w_in, h_in, title, body="", title_sz=15.0, body_sz=13.5,
              fc=C_SURFACE, ec=C_BORDER, title_color=C_INK, bc=C_MUTED, align=0, stripe_col=None):
    draw_box(c, x_in, y_in, w_in, h_in, fc=fc, ec=ec, lw=0.95, radius=8)
    if stripe_col is not None:
        draw_box(c, x_in, y_in + 0.08, 0.07, h_in - 0.16, fc=stripe_col, ec=None, radius=2)
        px_off = 0.22
    else:
        px_off = 0.16
    if body:
        draw_para(c, x_in + px_off, y_in + 0.12, w_in - px_off - 0.14, 0.38, f"<b>{title}</b>", sz=title_sz, color=title_color, align=align)
        draw_para(c, x_in + px_off, y_in + 0.50, w_in - px_off - 0.14, h_in - 0.60, body, sz=body_sz, color=bc, align=align, leading_mult=1.32)
    else:
        draw_para(c, x_in + px_off, y_in + 0.06, w_in - px_off - 0.14, h_in - 0.12, f"<b>{title}</b>", sz=title_sz, color=title_color, align=align, valign="MIDDLE")


def draw_arrow(c, x1_in, y1_in, x2_in, y2_in, color=C_MUTED, lw=1.8, head=5.5):
    import math
    x1, y1 = x1_in * 72.0, H - y1_in * 72.0
    x2, y2 = x2_in * 72.0, H - y2_in * 72.0
    c.saveState()
    c.setStrokeColor(color); c.setFillColor(color); c.setLineWidth(lw)
    ang = math.atan2(y2 - y1, x2 - x1)
    ex = x2 - head * 0.75 * math.cos(ang)
    ey = y2 - head * 0.75 * math.sin(ang)
    c.line(x1, y1, ex, ey)
    path = c.beginPath()
    path.moveTo(x2, y2)
    path.lineTo(x2 - head * math.cos(ang - 0.45), y2 - head * math.sin(ang - 0.45))
    path.lineTo(x2 - head * math.cos(ang + 0.45), y2 - head * math.sin(ang + 0.45))
    path.close()
    c.drawPath(path, fill=1, stroke=0)
    c.restoreState()


def draw_img(c, path, x_in, y_in, w_in=None, h_in=None):
    from PIL import Image as PILImg
    im = PILImg.open(path)
    iw, ih = im.size
    if w_in is not None and h_in is None:
        h_in = w_in * (ih / iw)
    elif h_in is not None and w_in is None:
        w_in = h_in * (iw / ih)
    elif w_in is not None and h_in is not None:
        # Fit preserving aspect ratio centered inside box
        scale = min(w_in / iw, h_in / ih)
        nw, nh = iw * scale, ih * scale
        x_in += (w_in - nw) / 2.0
        y_in += (h_in - nh) / 2.0
        w_in, h_in = nw, nh
    x, y, w, h = pxy(x_in, y_in, w_in, h_in)
    c.drawImage(path, x, y, width=w, height=h, mask="auto", preserveAspectRatio=True)


def draw_chrome(c, active_idx, title, slide_num, dur_lbl, accent=C_CORAL):
    set_bg(c)
    px = 0.50
    pw_tot = 10.35
    seg_w = (pw_tot - 0.24) / len(SECTIONS)
    for i, sec in enumerate(SECTIONS):
        sx = px + i * (seg_w + 0.08)
        is_act = (i == active_idx)
        is_done = (i < active_idx)
        fc = accent if is_act else (C_BLUE_BG if is_done else C_SURFACE)
        ec = accent if is_act else (C_BLUE_BD if is_done else C_BORDER)
        tc = C_WHITE if is_act else (C_BLUE_DK if is_done else C_DIM)
        draw_box(c, sx, 0.18, seg_w, 0.28, fc=fc, ec=ec, lw=0.85, radius=5)
        draw_para(c, sx + 0.02, 0.18, seg_w - 0.04, 0.28, f"<b>{sec}</b>", sz=8.8, color=tc, align=1, valign="MIDDLE")

    draw_badge(c, 11.00, 0.18, 1.83, 0.28, f"SLIDE {slide_num}/16  |  {dur_lbl}", fc=C_SURFACE, ec=C_BORDER, tc=C_MUTED, sz=8.6)
    draw_para(c, 0.50, 0.54, 12.33, 0.52, f"<b>{title}</b>", sz=24.0, color=C_INK, valign="MIDDLE")
    draw_box(c, 0.50, 1.07, 12.33, 0.02, fc=C_BORDER, ec=None, radius=0)


def draw_mini_pipeline(c, y=6.32):
    stages = [
        ("BALL-BY-BALL DATA", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("HISTORICAL CONTEXT", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("TEMPORAL + GRAPH AI", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("PLAYER FORECASTS", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("OPTIMAL PLAYING XI", C_OCHRE_BD, C_OCHRE_BG, C_OCHRE_DK),
    ]
    h = 0.44
    x0 = 0.50
    w_box = 2.22
    gap = 0.305
    for i, (lbl, ec, fc, tc) in enumerate(stages):
        x = x0 + i * (w_box + gap)
        draw_box(c, x, y, w_box, h, fc=fc, ec=ec, lw=0.95, radius=6)
        draw_para(c, x + 0.04, y, w_box - 0.08, h, f"<b>{lbl}</b>", sz=9.6, color=tc, align=1, valign="MIDDLE")
        if i < 4:
            draw_arrow(c, x + w_box + 0.03, y + h / 2, x + w_box + gap - 0.03, y + h / 2, color=C_CORAL, lw=1.6)


def draw_styled_table(c, x_in, y_in, w_in, h_in, rows_data, col_widths_in, hdr_bg=C_SURFACE2, cell_sz=10.8, hdr_sz=11.4):
    t_rows = []
    for r_i, row in enumerate(rows_data):
        row_cells = []
        for c_i, (txt, col_hex, b_flag) in enumerate(row):
            f_name = "Helvetica-Bold" if (r_i == 0 or b_flag) else "Helvetica"
            sz = hdr_sz if r_i == 0 else cell_sz
            st = ParagraphStyle(f"T_{r_i}_{c_i}", fontName=f_name, fontSize=sz, leading=sz * 1.22, textColor=col_hex)
            row_cells.append(Paragraph(txt.replace("\n", "<br/>"), st))
        t_rows.append(row_cells)

    tbl = Table(t_rows, colWidths=[cw * 72.0 for cw in col_widths_in])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), hdr_bg),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_SURFACE, C_BG]),
        ("GRID", (0, 0), (-1, -1), 0.6, C_BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    tw, th = tbl.wrap(w_in * 72.0, h_in * 72.0)
    x = x_in * 72.0
    y = H - y_in * 72.0 - th
    tbl.drawOn(c, x, y)


def build_pdf():
    c = canvas.Canvas(OUT_PDF, pagesize=(W, H))
    c.setTitle("CricEngine AI — 7-Minute ML Research Presentation")
    notes_collect = []

    # =========================================================================
    # SLIDE 1 / 16 — TITLE
    # =========================================================================
    set_bg(c)
    draw_box(c, 0.0, 0.0, 0.16, 7.5, fc=C_CORAL, ec=None, radius=0)
    draw_badge(c, 0.65, 0.60, 3.60, 0.36, "7-MINUTE ML RESEARCH PRESENTATION", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=10.2)
    draw_para(c, 0.65, 1.15, 7.2, 0.85, "<b>CricEngine AI</b>", sz=38, color=C_INK)
    draw_para(c, 0.65, 2.02, 7.2, 0.90,
              "<b>Multi-Format Player Performance Forecasting &amp; Playing XI Optimization</b><br/>Spatio-Temporal Sequence &amp; Matchup Graph + Constrained Solver",
              sz=16.5, color=C_BLUE_DK, leading_mult=1.38)

    draw_card(c, 0.65, 3.15, 7.05, 1.85,
              "Presenter &amp; Project Overview",
              "• Team Members: [TODO: Team member names]\n• Course / Institution: [TODO: Course &amp; institution]\n• Formats Covered: Test, ODI, and T20 International Cricket (9,085 Matches)",
              title_sz=15.5, body_sz=14.0, fc=C_SURFACE, ec=C_OCHRE_BD, title_color=C_OCHRE_DK, bc=C_INK, stripe_col=C_OCHRE)

    # Simple Bipartite Pitch Graphic on Right
    fx, fy, fw, fh = 8.20, 0.72, 4.55, 4.55
    cx_f, cy_f = (fx + fw / 2) * 72.0, H - (fy + fh / 2) * 72.0
    c.saveState()
    c.setFillColor(C_SAGE_BG); c.setStrokeColor(C_SAGE); c.setLineWidth(1.5)
    c.circle(cx_f, cy_f, (fw / 2) * 72.0, fill=1, stroke=1)
    c.setStrokeColor(C_BLUE_BD); c.setLineWidth(1.0)
    c.circle(cx_f, cy_f, (fw / 2 - 0.54) * 72.0, fill=0, stroke=1)
    c.restoreState()
    draw_box(c, fx + fw / 2 - 0.24, fy + fh / 2 - 0.76, 0.48, 1.52, fc=C_OCHRE_BG, ec=C_OCHRE, lw=1.0, radius=0)
    team_a = [(8.82, 2.50, "BAT\nA1"), (9.12, 1.42, "BAT\nA2"), (9.16, 3.80, "AR\nA3"), (8.70, 3.22, "WK\nA4")]
    team_b = [(11.50, 2.42, "PACE\nB1"), (11.15, 1.38, "SPIN\nB2"), (11.20, 3.76, "PACE\nB3")]
    for ix, iy, _ in team_a[:2]:
        for ax_, ay_, _ in team_b:
            draw_arrow(c, ax_, ay_ + 0.24, ix + 0.48, iy + 0.24, color=C_CORAL, lw=1.1, head=4.2)
    for nx, ny, ntxt in team_a:
        c.saveState(); c.setFillColor(C_CORAL_BG); c.setStrokeColor(C_CORAL); c.setLineWidth(1.4)
        c.circle((nx + 0.27) * 72.0, H - (ny + 0.27) * 72.0, 0.27 * 72.0, fill=1, stroke=1); c.restoreState()
        draw_para(c, nx, ny + 0.02, 0.54, 0.50, f"<b>{ntxt}</b>", sz=8.2, color=C_CORAL_DK, align=1, valign="MIDDLE", leading_mult=1.12)
    for nx, ny, ntxt in team_b:
        c.saveState(); c.setFillColor(C_BLUE_BG); c.setStrokeColor(C_BLUE); c.setLineWidth(1.4)
        c.circle((nx + 0.27) * 72.0, H - (ny + 0.27) * 72.0, 0.27 * 72.0, fill=1, stroke=1); c.restoreState()
        draw_para(c, nx, ny + 0.02, 0.54, 0.50, f"<b>{ntxt}</b>", sz=8.2, color=C_BLUE_DK, align=1, valign="MIDDLE", leading_mult=1.12)
    draw_para(c, 8.05, 5.40, 4.85, 0.35, "<b>Opponent-Only Player Matchup Interaction Graph</b>", sz=11.5, color=C_MUTED, align=1)
    draw_mini_pipeline(c, y=6.28)
    c.showPage()

    # =========================================================================
    # SLIDE 2 / 16 — 1. INTRODUCTION (30 sec): INPUT <> OUTPUT
    # =========================================================================
    draw_chrome(c, 0, "Introduction: Input ↔ Output Mapping We Learn", 2, "30 sec", accent=C_CORAL)

    draw_box(c, 0.50, 1.24, 12.33, 0.88, fc=C_SURFACE, ec=C_CORAL_BD, lw=1.0)
    draw_para(c, 0.68, 1.26, 11.95, 0.84,
              "<b>Problem Statement:</b> Given only pre-match history before a fixture, predict each candidate player's single-match runs, wickets, and impact across Test, ODI, and T20 matches—then solve for the optimal role-constrained Playing XI and 15-player squad.",
              sz=14.8, color=C_INK, valign="MIDDLE", leading_mult=1.34)

    draw_card(c, 0.50, 2.38, 3.85, 3.55,
              "INPUT (Strictly Pre-Match)",
              "For all 22 match participants:\n\n• 15-Match History Tensor\n  42 batting, bowling, fielding &amp; phase stats\n\n• Pre-Match Context (41 dims)\n  Bayesian skill ratings (bat/bowl/field),\n  form trends, venue &amp; opponent quality\n\n• Prior Matchup Graph\n  Historical batter-vs-bowler encounters",
              title_sz=16.0, body_sz=13.2, fc=C_BLUE_BG, ec=C_BLUE_BD, title_color=C_BLUE_DK, bc=C_INK, stripe_col=C_BLUE)

    draw_arrow(c, 4.42, 4.15, 4.82, 4.15, color=C_CORAL, lw=2.5, head=6.5)

    draw_card(c, 4.88, 2.38, 3.60, 3.55,
              "STAGE 1 AI FORECASTER",
              "Spatio-Temporal Neural Network:\n\n• 2-Layer Temporal GRU\n  Learns format tempo &amp; recent form\n\n• Opponent-Only Graph Attention\n  Weights prior batter-bowler threats\n\nOutput:\n• Expected Runs (± 90% Interval)\n• Expected Wickets &amp; Match Impact",
              title_sz=16.0, body_sz=13.2, fc=C_CORAL_BG, ec=C_CORAL_BD, title_color=C_CORAL_DK, bc=C_INK, stripe_col=C_CORAL)

    draw_arrow(c, 8.54, 4.15, 8.94, 4.15, color=C_SAGE, lw=2.5, head=6.5)

    draw_card(c, 9.00, 2.38, 3.83, 3.55,
              "STAGE 2 TEAM SOLVER",
              "Constrained Linear Optimizer:\n\n• Decoupled from neural training\n• Combines predicted player scores\n  with tactical team quotas\n  (Wicketkeeper, Pace, Spin, Batters)\n\nFinal Output:\n• Optimal 11-Player Playing XI\n• Optimal 15-Player Touring Squad",
              title_sz=16.0, body_sz=13.2, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)

    draw_mini_pipeline(c, y=6.32)
    notes_collect.append(("Slide 2 — 1. Introduction (Input <> Output)", "30 sec (~68 words)",
        "We solve a concrete two-stage prediction-to-optimization problem. First, using strictly pre-match data—a player's 15-match sequence, Bayesian skill ratings, venue context, and historical batter-vs-bowler edges—our neural model predicts individual single-match runs, wickets, and match impact across Test, ODI, and T20 matches. Second, a constrained linear solver selects the optimal 11-player Playing XI and 15-man squad satisfying tactical cricket role quotas."))
    c.showPage()

    # =========================================================================
    # SLIDE 3 / 16 — 2. DATASET (1/2): SOURCE, VOLUME & SPLITS
    # =========================================================================
    draw_chrome(c, 1, "Dataset: Source, Volume, No Pretraining & Chronological Splits", 3, "15 sec", accent=C_CORAL)

    kpis = [
        ("4.38M", "Deliveries Analyzed\n4,383,700 balls across 14 DB tables", C_BLUE_DK, C_BLUE_BG, C_BLUE_BD),
        ("9,085", "International &amp; League Matches\nTest (897) · ODI (2,607) · T20 (5,581)", C_BLUE_DK, C_BLUE_BG, C_BLUE_BD),
        ("199,704", "Starting-XI Player Samples\n7,014 unique canonical players (99.98%)", C_CORAL_DK, C_CORAL_BG, C_CORAL_BD),
        ("Zero", "Pretraining Datasets Used\nTrained strictly from scratch on Cricsheet", C_SAGE_DK, C_SAGE_BG, C_SAGE_BD),
    ]
    for idx, (big, sub, tc, fc, ec) in enumerate(kpis):
        kx = 0.50
        ky = 1.24 + idx * 1.44
        draw_box(c, kx, ky, 5.80, 1.28, fc=fc, ec=ec, lw=1.0, radius=8)
        draw_para(c, kx + 0.16, ky + 0.10, 1.95, 1.08, f"<b>{big}</b>", sz=27, color=tc, align=1, valign="MIDDLE")
        draw_para(c, kx + 2.18, ky + 0.12, 3.45, 1.04, f"<b>{sub}</b>", sz=13.2, color=C_INK, valign="MIDDLE", leading_mult=1.30)

    draw_box(c, 6.55, 1.24, 6.28, 5.60, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "splits_chart.png"), 6.70, 1.38, w_in=5.98)
    draw_card(c, 6.75, 5.20, 5.88, 1.46,
              "Strict Walk-Forward Splitting (2001–2026)",
              "• Train (2001–2022): 134,035 rows (6,090 matches)\n• Validation (2023): 15,022 rows (686 matches)\n• Untouched Test (2024–2026): 50,647 rows (2,309 matches)\nAll feature scalers &amp; Bayesian priors fit strictly on pre-match data.",
              title_sz=13.5, body_sz=12.0, fc=C_SURFACE2, ec=C_BORDER, title_color=C_BLUE_DK, bc=C_INK)
    notes_collect.append(("Slide 3 — 2. Dataset (Source & Splits)", "15 sec (~45 words)",
        "We curate 4.38 million ball-by-ball deliveries from the open Cricsheet archive spanning 9,085 matches and 7,014 players—yielded 199,704 Starting-XI samples—with zero external pretraining datasets. We enforce strict chronological splits: pre-2023 training, 2023 validation, and 50,647 untouched 2024-to-2026 test performances."))
    c.showPage()

    # =========================================================================
    # SLIDE 4 / 16 — 2. DATASET (2/2): SPECIFIC DATA OBSERVATIONS & FIXES
    # =========================================================================
    draw_chrome(c, 1, "Specific Data Observations & Integrity Fixes Discovered", 4, "15 sec", accent=C_CORAL)

    obs = [
        ("1. Missing Player Age (92.5% NULL)",
         "Observed that demographic age was missing in 92.5% of records. Zero-imputing misled sequence models—so we excluded player age completely.",
         C_ROSE_BG, C_ROSE_BD, C_ROSE_DK, C_ROSE),
        ("2. Mislabeled Match Phases (877k Balls)",
         "Upstream phase tags incorrectly labeled ODI overs 16–49 as Death Overs. Recomputing phases directly from over number restored realistic run profiles.",
         C_ROSE_BG, C_ROSE_BD, C_ROSE_DK, C_ROSE),
        ("3. Same-Day Double-Headers (3,454 Pairs)",
         "Players often play two matches on one date. Using strict (< match date) lookbacks guarantees zero same-day future leakage.",
         C_CORAL_BG, C_CORAL_BD, C_CORAL_DK, C_CORAL),
        ("4. Extreme Skew & Zero-Inflation",
         "Test scores exceed 200+ runs while tailenders & non-bowlers yield frequent zeros. Explicit missingness flags separate debutants from true zeroes.",
         C_BLUE_BG, C_BLUE_BD, C_BLUE_DK, C_BLUE),
    ]
    for oi, (ot, ob, ofc, oec, otc, osc) in enumerate(obs):
        r, col_i = divmod(oi, 2)
        ox = 0.50 + col_i * 6.30
        oy = 1.32 + r * 2.15
        draw_card(c, ox, oy, 6.03, 1.92, ot, ob, title_sz=16.0, body_sz=13.8, fc=ofc, ec=oec, title_color=otc, bc=C_INK, stripe_col=osc)

    draw_card(c, 0.50, 5.68, 12.33, 1.15,
              "Also Reconciled Match Participation & Super Overs",
              "Removed 692 Super Over deliveries, reconciled 5,485 inactive starters vs 1,005 Impact/Concussion substitutes, and joined 508,854 strictly prior H2H edges.",
              title_sz=15.0, body_sz=13.5, fc=C_SURFACE, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_MUTED, stripe_col=C_SAGE)
    notes_collect.append(("Slide 4 — 2. Dataset (Data Observations)", "15 sec (~44 words)",
        "Four dataset observations shaped our pipeline: we dropped 92.5%-missing age, repaired 877,000 mislabeled ODI overs from raw over numbers, blocked 3,454 same-day double-header leaks with strict prior-day cutoffs, and separated missing debutant histories from genuine zero scores."))
    c.showPage()

    # =========================================================================
    # SLIDE 5 / 16 — 3. LITERATURE REVIEW & RESEARCH GAPS
    # =========================================================================
    draw_chrome(c, 2, "Literature Review: Key Findings & Open Research Gaps", 5, "30 sec", accent=C_BLUE)

    gaps = [
        ("1. Fantasy-Sport Focus Only",
         "Dream11 & IPL papers (Singla & Shukla 2020; Bhattacharjee et al. 2024)",
         "Optimize fantasy credit budgets/points rather than real tactical roles, injuries, or long-term team balance.",
         C_CORAL_BG, C_CORAL_BD, C_CORAL_DK, C_CORAL),
        ("2. Single-Format Evaluation",
         "Standard ML cricket studies (Random Forest / XGBoost on IPL T20)",
         "Train on isolated T20 leagues only—failing to transfer or adapt across Test, ODI, and T20 tempo shifts.",
         C_BLUE_BG, C_BLUE_BD, C_BLUE_DK, C_BLUE),
        ("3. Static Tabular / Scalar Ratings",
         "Classical ratings (Elo 1978; Glicko-2, Glickman 2012)",
         "Update single win/loss scalars after matches without continuous run targets, phase context, or uncertainty bounds.",
         C_OCHRE_BG, C_OCHRE_BD, C_OCHRE_DK, C_OCHRE),
        ("4. Separate Temporal & Relational Models",
         "Sequences (GRU, Cho 2014) vs Complete Graphs (GAT, Velickovic 2018)",
         "Sequence models ignore bowler matchups, while fully connected match graphs dilute attention across teammates.",
         C_ROSE_BG, C_ROSE_BD, C_ROSE_DK, C_ROSE),
    ]
    for gi, (gt, gc, gb, gfc, gec, gtc, gsc) in enumerate(gaps):
        r, col_i = divmod(gi, 2)
        gx = 0.50 + col_i * 6.30
        gy = 1.30 + r * 2.18
        draw_box(c, gx, gy, 6.03, 1.98, fc=gfc, ec=gec, lw=0.95, radius=8)
        draw_box(c, gx, gy + 0.08, 0.07, 1.82, fc=gsc, ec=None, radius=2)
        draw_para(c, gx + 0.22, gy + 0.14, 5.65, 0.36, f"<b>{gt}</b>", sz=16.5, color=gtc)
        draw_para(c, gx + 0.22, gy + 0.52, 5.65, 0.34, f"<b><i>{gc}</i></b>", sz=12.4, color=C_MUTED)
        draw_para(c, gx + 0.22, gy + 0.90, 5.65, 0.96, gb, sz=13.5, color=C_INK, leading_mult=1.30)

    draw_card(c, 0.50, 5.72, 12.33, 1.06,
              "Research Motivation Summarized",
              "None of the prior approaches jointly combine multi-format temporal history, Bayesian skill priors, opponent-only H2H graph attention, and role-constrained MILP selection.",
              title_sz=15.0, body_sz=13.6, fc=C_SURFACE, ec=C_BLUE_BD, title_color=C_BLUE_DK, bc=C_INK, stripe_col=C_BLUE)
    notes_collect.append(("Slide 5 — 3. Literature Review", "30 sec (~62 words)",
        "From our literature survey, existing cricket AI falls into four clear gaps: fantasy sports papers optimize Dream11 credits instead of real team tactics; most ML studies handle only one format like IPL T20; classical Elo and Glicko-2 reduce innings to binary wins; and sequence models miss opponent matchup graphs while naive complete graphs leak teammate attention."))
    c.showPage()

    # =========================================================================
    # SLIDE 6 / 16 — 3. SOTA PAPER 1: TEAM-SPORTS GRU + GAT/GCN (TAAI 2024)
    # =========================================================================
    draw_chrome(c, 2, "Closest Team-Sports SOTA: Basketball GRU + GAT/GCN (TAAI 2024)", 6, "35 sec", accent=C_BLUE)

    draw_box(c, 0.50, 1.18, 12.33, 0.54, fc=C_BLUE_BG, ec=C_BLUE_BD, lw=0.95)
    draw_para(c, 0.68, 1.18, 11.95, 0.54,
              "<b>Published SOTA Paper 1:</b> Wu, Y.-T., Wang, J.-H., &amp; Chien, N. (TAAI 2024) — <i>\"Predicting the Outcome of Games Based on Graph Neural Networks\"</i> (NBA).",
              sz=13.2, color=C_BLUE_DK, valign="MIDDLE")

    s1_stages = [
        ("1. Box-Score Seq", "Historical NBA\nplayer game logs\nper roster slot"),
        ("2. GRU Forecaster", "Predicts pre-game\nplayer stats →\ninitial node feats"),
        ("3. Court Graph", "Players = nodes;\npositional roles\n= homogeneous edges"),
        ("4. GAT + GCN", "Spatial attention &\nconvolution pass\nmessages over court"),
        ("5. Mean Pool + CE", "Team readout →\nSoftmax win prob\n76.9% NBA Accuracy"),
    ]
    sw, sgap = 2.274, 0.24
    for i, (st, sb) in enumerate(s1_stages):
        sx = 0.50 + i * (sw + sgap)
        is_res = (i == 4)
        is_gap = (i == 2)
        draw_card(c, sx, 1.88, sw, 1.88, st, sb, title_sz=13.6, body_sz=12.0,
                  fc=C_SAGE_BG if is_res else (C_ROSE_BG if is_gap else C_SURFACE),
                  ec=C_SAGE_BD if is_res else (C_ROSE_BD if is_gap else C_BLUE_BD),
                  title_color=C_SAGE_DK if is_res else (C_ROSE_DK if is_gap else C_BLUE_DK), bc=C_INK)
        if i < 4:
            draw_arrow(c, sx + sw + 0.02, 2.82, sx + sw + sgap - 0.02, 2.82, color=C_BLUE, lw=1.8)

    draw_box(c, 0.50, 3.92, 12.33, 1.22, fc=C_SURFACE, ec=C_BLUE_BD, lw=0.95)
    draw_badge(c, 0.68, 4.06, 2.65, 0.30, "OBJECTIVE & OUTPUT", fc=C_BLUE_BG, ec=C_BLUE_BD, tc=C_BLUE_DK, sz=9.0)
    draw_para(c, 0.68, 4.44, 2.85, 0.60, "Predicts team win probability\nwith Cross-Entropy Loss", sz=11.8, color=C_MUTED)
    draw_img(c, os.path.join(ADIR, "eq_sota1_ce.png"), 3.70, 4.00, w_in=8.85, h_in=1.06)

    draw_card(c, 0.50, 5.30, 5.95, 1.74,
              "Why We Adopt This GRU + Graph Core",
              "• Validates combining temporal sequence models (GRU) for recent form with graph message passing (GAT/GCN) over team lineups.\n• Outperforms non-graph box-score baselines by capturing teammate interaction context.",
              title_sz=14.6, body_sz=12.4, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)

    draw_card(c, 6.68, 5.30, 6.15, 1.74,
              "Why It Fails Directly on Multi-Format Cricket",
              "• Predicts binary game win only—not per-player continuous runs and wickets.\n• Uses homogeneous court-position edges—lacks adversarial batter-vs-bowler H2H edges, Bayesian priors, and Test/ODI/T20 score scaling.",
              title_sz=14.6, body_sz=12.4, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    notes_collect.append(("Slide 6 — 3. SOTA Paper 1 (Basketball GRU + GAT/GCN)", "35 sec (~72 words)",
        "For our closest team-sports architecture, Wu et al. at TAAI 2024 predict NBA game outcomes using a GRU to forecast pre-game player features, followed by positional Graph Attention and GCN layers pooled into a Softmax cross-entropy head at 76.9% accuracy. While this validates temporal-plus-graph sports modeling, basketball positions lack cricket's multi-format score skew, continuous player run and wicket targets, and adversarial batter-versus-bowler matchup edges."))
    c.showPage()

    # =========================================================================
    # SLIDE 7 / 16 — 3. SOTA PAPER 2: CRICKET DRL OPTIMIZATION (CODS-COMAD 2024)
    # =========================================================================
    draw_chrome(c, 2, "Closest Cricket DL SOTA: Deep RL Team Selection (CODS-COMAD 2024)", 7, "35 sec", accent=C_BLUE)

    draw_box(c, 0.50, 1.18, 12.33, 0.54, fc=C_BLUE_BG, ec=C_BLUE_BD, lw=0.95)
    draw_para(c, 0.68, 1.18, 11.95, 0.54,
              "<b>Published SOTA Paper 2:</b> Bhattacharjee, S., Patil, N., Marathe, K., &amp; Kapoor, H. (CODS-COMAD 2024, arXiv:2412.19215) — <i>\"Optimizing Fantasy Sports Team Selection with DRL\"</i>.",
              sz=12.8, color=C_BLUE_DK, valign="MIDDLE")

    s2_stages = [
        ("1. MDP State s_t", "Selected XI slots,\nbudget cap, roles\n& player metrics"),
        ("2. Action a_t", "Draft or swap an\neligible player\ninto open roster slot"),
        ("3. DQN Value Net", "Q(s, a) trained\nvia Bellman MSE\nTD-error loss"),
        ("4. PPO Policy Net", "Actor-critic with\nclipped ratio\nsurrogate loss"),
        ("5. Fantasy XI", "Selects 11-player\nsquad maximizing\nDream11 points"),
    ]
    for i, (st, sb) in enumerate(s2_stages):
        sx = 0.50 + i * (sw + sgap)
        is_gap = (i == 4)
        draw_card(c, sx, 1.88, sw, 1.88, st, sb, title_sz=13.6, body_sz=12.0,
                  fc=C_ROSE_BG if is_gap else C_SURFACE,
                  ec=C_ROSE_BD if is_gap else C_BLUE_BD,
                  title_color=C_ROSE_DK if is_gap else C_BLUE_DK, bc=C_INK)
        if i < 4:
            draw_arrow(c, sx + sw + 0.02, 2.82, sx + sw + sgap - 0.02, 2.82, color=C_BLUE, lw=1.8)

    draw_box(c, 0.50, 3.92, 12.33, 1.22, fc=C_SURFACE, ec=C_BLUE_BD, lw=0.95)
    draw_badge(c, 0.68, 4.06, 2.75, 0.30, "DRL POLICY & VALUE LOSSES", fc=C_BLUE_BG, ec=C_BLUE_BD, tc=C_BLUE_DK, sz=9.0)
    draw_para(c, 0.68, 4.44, 2.95, 0.60, "Trains DQN value & PPO\npolicy over sequential picks", sz=11.8, color=C_MUTED)
    draw_img(c, os.path.join(ADIR, "eq_sota2_rl.png"), 3.75, 4.00, w_in=8.80, h_in=1.06)

    draw_card(c, 0.50, 5.30, 5.95, 1.74,
              "What This Cricket DL Study Establishes",
              "• Deep neural team selection (DQN &amp; PPO) outperforms static greedy drafting heuristics by modeling roster synergies under budget/role constraints.\n• Motivates structured optimization over naive score-sorting.",
              title_sz=14.6, body_sz=12.4, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)

    draw_card(c, 6.68, 5.30, 6.15, 1.74,
              "Critical Gaps for Real International Selection",
              "• Optimizes Dream11 credit budgets instead of Test, ODI, and T20 national tactics.\n• Uses fixed tabular states—no temporal GRUs, H2H bowler matchup graphs, exact MILP guarantees, or 90% uncertainty intervals.",
              title_sz=14.6, body_sz=12.4, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    notes_collect.append(("Slide 7 — 3. SOTA Paper 2 (Cricket DRL Team Selection)", "35 sec (~74 words)",
        "In cricket deep-learning optimization, Bhattacharjee et al. at CODS-COMAD 2024 formulate 11-player team selection as a Markov Decision Process solved via DQN Bellman error and PPO clipped surrogate objectives. While deep RL beats greedy drafting heuristics on fantasy contests, it optimizes Dream11 credit budgets instead of Test, ODI, and T20 national selection, lacks temporal-graph forecasting over opponent bowlers, and offers no formal MILP constraint guarantees."))
    c.showPage()

    # =========================================================================
    # SLIDE 8 / 16 — 3. ADAPTED STARTING BASELINE & OBSERVED FAILURES
    # =========================================================================
    draw_chrome(c, 2, "Our Adapted Baseline (Complete GRU + GAT) & Observed Failures", 8, "20 sec", accent=C_BLUE)

    draw_box(c, 0.50, 1.18, 12.33, 0.96, fc=C_BLUE_BG, ec=C_BLUE_BD, lw=0.95)
    draw_para(c, 0.68, 1.24, 11.95, 0.86,
              "<b>Starting Adaptation (259,427 Params):</b> 5-Match × 15-Stat Window (StandardScaler) → 2-Layer GRU (128d) → Complete 22×22 GAT (All Edges, No H2H) → 3× MLP Heads.<br/><i>Also benchmarked:</i> Two-Stage Hurdle GLM (16.70 Bat MAE / 1.04 Bowl MAE) &amp; early Softplus Complete-GAT prototype (20.0% India Playing XI agreement).",
              sz=12.8, color=C_BLUE_DK, valign="MIDDLE")

    draw_box(c, 0.50, 2.30, 12.33, 1.34, fc=C_SURFACE, ec=C_BLUE_BD, lw=0.95)
    draw_img(c, os.path.join(ADIR, "eq_base_loss.png"), 2.35, 2.38, w_in=8.60, h_in=1.18)

    draw_card(c, 0.50, 3.80, 5.95, 3.20,
              "Adapted Baseline Test Results (50,647 Rows)",
              "• Optimizer: AdamW (lr = 8e-4), batch size 64\n• Normalization: Global StandardScaler (pre-2023)\n• Loss Weighting: Smooth L1 with 10× wicket weight\n• Runs MAE: 11.95  |  Within ±10 Runs: 60.9%\n• Wickets MAE: 0.521  |  Match NDCG@11: 0.599",
              title_sz=15.0, body_sz=13.2, fc=C_BLUE_BG, ec=C_BLUE_BD, title_color=C_BLUE_DK, bc=C_INK, stripe_col=C_BLUE)

    draw_card(c, 6.68, 3.80, 6.15, 3.20,
              "Three Observed Baseline Failures to Fix",
              "1. Teammate Leakage (IND vs AUS ODI): Complete graph lets Kohli attend highest to teammates W Sundar (0.1065) &amp; AR Patel (0.1051) above dismissal bowler M Starc (0.0465).\n\n2. Tailender Inflation: Without skill priors, fast bowler M Siraj is forecast at 17.15 runs when he scored 0.\n\n3. Multi-Format Skew: Rare 200+ Test scores distort StandardScaler across ODI &amp; T20.",
              title_sz=15.0, body_sz=12.8, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    notes_collect.append(("Slide 8 — 3. Adapted Baseline & Failures", "20 sec (~52 words)",
        "Bridging both papers into multi-format cricket gives our starting complete-graph GRU-plus-GAT baseline under weighted Smooth L1 loss, reaching 11.95 Runs MAE. However, inspecting predictions exposes three failures: rare Test outliers distort StandardScaler, missing role priors inflate bowler M Siraj to 17 runs, and unmasked graphs leak Kohli's attention to teammates."))
    c.showPage()

    # =========================================================================
    # SLIDE 9 / 16 — 4. INNOVATIONS (1/8): INTUITION & KEY CHANGES
    # =========================================================================
    draw_chrome(c, 3, "Innovations: Intuition Behind Our Architectural & Loss Upgrades", 9, "25 sec", accent=C_SAGE)

    inns = [
        ("1. Hybrid 15-Match Temporal Window (42 Features)",
         "Problem: 5 matches miss format form &amp; phases.",
         "Intuition &amp; Fix: Expand to 15 prior matches (up to 7 same-format + 8 recent) with true Powerplay/Middle/Death splits and format embeddings.",
         C_BLUE_BG, C_BLUE_BD, C_BLUE_DK, C_BLUE),
        ("2. Post-GRU Bayesian Skill Pillars &amp; Venue Context",
         "Problem: Unanchored heads inflate tailenders.",
         "Intuition &amp; Fix: Inject 41 pre-match features—Bayesian Bat/Bowl/Field ratings, uncertainties, VORP, venue park factor, and 6-role embeddings—post-GRU.",
         C_SAGE_BG, C_SAGE_BD, C_SAGE_DK, C_SAGE),
        ("3. Opponent-Only Bipartite Matchup Graph",
         "Problem: Complete graphs leak teammate noise.",
         "Intuition &amp; Fix: Zero out all teammate edges; connect only opposing batters and bowlers with 7D historical H2H edge features (smoothed at m=30).",
         C_CORAL_BG, C_CORAL_BD, C_CORAL_DK, C_CORAL),
        ("4. Huber Loss + RobustScaler + Decoupled MILP",
         "Problem: Outlier scores skew scaling &amp; greedy XIs lack balance.",
         "Intuition &amp; Fix: Switch to Huber (δ=0.75) + clipped RobustScaler [-10,10], 90% conformal bounds, and role-constrained HiGHS MILP team selection.",
         C_OCHRE_BG, C_OCHRE_BD, C_OCHRE_DK, C_OCHRE),
    ]
    for ii, (it, ip, ib, ifc, iec, itc, isc) in enumerate(inns):
        r, col_i = divmod(ii, 2)
        ix = 0.50 + col_i * 6.30
        iy = 1.28 + r * 2.75
        draw_box(c, ix, iy, 6.03, 2.52, fc=ifc, ec=iec, lw=1.0, radius=8)
        draw_box(c, ix, iy + 0.10, 0.07, 2.32, fc=isc, ec=None, radius=2)
        draw_para(c, ix + 0.22, iy + 0.16, 5.65, 0.40, f"<b>{it}</b>", sz=15.5, color=itc)
        draw_para(c, ix + 0.22, iy + 0.62, 5.65, 0.36, f"<b><i>{ip}</i></b>", sz=12.6, color=C_ROSE_DK)
        draw_para(c, ix + 0.22, iy + 1.04, 5.65, 1.32, ib, sz=13.5, color=C_INK, leading_mult=1.32)
    notes_collect.append(("Slide 9 — 4. Innovations (Intuition)", "25 sec (~65 words)",
        "To resolve every baseline limitation, we introduce four linked innovations: a 15-match hybrid sequence capturing format-specific phase play, post-GRU Bayesian skill and role priors to anchor predictions, an opponent-only bipartite Graph Attention network carrying 7-dimensional head-to-head edges, and Huber loss with RobustScaler feeding a role-constrained MILP selector."))
    c.showPage()

    # =========================================================================
    # SLIDE 10 / 16 — 4. INNOVATIONS (2/8): FULL ARCHITECTURE DIAGRAM (FIG 1)
    # =========================================================================
    draw_chrome(c, 3, "Full Two-Stage Architecture Diagram (387,023 Neural Params + MILP)", 10, "35 sec", accent=C_SAGE)
    draw_box(c, 0.50, 1.18, 12.33, 5.95, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "fig1_arch.png"), 0.58, 1.24, w_in=12.17, h_in=5.82)
    notes_collect.append(("Slide 10 — 4. Full Architecture Diagram", "35 sec (~85 words)",
        "Here is our complete end-to-end architecture totaling 387,023 parameters. Train-only RobustScaler standardizes a 15-match hybrid history tensor concatenated with a learned format embedding inside a two-layer 160-hidden GRU. Post-GRU, we fuse 41 pre-match context and Bayesian rating features plus a 16-dimensional role embedding before two edge-aware bipartite GAT layers pass messages strictly between opposing teams. Three unclipped linear heads feed equity scores into our post-training HiGHS MILP optimizer."))
    c.showPage()

    # =========================================================================
    # SLIDE 11 / 16 — 4. INNOVATIONS (3/8): MATHEMATICAL EQUATIONS
    # =========================================================================
    draw_chrome(c, 3, "Key Equations: Bipartite Matchup Attention, Huber Loss & MILP", 11, "30 sec", accent=C_SAGE)

    draw_box(c, 0.50, 1.24, 12.33, 1.72, fc=C_SURFACE, ec=C_CORAL_BD, lw=1.0)
    draw_badge(c, 0.68, 1.34, 4.10, 0.30, "1. EDGE-AWARE BIPARTITE GRAPH ATTENTION", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=9.2)
    draw_img(c, os.path.join(ADIR, "eq_bipartite_gat.png"), 0.72, 1.66, w_in=11.85, h_in=1.22)

    draw_box(c, 0.50, 3.12, 6.05, 2.02, fc=C_SURFACE, ec=C_BLUE_BD, lw=1.0)
    draw_badge(c, 0.68, 3.22, 4.35, 0.30, "2. HUBER LOSS, ROBUST SCALING & PI90", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=9.0)
    draw_img(c, os.path.join(ADIR, "eq_huber_loss.png"), 0.65, 3.58, w_in=5.75, h_in=1.10)
    draw_para(c, 0.72, 4.68, 5.60, 0.38, "Fixed 1 : 8 : 0.5 weights outperformed Kendall uncertainty weights.", sz=11.5, color=C_MUTED)

    draw_box(c, 6.78, 3.12, 6.05, 2.02, fc=C_SURFACE, ec=C_OCHRE_BD, lw=1.0)
    draw_badge(c, 6.96, 3.22, 4.55, 0.30, "3. POST-TRAINING CONSTRAINED MILP SOLVER", fc=C_OCHRE_BG, ec=C_OCHRE_BD, tc=C_OCHRE_DK, sz=9.0)
    draw_img(c, os.path.join(ADIR, "eq_milp.png"), 6.90, 3.58, w_in=5.80, h_in=1.10)
    draw_para(c, 7.00, 4.68, 5.60, 0.38, "Linearizes pairwise synergies with zero gradients back into neural net.", sz=11.5, color=C_MUTED)

    draw_card(c, 0.50, 5.34, 12.33, 1.56,
              "Why Unclipped Linear Heads + 3-Seed Ensemble?",
              "Removing Softplus allows unbiased negative standardized predictions (reducing tailender bias), while averaging three random seeds provides calibrated prediction uncertainty (±29.76 runs conformal half-width with 91.17% empirical test coverage).",
              title_sz=15.0, body_sz=13.5, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    notes_collect.append(("Slide 11 — 4. Equations (Graph, Loss, MILP)", "30 sec (~72 words)",
        "Three mathematical upgrades drive our improvements. First, bipartite attention softmaxes strictly over opposing players weighted by Bayesian-smoothed head-to-head vectors. Second, Huber loss at delta 0.75 paired with RobustScaler bounds heavy-tail gradients and produces 91.17% conformal interval coverage. Third, McCormick-linearized MILP maximizes expected team equity plus synergy under strict role quotas."))
    c.showPage()

    # =========================================================================
    # SLIDE 12 / 16 — 4. INNOVATIONS (4/8): WORKED MATCH TRACE (FIG 6)
    # =========================================================================
    draw_chrome(c, 3, "Worked Real-Match Trace: India vs Australia ODI (Kohli & Starc)", 12, "30 sec", accent=C_SAGE)
    draw_box(c, 0.50, 1.20, 12.33, 4.72, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "fig6_match_trace.png"), 0.60, 1.28, w_in=12.13, h_in=4.56)

    draw_card(c, 0.50, 6.08, 12.33, 0.92,
              "Key Qualitative Takeaway on Match 1478904 (2025-10-19)",
              "Removing Softplus and blocking teammate leakage flips prediction quality: Starc rises from near-zero attention to 0.1418 and is predicted at 7.77 runs / 0.86 wickets (actual: 0 runs, 1 wicket catching Kohli).",
              title_sz=14.0, body_sz=12.8, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    notes_collect.append(("Slide 12 — 4. Worked Match Trace", "30 sec (~65 words)",
        "Walking through an untouched India vs Australia ODI from our test split illustrates our model end-to-end. Using 15 pre-match histories, Perth park factor, and 681 prior deliveries between Virat Kohli and Mitchell Starc, teammate edges drop to zero, Starc receives 0.1418 attention, and the model forecasts 0.86 wickets for Starc—matching his real dismissal of Kohli."))
    c.showPage()

    # =========================================================================
    # SLIDE 13 / 16 — 4. RESULTS (5/8): TRAINING & VALIDATION CURVES (FIG 2)
    # =========================================================================
    draw_chrome(c, 3, "Results: Training Convergence, Runs MAE, Wickets MAE & NDCG@11", 13, "25 sec", accent=C_SAGE)
    draw_box(c, 0.50, 1.18, 12.33, 5.20, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "fig2_curves.png"), 0.64, 1.24, w_in=12.05, h_in=5.08)

    draw_box(c, 0.50, 6.48, 12.33, 0.60, fc=C_SAGE_BG, ec=C_SAGE_BD, lw=0.95)
    draw_para(c, 0.70, 6.48, 11.90, 0.60,
              "<b>Convergence Observation:</b> All three ensemble seeds eliminate the baseline's mid-training Runs MAE spike, converge smoothly in Huber loss, and maintain a steady +0.025 NDCG@11 ranking margin.",
              sz=13.0, color=C_SAGE_DK, align=1, valign="MIDDLE")
    notes_collect.append(("Slide 13 — 4. Results (Training Curves)", "25 sec (~50 words)",
        "Across 2023 validation epochs, all three ensemble seeds converge smoothly without the baseline's instability spike in Runs MAE, consistently improve Wickets MAE, and sustain a clear +0.025 gain in per-match player ranking NDCG@11."))
    c.showPage()

    # =========================================================================
    # SLIDE 14 / 16 — 4. RESULTS (6/8): ABLATION & TUNING (FIG 3)
    # =========================================================================
    draw_chrome(c, 3, "Results: Controlled Ablation Ladder & Hyperparameter Tuning", 14, "30 sec", accent=C_SAGE)
    draw_box(c, 0.50, 1.22, 12.33, 4.46, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "fig3_ablation_tuning.png"), 0.62, 1.30, w_in=12.09, h_in=4.30)

    ab_cards = [
        ("Biggest Jump: +Skill Ratings", "+0.023 NDCG@11 (0.580 → 0.603) by anchoring players with pre-match Bayesian ratings &amp; role priors.", C_SAGE_BG, C_SAGE_BD, C_SAGE_DK),
        ("Best Batting Val MAE: 15-Game History", "Expanding to 15 hybrid games yields lowest validation Runs MAE (12.68 runs) &amp; highest ±10r tolerance (60.4%).", C_BLUE_BG, C_BLUE_BD, C_BLUE_DK),
        ("Optimal Capacity: 160d GRU / 8 Heads", "160-hidden GRU + 8-head Bipartite GAT + RobustScaler wins staged tuning &amp; generalizes across 4 rolling folds (2019–22: 0.604 NDCG).", C_CORAL_BG, C_CORAL_BD, C_CORAL_DK),
    ]
    for ai, (at, ab, afc, aec, atc) in enumerate(ab_cards):
        draw_card(c, 0.50 + ai * 4.18, 5.82, 3.97, 1.22, at, ab, title_sz=13.5, body_sz=11.6, fc=afc, ec=aec, title_color=atc, bc=C_INK)
    notes_collect.append(("Slide 14 — 4. Results (Ablations & Tuning)", "30 sec (~52 words)",
        "Single-variable ablations verify where each gain comes from: Bayesian ratings yield the largest +0.023 ranking jump, expanding history to 15 games minimizes validation Runs MAE to 12.68, and adding opponent H2H edges with Huber loss and RobustScaler inside a 160-dim 8-head model wins staged tuning."))
    c.showPage()

    # =========================================================================
    # SLIDE 15 / 16 — 4. RESULTS (7/8): TEST BY FORMAT & SUBGROUPS (FIG 4)
    # =========================================================================
    draw_chrome(c, 3, "Results: 2024–2026 Untouched Test Set Across Formats & Subgroups", 15, "35 sec", accent=C_SAGE)
    draw_box(c, 0.50, 1.18, 12.33, 3.88, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "fig4_test_subgroups.png"), 0.60, 1.24, w_in=12.13, h_in=3.76)

    fmt_tbl = [
        [("2024–26 Test Split (N)", C_INK, True), ("Runs MAE (Base → Ours)", C_INK, True), ("±10r Acc", C_INK, True), ("Runs r / ρ", C_INK, True), ("Wickets MAE (Base → Ours)", C_INK, True), ("Wkts r", C_INK, True), ("Top-11 %", C_INK, True), ("NDCG@11", C_INK, True)],
        [("Test Matches (2,442)", C_INK, True), ("29.05 → 28.14", C_SAGE_DK, True), ("31.0%", C_MUTED, False), ("0.436 / 0.497", C_MUTED, False), ("0.976 → 0.933", C_SAGE_DK, True), ("0.707", C_INK, True), ("61.9%", C_INK, False), ("0.689 → 0.700", C_SAGE_DK, True)],
        [("ODI Matches (6,532)", C_INK, True), ("16.02 → 15.71", C_SAGE_DK, True), ("50.8%", C_MUTED, False), ("0.432 / 0.496", C_MUTED, False), ("0.532 → 0.533", C_MUTED, False), ("0.561", C_INK, False), ("56.6%", C_INK, False), ("0.564 → 0.580", C_SAGE_DK, True)],
        [("T20 Matches (41,673)", C_INK, True), ("10.31 → 10.02", C_SAGE_DK, True), ("66.8%", C_MUTED, False), ("0.471 / 0.552", C_MUTED, False), ("0.493 → 0.489", C_SAGE_DK, True), ("0.504", C_INK, False), ("61.2%", C_INK, False), ("0.599 → 0.620", C_SAGE_DK, True)],
        [("Overall Test (50,647)", C_BLUE_DK, True), ("11.95 → 11.63", C_SAGE_DK, True), ("63.0% (+2.1)", C_SAGE_DK, True), ("0.531 / 0.576", C_BLUE_DK, True), ("0.521 → 0.516", C_SAGE_DK, True), ("0.588", C_SAGE_DK, True), ("60.6%", C_SAGE_DK, True), ("0.599 → 0.619", C_SAGE_DK, True)],
    ]
    draw_styled_table(c, 0.50, 5.18, 12.33, 1.90, fmt_tbl, [1.85, 1.75, 1.25, 1.45, 2.05, 0.95, 1.15, 1.88], hdr_bg=C_SURFACE2, cell_sz=10.2, hdr_sz=10.5)
    notes_collect.append(("Slide 15 — 4. Results (Test Formats & Subgroups)", "35 sec (~62 words)",
        "Across all 50,647 untouched 2024-to-2026 test rows, our 3-seed ensemble outperforms the baseline across every single format: overall Runs MAE drops from 11.95 to 11.63, within-10-run accuracy climbs to 63.0%, Wickets MAE improves to 0.516 with 0.588 correlation, and NDCG@11 rises from 0.599 to 0.619—holding strongly even for debutants and players returning from 90-day layoffs."))
    c.showPage()

    # =========================================================================
    # SLIDE 16 / 16 — 4. RESULTS (8/8): ATTENTION PROOF & TEAM SELECTION (FIG 5)
    # =========================================================================
    draw_chrome(c, 3, "Results: Opponent Attention Proof, Team Selection & Takeaways", 16, "30 sec", accent=C_SAGE)
    draw_box(c, 0.50, 1.18, 12.33, 4.18, fc=C_SURFACE, ec=C_BORDER, lw=0.95)
    draw_img(c, os.path.join(ADIR, "fig5_attn_stage2.png"), 0.62, 1.24, w_in=12.09, h_in=4.06)

    draw_card(c, 0.50, 5.48, 6.05, 1.56,
              "Stage 2 India Selection Summary (130 Fixtures, 2024–26)",
              "• 11-Player Role-MILP XI Agreement: 70.77% Overall (ODI: 83.6%, Test: 73.1%, T20: 65.6%) — outperforming Top-11 (70.42%) &amp; uncalibrated synergy (70.00%).\n• Injury-Filtered 15-Man Touring Squad Recall: 45.40% ± 15.26%.",
              title_sz=14.0, body_sz=12.2, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)

    draw_card(c, 6.78, 5.48, 6.05, 1.56,
              "Honest Limitations &amp; Future Work",
              "• Unimodal Huber heads smooth rare zero-run dismissals (ducks); future hurdle neural heads can model dismissal spikes explicitly.\n• Uncalibrated fixed synergy (0.35) trails pure Role-MILP; domestic red/white-ball ball-by-ball coverage will boost squad recall.",
              title_sz=14.0, body_sz=12.2, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    notes_collect.append(("Slide 16 — 4. Results (Attention & Team Selection)", "30 sec (~58 words)",
        "Finally, Match 1478904 confirms teammate attention drops strictly to zero while opponent bowlers absorb 100% weight. Evaluated across 130 untouched India matches, our role-constrained MILP reaches 70.77% overall and 83.6% ODI Playing XI agreement—beating greedy selection—while leaving hurdle duck modeling and domestic scorecard ingestion as future work. Thank you."))
    c.showPage()

    # =========================================================================
    # APPENDIX PAGES 17-20: RECORDING SCRIPT (7 MIN = 420 SEC) & PLACEHOLDERS
    # =========================================================================
    chunks = [notes_collect[0:4], notes_collect[4:8], notes_collect[8:12], notes_collect[12:15]]
    note_st = ParagraphStyle("NoteMeas", fontName="Helvetica", fontSize=10.5, leading=10.5 * 1.28)
    for p_idx, chunk in enumerate(chunks):
        set_bg(c)
        draw_badge(c, 0.50, 0.20, 5.20, 0.28, f"SPEAKER SCRIPT ({p_idx+1}/4) — PROF RUBRIC 7:00 (30s / 30s / 2m / 4m)", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=9.2)
        draw_para(c, 0.50, 0.52, 12.33, 0.44, f"<b>7-Minute Video Recording Script (Part {p_idx+1} of 4)</b>", sz=20.0, color=C_INK)
        y_cur = 1.04
        for s_lbl, s_dur, s_txt in chunk:
            _, ph_pt = Paragraph(s_txt, note_st).wrap((12.33 - 0.30) * 72.0, 4.0 * 72.0)
            h_box = max(0.86, 0.50 + (ph_pt / 72.0) + 0.16)
            draw_card(c, 0.50, y_cur, 12.33, h_box, f"{s_lbl}  [{s_dur}]", s_txt,
                      title_sz=12.0, body_sz=10.5, fc=C_SURFACE, ec=C_BORDER, title_color=C_CORAL_DK, bc=C_INK, stripe_col=C_CORAL)
            y_cur += h_box + 0.12
        if p_idx == 3:
            draw_card(c, 0.50, y_cur + 0.06, 12.33, 0.88,
                      "Explicit Visible [TODO: ...] Placeholders Included in Deck",
                      "1. [TODO: Team member names] (Slide 1)   |   2. [TODO: Course & institution] (Slide 1)",
                      title_sz=12.0, body_sz=11.0, fc=C_OCHRE_BG, ec=C_OCHRE_BD, title_color=C_OCHRE_DK, bc=C_INK, stripe_col=C_OCHRE)
        c.showPage()

    c.save()
    shutil.copyfile(OUT_PDF, ART_PDF)
    print(f"Saved Clean 16-Slide PDF (20 pages):\n  1. {OUT_PDF}\n  2. {ART_PDF}")


if __name__ == "__main__":
    build_pdf()
