"""Builds PBIR files for page 1 into a staging folder (argv[1])."""
import json, os, sys, shutil

OUT = sys.argv[1]
PAGE = "p1forecast0000000001"
ITEM_PAGE = "p2itemdetail00000001"
TIP_PAGE = "p3itemtooltip0000001"
LOOK_PAGE = "p4itemlookup000001"
STOCK_PAGE = "p5stock0000000001"
SCEN_PAGE = "p6scenarios0000001"
SOP_PAGE = "p7sopdecisions0001"
ABOUT_PAGE = "p8about000000001"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json"

BLUE, GREY, LGREY, ORANGE, TEAL, SKY, GOLD = "#1F4E79", "#7F7F7F", "#BFBFBF", "#C55A11", "#2A9D8F", "#8FB4D9", "#C9A227"
TXT, SUB = "#252423", "#605E5C"


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def col(hexv):
    return {"solid": {"color": lit("'%s'" % hexv)}}


def s(v):
    return lit("'%s'" % v)


def d(v):
    return lit("%sD" % v)


def b(v):
    return lit("true" if v else "false")


def column_field(ent, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": ent}}, "Property": prop}}


def measure_field(prop, ent="_Measures"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": ent}}, "Property": prop}}


def proj(field, ent, prop, display=None, active=None):
    p = {"field": field, "queryRef": "%s.%s" % (ent, prop), "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    if active:
        p["active"] = True
    return p


def mproj(prop, display=None):
    return proj(measure_field(prop), "_Measures", prop, display)


def cproj(ent, prop, display=None, active=None):
    return proj(column_field(ent, prop), ent, prop, display, active)


def mexpr(prop):
    return {"expr": measure_field(prop)}


def container_objects(title=None, bg="#FFFFFF", title_size=12, title_measure=None, sub_measure=None, sub_size=10, title_color=TXT, alt=None, header=False, sub_text=None):
    o = {
        "background": [{"properties": {"show": b(True), "color": col(bg), "transparency": d(0)}}],
        "border": [{"properties": {"show": b(False)}}],
        "dropShadow": [{"properties": {"show": b(False)}}],
        "visualHeader": [{"properties": {"show": b(header)}}],
        "subTitle": [{"properties": {"show": b(False)}}],
    }
    if alt:
        o["general"] = [{"properties": {"altText": s(alt)}}]
    if title or title_measure:
        o["title"] = [{"properties": {
            "show": b(True), "text": mexpr(title_measure) if title_measure else s(title),
            "fontSize": d(title_size), "bold": b(True), "fontColor": col(title_color), "alignment": s("left")}}]
    else:
        o["title"] = [{"properties": {"show": b(False)}}]
    if sub_text:
        o["subTitle"] = [{"properties": {"show": b(True), "text": s(sub_text), "fontSize": d(sub_size), "fontColor": col(SUB), "alignment": s("left")}}]
    if sub_measure:
        o["subTitle"] = [{"properties": {
            "show": b(True), "text": mexpr(sub_measure), "fontSize": d(sub_size),
            "fontColor": col(SUB), "alignment": s("left")}}]
    return o


def write_visual(name, vtype, x, y, w, h, z, query=None, objects=None, cont=None, filters=None, tab=None):
    vis = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if query:
        vis["query"] = query
    if objects:
        vis["objects"] = objects
    vis["visualContainerObjects"] = cont or container_objects()
    doc = {
        "$schema": SCHEMA,
        "name": name,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": tab if tab is not None else z},
        "visual": vis,
    }
    if filters:
        doc["filterConfig"] = {"filters": filters}
    folder = os.path.join(OUT, "pages", PAGE, "visuals", name)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "visual.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)


def axis_text(size=10):
    return {"labelColor": col(SUB), "fontSize": d(size), "showAxisTitle": b(False)}


# ---------- text cards (classic card, measure driven) ----------
def text_card(name, measure, x, y, w, h, z, size, bold, color, bg="#F7F7F7", title=None):
    objs = {
        "labels": [{"properties": {"fontSize": d(size), "color": col(color), "bold": b(bold), "fontFamily": s("Segoe UI")}}],
        "categoryLabels": [{"properties": {"show": b(False)}}],
    }
    q = {"queryState": {"Values": {"projections": [mproj(measure)]}}}
    write_visual(name, "card", x, y, w, h, z, q, objs, container_objects(title, bg, 11))


# headline and subtitle: one card whose title and subtitle are measures
hq = {"queryState": {"Values": {"projections": [mproj("Forecast Units")]}}}
ho = {"labels": [{"properties": {"show": b(False)}}], "categoryLabels": [{"properties": {"show": b(False)}}]}
write_visual("headline", "card", 24, 8, 1000, 62, 1, hq, ho,
             container_objects(None, "#F7F7F7", 17, "Text Forecast Headline", "Text Forecast Subtitle", 11))

# family slicer
slicer_q = {"queryState": {"Values": {"projections": [cproj("dim_family", "family", "Family", True)]}}}
slicer_o = {
    "data": [{"properties": {"mode": s("Dropdown")}}],
    "selection": [{"properties": {"selectAllCheckboxEnabled": b(True), "strictSingleSelect": b(False)}}],
    "header": [{"properties": {"show": b(False)}}],
    "items": [{"properties": {"fontSize": d(11), "fontColor": col(TXT)}}],
}
write_visual("family_slicer", "slicer", 1040, 6, 224, 64, 3, slicer_q, slicer_o,
             container_objects("Family", "#FFFFFF", 10))

# ---------- KPI tiles ----------
kpis = [
    ("Card Forecast", "Text Sub Forecast", "Forecast, planning horizon (units)", BLUE, False),
    ("Forecast vs Last Year %", "Text Sub Last Year", "Forecast vs same weeks last year", BLUE, False),
    ("Card Accuracy", "Text Sub Accuracy", "Accuracy, item across the account", TXT, False),
    ("Card Lean", "Text Sub Lean", "Forecast bias (negative means low)", TXT, False),
    ("Planned Fill Rate", "Text Sub Fill Rate", "Planned fill rate (simulated)", TXT, False),
]
xs = [24 + i * 250 for i in range(5)]
for i, (m, sub, title, colr, millions) in enumerate(kpis):
    objs = {
        "labels": [{"properties": dict({"fontSize": d(22), "color": col(colr), "bold": b(True), "fontFamily": s("Segoe UI")},
                                       **({"labelDisplayUnits": d(1000000), "labelPrecision": d(1)} if millions else {}))}],
        "categoryLabels": [{"properties": {"show": b(False)}}],
    }
    q = {"queryState": {"Values": {"projections": [mproj(m)]}}}
    cont = container_objects(title, "#FFFFFF", 11, None, sub, 10, alt="KPI tile: " + title)
    write_visual("kpi_%d" % (i + 1), "card", xs[i], 76, 240, 106, 10 + i, q, objs, cont)

# ---------- weekly line chart ----------
line_q = {
    "queryState": {
        "Category": {"projections": [cproj("dim_week", "week_start", "Week starting", True)]},
        "Y": {"projections": [mproj("Actual Units", "Actual sales"), mproj("Forecast Units", "Forecast"),
                              mproj("Run Rate Reference", "Recent run rate"), mproj("Last Year Units", "Same weeks last year")]},
    },
    "sortDefinition": {"sort": [{"field": column_field("dim_week", "week_start"), "direction": "Ascending"}], "isDefaultSort": True},
}
line_o = {
    "legend": [{"properties": {"show": b(True), "position": s("Top"), "fontSize": d(10), "labelColor": col(SUB)}}],
    "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Scalar"))}],
    "valueAxis": [{"properties": dict(axis_text(), start=d(3000000), gridlineShow=b(False), labelDisplayUnits=d(1000000))}],
    "dataPoint": [
        {"properties": {"fill": col(GREY)}, "selector": {"metadata": "_Measures.Actual Units"}},
        {"properties": {"fill": col(BLUE)}, "selector": {"metadata": "_Measures.Forecast Units"}},
        {"properties": {"fill": col(TEAL)}, "selector": {"metadata": "_Measures.Run Rate Reference"}},
        {"properties": {"fill": col(GOLD)}, "selector": {"metadata": "_Measures.Last Year Units"}},
    ],
    "lineStyles": [
        {"properties": {"strokeWidth": d(2), "showMarker": b(False)}},
        {"properties": {"strokeWidth": d(3)}, "selector": {"metadata": "_Measures.Forecast Units"}},
        {"properties": {"strokeWidth": d(1.5), "lineStyle": s("dashed")}, "selector": {"metadata": "_Measures.Run Rate Reference"}},
        {"properties": {"strokeWidth": d(2), "lineStyle": s("dotted")}, "selector": {"metadata": "_Measures.Last Year Units"}},
    ],
}
line_filter = [{
    "name": "trend_window",
    "field": measure_field("In Trend Window"),
    "type": "Advanced",
    "filter": {
        "Version": 2,
        "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
        "Where": [{"Condition": {"Comparison": {
            "ComparisonKind": 0,
            "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "In Trend Window"}},
            "Right": {"Literal": {"Value": "1L"}}}}}],
    },
}]
write_visual("weekly_trend", "lineChart", 24, 190, 760, 206, 30, line_q, line_o,
             container_objects("Weekly units (millions): last 52 weeks of sales, then the forecast", "#FFFFFF", 12, alt="Line chart of weekly actual sales, forecast and run rate"), line_filter)

