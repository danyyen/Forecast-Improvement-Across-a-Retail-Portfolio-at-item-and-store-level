"""Builds the 6 slide case study.

    python reports/case_study/build_deck.py

Needs python-pptx. Charts are the project's own PNGs from reports/figures/.
"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "reports" / "figures"
OUT = Path(__file__).with_name("demand_planning_case_study.pptx")

INK = RGBColor(0x1A, 0x1A, 0x1A)
SOFT = RGBColor(0x4A, 0x4A, 0x4A)
BLUE = RGBColor(0x2A, 0x78, 0xD4)
GREY = RGBColor(0xF2, 0xF2, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, content, size=14, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         bullets=False, space_after=0, name=None):
    """content is a string, or a list of strings (one paragraph each)."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    items = content if isinstance(content, list) else [content]
    for i, t in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = t
        r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
        r.font.color.rgb = color
        if bullets:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", "228600")
            pPr.set("indent", "-228600")
            bu = etree.SubElement(pPr, qn("a:buChar"))
            bu.set("char", "\u2022")
    return box


def card(slide, x, y, w, h, fill=GREY, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.04
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def title(slide, t):
    box = text(slide, 0.6, 0.45, 12.1, 0.9, t, size=30, bold=True, name="Title")
    return box


def picture(slide, name, x, y, w, alt):
    pic = slide.shapes.add_picture(str(FIG / f"{name}.png"), Inches(x), Inches(y), width=Inches(w))
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


# ------------------------------------------------------------------ 1
s = prs.slides.add_slide(BLANK)
title(s, "Five approvals lift demand filled from 92.4% to 94.0%")
text(s, 0.6, 1.5, 8.2, 0.6, "Demand planning and replenishment for a grocery chain, seen from a manufacturer's seat. Recommendations for the S&OP cycle starting 14 August 2017.", color=SOFT)
rows = [
    ("Keep a 95% service target for every item", "99% holds 2.1 times the safety stock to win back 4.2 points of demand"),
    ("Share delivery records, halve late deliveries, pass lead time changes to the order policy at once", "Halving late deliveries is worth 2.0 million units of stock"),
    ("Lock the promotion calendar 8 weeks ahead, 4 weeks at the least", "Forecast lean on promoted weeks falls from 17% low to 10% low"),
    ("Review one weekly list of 130 items and log every override", "Covers 21% of expected lost units, up from 12%"),
    ("Check demand every week and act within 1 to 2 weeks on a 20% rise", "Each week of delay costs about half a point of demand"),
]
for i, (head, sub) in enumerate(rows):
    y = 2.2 + i * 0.97
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.6), Inches(y + 0.05), Inches(0.55), Inches(0.55))
    c.fill.solid(); c.fill.fore_color.rgb = BLUE; c.line.fill.background(); c.shadow.inherit = False
    c.name = f"Number {i + 1}"
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = str(i + 1); r.font.size = Pt(18); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = WHITE
    text(s, 1.4, y, 7.5, 0.5, head, size=16, bold=True)
    text(s, 1.4, y + (0.65 if len(head) >= 80 else 0.38), 7.5, 0.4, sub, color=SOFT)
card(s, 9.3, 1.6, 3.45, 5.1, name="Result card")
text(s, 9.55, 1.85, 3.0, 0.4, "Asks 1 to 4 together, simulated", color=SOFT)
text(s, 9.55, 2.4, 3.0, 0.9, "94.0%", size=54, bold=True, color=BLUE)
text(s, 9.55, 3.4, 3.0, 0.7, "of demand filled, up from 92.4% over 12 weeks")
text(s, 9.55, 4.35, 3.0, 0.45, "5.4% under", size=22, bold=True)
text(s, 9.55, 4.8, 3.0, 0.6, "the recent run rate in orders over 12 weeks")
text(s, 9.55, 5.5, 3.0, 0.45, "7.7% headroom", size=22, bold=True)
text(s, 9.55, 5.95, 3.0, 0.4, "needed in the busiest week")
notes(s, "The five approvals in the order the memo ranks them. Asks 1 to 4 together lift the simulated share of demand filled from 92.4% to 94.0%. The calendar lock also frees about 0.5 million units of safety stock, measured separately and outside the 94.0%. Ask 5 only draws on supply when demand runs high. Every level rests on simulated lead times, late deliveries and starting stock. No prices are assumed.")

# ------------------------------------------------------------------ 2
s = prs.slides.add_slide(BLANK)
title(s, "Evidence: every option sized on the same simulated futures")
charts = [("p6_04_service_target_trade_off", "Ask 1, service target trade off"), ("p6_05_delivery_reliability_in_stock", "Ask 2, delivery reliability in stock"),
          ("p6_06_calendar_lock", "Ask 3, calendar lock"), ("p6_08_reaction_speed", "Ask 5, reaction speed")]
