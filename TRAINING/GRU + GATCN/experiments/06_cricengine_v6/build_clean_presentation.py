import os
import shutil
from PIL import Image as PILImg
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml import parse_xml

BASE = "/Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU + GATCN/experiments/06_cricengine_v6"
ADIR = os.path.join(BASE, "presentation_assets_clean")
OUT_PPTX = os.path.join(BASE, "CricEngine_AI_Presentation.pptx")
ART_PPTX = "/Users/sunnycheerla/.gemini/antigravity/brain/6a6c5508-c8a2-4b11-9efe-3ca14e4b173f/CricEngine_AI_Presentation.pptx"

# Soft Cloud Ivory + Matte Pastel Editorial Palette
C_BG       = RGBColor(0xF6, 0xF7, 0xFB)
C_SURFACE  = RGBColor(0xFF, 0xFF, 0xFF)
C_SURFACE2 = RGBColor(0xEE, 0xF2, 0xF7)
C_BORDER   = RGBColor(0xD8, 0xE0, 0xEB)
C_WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
C_INK      = RGBColor(0x1E, 0x29, 0x3B)
C_MUTED    = RGBColor(0x47, 0x55, 0x69)
C_DIM      = RGBColor(0x64, 0x74, 0x8B)

C_BLUE     = RGBColor(0x4B, 0x7A, 0xA6)
C_BLUE_DK  = RGBColor(0x35, 0x65, 0x94)
C_BLUE_BG  = RGBColor(0xEB, 0xF2, 0xF8)
C_BLUE_BD  = RGBColor(0xC0, 0xD4, 0xE6)

C_CORAL    = RGBColor(0xC8, 0x76, 0x51)
C_CORAL_DK = RGBColor(0xA6, 0x54, 0x33)
C_CORAL_BG = RGBColor(0xFC, 0xF1, 0xEB)
C_CORAL_BD = RGBColor(0xEA, 0xC7, 0xB6)

C_SAGE     = RGBColor(0x45, 0x8B, 0x6D)
C_SAGE_DK  = RGBColor(0x30, 0x6D, 0x54)
C_SAGE_BG  = RGBColor(0xEB, 0xF5, 0xF0)
C_SAGE_BD  = RGBColor(0xB8, 0xD9, 0xC9)

C_ROSE     = RGBColor(0xB8, 0x5D, 0x66)
C_ROSE_DK  = RGBColor(0x9A, 0x43, 0x4C)
C_ROSE_BG  = RGBColor(0xFB, 0xEF, 0xEF)
C_ROSE_BD  = RGBColor(0xE5, 0xBE, 0xC2)

C_OCHRE    = RGBColor(0xA9, 0x7F, 0x38)
C_OCHRE_DK = RGBColor(0x87, 0x63, 0x22)
C_OCHRE_BG = RGBColor(0xFA, 0xF3, 0xE3)
C_OCHRE_BD = RGBColor(0xE2, 0xCE, 0xAA)

FONT = "Calibri"
SECTIONS = ["1. Introduction (30s)", "2. Dataset (30s)", "3. Baseline (2m)", "4. Innovations & Results (4m)"]


def set_bg(slide, color=C_BG):
    fill = slide.background.fill; fill.solid(); fill.fore_color.rgb = color


def add_box(slide, x, y, w, h, fc=C_SURFACE, ec=C_BORDER, lw=1.0, radius=True):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius and len(sh.adjustments) > 0:
        sh.adjustments[0] = 0.05
    sh.fill.solid(); sh.fill.fore_color.rgb = fc
    if ec is not None:
        sh.line.color.rgb = ec; sh.line.width = Pt(lw)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def add_text(slide, x, y, w, h, text, sz=15, bold=False, italic=False, color=C_INK,
             align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, margin=0.04):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = valign
    m = Inches(margin)
    tf.margin_left = m; tf.margin_right = m; tf.margin_top = Inches(margin * 0.4); tf.margin_bottom = Inches(margin * 0.4)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(2)
        run = p.add_run(); run.text = line
        run.font.name = FONT; run.font.size = Pt(sz); run.font.bold = bold; run.font.italic = italic; run.font.color.rgb = color
    return tb


def add_card(slide, x, y, w, h, title, body="", title_sz=17.5, body_sz=15.0,
             fc=C_SURFACE, ec=C_BORDER, title_color=C_INK, bc=C_MUTED, align=PP_ALIGN.LEFT, stripe_col=None):
    add_box(slide, x, y, w, h, fc=fc, ec=ec, lw=1.0)
    if stripe_col is not None:
        add_box(slide, x, y + 0.08, 0.07, h - 0.16, fc=stripe_col, ec=None, radius=False)
        px_off = 0.20
    else:
        px_off = 0.14
    if body:
        add_text(slide, x + px_off, y + 0.10, w - px_off - 0.12, 0.40, title, sz=title_sz, bold=True, color=title_color, align=align)
        add_text(slide, x + px_off, y + 0.48, w - px_off - 0.12, h - 0.56, body, sz=body_sz, color=bc, align=align)
    else:
        add_text(slide, x + px_off, y + 0.05, w - px_off - 0.12, h - 0.10, title, sz=title_sz, bold=True, color=title_color, align=align, valign=MSO_ANCHOR.MIDDLE)


def add_badge(slide, x, y, w, h, text, fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=11.0):
    sh = add_box(slide, x, y, w, h, fc=fc, ec=ec, lw=0.85, radius=True)
    tf = sh.text_frame; tf.word_wrap = False; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = text
    r.font.name = FONT; r.font.size = Pt(sz); r.font.bold = True; r.font.color.rgb = tc
    return sh


def add_arrow(slide, x1, y1, x2, y2, color=C_MUTED, lw=1.8):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color; conn.line.width = Pt(lw)
    ln = conn.line._get_or_add_ln()
    for ch in list(ln):
        if ch.tag.endswith("tailEnd"): ln.remove(ch)
    ln.append(parse_xml('<a:tailEnd xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" type="triangle" w="med" len="med"/>'))
    return conn


def add_pic_fit(slide, path, x, y, box_w, box_h):
    with PILImg.open(path) as im:
        iw, ih = im.size
    scale = min(box_w / iw, box_h / ih)
    nw, nh = iw * scale, ih * scale
    px = x + (box_w - nw) / 2.0
    py = y + (box_h - nh) / 2.0
    slide.shapes.add_picture(path, Inches(px), Inches(py), width=Inches(nw), height=Inches(nh))