# ---------- backtest: forecast against what sold, by forecast date ----------
bt_q = {
    "queryState": {
        "Category": {"projections": [cproj("fact_backtest_by_cycle", "forecast_date", "Forecast date", True)]},
        "Y": {"projections": [mproj("Backtest Actual", "What sold"), mproj("Backtest Forecast", "What we forecast")]},
        "Tooltips": {"projections": [mproj("Backtest Bias %", "Bias"), mproj("Backtest Accuracy by Date", "Accuracy")]},
    },
    "sortDefinition": {"sort": [{"field": column_field("fact_backtest_by_cycle", "forecast_date"), "direction": "Ascending"}], "isDefaultSort": True},
}
bt_o = {
    "legend": [{"properties": {"show": b(True), "position": s("Top"), "fontSize": d(10), "labelColor": col(SUB)}}],
    "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Categorical"))}],
    "valueAxis": [{"properties": dict(axis_text(), gridlineShow=b(False), labelDisplayUnits=d(1000000))}],
    "dataPoint": [
        {"properties": {"fill": col(GREY)}, "selector": {"metadata": "_Measures.Backtest Actual"}},
        {"properties": {"fill": col(BLUE)}, "selector": {"metadata": "_Measures.Backtest Forecast"}},
    ],
    "lineStyles": [{"properties": {"strokeWidth": d(2.5), "showMarker": b(True)}}],
}
cont = container_objects("Backtest: forecast against what sold, 12 weeks after each forecast date (M units)", "#FFFFFF", 12, None, None, 10,
                         alt="Line chart of what we forecast against what sold at each past forecast date")
cont["subTitle"] = [{"properties": {"show": b(True), "text": mexpr("Text Backtest Note"), "fontSize": d(10), "fontColor": col(SUB), "alignment": s("left")}}]
write_visual("backtest_by_cycle", "lineChart", 796, 190, 468, 206, 31, bt_q, bt_o, cont)

# ---------- demand and service by family ----------
fam_q = {
    "queryState": {"Values": {"projections": [
        cproj("dim_family", "family", "Family"),
        mproj("Forecast Units", "Forecast (units)"),
        mproj("Forecast vs Last Year %", "vs last year"),
        mproj("Forecast vs Run Rate %", "vs run rate"),
        mproj("Accuracy", "Accuracy"),
        mproj("Lean", "Bias"),
        mproj("Planned Fill Rate", "Planned fill rate (sim.)"),
        mproj("Expected Lost Units", "Expected lost units (sim.)"),
    ]}},
    "sortDefinition": {"sort": [{"field": measure_field("Forecast Units"), "direction": "Descending"}], "isDefaultSort": True},
}
def tbl_objects(widths, total, tooltip=False):
    o = {
        "columnHeaders": [{"properties": {"fontColor": col(TXT), "bold": b(True), "fontSize": d(10), "backColor": col("#F2F2F2")}}],
        "values": [{"properties": {"fontSize": d(10), "fontColor": col(TXT)}}],
        "columnWidth": [{"properties": {"value": d(w)}, "selector": {"metadata": m}} for m, w in widths],
        "total": [{"properties": {"totals": b(total)}}],
        "grid": [{"properties": {"gridVertical": b(False), "gridHorizontal": b(True), "gridHorizontalColor": col("#E1E1E1"), "rowPadding": d(2)}}],
    }
    if tooltip:
        o["visualTooltip"] = [{"properties": {"show": b(True), "type": s("ReportPage"), "section": s(TIP_PAGE)}}]
    return o
fam_o = tbl_objects([("dim_family.family", 230), ("_Measures.Forecast Units", 120), ("_Measures.Forecast vs Last Year %", 105),
                     ("_Measures.Forecast vs Run Rate %", 105), ("_Measures.Accuracy", 95), ("_Measures.Lean", 95),
                     ("_Measures.Planned Fill Rate", 185), ("_Measures.Expected Lost Units", 200)], True)
write_visual("family_table", "tableEx", 24, 404, 1240, 258, 32, fam_q, fam_o,
             container_objects("Demand and service by family: click a family to filter the page", "#FFFFFF", 12,
                               alt="Table of forecast, change against last year and run rate, accuracy, bias, planned fill rate and expected lost units for each family"))

# ---------- footnote ----------
foot = ("Forecast and run rate cover the modelled shelves. Actual sales and last year cover every store, so the lines step where they meet. Last year is the same items in every store, and growth against it includes new items. "
        "Run rate is held by family. Accuracy, bias and the backtest chart come from the full backtest and follow the filters. Fill rate and lost units are simulated from the stock plan, "
        "because the data holds no stock on hand. Item level detail is on the planner's item lookup page.")
foot_o = {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": foot, "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]}
write_visual("footnote", "textbox", 24, 670, 1240, 46, 40, None, foot_o, container_objects(None, "#F7F7F7"))


# ======================= page 2: item detail (drillthrough) =======================
def item_field():
    return {"Column": {"Expression": {"SourceRef": {"Entity": "dim_item"}}, "Property": "item_nbr"}}