from PIL import Image
CELL_W, CELL_H = 5.95, 2.85
for i, (name, alt) in enumerate(charts):
    iw, ih = Image.open(FIG / f"{name}.png").size
    w = min(CELL_W, CELL_H * iw / ih)
    picture(s, name, 0.6 + (i % 2) * 6.2, 1.5 + (i // 2) * 2.95, w, alt + " chart")
notes(s, "Four of the five asks with their evidence. Top left: each step up in service target costs more stock per point of sales won back. Top right: halving late deliveries equals 2 million units of safety stock. Bottom left: a 4 week lock frees the stock, and longer locks keep cutting the forecast lean. Bottom right: each week of delay in noticing a 20% rise costs half a point of sales. Ask 4, planner time, is chart p6_07 in reports/figures. All options ran on the same 500 simulated futures, so differences come from the option.")

# ------------------------------------------------------------------ 3
s = prs.slides.add_slide(BLANK)
title(s, "Why it matters: late deliveries drive 46% of lost sales")
cards = [("46%", "of simulated lost sales trace to late deliveries. The same stock loses 7.6% as simulated and 4.1% with none late."),
         ("17% low", "is how far promoted weeks after week 2 are forecast under what sold. They hold 34% of the units."),
         ("19.3%", "of demand is lost if a lead time one week longer never reaches the order policy. It is 7.6% when told.")]
for i, (big, small) in enumerate(cards):
    y = 1.55 + i * 1.7
    card(s, 0.6, y, 5.6, 1.5, name=f"Stat card {i + 1}")
    text(s, 0.85, y + 0.1, 2.1, 1.3, big, size=32, bold=True, color=BLUE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 3.0, y + 0.1, 3.0, 1.3, small, anchor=MSO_ANCHOR.MIDDLE)
picture(s, "p6_01_plan_against_recent_sales", 6.6, 1.55, 6.1, "Line chart of the 12 week demand plan against the recent run rate, peaking in weeks 8 and 12")
text(s, 6.6, 5.3, 6.1, 0.9, "The plan is 67.6 million units, 3.8% under the last 12 weeks of sales. The demand review should confirm that is intended before supply plans to it.", color=SOFT)
text(s, 0.6, 6.75, 12.1, 0.4, "Owners: demand planning lead, supply planning and logistics, sales and key account.", bold=True)
notes(s, "Three reasons the asks matter. Delivery explains nearly half of the lost sales in the simulation, so it carries more weight than any other simulated input, and real on time in full records would replace it. The forecast cannot see promotions beyond two weeks, which is why promoted weeks lean low. A lead time change that does not reach the order policy is the costliest event in the scenarios. Weeks 8 and 12 sit above the run rate and hold the first days of October and November.")

# ------------------------------------------------------------------ 3b
s = prs.slides.add_slide(BLANK)
title(s, "Forecast quality: about 80% accurate for one item across the account")
facts = [("80%", "accurate for one item with all stores added up. It is off by about 20 units in every 100 sold, 15% better than the best simple method."),
         ("67%", "accurate for one item in one store. A single shop's week is mostly luck, so this is the harder score."),
         ("82%", "of outcomes landed inside a range aimed at 80%, on dates the method had not seen."),
         ("3% low", "is the average lean. The forecast runs slightly under what sold, so busy items get extra protection.")]
for i, (big, small) in enumerate(facts):
    y = 1.5 + i * 1.3
    card(s, 0.6, y, 6.0, 1.15, name=f"Forecast fact {i + 1}")
    text(s, 0.85, y + 0.1, 1.75, 0.95, big, size=30, bold=True, color=BLUE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.7, y + 0.1, 3.7, 0.95, small, anchor=MSO_ANCHOR.MIDDLE)
picture(s, "p3_06_planning_level", 6.9, 1.5, 5.8, "Bar chart of forecast error: 33% for one item in one store and 20% for one item with all stores added up")
card(s, 6.9, 4.95, 5.8, 1.85, name="Example")
text(s, 7.1, 5.05, 5.4, 0.35, "Why the two scores differ", size=16, bold=True)
text(s, 7.1, 5.45, 5.4, 1.3, "Store A is forecast to sell 6 and sells 4. Store B is forecast to sell 6 and sells 8. Each store misses by 2. Added together the forecast is 12 and sales are 12, so the miss for the item is zero.", size=14)
notes(s, "A score of 67% sounds poor until you see what it measures. It is one item in one store in one week, where luck dominates. The planning number is the 80% for one item across the whole account, because a manufacturer plans an item across the account and the stores average each other out. The error measure is WAPE, the total miss in units as a share of the total units sold. A 20% error means the forecast was off by 20 units for every 100 sold. The best simple method, a 13 week average with a calendar adjustment, scores 23.5% at item level against 19.9% for machine learning, which is 15% less error. The forecast leans about 3% low on average. The weak spot is lumpy items that sell in a few big orders a year, where no method does well. Detail is in reports/phase3_forecasting.md.")

# ------------------------------------------------------------------ 4
s = prs.slides.add_slide(BLANK)
title(s, "Methodology and data: real demand, simulated supply inputs")
steps = [("1 History", "Daily sales added into Monday to Sunday weeks. Blanks kept as missing, not zero."),
         ("2 Segments", "ABC, XYZ, demand kind and season set who owns each number."),
         ("3 Forecast", "Simple average benchmark against machine learning, tested on 8 past dates."),
         ("4 Promotions", "Lift on daily sellers, split of weeks 1 and 2, planner queue."),
         ("5 Stock", "500 simulated futures for 3,859 items, ordering up to target."),
         ("6 Options", "Five asks sized on the same futures, with an owner each.")]
w, gap = 1.95, 0.08
for i, (head, body) in enumerate(steps):
    x = 0.6 + i * (w + gap)
    dark = i in (2, 4)
    card(s, x, 1.5, w, 2.15, fill=BLUE if dark else GREY, name=f"Step {i + 1}")
    text(s, x + 0.15, 1.62, w - 0.3, 0.4, head, size=16, bold=True, color=WHITE if dark else INK)
    text(s, x + 0.15, 2.1, w - 0.3, 1.5, body, color=WHITE if dark else INK)
card(s, 0.6, 3.85, 6.0, 3.0, name="Data used")
text(s, 0.85, 3.98, 5.5, 0.4, "Data used", size=18, bold=True)
text(s, 0.85, 4.45, 5.5, 2.3, ["Favorita grocery chain, Ecuador: 125.5 million daily sales rows, 54 stores, about 4,000 items, 2013 to 2017",
                               "Clean window 8 June 2015 to 7 August 2017, 114 weeks",
                               "Forecast for 12 weeks from 14 August 2017: 3,859 items, 148,677 store and item series",
                               "Backtest: 8 past dates, 650 items, 2.3 million forecast weeks scored"], bullets=True, space_after=6)
card(s, 6.85, 3.85, 5.85, 3.0, name="Real and simulated")
text(s, 7.1, 3.98, 5.4, 0.4, "Real and simulated", size=18, bold=True)
text(s, 7.1, 4.45, 5.4, 2.3, ["Real: demand, forecast errors, promotion calendar, promotion lift",
                              "Simulated, labelled sim_: lead times, late deliveries, starting stock, planner hit rates",
                              "Absent from the data: prices, costs, supplier records, stock levels, capacity",
                              "Results are in units, weeks of cover and points of demand"], bullets=True, space_after=6)
notes(s, "The method follows the order a planning team would use: check what the history supports, segment the range, forecast with simple methods first, bring in machine learning where it improves a decision, then turn the forecast into stock and options. Machine learning cut the error by 3.5 points and won at all 8 past dates. Every simulated input carries the sim_ prefix and is listed in outputs/inventory/sim_assumptions.csv.")

# ------------------------------------------------------------------ 5
s = prs.slides.add_slide(BLANK)
title(s, "Assumptions, limits and what more resources would add")


def column(x, w, head, items, fill, fg):
    card(s, x, 1.5, w, 5.35, fill=fill, name=head)
    text(s, x + 0.25, 1.65, w - 0.5, 0.4, head, size=18, bold=True, color=fg)
    text(s, x + 0.25, 2.2, w - 0.5, 4.5, items, size=16, bullets=True, space_after=9, color=fg)


column(0.6, 4.0, "Assumptions", ["Lead times of 1, 2 and 4 weeks by range", "Late deliveries on 10%, 20% and 30% of orders",
                                 "Starting stock of 0.5 to 2 weeks of cover", "One 95% target for every item", "Supply is uncapped", "Lost demand is never recovered"], GREY, INK)
column(4.75, 4.0, "Limitations", ["Levels move with the simulated inputs. Eight tests kept the order of the options", "No prices, so no money figures",
                                  "Calendar gains are upper bounds, since backtest promotions ran as agreed", "Stock is one pool per item. Store shortages are not modelled",
                                  "A plan 4% under recent sales needs confirming"], GREY, INK)
column(8.9, 3.85, "With more resources", ["Real delivery records and lead times by supplier", "Stock on hand and weekly supply capacity",
                                          "Prices and holding cost, to price the 4 points and test class targets", "A planner override log, to replace simulated hit rates",
                                          "How often promotions change after a lock", "A staged build for lead time changes"], BLUE, WHITE)
notes(s, "Assumptions are the simulated inputs and policy choices. Limitations say how far to trust each number. The simulated inputs were moved one at a time across eight settings, and the ranking of the service targets and the direction of the asks held, while the loss at a 95% target ranged from 6.0% to 10.7%. The future work list is ordered by how much it would move the memo: real delivery records first, because simulated late deliveries explain 46% of lost sales. The last column is the shopping list for a team with access to the account's own records. Detail is in reports/phase6_sop_decision_memo.md and docs/decision_log.md.")

prs.core_properties.title = "Demand planning and replenishment: case study"
prs.save(OUT)
print("saved", OUT)