def add_chrome(slide, active_idx, title, slide_num, dur_lbl, accent=C_CORAL):
    set_bg(slide)
    px = 0.50; pw_tot = 10.35; seg_w = (pw_tot - 0.24) / len(SECTIONS)
    for i, sec in enumerate(SECTIONS):
        sx = px + i * (seg_w + 0.08)
        is_act = (i == active_idx); is_done = (i < active_idx)
        fc = accent if is_act else (C_BLUE_BG if is_done else C_SURFACE)
        ec = accent if is_act else (C_BLUE_BD if is_done else C_BORDER)
        tc = C_WHITE if is_act else (C_BLUE_DK if is_done else C_DIM)
        add_badge(slide, sx, 0.18, seg_w, 0.28, sec, fc=fc, ec=ec, tc=tc, sz=10.5)
    add_badge(slide, 11.00, 0.18, 1.83, 0.28, f"SLIDE {slide_num}/16  |  {dur_lbl}", fc=C_SURFACE, ec=C_BORDER, tc=C_MUTED, sz=10.0)
    add_text(slide, 0.50, 0.52, 12.33, 0.52, title, sz=26, bold=True, color=C_INK, valign=MSO_ANCHOR.MIDDLE, margin=0.02)
    add_box(slide, 0.50, 1.07, 12.33, 0.02, fc=C_BORDER, ec=None, radius=False)