def write_page(page_name, display, width, height, binding, visibility="HiddenInViewMode", bg="#F7F7F7"):
    doc = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
        "name": page_name, "displayName": display, "displayOption": "FitToPage",
        "height": height, "width": width,
        "filterConfig": {"filters": [{"name": "filter_item", "field": item_field(), "type": "Categorical"}]},
        "pageBinding": binding,
        "objects": {"background": [{"properties": {"color": col(bg), "transparency": d(0)}}]},
    }
    if binding["type"] == "Tooltip":
        doc["type"] = "Tooltip"
    if visibility:
        doc["visibility"] = visibility
    os.makedirs(os.path.join(OUT, "pages", page_name), exist_ok=True)
    with open(os.path.join(OUT, "pages", page_name, "page.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)


PAGE = ITEM_PAGE
write_page(ITEM_PAGE, "Item detail", 1280, 720, {
    "name": "item_drill", "type": "Drillthrough", "acceptsFilterContext": "Default",
    "parameters": [{"name": "Param_item", "boundFilter": "filter_item", "fieldExpr": item_field()}]})

hq2 = {"queryState": {"Values": {"projections": [mproj("Forecast Units")]}}}
ho2 = {"labels": [{"properties": {"show": b(False)}}], "categoryLabels": [{"properties": {"show": b(False)}}]}
write_visual("headline", "card", 24, 8, 1232, 62, 1, hq2, ho2,
             container_objects(None, "#F7F7F7", 17, "Text Item Headline", "Text Item Subtitle", 11, alt="Item headline"))

# six KPI tiles
tiles = [("Card Forecast", "Forecast, 12 weeks", BLUE), ("Card Accuracy", "Backtest accuracy", TXT),
         ("Card Lean", "Backtest bias", TXT), ("Card Expected Lost Units", "Expected lost units (sim.)", ORANGE),
         ("Card Safety Stock", "Safety stock (sim.)", TXT), ("Average Stockout Chance", "Stockout chance (sim.)", ORANGE)]
w6 = 197
for i, (m, title, colr) in enumerate(tiles):
    objs = {"labels": [{"properties": {"fontSize": d(20), "color": col(colr), "bold": b(True), "fontFamily": s("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    write_visual("tile_%d" % (i + 1), "card", 24 + i * (w6 + 10), 76, w6, 84, 10 + i,
                 {"queryState": {"Values": {"projections": [mproj(m)]}}}, objs,
                 container_objects(title, "#FFFFFF", 10, alt="KPI tile: " + title))

# demand category strip
profile = [("Item Value Class", "Value class"), ("Item Sales Pattern", "Sales pattern"), ("Item Seasonality", "Seasonality"),
           ("Item Promotion Intensity", "Promotion intensity"), ("Item Treatment", "Planning treatment")]
for i, (m, title) in enumerate(profile):
    objs = {"labels": [{"properties": {"fontSize": d(13), "color": col(TXT), "bold": b(True), "fontFamily": s("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    write_visual("profile_%d" % (i + 1), "card", 24 + i * 250, 166, 240, 54, 20 + i,
                 {"queryState": {"Values": {"projections": [mproj(m)]}}}, objs,
                 container_objects(title, "#FFFFFF", 10, alt="Demand category: " + title))

# forecast with range by week
fq = {"queryState": {
    "Category": {"projections": [cproj("dim_week", "week_start", "Week starting", True)]},
    "Y": {"projections": [mproj("Forecast Low", "Low"), mproj("Forecast Units", "Forecast"), mproj("Forecast High", "High")]}},
    "sortDefinition": {"sort": [{"field": column_field("dim_week", "week_start"), "direction": "Ascending"}], "isDefaultSort": True}}
fo = {
    "legend": [{"properties": {"show": b(True), "position": s("Top"), "fontSize": d(10), "labelColor": col(SUB)}}],
    "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Scalar"))}],
    "valueAxis": [{"properties": dict(axis_text(), start=d(0), gridlineShow=b(False))}],
    "dataPoint": [{"properties": {"fill": col(SKY)}, "selector": {"metadata": "_Measures.Forecast Low"}},
                  {"properties": {"fill": col(BLUE)}, "selector": {"metadata": "_Measures.Forecast Units"}},
                  {"properties": {"fill": col(SKY)}, "selector": {"metadata": "_Measures.Forecast High"}}],
    "lineStyles": [{"properties": {"strokeWidth": d(1.5), "showMarker": b(False)}},
                   {"properties": {"strokeWidth": d(3)}, "selector": {"metadata": "_Measures.Forecast Units"}},
                   {"properties": {"lineStyle": s("dashed")}, "selector": {"metadata": "_Measures.Forecast Low"}},
                   {"properties": {"lineStyle": s("dashed")}, "selector": {"metadata": "_Measures.Forecast High"}}],
}
write_visual("forecast_range", "lineChart", 24, 228, 620, 216, 30, fq, fo,
             container_objects("Weekly forecast with its low and high range (units)", "#FFFFFF", 12, alt="Line chart of the weekly forecast and range for the item"))

col_o = {
    "legend": [{"properties": {"show": b(False)}}],
    "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Categorical"))}],
    "valueAxis": [{"properties": {"show": b(False), "start": d(0), "end": d(1), "gridlineShow": b(False)}}],
    "labels": [{"properties": {"show": b(True), "fontSize": d(10), "color": col(TXT), "labelPrecision": d(0), "labelPosition": s("OutsideEnd")}}],
    "dataPoint": [{"properties": {"fill": col(BLUE)}}],
}
# accuracy by weeks ahead for the item
aq = {"queryState": {"Category": {"projections": [cproj("fact_item_horizon_accuracy", "weeks_ahead", "Weeks ahead", True)]},
                     "Y": {"projections": [mproj("Accuracy by Weeks Ahead", "Accuracy")]}},
      "sortDefinition": {"sort": [{"field": column_field("fact_item_horizon_accuracy", "weeks_ahead"), "direction": "Ascending"}], "isDefaultSort": True}}
write_visual("item_accuracy_by_week", "clusteredColumnChart", 656, 228, 608, 216, 31, aq, col_o,
             container_objects("Backtest accuracy by weeks ahead for this item", "#FFFFFF", 12, alt="Column chart of backtest accuracy by weeks ahead for the item"))

# expected lost units by week and planned shipments
lq = {"queryState": {"Category": {"projections": [cproj("dim_week", "week_start", "Week starting", True)]},
                     "Y": {"projections": [mproj("Expected Lost Units by Week", "Expected lost units")]}},
      "sortDefinition": {"sort": [{"field": column_field("dim_week", "week_start"), "direction": "Ascending"}], "isDefaultSort": True}}
lo = {"legend": [{"properties": {"show": b(False)}}],
      "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Categorical"))}],
      "valueAxis": [{"properties": dict(axis_text(), start=d(0), gridlineShow=b(False))}],
      "labels": [{"properties": {"show": b(True), "fontSize": d(10), "color": col(TXT), "labelPosition": s("OutsideEnd")}}],
      "dataPoint": [{"properties": {"fill": col(ORANGE)}}]}
write_visual("item_lost_by_week", "clusteredColumnChart", 24, 452, 1240, 220, 32, lq, lo,
             container_objects("Units we expect to miss each week (simulated stock plan)", "#FFFFFF", 12, alt="Column chart of expected lost units by week for the item"))