def add_mini_pipeline(slide, y=6.32):
    stages = [
        ("BALL-BY-BALL DATA", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("HISTORICAL CONTEXT", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("TEMPORAL + GRAPH AI", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("PLAYER FORECASTS", C_CORAL_BD, C_CORAL_BG, C_CORAL_DK),
        ("OPTIMAL PLAYING XI", C_OCHRE_BD, C_OCHRE_BG, C_OCHRE_DK),
    ]
    h = 0.44; x0 = 0.50; w_box = 2.22; gap = 0.305
    for i, (lbl, ec, fc, tc) in enumerate(stages):
        x = x0 + i * (w_box + gap)
        add_box(slide, x, y, w_box, h, fc=fc, ec=ec, lw=1.0)
        add_text(slide, x + 0.04, y, w_box - 0.08, h, lbl, sz=11.0, bold=True, color=tc, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, margin=0.02)
        if i < 4:
            add_arrow(slide, x + w_box + 0.03, y + h / 2, x + w_box + gap - 0.03, y + h / 2, color=C_CORAL, lw=1.7)


def style_table(tbl, col_widths, hdr_bg=C_SURFACE2, cell_sz=12.5, hdr_sz=13.0):
    for i, w in enumerate(col_widths): tbl.columns[i].width = Inches(w)
    for r_i, row in enumerate(tbl.rows):
        for c_i, cell in enumerate(row.cells):
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08); cell.margin_right = Inches(0.08); cell.margin_top = Inches(0.04); cell.margin_bottom = Inches(0.04)
            cell.fill.solid(); cell.fill.fore_color.rgb = hdr_bg if r_i == 0 else (C_SURFACE if r_i % 2 == 1 else C_BG)
            for p in cell.text_frame.paragraphs:
                for run in p.runs:
                    run.font.name = FONT; run.font.size = Pt(hdr_sz if r_i == 0 else cell_sz)
                    if r_i == 0: run.font.bold = True; run.font.color.rgb = C_INK


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # SLIDE 1 / 16 — TITLE
    s1 = prs.slides.add_slide(blank); set_bg(s1)
    add_box(s1, 0.0, 0.0, 0.16, 7.5, fc=C_CORAL, ec=None, radius=False)
    add_badge(s1, 0.65, 0.60, 3.60, 0.36, "7-MINUTE ML RESEARCH PRESENTATION", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=11.5)
    add_text(s1, 0.65, 1.15, 7.2, 0.85, "CricEngine AI", sz=44, bold=True, color=C_INK)
    add_text(s1, 0.65, 2.02, 7.2, 0.85, "Multi-Format Player Performance Forecasting & Playing XI Selection\nSpatio-Temporal Sequence & Matchup Graph + Constrained Solver", sz=19.5, bold=True, color=C_BLUE_DK)
    add_card(s1, 0.65, 3.15, 7.05, 1.85, "Presenter & Project Overview",
             "• Team Members: [TODO: Team member names]\n• Course / Institution: [TODO: Course & institution]\n• Formats Covered: Test, ODI, and T20 International Cricket (9,085 Matches)",
             title_sz=18.5, body_sz=16, fc=C_SURFACE, ec=C_OCHRE_BD, title_color=C_OCHRE_DK, bc=C_INK, stripe_col=C_OCHRE)
    fx, fy, fw, fh = 8.20, 0.72, 4.55, 4.55
    field = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(fx), Inches(fy), Inches(fw), Inches(fh))
    field.fill.solid(); field.fill.fore_color.rgb = C_SAGE_BG; field.line.color.rgb = C_SAGE; field.line.width = Pt(1.5)
    inner = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(fx + 0.54), Inches(fy + 0.54), Inches(fw - 1.08), Inches(fh - 1.08))
    inner.fill.background(); inner.line.color.rgb = C_BLUE_BD; inner.line.width = Pt(1.0)
    add_box(s1, fx + fw / 2 - 0.24, fy + fh / 2 - 0.76, 0.48, 1.52, fc=C_OCHRE_BG, ec=C_OCHRE, lw=1.0, radius=False)
    team_a = [(8.82, 2.50, "BAT\nA1"), (9.12, 1.42, "BAT\nA2"), (9.16, 3.80, "AR\nA3"), (8.70, 3.22, "WK\nA4")]
    team_b = [(11.50, 2.42, "PACE\nB1"), (11.15, 1.38, "SPIN\nB2"), (11.20, 3.76, "PACE\nB3")]
    for ix, iy, _ in team_a[:2]:
        for ax_, ay_, _ in team_b: add_arrow(s1, ax_, ay_ + 0.24, ix + 0.48, iy + 0.24, color=C_CORAL, lw=1.1)
    for nx, ny, ntxt in team_a:
        nd = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(nx), Inches(ny), Inches(0.54), Inches(0.54))
        nd.fill.solid(); nd.fill.fore_color.rgb = C_CORAL_BG; nd.line.color.rgb = C_CORAL; nd.line.width = Pt(1.4)
        p = nd.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; r = p.add_run(); r.text = ntxt; r.font.name = FONT; r.font.size = Pt(9.5); r.font.bold = True; r.font.color.rgb = C_CORAL_DK
    for nx, ny, ntxt in team_b:
        nd = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(nx), Inches(ny), Inches(0.54), Inches(0.54))
        nd.fill.solid(); nd.fill.fore_color.rgb = C_BLUE_BG; nd.line.color.rgb = C_BLUE; nd.line.width = Pt(1.4)
        p = nd.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; r = p.add_run(); r.text = ntxt; r.font.name = FONT; r.font.size = Pt(9.5); r.font.bold = True; r.font.color.rgb = C_BLUE_DK
    add_text(s1, 8.05, 5.40, 4.85, 0.35, "Opponent-Only Player Matchup Interaction Graph", sz=13.5, bold=True, color=C_MUTED, align=PP_ALIGN.CENTER)
    add_mini_pipeline(s1, y=6.28)
    set_notes(s1, "Title slide with team/course TODO placeholders.")

    # SLIDE 2 / 16 — 1. INTRODUCTION (30s)
    s2 = prs.slides.add_slide(blank); add_chrome(s2, 0, "Introduction: Input ↔ Output Mapping We Learn", 2, "30 sec")
    add_box(s2, 0.50, 1.24, 12.33, 0.88, fc=C_SURFACE, ec=C_CORAL_BD)
    add_text(s2, 0.68, 1.26, 11.95, 0.84, "Problem Statement: Given only pre-match history before a fixture, predict each candidate player's single-match runs, wickets, and impact across Test, ODI, and T20 matches—then solve for the optimal role-constrained Playing XI and 15-player squad.", sz=16.5, bold=True, color=C_INK, valign=MSO_ANCHOR.MIDDLE)
    add_card(s2, 0.50, 2.38, 3.85, 3.55, "INPUT (Strictly Pre-Match)", "For all 22 match participants:\n\n• 15-Match History Tensor\n  42 batting, bowling, fielding & phase stats\n\n• Pre-Match Context (41 dims)\n  Bayesian skill ratings (bat/bowl/field),\n  form trends, venue & opponent quality\n\n• Prior Matchup Graph\n  Historical batter-vs-bowler encounters", title_sz=18, body_sz=14.8, fc=C_BLUE_BG, ec=C_BLUE_BD, title_color=C_BLUE_DK, bc=C_INK, stripe_col=C_BLUE)
    add_arrow(s2, 4.42, 4.15, 4.82, 4.15, color=C_CORAL, lw=2.4)
    add_card(s2, 4.88, 2.38, 3.60, 3.55, "STAGE 1 AI FORECASTER", "Spatio-Temporal Neural Network:\n\n• 2-Layer Temporal GRU\n  Learns format tempo & recent form\n\n• Opponent-Only Graph Attention\n  Weights prior batter-bowler threats\n\nOutput:\n• Expected Runs (± 90% Interval)\n• Expected Wickets & Match Impact", title_sz=18, body_sz=14.8, fc=C_CORAL_BG, ec=C_CORAL_BD, title_color=C_CORAL_DK, bc=C_INK, stripe_col=C_CORAL)
    add_arrow(s2, 8.54, 4.15, 8.94, 4.15, color=C_SAGE, lw=2.4)
    add_card(s2, 9.00, 2.38, 3.83, 3.55, "STAGE 2 TEAM SOLVER", "Constrained Linear Optimizer:\n\n• Decoupled from neural training\n• Combines predicted player scores\n  with tactical team quotas\n  (Wicketkeeper, Pace, Spin, Batters)\n\nFinal Output:\n• Optimal 11-Player Playing XI\n• Optimal 15-Player Touring Squad", title_sz=18, body_sz=14.8, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    add_mini_pipeline(s2, y=6.32)
    set_notes(s2, "We solve a two-stage prediction-to-optimization problem. Given only pre-match sequences, Bayesian skill ratings, venue context, and prior batter-bowler matchups, Stage 1 predicts single-match runs, wickets, and impact; Stage 2 then selects an optimal role-constrained Playing XI and 15-man squad.")

    # SLIDE 3 / 16 — 2. DATASET 1/2
    s3 = prs.slides.add_slide(blank); add_chrome(s3, 1, "Dataset: Source, Volume, No Pretraining & Chronological Splits", 3, "15 sec")
    for idx, (big, sub, tc, fc, ec) in enumerate([
        ("4.38M", "Deliveries Analyzed\n4,383,700 balls across 14 DB tables", C_BLUE_DK, C_BLUE_BG, C_BLUE_BD),
        ("9,085", "International & League Matches\nTest (897) · ODI (2,607) · T20 (5,581)", C_BLUE_DK, C_BLUE_BG, C_BLUE_BD),
        ("199,704", "Starting-XI Player Samples\n7,014 unique canonical players (99.98%)", C_CORAL_DK, C_CORAL_BG, C_CORAL_BD),
        ("Zero", "Pretraining Datasets Used\nTrained strictly from scratch on Cricsheet", C_SAGE_DK, C_SAGE_BG, C_SAGE_BD),
    ]):
        ky = 1.24 + idx * 1.44
        add_box(s3, 0.50, ky, 5.80, 1.28, fc=fc, ec=ec)
        add_text(s3, 0.66, ky + 0.10, 1.95, 1.08, big, sz=30, bold=True, color=tc, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_text(s3, 2.68, ky + 0.12, 3.45, 1.04, sub, sz=15, bold=True, color=C_INK, valign=MSO_ANCHOR.MIDDLE)
    add_box(s3, 6.55, 1.24, 6.28, 5.60, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s3, os.path.join(ADIR, "splits_chart.png"), 6.70, 1.36, 5.98, 3.72)
    add_card(s3, 6.75, 5.20, 5.88, 1.46, "Strict Walk-Forward Splitting (2001–2026)",
             "• Train (2001–2022): 134,035 rows (6,090 matches)\n• Validation (2023): 15,022 rows (686 matches)\n• Untouched Test (2024–2026): 50,647 rows (2,309 matches)\nAll feature scalers & Bayesian priors fit strictly on pre-match data.", title_sz=15.5, body_sz=13.5, fc=C_SURFACE2, ec=C_BORDER, title_color=C_BLUE_DK, bc=C_INK)
    set_notes(s3, "We curate 4.38 million deliveries from Cricsheet across 9,085 matches and 7,014 players—199,704 Starting-XI rows—with zero external pretraining datasets, evaluated on 50,647 untouched 2024-to-2026 test rows.")

    # SLIDE 4 / 16 — 2. DATASET 2/2
    s4 = prs.slides.add_slide(blank); add_chrome(s4, 1, "Specific Data Observations & Integrity Fixes Discovered", 4, "15 sec")
    for oi, (ot, ob, ofc, oec, otc, osc) in enumerate([
        ("1. Missing Player Age (92.5% NULL)", "Demographic age is missing in 92.5% of records. Zero-imputing misled sequence models—so we excluded player age completely.", C_ROSE_BG, C_ROSE_BD, C_ROSE_DK, C_ROSE),
        ("2. Mislabeled Match Phases (877k Balls)", "Upstream phase tags incorrectly labeled ODI overs 16–49 as Death Overs. Recomputing phases directly from over numbers restored true splits.", C_ROSE_BG, C_ROSE_BD, C_ROSE_DK, C_ROSE),
        ("3. Same-Day Double-Headers (3,454 Pairs)", "Players often play twice on one date. Using strict (< match date) lookbacks guarantees zero same-day future leakage.", C_CORAL_BG, C_CORAL_BD, C_CORAL_DK, C_CORAL),
        ("4. Extreme Skew & Zero-Inflation", "Test scores exceed 200+ runs while tailenders & non-bowlers yield frequent zeroes. Missingness flags separate debutants from true zeroes.", C_BLUE_BG, C_BLUE_BD, C_BLUE_DK, C_BLUE),
    ]):
        r, col_i = divmod(oi, 2)
        add_card(s4, 0.50 + col_i * 6.30, 1.32 + r * 2.15, 6.03, 1.92, ot, ob, title_sz=18, body_sz=15.2, fc=ofc, ec=oec, title_color=otc, bc=C_INK, stripe_col=osc)
    add_card(s4, 0.50, 5.68, 12.33, 1.15, "Also Reconciled Match Participation & Super Overs",
             "Removed 692 Super Over deliveries, reconciled 5,485 inactive starters vs 1,005 Impact/Concussion substitutes, and joined 508,854 strictly prior H2H edges.",
             title_sz=17, body_sz=15, fc=C_SURFACE, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_MUTED, stripe_col=C_SAGE)
    set_notes(s4, "Four dataset observations shaped our pipeline: dropping 92.5%-missing age, repairing 877,000 mislabeled ODI overs, isolating 3,454 same-day double-headers, and adding explicit missingness masks.")

    # SLIDE 5 / 16 — 3. LITERATURE REVIEW
    s5 = prs.slides.add_slide(blank); add_chrome(s5, 2, "Literature Review: Key Findings & Open Research Gaps", 5, "30 sec", accent=C_BLUE)
    for gi, (gt, gc, gb, gfc, gec, gtc, gsc) in enumerate([
        ("1. Fantasy-Sport Focus Only", "Dream11 & IPL papers (Singla & Shukla 2020; Bhattacharjee et al. 2024)", "Optimize fantasy credit budgets/points rather than real tactical roles, injuries, or long-term team balance.", C_CORAL_BG, C_CORAL_BD, C_CORAL_DK, C_CORAL),
        ("2. Single-Format Evaluation", "Standard ML cricket studies (Random Forest / XGBoost on IPL T20)", "Train on isolated T20 leagues only—failing to transfer or adapt across Test, ODI, and T20 tempo shifts.", C_BLUE_BG, C_BLUE_BD, C_BLUE_DK, C_BLUE),
        ("3. Static Tabular / Scalar Ratings", "Classical ratings (Elo 1978; Glicko-2, Glickman 2012)", "Update single win/loss scalars after matches without continuous run targets, phase context, or uncertainty bounds.", C_OCHRE_BG, C_OCHRE_BD, C_OCHRE_DK, C_OCHRE),
        ("4. Separate Temporal & Relational Models", "Sequences (GRU, Cho 2014) vs Complete Graphs (GAT, Velickovic 2018)", "Sequence models ignore bowler matchups, while fully connected match graphs dilute attention across teammates.", C_ROSE_BG, C_ROSE_BD, C_ROSE_DK, C_ROSE),
    ]):
        r, col_i = divmod(gi, 2); gx = 0.50 + col_i * 6.30; gy = 1.30 + r * 2.18
        add_box(s5, gx, gy, 6.03, 1.98, fc=gfc, ec=gec)
        add_box(s5, gx, gy + 0.08, 0.07, 1.82, fc=gsc, ec=None, radius=False)
        add_text(s5, gx + 0.20, gy + 0.12, 5.65, 0.36, gt, sz=18, bold=True, color=gtc)
        add_text(s5, gx + 0.20, gy + 0.50, 5.65, 0.36, gc, sz=13.8, italic=True, bold=True, color=C_MUTED)
        add_text(s5, gx + 0.20, gy + 0.90, 5.65, 0.96, gb, sz=15, color=C_INK)
    add_card(s5, 0.50, 5.72, 12.33, 1.06, "Research Motivation Summarized",
             "None of the prior approaches jointly combine multi-format temporal history, Bayesian skill priors, opponent-only H2H graph attention, and role-constrained MILP selection.",
             title_sz=17, body_sz=15, fc=C_SURFACE, ec=C_BLUE_BD, title_color=C_BLUE_DK, bc=C_INK, stripe_col=C_BLUE)
    set_notes(s5, "Our literature review found four gaps: fantasy papers optimize Dream11 points instead of team balance; tabular studies model single formats only; classical ratings collapse scores to binary outcomes; and sequence vs complete-graph methods ignore opponent matchup structure.")

    # SLIDE 6 / 16 — 3. SOTA PAPER 1: TEAM-SPORTS GRU + GAT/GCN (TAAI 2024)
    s6 = prs.slides.add_slide(blank); add_chrome(s6, 2, "Closest Team-Sports SOTA: Basketball GRU + GAT/GCN (TAAI 2024)", 6, "35 sec", accent=C_BLUE)
    add_box(s6, 0.50, 1.18, 12.33, 0.54, fc=C_BLUE_BG, ec=C_BLUE_BD)
    add_text(s6, 0.68, 1.19, 11.95, 0.52, 'Published SOTA Paper 1: Wu, Y.-T., Wang, J.-H., & Chien, N. (TAAI 2024) — "Predicting the Outcome of Games Based on Graph Neural Networks" (NBA).', sz=15.2, bold=True, color=C_BLUE_DK, valign=MSO_ANCHOR.MIDDLE)
    sw, sgap = 2.274, 0.24
    for i, (st, sb) in enumerate([
        ("1. Box-Score Seq", "Historical NBA\nplayer game logs\nper roster slot"),
        ("2. GRU Forecaster", "Predicts pre-game\nplayer stats →\ninitial node feats"),
        ("3. Court Graph", "Players = nodes;\npositional roles\n= homogeneous edges"),
        ("4. GAT + GCN", "Spatial attention &\nconvolution pass\nmessages over court"),
        ("5. Mean Pool + CE", "Team readout →\nSoftmax win prob\n76.9% NBA Accuracy"),
    ]):
        sx = 0.50 + i * (sw + sgap); is_res = (i == 4); is_gap = (i == 2)
        add_card(s6, sx, 1.88, sw, 1.88, st, sb, title_sz=15.5, body_sz=13.8,
                 fc=C_SAGE_BG if is_res else (C_ROSE_BG if is_gap else C_SURFACE),
                 ec=C_SAGE_BD if is_res else (C_ROSE_BD if is_gap else C_BLUE_BD),
                 title_color=C_SAGE_DK if is_res else (C_ROSE_DK if is_gap else C_BLUE_DK), bc=C_INK)
        if i < 4: add_arrow(s6, sx + sw + 0.02, 2.82, sx + sw + sgap - 0.02, 2.82, color=C_BLUE)
    add_box(s6, 0.50, 3.92, 12.33, 1.22, fc=C_SURFACE, ec=C_BLUE_BD)
    add_badge(s6, 0.68, 4.06, 2.65, 0.30, "OBJECTIVE & OUTPUT", fc=C_BLUE_BG, ec=C_BLUE_BD, tc=C_BLUE_DK, sz=10.2)
    add_text(s6, 0.68, 4.44, 2.85, 0.60, "Predicts team win probability\nwith Cross-Entropy Loss", sz=13.5, color=C_MUTED)
    add_pic_fit(s6, os.path.join(ADIR, "eq_sota1_ce.png"), 3.70, 4.00, 8.85, 1.06)
    add_card(s6, 0.50, 5.30, 5.95, 1.74, "Why We Adopt This GRU + Graph Core",
             "• Validates combining temporal sequence models (GRU) for recent form with graph message passing (GAT/GCN) over team lineups.\n• Outperforms non-graph box-score baselines by capturing teammate interaction context.",
             title_sz=16.5, body_sz=14.0, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    add_card(s6, 6.68, 5.30, 6.15, 1.74, "Why It Fails Directly on Multi-Format Cricket",
             "• Predicts binary game win only—not per-player continuous runs and wickets.\n• Uses homogeneous court-position edges—lacks adversarial batter-vs-bowler H2H edges, Bayesian priors, and Test/ODI/T20 score scaling.",
             title_sz=16.5, body_sz=14.0, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    set_notes(s6, "For our closest team-sports architecture, Wu et al. at TAAI 2024 predict NBA game outcomes using a GRU to forecast pre-game player features, followed by positional Graph Attention and GCN layers pooled into a Softmax cross-entropy head at 76.9% accuracy. While this validates temporal-plus-graph sports modeling, basketball positions lack cricket's multi-format score skew, continuous player run and wicket targets, and adversarial batter-versus-bowler matchup edges.")

    # SLIDE 7 / 16 — 3. SOTA PAPER 2: CRICKET DRL OPTIMIZATION (CODS-COMAD 2024)
    s7 = prs.slides.add_slide(blank); add_chrome(s7, 2, "Closest Cricket DL SOTA: Deep RL Team Selection (CODS-COMAD 2024)", 7, "35 sec", accent=C_BLUE)
    add_box(s7, 0.50, 1.18, 12.33, 0.54, fc=C_BLUE_BG, ec=C_BLUE_BD)
    add_text(s7, 0.68, 1.19, 11.95, 0.52, 'Published SOTA Paper 2: Bhattacharjee, S., Patil, N., Marathe, K., & Kapoor, H. (CODS-COMAD 2024, arXiv:2412.19215) — "Optimizing Fantasy Sports Team Selection with DRL".', sz=14.5, bold=True, color=C_BLUE_DK, valign=MSO_ANCHOR.MIDDLE)
    for i, (st, sb) in enumerate([
        ("1. MDP State s_t", "Selected XI slots,\nbudget cap, roles\n& player metrics"),
        ("2. Action a_t", "Draft or swap an\neligible player\ninto open roster slot"),
        ("3. DQN Value Net", "Q(s, a) trained\nvia Bellman MSE\nTD-error loss"),
        ("4. PPO Policy Net", "Actor-critic with\nclipped ratio\nsurrogate loss"),
        ("5. Fantasy XI", "Selects 11-player\nsquad maximizing\nDream11 points"),
    ]):
        sx = 0.50 + i * (sw + sgap); is_gap = (i == 4)
        add_card(s7, sx, 1.88, sw, 1.88, st, sb, title_sz=15.5, body_sz=13.8,
                 fc=C_ROSE_BG if is_gap else C_SURFACE,
                 ec=C_ROSE_BD if is_gap else C_BLUE_BD,
                 title_color=C_ROSE_DK if is_gap else C_BLUE_DK, bc=C_INK)
        if i < 4: add_arrow(s7, sx + sw + 0.02, 2.82, sx + sw + sgap - 0.02, 2.82, color=C_BLUE)
    add_box(s7, 0.50, 3.92, 12.33, 1.22, fc=C_SURFACE, ec=C_BLUE_BD)
    add_badge(s7, 0.68, 4.06, 2.75, 0.30, "DRL POLICY & VALUE LOSSES", fc=C_BLUE_BG, ec=C_BLUE_BD, tc=C_BLUE_DK, sz=10.2)
    add_text(s7, 0.68, 4.44, 2.95, 0.60, "Trains DQN value & PPO\npolicy over sequential picks", sz=13.5, color=C_MUTED)
    add_pic_fit(s7, os.path.join(ADIR, "eq_sota2_rl.png"), 3.75, 4.00, 8.80, 1.06)
    add_card(s7, 0.50, 5.30, 5.95, 1.74, "What This Cricket DL Study Establishes",
             "• Deep neural team selection (DQN & PPO) outperforms static greedy drafting heuristics by modeling roster synergies under budget/role constraints.\n• Motivates structured optimization over naive score-sorting.",
             title_sz=16.5, body_sz=14.0, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    add_card(s7, 6.68, 5.30, 6.15, 1.74, "Critical Gaps for Real International Selection",
             "• Optimizes Dream11 credit budgets instead of Test, ODI, and T20 national tactics.\n• Uses fixed tabular states—no temporal GRUs, H2H bowler matchup graphs, exact MILP guarantees, or 90% uncertainty intervals.",
             title_sz=16.5, body_sz=14.0, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    set_notes(s7, "In cricket deep-learning optimization, Bhattacharjee et al. at CODS-COMAD 2024 formulate 11-player team selection as a Markov Decision Process solved via DQN Bellman error and PPO clipped surrogate objectives. While deep RL beats greedy drafting heuristics on fantasy contests, it optimizes Dream11 credit budgets instead of Test, ODI, and T20 national selection, lacks temporal-graph forecasting over opponent bowlers, and offers no formal MILP constraint guarantees.")

    # SLIDE 8 / 16 — 3. ADAPTED BASELINE & OBSERVED FAILURES
    s8_base = prs.slides.add_slide(blank); add_chrome(s8_base, 2, "Our Adapted Baseline (Complete GRU + GAT) & Observed Failures", 8, "20 sec", accent=C_BLUE)
    add_box(s8_base, 0.50, 1.18, 12.33, 0.96, fc=C_BLUE_BG, ec=C_BLUE_BD)
    add_text(s8_base, 0.68, 1.21, 11.95, 0.90,
             "Starting Adaptation (259,427 Params): 5-Match × 15-Stat Window (StandardScaler) → 2-Layer GRU (128d) → Complete 22×22 GAT (All Edges, No H2H) → 3× MLP Heads.\nAlso benchmarked: Two-Stage Hurdle GLM (16.70 Bat MAE / 1.04 Bowl MAE) & early Softplus Complete-GAT prototype (20.0% India Playing XI agreement).",
             sz=14.2, bold=True, color=C_BLUE_DK, valign=MSO_ANCHOR.MIDDLE)
    add_box(s8_base, 0.50, 2.30, 12.33, 1.34, fc=C_SURFACE, ec=C_BLUE_BD)
    add_pic_fit(s8_base, os.path.join(ADIR, "eq_base_loss.png"), 2.35, 2.38, 8.60, 1.18)
    add_card(s8_base, 0.50, 3.80, 5.95, 3.20, "Adapted Baseline Test Results (50,647 Rows)",
             "• Optimizer: AdamW (lr = 8e-4), batch size 64\n• Normalization: Global StandardScaler (pre-2023)\n• Loss Weighting: Smooth L1 with 10× wicket weight\n• Runs MAE: 11.95  |  Within ±10 Runs: 60.9%\n• Wickets MAE: 0.521  |  Match NDCG@11: 0.599",
             title_sz=17, body_sz=14.8, fc=C_BLUE_BG, ec=C_BLUE_BD, title_color=C_BLUE_DK, bc=C_INK, stripe_col=C_BLUE)
    add_card(s8_base, 6.68, 3.80, 6.15, 3.20, "Three Observed Baseline Failures to Fix",
             "1. Teammate Leakage (IND vs AUS ODI): Complete graph lets Kohli attend highest to teammates W Sundar (0.1065) & AR Patel (0.1051) above dismissal bowler M Starc (0.0465).\n\n2. Tailender Inflation: Without skill priors, fast bowler M Siraj is forecast at 17.15 runs when he scored 0.\n\n3. Multi-Format Skew: Rare 200+ Test scores distort StandardScaler across ODI & T20.",
             title_sz=17, body_sz=14.2, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    set_notes(s8_base, "Bridging both papers into multi-format cricket gives our starting complete-graph GRU-plus-GAT baseline under weighted Smooth L1 loss, reaching 11.95 Runs MAE. However, inspecting predictions exposes three failures: rare Test outliers distort StandardScaler, missing role priors inflate bowler M Siraj to 17 runs, and unmasked graphs leak Kohli's attention to teammates.")

    # SLIDE 9 / 16 — 4. INNOVATIONS: INTUITION
    s8 = prs.slides.add_slide(blank); add_chrome(s8, 3, "Innovations: Intuition Behind Our Architectural & Loss Upgrades", 9, "25 sec", accent=C_SAGE)
    for ii, (it, ip, ib, ifc, iec, itc, isc) in enumerate([
        ("1. Hybrid 15-Match Temporal Window (42 Features)", "Problem: 5 matches miss format form & phases.", "Intuition & Fix: Expand to 15 prior matches (up to 7 same-format + 8 recent) with true Powerplay/Middle/Death splits and format embeddings.", C_BLUE_BG, C_BLUE_BD, C_BLUE_DK, C_BLUE),
        ("2. Post-GRU Bayesian Skill Pillars & Venue Context", "Problem: Unanchored heads inflate tailenders.", "Intuition & Fix: Inject 41 pre-match features—Bayesian Bat/Bowl/Field ratings, uncertainties, VORP, venue park factor, and 6-role embeddings—post-GRU.", C_SAGE_BG, C_SAGE_BD, C_SAGE_DK, C_SAGE),
        ("3. Opponent-Only Bipartite Matchup Graph", "Problem: Complete graphs leak teammate noise.", "Intuition & Fix: Zero out all teammate edges; connect only opposing batters and bowlers with 7D historical H2H edge features (smoothed at m=30).", C_CORAL_BG, C_CORAL_BD, C_CORAL_DK, C_CORAL),
        ("4. Huber Loss + RobustScaler + Decoupled MILP", "Problem: Outlier scores skew scaling & greedy XIs lack balance.", "Intuition & Fix: Switch to Huber (δ=0.75) + clipped RobustScaler [-10,10], 90% conformal bounds, and role-constrained HiGHS MILP team selection.", C_OCHRE_BG, C_OCHRE_BD, C_OCHRE_DK, C_OCHRE),
    ]):
        r, col_i = divmod(ii, 2); ix = 0.50 + col_i * 6.30; iy = 1.28 + r * 2.75
        add_box(s8, ix, iy, 6.03, 2.52, fc=ifc, ec=iec)
        add_box(s8, ix, iy + 0.10, 0.07, 2.32, fc=isc, ec=None, radius=False)
        add_text(s8, ix + 0.20, iy + 0.14, 5.65, 0.40, it, sz=17, bold=True, color=itc)
        add_text(s8, ix + 0.20, iy + 0.60, 5.65, 0.36, ip, sz=14, italic=True, bold=True, color=C_ROSE_DK)
        add_text(s8, ix + 0.20, iy + 1.02, 5.65, 1.32, ib, sz=15, color=C_INK)
    set_notes(s8, "Four clean innovations fix every baseline flaw: 15-game hybrid histories, post-GRU Bayesian ratings and roles, an opponent-only bipartite H2H graph, and Huber loss with RobustScaler plus constrained MILP.")

    # SLIDE 10 / 16 — 4. FULL ARCHITECTURE DIAGRAM (FIG 1)
    s9 = prs.slides.add_slide(blank); add_chrome(s9, 3, "Full Two-Stage Architecture Diagram (387,023 Neural Params + MILP)", 10, "35 sec", accent=C_SAGE)
    add_box(s9, 0.50, 1.18, 12.33, 5.95, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s9, os.path.join(ADIR, "fig1_arch.png"), 0.58, 1.24, 12.17, 5.82)
    set_notes(s9, "Our complete architecture totals 387,023 parameters cleanly organized across audited 14-table inputs, RobustScaler, a two-layer 160-dim GRU, post-GRU Bayesian and venue context fusion, an 8-head bipartite GATCN over 264 opponent edges, unclipped linear heads, and decoupled MILP.")

    # SLIDE 11 / 16 — 4. MATHEMATICAL EQUATIONS
    s10 = prs.slides.add_slide(blank); add_chrome(s10, 3, "Key Equations: Bipartite Matchup Attention, Huber Loss & MILP", 11, "30 sec", accent=C_SAGE)
    add_box(s10, 0.50, 1.24, 12.33, 1.72, fc=C_SURFACE, ec=C_CORAL_BD)
    add_badge(s10, 0.68, 1.34, 4.10, 0.30, "1. EDGE-AWARE BIPARTITE GRAPH ATTENTION", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=10.5)
    add_pic_fit(s10, os.path.join(ADIR, "eq_bipartite_gat.png"), 0.72, 1.66, 11.85, 1.22)
    add_box(s10, 0.50, 3.12, 6.05, 2.02, fc=C_SURFACE, ec=C_BLUE_BD)
    add_badge(s10, 0.68, 3.22, 4.35, 0.30, "2. HUBER LOSS, ROBUST SCALING & PI90", fc=C_CORAL_BG, ec=C_CORAL_BD, tc=C_CORAL_DK, sz=10.2)
    add_pic_fit(s10, os.path.join(ADIR, "eq_huber_loss.png"), 0.65, 3.58, 5.75, 1.10)
    add_text(s10, 0.72, 4.68, 5.60, 0.38, "Fixed 1 : 8 : 0.5 weights outperformed Kendall uncertainty weights.", sz=13.5, color=C_MUTED)
    add_box(s10, 6.78, 3.12, 6.05, 2.02, fc=C_SURFACE, ec=C_OCHRE_BD)
    add_badge(s10, 6.96, 3.22, 4.55, 0.30, "3. POST-TRAINING CONSTRAINED MILP SOLVER", fc=C_OCHRE_BG, ec=C_OCHRE_BD, tc=C_OCHRE_DK, sz=10.2)
    add_pic_fit(s10, os.path.join(ADIR, "eq_milp.png"), 6.90, 3.58, 5.80, 1.10)
    add_text(s10, 7.00, 4.68, 5.60, 0.38, "Linearizes pairwise synergies with zero gradients back into neural net.", sz=13.5, color=C_MUTED)
    add_card(s10, 0.50, 5.34, 12.33, 1.56, "Why Unclipped Linear Heads + 3-Seed Ensemble?",
             "Removing Softplus allows unbiased negative standardized predictions (reducing tailender bias), while averaging three random seeds provides calibrated prediction uncertainty (±29.76 runs conformal half-width with 91.17% empirical test coverage).",
             title_sz=17, body_sz=15, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    set_notes(s10, "Three equations govern our system: opponent-only edge-aware attention softmaxed with m=30 smoothed H2H edges, weighted Huber loss at delta 0.75 with clipped RobustScaler, and McCormick-linearized MILP under tactical BCCI role quotas.")

    # SLIDE 12 / 16 — 4. WORKED TRACE (FIG 6)
    s11 = prs.slides.add_slide(blank); add_chrome(s11, 3, "Worked Real-Match Trace: India vs Australia ODI (Kohli & Starc)", 12, "30 sec", accent=C_SAGE)
    add_box(s11, 0.50, 1.20, 12.33, 4.72, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s11, os.path.join(ADIR, "fig6_match_trace.png"), 0.60, 1.28, 12.13, 4.56)
    add_card(s11, 0.50, 6.08, 12.33, 0.92, "Key Qualitative Takeaway on Match 1478904 (2025-10-19)",
             "Removing Softplus and blocking teammate leakage flips prediction quality: Starc rises from near-zero attention to 0.1418 and is predicted at 7.77 runs / 0.86 wickets (actual: 0 runs, 1 wicket catching Kohli).",
             title_sz=16, body_sz=14.2, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    set_notes(s11, "Walking through an untouched India vs Australia ODI from our test split shows 15-match sequence features, pre-match ratings, and 681 H2H deliveries producing 0.1418 attention and 0.86 predicted wickets for Mitchell Starc.")

    # SLIDE 13 / 16 — 4. RESULTS: TRAINING CURVES (FIG 2)
    s12 = prs.slides.add_slide(blank); add_chrome(s12, 3, "Results: Training Convergence, Runs MAE, Wickets MAE & NDCG@11", 13, "25 sec", accent=C_SAGE)
    add_box(s12, 0.50, 1.18, 12.33, 5.20, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s12, os.path.join(ADIR, "fig2_curves.png"), 0.64, 1.24, 12.05, 5.08)
    add_box(s12, 0.50, 6.48, 12.33, 0.60, fc=C_SAGE_BG, ec=C_SAGE_BD)
    add_text(s12, 0.70, 6.49, 11.90, 0.58, "Convergence Observation: All three ensemble seeds eliminate the baseline's mid-training Runs MAE spike, converge smoothly in Huber loss, and maintain a steady +0.025 NDCG@11 ranking margin.", sz=14.8, bold=True, color=C_SAGE_DK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    set_notes(s12, "Training curves across 2023 validation show smooth multi-seed convergence without the baseline's MAE spikes, lower Wickets MAE, and a consistent +0.025 NDCG@11 jump.")

    # SLIDE 14 / 16 — 4. RESULTS: ABLATIONS & TUNING (FIG 3)
    s13 = prs.slides.add_slide(blank); add_chrome(s13, 3, "Results: Controlled Ablation Ladder & Hyperparameter Tuning", 14, "30 sec", accent=C_SAGE)
    add_box(s13, 0.50, 1.22, 12.33, 4.46, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s13, os.path.join(ADIR, "fig3_ablation_tuning.png"), 0.62, 1.30, 12.09, 4.30)
    for ai, (at, ab, afc, aec, atc) in enumerate([
        ("Biggest Jump: +Skill Ratings", "+0.023 NDCG@11 (0.580 → 0.603) by anchoring players with pre-match Bayesian ratings & role priors.", C_SAGE_BG, C_SAGE_BD, C_SAGE_DK),
        ("Best Batting Val MAE: 15-Game History", "Expanding to 15 hybrid games yields lowest validation Runs MAE (12.68 runs) & highest ±10r tolerance (60.4%).", C_BLUE_BG, C_BLUE_BD, C_BLUE_DK),
        ("Optimal Capacity: 160d GRU / 8 Heads", "160-hidden GRU + 8-head Bipartite GAT + RobustScaler wins staged tuning & generalizes across 4 rolling folds (2019–22: 0.604 NDCG).", C_CORAL_BG, C_CORAL_BD, C_CORAL_DK),
    ]):
        add_card(s13, 0.50 + ai * 4.18, 5.82, 3.97, 1.22, at, ab, title_sz=15, body_sz=13, fc=afc, ec=aec, title_color=atc, bc=C_INK)
    set_notes(s13, "Controlled ablations prove Bayesian skill ratings drive the +0.023 NDCG jump, 15-game history lowers validation MAE to 12.68 runs, and our 160-hidden 8-head model wins staged tuning.")

    # SLIDE 15 / 16 — 4. RESULTS: TEST BY FORMAT & SUBGROUPS (FIG 4)
    s14 = prs.slides.add_slide(blank); add_chrome(s14, 3, "Results: 2024–2026 Untouched Test Set Across Formats & Subgroups", 15, "35 sec", accent=C_SAGE)
    add_box(s14, 0.50, 1.18, 12.33, 3.88, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s14, os.path.join(ADIR, "fig4_test_subgroups.png"), 0.60, 1.24, 12.13, 3.76)
    ft = s14.shapes.add_table(5, 8, Inches(0.50), Inches(5.18), Inches(12.33), Inches(1.90)).table
    fr = [("2024–26 Test Split (N)", "Runs MAE (Base→Ours)", "±10r Acc", "Runs r / ρ", "Wkts MAE (Base→Ours)", "Wkts r", "Top-11 %", "NDCG@11"),
          ("Test Matches (2,442)", "29.05 → 28.14", "31.0%", "0.436 / 0.497", "0.976 → 0.933", "0.707", "61.9%", "0.689 → 0.700"),
          ("ODI Matches (6,532)", "16.02 → 15.71", "50.8%", "0.432 / 0.496", "0.532 → 0.533", "0.561", "56.6%", "0.564 → 0.580"),
          ("T20 Matches (41,673)", "10.31 → 10.02", "66.8%", "0.471 / 0.552", "0.493 → 0.489", "0.504", "61.2%", "0.599 → 0.620"),
          ("Overall Test (50,647)", "11.95 → 11.63", "63.0% (+2.1)", "0.531 / 0.576", "0.521 → 0.516", "0.588", "60.6%", "0.599 → 0.619")]
    for ri, row in enumerate(fr):
        for ci, val in enumerate(row):
            c = ft.cell(ri, ci); c.text = val
            if ri > 0:
                for p in c.text_frame.paragraphs:
                    for r in p.runs:
                        r.font.bold = (ri == 4 or ci in (1, 7))
                        r.font.color.rgb = C_SAGE_DK if ci in (1, 7) else (C_BLUE_DK if ri == 4 else C_INK)
    style_table(ft, [1.85, 1.75, 1.25, 1.45, 2.05, 0.95, 1.15, 1.88], cell_sz=11.5, hdr_sz=12.0)
    set_notes(s14, "On 50,647 untouched 2024-to-2026 test rows, our 3-seed ensemble improves across all formats: Runs MAE drops from 11.95 to 11.63, Wickets MAE improves to 0.516, and NDCG@11 rises from 0.599 to 0.619.")

    # SLIDE 16 / 16 — 4. RESULTS: ATTENTION & TEAM SELECTION (FIG 5)
    s15 = prs.slides.add_slide(blank); add_chrome(s15, 3, "Results: Opponent Attention Proof, Team Selection & Takeaways", 16, "30 sec", accent=C_SAGE)
    add_box(s15, 0.50, 1.18, 12.33, 4.18, fc=C_SURFACE, ec=C_BORDER)
    add_pic_fit(s15, os.path.join(ADIR, "fig5_attn_stage2.png"), 0.62, 1.24, 12.09, 4.06)
    add_card(s15, 0.50, 5.48, 6.05, 1.56, "Stage 2 India Selection Summary (130 Fixtures, 2024–26)",
             "• 11-Player Role-MILP XI Agreement: 70.77% Overall (ODI: 83.6%, Test: 73.1%, T20: 65.6%) — outperforming Top-11 (70.42%) & uncalibrated synergy (70.00%).\n• Injury-Filtered 15-Man Touring Squad Recall: 45.40% ± 15.26%.",
             title_sz=16, body_sz=13.8, fc=C_SAGE_BG, ec=C_SAGE_BD, title_color=C_SAGE_DK, bc=C_INK, stripe_col=C_SAGE)
    add_card(s15, 6.78, 5.48, 6.05, 1.56, "Honest Limitations & Future Work",
             "• Unimodal Huber heads smooth rare zero-run dismissals (ducks); future hurdle neural heads can model dismissal spikes explicitly.\n• Uncalibrated fixed synergy (0.35) trails pure Role-MILP; domestic red/white-ball ball-by-ball coverage will boost squad recall.",
             title_sz=16, body_sz=13.8, fc=C_ROSE_BG, ec=C_ROSE_BD, title_color=C_ROSE_DK, bc=C_INK, stripe_col=C_ROSE)
    set_notes(s15, "Attention weights shift 100% onto opposing bowlers while blocking teammates, and Stage 2 role-constrained MILP reaches 70.77% overall and 83.6% ODI Playing XI agreement across 130 India fixtures. Thank you.")

    prs.save(OUT_PPTX)
    shutil.copyfile(OUT_PPTX, ART_PPTX)
    print(f"Saved Clean 16-Slide PPTX ({len(prs.slides)} slides):\n  1. {OUT_PPTX}\n  2. {ART_PPTX}")


if __name__ == "__main__":
    build_deck()