write_visual("footnote", "textbox", 24, 678, 1240, 34, 40, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "Stock figures come from the simulated stock plan, not from observed stock, because the data holds no stock on hand. Range low and high show where actual sales are expected to land most of the time.", "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))

# ======================= page 3: tooltip =======================
PAGE = TIP_PAGE
write_page(TIP_PAGE, "Item tooltip", 360, 260, {
    "name": "item_tip", "type": "Tooltip", "acceptsFilterContext": "Default",
    "parameters": [{"name": "Param_item_tip", "boundFilter": "filter_item", "fieldExpr": item_field()}]}, bg="#FFFFFF")
write_visual("tip_title", "card", 8, 4, 344, 44, 1, hq2, ho2,
             container_objects(None, "#FFFFFF", 12, "Text Item Headline", None, 10, alt="Item"))
for i, (m, title, colr) in enumerate([("Card Forecast", "Forecast, 12 wks", BLUE), ("Card Accuracy", "Accuracy", TXT), ("Card Lean", "Bias", TXT)]):
    objs = {"labels": [{"properties": {"fontSize": d(16), "color": col(colr), "bold": b(True), "fontFamily": s("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    write_visual("tip_tile_%d" % i, "card", 8 + i * 116, 50, 112, 56, 2 + i, {"queryState": {"Values": {"projections": [mproj(m)]}}}, objs,
                 container_objects(title, "#FFFFFF", 9, alt="KPI " + title))
tfo = dict(fo); tfo["legend"] = [{"properties": {"show": b(False)}}]
write_visual("tip_chart", "lineChart", 8, 110, 344, 146, 6, fq, tfo, container_objects("Weekly forecast and range", "#FFFFFF", 10, alt="Weekly forecast and range"))
PAGE = "p1forecast0000000001"


# ======================= item lookup (planner page) =======================
PAGE = LOOK_PAGE
look = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
    "name": LOOK_PAGE, "displayName": "2 Planner's Item lookup", "displayOption": "FitToPage", "height": 720, "width": 1280,
    "objects": {"background": [{"properties": {"color": col("#F7F7F7"), "transparency": d(0)}}]},
}
os.makedirs(os.path.join(OUT, "pages", LOOK_PAGE), exist_ok=True)
with open(os.path.join(OUT, "pages", LOOK_PAGE, "page.json"), "w", encoding="utf-8") as f:
    json.dump(look, f, indent=2)

title_o = {"general": [{"properties": {"paragraphs": [
    {"textRuns": [{"value": "Planner's item lookup: find an item and see its forecast, accuracy and service", "textStyle": {"fontSize": "18pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}}]},
    {"textRuns": [{"value": "Type an item number in the first box. Right click an item, then Drillthrough, Item detail. Hover over a row for a quick look.", "textStyle": {"fontSize": "11pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]}
write_visual("title", "textbox", 24, 8, 1240, 56, 1, None, title_o, container_objects(None, "#F7F7F7"))

def slicer(name, ent, prop, label, x, w, z, mode="Dropdown", search=False):
    q = {"queryState": {"Values": {"projections": [cproj(ent, prop, label, True)]}}}
    o = {"data": [{"properties": {"mode": s(mode)}}],
         "selection": [{"properties": {"selectAllCheckboxEnabled": b(True), "strictSingleSelect": b(False)}}],
         "header": [{"properties": {"show": b(False)}}],
         "items": [{"properties": {"fontSize": d(11), "fontColor": col(TXT)}}]}
    if search:
        o["general"] = [{"properties": {"selfFilterEnabled": b(True)}}]
    write_visual(name, "slicer", x, 68, w, 60, z, q, o, container_objects(label, "#FFFFFF", 10, alt="Slicer: " + label, header=search))

slicer("sl_item", "dim_item", "item_nbr", "Item number (type to search)", 24, 210, 2, search=True)
slicer("sl_family", "dim_family", "family", "Family (type to search)", 244, 220, 3, search=True)
slicer("sl_abc", "dim_item", "abc", "Value class", 474, 120, 4)
slicer("sl_xyz", "dim_item", "xyz", "Sales pattern", 604, 120, 5)
slicer("sl_lean", "dim_item", "backtest_lean", "Backtest lean", 734, 190, 6)
slicer("sl_treat", "dim_item", "treatment", "Planning treatment", 934, 330, 7)

lk = [("Items in View", "Items in view", TXT), ("Card Forecast", "Forecast, 12 weeks (units)", BLUE), ("Card Accuracy", "Accuracy", TXT),
      ("Planned Fill Rate", "Planned fill rate (simulated)", TXT), ("Card Expected Lost Units", "Expected lost units (simulated)", ORANGE)]
for i, (m, title, colr) in enumerate(lk):
    objs = {"labels": [{"properties": dict({"fontSize": d(20), "color": col(colr), "bold": b(True), "fontFamily": s("Segoe UI")},
                                           **({}))}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    write_visual("lk_tile_%d" % (i + 1), "card", 24 + i * 250, 136, 240, 88, 10 + i,
                 {"queryState": {"Values": {"projections": [mproj(m)]}}}, objs, container_objects(title, "#FFFFFF", 10, alt="KPI tile: " + title))

it_q = {"queryState": {"Values": {"projections": [
    cproj("dim_item", "item_nbr", "Item"), cproj("dim_family", "family", "Family"),
    cproj("dim_item", "abc", "Value"), cproj("dim_item", "xyz", "Pattern"), cproj("dim_item", "treatment", "Planning treatment"),
    mproj("Forecast Units", "Forecast"), mproj("Forecast Low", "Low"), mproj("Forecast High", "High"),
    mproj("Accuracy", "Accuracy"), mproj("Lean", "Bias"),
    mproj("Planned Fill Rate", "Fill rate (sim.)"), mproj("Average Stockout Chance", "Stockout % (sim.)"),
    mproj("Expected Lost Units", "Lost units (sim.)")]}},
    "sortDefinition": {"sort": [{"field": measure_field("Expected Lost Units"), "direction": "Descending"}], "isDefaultSort": True}}
it_o = tbl_objects([("dim_item.item_nbr", 75), ("dim_family.family", 130), ("dim_item.abc", 50), ("dim_item.xyz", 60), ("dim_item.treatment", 195),
                    ("_Measures.Forecast Units", 80), ("_Measures.Forecast Low", 70), ("_Measures.Forecast High", 70), ("_Measures.Accuracy", 70),
                    ("_Measures.Lean", 60), ("_Measures.Planned Fill Rate", 105), ("_Measures.Average Stockout Chance", 110), ("_Measures.Expected Lost Units", 105)], False, True)
write_visual("item_table", "tableEx", 24, 232, 1240, 436, 30, it_q, it_o,
             container_objects("Items, largest units at risk first", "#FFFFFF", 12, alt="Table of items with forecast, range, accuracy, bias, planned fill rate and stockout risk"))
write_visual("footnote", "textbox", 24, 676, 1240, 40, 40, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "Fill rate, stockout chance and lost units are simulated from the stock plan because the data holds no stock on hand. Low and high are the 12 week range for the item. Bias is negative when the forecast ran below what sold. Blank accuracy and bias mean the item was not in the backtest, for example a new item.", "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))
PAGE = "p1forecast0000000001"


# ======================= stock and service page =======================
PAGE = STOCK_PAGE
stk = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
    "name": STOCK_PAGE, "displayName": "3 Stock and service", "displayOption": "FitToPage", "height": 720, "width": 1280,
    "objects": {"background": [{"properties": {"color": col("#F7F7F7"), "transparency": d(0)}}]},
}
os.makedirs(os.path.join(OUT, "pages", STOCK_PAGE), exist_ok=True)
with open(os.path.join(OUT, "pages", STOCK_PAGE, "page.json"), "w", encoding="utf-8") as f:
    json.dump(stk, f, indent=2)

write_visual("headline", "card", 24, 8, 1000, 62, 1, {"queryState": {"Values": {"projections": [mproj("Planned Fill Rate")]}}},
             {"labels": [{"properties": {"show": b(False)}}], "categoryLabels": [{"properties": {"show": b(False)}}]},
             container_objects(None, "#F7F7F7", 17, "Text Stock Headline", "Text Stock Subtitle", 11, alt="Stock page headline"))
write_visual("family_slicer", "slicer", 1040, 6, 224, 64, 3,
             {"queryState": {"Values": {"projections": [cproj("dim_family", "family", "Family", True)]}}},
             {"data": [{"properties": {"mode": s("Dropdown")}}],
              "selection": [{"properties": {"selectAllCheckboxEnabled": b(True), "strictSingleSelect": b(False)}}],
              "header": [{"properties": {"show": b(False)}}], "items": [{"properties": {"fontSize": d(11), "fontColor": col(TXT)}}]},
             container_objects("Family", "#FFFFFF", 10, alt="Slicer: family"))

stiles = [("Planned Fill Rate", "Planned fill rate (simulated)", TXT, None, "Share of forecast demand served"),
          ("Card Expected Lost Units", "Expected lost units (simulated)", ORANGE, "Text Sub Lost", None),
          ("Items at Risk", "Items at risk (simulated)", ORANGE, "Text Sub Items at Risk", None),
          ("Card Safety Stock", "Safety stock, units (simulated)", TXT, "Text Sub Safety Stock", None),
          ("Weeks of Cover", "Weeks of cover (simulated)", TXT, "Text Sub Cover", None)]
for i, (m, title, colr, subm, subt) in enumerate(stiles):
    objs = {"labels": [{"properties": {"fontSize": d(22), "color": col(colr), "bold": b(True), "fontFamily": s("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    write_visual("stk_tile_%d" % (i + 1), "card", 24 + i * 250, 76, 240, 106, 10 + i,
                 {"queryState": {"Values": {"projections": [mproj(m)]}}}, objs,
                 container_objects(title, "#FFFFFF", 11, None, subm, 10, alt="KPI tile: " + title, sub_text=subt))

# units lost by week
wq = {"queryState": {"Category": {"projections": [cproj("dim_week", "forecast_week", "Forecast week", True)]},
                     "Y": {"projections": [mproj("Expected Lost Units by Week", "Expected lost units")]}},
      "sortDefinition": {"sort": [{"field": column_field("dim_week", "forecast_week"), "direction": "Ascending"}], "isDefaultSort": True}}
wo = {"legend": [{"properties": {"show": b(False)}}],
      "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Categorical"))}],
      "valueAxis": [{"properties": {"show": b(False), "start": d(0), "gridlineShow": b(False)}}],
      "labels": [{"properties": {"show": b(True), "fontSize": d(9), "color": col(TXT), "labelDisplayUnits": d(1000), "labelPrecision": d(0), "labelPosition": s("OutsideEnd")}}],
      "dataPoint": [{"properties": {"fill": col(ORANGE)}}]}
write_visual("lost_by_week", "clusteredColumnChart", 24, 190, 520, 206, 30, wq, wo,
             container_objects("Units we expect to miss, by forecast week (thousands, simulated)", "#FFFFFF", 12, None, None, 10,
                               alt="Column chart of expected lost units for each of the 12 forecast weeks"))

# cost of service
cq = {"queryState": {"Category": {"projections": [cproj("fact_service_curve", "policy_label", "Service target", True)]},
                     "Y": {"projections": [mproj("Service Safety Index", "Safety stock vs 95% target")]},
                     "Tooltips": {"projections": [mproj("Service Cycle Service", "Cycles with no stockout"), mproj("Service Cover Weeks", "Weeks of cover needed")]}},
      "sortDefinition": {"sort": [{"field": column_field("fact_service_curve", "policy_label"), "direction": "Ascending"}], "isDefaultSort": True}}
co = {"legend": [{"properties": {"show": b(False)}}],
      "categoryAxis": [{"properties": dict(axis_text(9), axisType=s("Categorical"))}],
      "valueAxis": [{"properties": {"show": b(False), "start": d(0), "gridlineShow": b(False)}}],
      "labels": [{"properties": {"show": b(True), "fontSize": d(9), "color": col(TXT), "labelPosition": s("OutsideEnd")}}],
      "dataPoint": [{"properties": {"fill": col(BLUE)}}]}
write_visual("service_cost", "clusteredColumnChart", 556, 190, 396, 206, 31, cq, co,
             container_objects("Safety stock by service target, against the 95% target", "#FFFFFF", 12, None, None, 10,
                               alt="Column chart of safety stock needed for each service target, relative to the 95 percent target"))

# lead time group
lq2 = {"queryState": {"Category": {"projections": [cproj("dim_item", "lead_group", "Lead time group", True)]},
                      "Y": {"projections": [mproj("Expected Lost Units", "Expected lost units")]}},
       "sortDefinition": {"sort": [{"field": measure_field("Expected Lost Units"), "direction": "Descending"}], "isDefaultSort": True}}
lo2 = {"legend": [{"properties": {"show": b(False)}}],
       "categoryAxis": [{"properties": axis_text()}],
       "valueAxis": [{"properties": {"show": b(False), "start": d(0), "gridlineShow": b(False)}}],
       "labels": [{"properties": {"show": b(True), "fontSize": d(10), "color": col(TXT), "labelPosition": s("OutsideEnd")}}],
       "dataPoint": [{"properties": {"fill": col(ORANGE)}}]}
write_visual("lost_by_lead_group", "clusteredBarChart", 964, 190, 300, 206, 32, lq2, lo2,
             container_objects("Lost units by lead time group (simulated)", "#FFFFFF", 12, None, None, 10,
                               alt="Bar chart of expected lost units by lead time group"))

# items most at risk
rq = {"queryState": {"Values": {"projections": [
    cproj("dim_item", "item_nbr", "Item"), cproj("dim_family", "family", "Family"),
    mproj("Forecast Units", "Forecast"), mproj("Lead Time Weeks", "Lead time (weeks)"),
    mproj("Chance of Any Stockout", "Chance of any stockout"), mproj("Worst Week Chance", "Worst week chance"),
    mproj("Planned Fill Rate", "Fill rate"), mproj("Expected Lost Units", "Lost units"), mproj("Safety Stock Units", "Safety stock")]}},
    "sortDefinition": {"sort": [{"field": measure_field("Expected Lost Units"), "direction": "Descending"}], "isDefaultSort": True}}
ro = tbl_objects([("dim_item.item_nbr", 90), ("dim_family.family", 180), ("_Measures.Forecast Units", 110), ("_Measures.Lead Time Weeks", 120),
                  ("_Measures.Chance of Any Stockout", 150), ("_Measures.Worst Week Chance", 140), ("_Measures.Planned Fill Rate", 100),
                  ("_Measures.Expected Lost Units", 110), ("_Measures.Safety Stock Units", 120)], False, True)
write_visual("items_at_risk", "tableEx", 24, 404, 1240, 258, 33, rq, ro,
             container_objects("Items most at risk, largest units lost first (simulated). Right click an item for detail", "#FFFFFF", 12,
                               alt="Table of items with forecast, lead time, stockout chances, fill rate, lost units and safety stock"))
write_visual("footnote", "textbox", 24, 668, 1240, 46, 40, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "Everything on this page is simulated, because the data holds no stock on hand. Lead times (1, 2 and 4 weeks for fresh, ambient and hardlines), late deliveries (10, 20 and 30% of the time) and starting stock (0.5 to 2 weeks of cover) are assumptions, not observed. The safety stock chart comes from a separate test, so read it as relative cost, not as units. It covers all items and does not follow the family filter. Tiered means A items 98%, B 95% and C 90%.", "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))
PAGE = "p1forecast0000000001"


# ======================= scenarios page =======================
def cat_filter(name, ent, prop, values):
    return {"name": name, "field": column_field(ent, prop), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "f", "Entity": ent, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": prop}}],
                           "Values": [[{"Literal": {"Value": "'%s'" % v}}] for v in values]}}}]}}

PAGE = SCEN_PAGE
sc = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
    "name": SCEN_PAGE, "displayName": "4 Scenarios", "displayOption": "FitToPage", "height": 720, "width": 1280,
    "objects": {"background": [{"properties": {"color": col("#F7F7F7"), "transparency": d(0)}}]},
}
os.makedirs(os.path.join(OUT, "pages", SCEN_PAGE), exist_ok=True)
with open(os.path.join(OUT, "pages", SCEN_PAGE, "page.json"), "w", encoding="utf-8") as f:
    json.dump(sc, f, indent=2)

write_visual("headline", "card", 24, 8, 1240, 62, 1, {"queryState": {"Values": {"projections": [mproj("Planned Fill Rate")]}}},
             {"labels": [{"properties": {"show": b(False)}}], "categoryLabels": [{"properties": {"show": b(False)}}]},
             container_objects(None, "#F7F7F7", 17, "Text Scenario Headline", "Text Scenario Subtitle", 11, alt="Scenarios page headline"))

stiles = [("Base case", "Base case", TXT), ("Demand 20% higher, not noticed", "Demand +20%, not noticed", ORANGE),
          ("Lead times 1 week longer, not planned for", "Lead +1 wk, not planned", ORANGE),
          ("Lead times 1 week longer, planned for", "Lead +1 wk, planned for", BLUE),
          ("Lead times 2 weeks longer, not planned for", "Lead +2 wks, not planned", ORANGE)]
for i, (scn, title, colr) in enumerate(stiles):
    objs = {"labels": [{"properties": {"fontSize": d(22), "color": col(colr), "bold": b(True), "fontFamily": s("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    write_visual("sc_tile_%d" % (i + 1), "card", 24 + i * 250, 76, 240, 104, 10 + i,
                 {"queryState": {"Values": {"projections": [mproj("Scenario Fill Rate")]}}}, objs,
                 container_objects(title, "#FFFFFF", 11, None, "Text Scenario Caption", 9, alt="Scenario tile: " + title),
                 [cat_filter("scn%d" % i, "fact_scenarios", "scenario", [scn])])

# fill rate by scenario
fq3 = {"queryState": {"Category": {"projections": [cproj("fact_scenarios", "scenario", "Scenario", True)]},
                      "Y": {"projections": [mproj("Scenario Fill Rate", "Fill rate")]}},
       "sortDefinition": {"sort": [{"field": measure_field("Scenario Fill Rate"), "direction": "Descending"}], "isDefaultSort": True}}
fo3 = {"legend": [{"properties": {"show": b(False)}}],
       "categoryAxis": [{"properties": axis_text(10)}],
       "valueAxis": [{"properties": {"show": b(False), "start": d(0), "end": d(1), "gridlineShow": b(False)}}],
       "labels": [{"properties": {"show": b(True), "fontSize": d(10), "color": col(TXT), "labelPosition": s("OutsideEnd")}}],
       "dataPoint": [{"properties": {"fill": col(BLUE)}}]}
read_items = [
    ("Each tile is one scenario.", "The big number is the share of demand served from stock. The table below ranks all seven."),
    ("Orange is trouble, blue is planned for.", "Orange tiles lose demand because the change was not noticed or not passed to the order policy."),
    ("Planned for means the policy knows at once.", "Compare the two lead time tiles: the same change, with and without that warning. The warning costs extra safety stock but holds the fill rate."),
    ("Items at risk counts items, not units.", "It can rise while the fill rate holds, because fill rate is weighted by units."),
]
rparas = [{"textRuns": [{"value": h + " ", "textStyle": {"fontSize": "10pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}},
                        {"value": r, "textStyle": {"fontSize": "10pt", "color": SUB, "fontFamily": "Segoe UI"}}]} for h, r in read_items]
write_visual("how_to_read", "textbox", 24, 186, 700, 196, 30, None, {"general": [{"properties": {"paragraphs": rparas}}]},
             container_objects("How to read this page", "#FFFFFF", 12, alt="Plain language guide to the scenario tiles"))

# where the loss comes from
dq = {"queryState": {"Category": {"projections": [cproj("fact_scenarios", "scenario", "Step", True)]},
                     "Y": {"projections": [mproj("Scenario Lost Share", "Share of demand lost")]}},
      "sortDefinition": {"sort": [{"field": measure_field("Scenario Lost Share"), "direction": "Ascending"}], "isDefaultSort": True}}
do = {"legend": [{"properties": {"show": b(False)}}],
      "categoryAxis": [{"properties": dict(axis_text(9), axisType=s("Categorical"))}],
      "valueAxis": [{"properties": {"show": b(False), "start": d(0), "gridlineShow": b(False)}}],
      "labels": [{"properties": {"show": b(True), "fontSize": d(10), "color": col(TXT), "labelPosition": s("OutsideEnd")}}],
      "dataPoint": [{"properties": {"fill": col(ORANGE)}}]}
dcont = container_objects("Where the base case loss comes from (simulated)", "#FFFFFF", 12, None, "Text Loss Driver", 10,
                          alt="Column chart of share of demand lost as causes are added one at a time")
write_visual("loss_build", "clusteredColumnChart", 736, 186, 528, 196, 31, dq, do, dcont,
             [cat_filter("steps", "fact_scenarios", "scenario", ["Demand error only", "Plus a simulated starting stock", "Base case"])])

# scenario table
sq = {"queryState": {"Values": {"projections": [
    cproj("fact_scenarios", "scenario", "Scenario"), mproj("Scenario Fill Rate", "Fill rate"), mproj("Scenario Fill Rate vs Base", "vs base"),
    mproj("Scenario Lost Units", "Lost units"), mproj("Scenario Lost Share", "Lost share"), mproj("Scenario Items at Risk Share", "Items at risk"),
    mproj("Scenario Safety Stock", "Safety stock"), mproj("Scenario Safety Stock vs Base", "vs base"),
    mproj("Scenario Units Ordered", "Units ordered"), mproj("Scenario Weeks of Cover", "Weeks of cover")]}},
    "sortDefinition": {"sort": [{"field": measure_field("Scenario Fill Rate"), "direction": "Descending"}], "isDefaultSort": True}}
so = tbl_objects([("fact_scenarios.scenario", 320), ("_Measures.Scenario Fill Rate", 80), ("_Measures.Scenario Fill Rate vs Base", 95),
                  ("_Measures.Scenario Lost Units", 105), ("_Measures.Scenario Lost Share", 85), ("_Measures.Scenario Items at Risk Share", 100),
                  ("_Measures.Scenario Safety Stock", 105), ("_Measures.Scenario Safety Stock vs Base", 85),
                  ("_Measures.Scenario Units Ordered", 115), ("_Measures.Scenario Weeks of Cover", 105)], False)
write_visual("table_title", "textbox", 24, 424, 700, 26, 45, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "All scenarios side by side (simulated)", "textStyle": {"fontSize": "12pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#FFFFFF"))
write_visual("scenario_table", "tableEx", 24, 388, 1240, 286, 32, sq, so,
             container_objects(None, "#FFFFFF", 12, alt="Table of fill rate, lost units, safety stock and orders for each scenario"),
             [cat_filter("kind_filter2", "fact_scenarios", "kind", ["scenario"])])
write_visual("footnote", "textbox", 24, 676, 1240, 38, 40, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "Simulated: same 500 futures per item in every scenario, so compare scenarios with each other, not with real service levels. Planned for means the order policy knows of the change at once. Loss chart adds one cause at a time. Items at risk counts items with a 20% or higher chance of a stockout in some week, so it can rise while fill rate, which is weighted by units, holds. Whole range: no family filter.", "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))
PAGE = "p1forecast0000000001"


# ======================= S&OP decisions page =======================
PAGE = SOP_PAGE
sp = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
      "name": SOP_PAGE, "displayName": "5 S&OP decisions", "displayOption": "FitToPage", "height": 720, "width": 1280,
      "objects": {"background": [{"properties": {"color": col("#F7F7F7"), "transparency": d(0)}}]}}
os.makedirs(os.path.join(OUT, "pages", SOP_PAGE), exist_ok=True)
with open(os.path.join(OUT, "pages", SOP_PAGE, "page.json"), "w", encoding="utf-8") as f:
    json.dump(sp, f, indent=2)

write_visual("headline", "card", 24, 8, 1240, 62, 1, {"queryState": {"Values": {"projections": [mproj("Plan vs Run Rate %")]}}},
             {"labels": [{"properties": {"show": b(False)}}], "categoryLabels": [{"properties": {"show": b(False)}}]},
             container_objects(None, "#F7F7F7", 17, "Text SOP Headline", None, 11,
                               alt="S&OP decisions headline",
                               sub_text="Each decision is sized in units and weeks of supply, because the data holds no prices, costs or capacity. Orders and stock are simulated."))

def sop_tile(name, measure, title, sub, x, w, z, color, filt=None, sub_measure=None):
    objs = {"labels": [{"properties": {"fontSize": d(24), "color": col(color), "bold": b(True), "fontFamily": s("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": b(False)}}]}
    cont = container_objects(title, "#FFFFFF", 11, None, sub_measure, 9, alt=title, sub_text=None if sub_measure else sub)
    write_visual(name, "card", x, 76, w, 104, z, {"queryState": {"Values": {"projections": [mproj(measure)]}}}, objs, cont, filt)

sop_tile("tile_plan", "Plan vs Run Rate %", "Plan against recent sales", "12 week plan against the last 12 weeks", 24, 300, 10, BLUE)
sop_tile("tile_orders", "Orders vs Run Rate %", "Simulated orders against recent sales", "Base case orders, 95% target (simulated)", 336, 300, 11, ORANGE)
sop_tile("tile_list", "List Share of Lost Units", "Weekly list: share of expected lost units", None, 648, 300, 12, BLUE,
         [cat_filter("lst", "fact_list_coverage", "list", ["Queue plus stockout list (top 50)"])], "Text List Caption")
sop_tile("tile_lock", "Calendar Lock Saving", "Safety stock saved by an 8 week calendar lock", "Share of safety stock, ambient and hardlines", 960, 304, 13, BLUE,
         [cat_filter("lck", "fact_calendar_lock", "calendar_locked_weeks_ahead_text", ["8"])] if False else None)

# weekly plan against orders and run rate
wq = {"queryState": {"Category": {"projections": [cproj("dim_week", "week_start", "Week starting", True)]},
                     "Y": {"projections": [mproj("Plan Units", "Demand plan"), mproj("Simulated Orders", "Simulated orders"), mproj("Run Rate Line", "Recent run rate")]}},
      "sortDefinition": {"sort": [{"field": column_field("dim_week", "week_start"), "direction": "Ascending"}], "isDefaultSort": True}}
wo = {"legend": [{"properties": {"show": b(True), "position": s("Top"), "fontSize": d(10), "labelColor": col(SUB)}}],
      "categoryAxis": [{"properties": dict(axis_text(), axisType=s("Scalar"))}],
      "valueAxis": [{"properties": dict(axis_text(), start=d(4000000), gridlineShow=b(False), labelDisplayUnits=d(1000000))}],
      "dataPoint": [{"properties": {"fill": col(BLUE)}, "selector": {"metadata": "_Measures.Plan Units"}},
                    {"properties": {"fill": col(ORANGE)}, "selector": {"metadata": "_Measures.Simulated Orders"}},
                    {"properties": {"fill": col(TEAL)}, "selector": {"metadata": "_Measures.Run Rate Line"}}],
      "lineStyles": [{"properties": {"strokeWidth": d(2), "showMarker": b(False), "smooth": b(False)}},
                     {"properties": {"strokeWidth": d(3)}, "selector": {"metadata": "_Measures.Plan Units"}},
                     {"properties": {"strokeWidth": d(1.5), "lineStyle": s("dashed")}, "selector": {"metadata": "_Measures.Run Rate Line"}}]}
write_visual("plan_orders", "lineChart", 24, 188, 620, 232, 30, wq, wo,
             container_objects("Weekly plan and simulated orders against the run rate (millions)", "#FFFFFF", 12,
                               alt="Line chart of weekly demand plan, simulated orders and recent run rate"))

OPTS = ["97% for every item", "99% for every item", "Late deliveries halved", "No late deliveries",
        "Lead times 1 week longer, planned for", "Lead times 2 weeks longer, planned for"]
oq = {"queryState": {"Category": {"projections": [cproj("fact_asks", "option", "Option", True)]},
                     "Y": {"projections": [mproj("Extra Orders in Weeks of Supply", "Extra orders, weeks of supply")]}},
      "sortDefinition": {"sort": [{"field": measure_field("Extra Orders in Weeks of Supply"), "direction": "Descending"}], "isDefaultSort": True}}
oo = {"legend": [{"properties": {"show": b(False)}}],
      "categoryAxis": [{"properties": axis_text(10)}],
      "valueAxis": [{"properties": {"show": b(False), "start": d(0), "gridlineShow": b(False)}}],
      "labels": [{"properties": {"show": b(True), "fontSize": d(10), "color": col(TXT), "labelPosition": s("OutsideEnd")}}],
      "dataPoint": [{"properties": {"fill": col(BLUE)}}]}
write_visual("extra_orders", "clusteredBarChart", 656, 188, 608, 232, 31, oq, oo,
             container_objects("What each option asks of supply: extra orders over 12 weeks, in weeks of supply", "#FFFFFF", 12,
                               alt="Bar chart of extra order volume of each option in weeks of current supply"),
             [cat_filter("opts", "fact_asks", "option", OPTS)])

appr = [
 ("1  Keep the service target at 95% for every item. ", "99% holds 2.1 times the safety stock to win back 4 points of sales."),
 ("2  Pass every lead time change to the order policy the week it is known, and halve late deliveries. ", "Worth about 2 million units of safety stock."),
 ("3  Lock the promotion calendar 8 weeks ahead for promoted items. ", "Saves 0.55 million units of safety stock."),
 ("4  Give planners one weekly list of 130 items. ", "It covers 21% of expected lost units."),
 ("5  Check demand every week. ", "Each week of delay in noticing a 20% rise costs half a point of sales."),
]
paras = []
for h, rest in appr:
    paras.append({"textRuns": [{"value": h, "textStyle": {"fontSize": "11pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}},
                               {"value": rest, "textStyle": {"fontSize": "11pt", "color": SUB, "fontFamily": "Segoe UI"}}]})
write_visual("approvals", "textbox", 24, 428, 620, 242, 32, None, {"general": [{"properties": {"paragraphs": paras}}]},
             container_objects("Five approvals for this cycle (Phase 6 memo)", "#FFFFFF", 12, alt="The five decisions put to leadership"))

tq = {"queryState": {"Values": {"projections": [
    cproj("fact_asks", "option", "Option"), mproj("Option Lost Share %", "Demand lost"), mproj("Option Safety Stock", "Safety stock"),
    mproj("Extra Orders in Weeks of Supply", "Extra weeks")]}},
    "sortDefinition": {"sort": [{"field": measure_field("Option Lost Share %"), "direction": "Descending"}], "isDefaultSort": True}}
to = tbl_objects([("fact_asks.option", 260), ("_Measures.Option Lost Share %", 100), ("_Measures.Option Safety Stock", 110), ("_Measures.Extra Orders in Weeks of Supply", 90)], False)
write_visual("option_table", "tableEx", 656, 428, 608, 242, 33, tq, to,
             container_objects("Options compared: demand lost and stock held (simulated)", "#FFFFFF", 12, alt="Table of the options with demand lost, safety stock and extra orders"),
             [cat_filter("opts2", "fact_asks", "option", OPTS)])
write_visual("footnote", "textbox", 24, 676, 1240, 38, 40, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "Recommendations are from the Phase 6 memo for the cycle starting 14 August 2017 and are written text, so review them each cycle. Options run on the same 500 simulated futures per item, so compare options with each other. Weeks of supply uses the recent run rate of 5.86 million units a week. The data holds no capacity: extra orders are requirements to be tested with supply. Whole range: no family filter.", "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))
PAGE = "p1forecast0000000001"


# ======================= About page =======================
PAGE = ABOUT_PAGE
ap = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
      "name": ABOUT_PAGE, "displayName": "6 About and data limits", "displayOption": "FitToPage", "height": 720, "width": 1280,
      "objects": {"background": [{"properties": {"color": col("#F7F7F7"), "transparency": d(0)}}]}}
os.makedirs(os.path.join(OUT, "pages", ABOUT_PAGE), exist_ok=True)
with open(os.path.join(OUT, "pages", ABOUT_PAGE, "page.json"), "w", encoding="utf-8") as f:
    json.dump(ap, f, indent=2)

write_visual("title", "textbox", 24, 8, 1240, 56, 1, None,
             {"general": [{"properties": {"paragraphs": [
                 {"textRuns": [{"value": "What is real, what is simulated, and what the data cannot tell us", "textStyle": {"fontSize": "17pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}}]},
                 {"textRuns": [{"value": "Read this page before using any number for a decision. Corporacion Favorita grocery data, seen from a manufacturer selling to the chain: sales are sell out.", "textStyle": {"fontSize": "11pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))

def about_card(name, title, items, x, w, z):
    paras = []
    for h, rest in items:
        paras.append({"textRuns": [{"value": h + " ", "textStyle": {"fontSize": "10pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}},
                                   {"value": rest, "textStyle": {"fontSize": "10pt", "color": SUB, "fontFamily": "Segoe UI"}}]})
    write_visual(name, "textbox", x, 72, w, 224, z, None, {"general": [{"properties": {"paragraphs": paras}}]},
                 container_objects(title, "#FFFFFF", 12, alt=title))

about_card("how_to_read", "How to read the numbers", [
    ("Forecast.", "Units expected each week for the next 12 weeks from the champion model. Low and high mark the planning range."),
    ("Run rate.", "Average weekly units over the last 12 weeks on the same shelves, about 5.86 million. A size yardstick, not a capacity."),
    ("Backtest.", "The model forecast 8 past dates, scored against what then sold. Accuracy is 1 minus WAPE. Lean is bias, negative when low."),
    ("Fill rate and week of supply.", "Fill rate is the share of demand served from stock in the simulation. A week of supply is one week of run rate."),
], 24, 404, 10)
about_card("real_simulated", "Real and simulated", [
    ("Real.", "Sales history, forecasts and their errors, the promotion calendar and the promotion effect."),
    ("Simulated.", "Lead times, late deliveries, starting stock, stock on hand and orders. Every figure marked simulated rests on the assumptions in the table below."),
    ("Comparing.", "Scenarios and options all use the same 500 futures per item, so compare them with each other and not with real service levels."),
], 438, 404, 11)
about_card("not_in_data", "Not in the data, and what it limits", [
    ("Budget or target.", "No view of plan against target."),
    ("Prior cycle forecast.", "No forecast value added against last cycle."),
    ("Price, cost, margin.", "Asks are sized in units, and a lost unit is not valued."),
    ("Capacity, delivery records.", "Extra orders are requirements to test, late deliveries are assumed."),
    ("Unscored items.", "10.7% of forecast units, mostly items launched after May 2016, have no backtest accuracy."),
    ("Last year.", "Compared on the same items in every store. Growth includes new items."),
], 852, 412, 12)

aq = {"queryState": {"Values": {"projections": [cproj("fact_sim_assumptions", "assumption", "Assumption"), cproj("fact_sim_assumptions", "value", "Value"), cproj("fact_sim_assumptions", "meaning", "Meaning")]}}}
ao = tbl_objects([("fact_sim_assumptions.assumption", 250), ("fact_sim_assumptions.value", 300), ("fact_sim_assumptions.meaning", 640)], False)
write_visual("assumptions_title", "textbox", 24, 330, 900, 26, 45, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "Simulation assumptions: the simulated inputs behind stock, scenarios and asks", "textStyle": {"fontSize": "12pt", "fontWeight": "bold", "color": TXT, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#FFFFFF"))
write_visual("assumptions", "tableEx", 24, 298, 1240, 376, 20, aq, ao,
             container_objects(None, "#FFFFFF", 12, alt="Table of simulation assumptions"))
write_visual("footnote", "textbox", 24, 676, 1240, 38, 40, None,
             {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": "To refresh for the next cycle: run python -m src.powerbi_export, then Refresh in Power BI. The data folder is set in the DataFolder parameter. Scheduled refresh in the Power BI service needs a data gateway. The assumptions above are the single place where simulated inputs are defined.", "textStyle": {"fontSize": "9pt", "color": SUB, "fontFamily": "Segoe UI"}}]}]}}]},
             container_objects(None, "#F7F7F7"))
PAGE = "p1forecast0000000001"

# ---------- page.json ----------
page = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
    "name": PAGE,
    "displayName": "1 Forecast",
    "displayOption": "FitToPage",
    "height": 720,
    "width": 1280,
    "objects": {"background": [{"properties": {"color": col("#F7F7F7"), "transparency": d(0)}}]},
}
os.makedirs(os.path.join(OUT, "pages", PAGE), exist_ok=True)
with open(os.path.join(OUT, "pages", PAGE, "page.json"), "w", encoding="utf-8") as f:
    json.dump(page, f, indent=2)
with open(os.path.join(OUT, "pages", "pages.json"), "w", encoding="utf-8") as f:
    json.dump({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [PAGE, LOOK_PAGE, STOCK_PAGE, SCEN_PAGE, SOP_PAGE, ABOUT_PAGE, ITEM_PAGE, TIP_PAGE], "activePageName": PAGE}, f, indent=2)
print("built", OUT)
