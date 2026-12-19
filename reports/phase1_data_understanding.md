# Phase 1: What the sales history can and cannot tell us

## Read this first

**The question.** Before forecasting anything, can we trust the sales records we have, and what do they say about how this chain sells?

**Who it is for.** Anyone starting a demand planning project: a planner, an analyst, or a leader from another function who wants to know what the data can support. No forecasting background is needed.

**What to read before it.** Nothing. This is the first phase. Words in italics are explained in `docs/glossary.md`.

**What it hands to the next phase.** One cleaned table of weekly sales, with every doubtful week flagged. Phase 2 sorts the items in that table, Phase 3 forecasts from it, and every later phase rests on it.

**Where this sits.** Phase 1 (this one) → Phase 2, segmentation → Phase 3, forecasting → Phase 4, promotions → Phase 5, inventory → Phase 6, the decision memo. `docs/how_the_phases_connect.md` shows how they link.

## What the data is

Daily sales for an Ecuadorian grocery chain: 54 stores and 4,036 items, from 1 January 2013 to 15 August 2017. That is 125.5 million sales lines and 1.07 billion units. A *unit* is one counted sale of an item. The data holds no prices, so every figure in this project is in units.

The project takes the view of a *CPG manufacturer*, a company that makes the products on the shelf. The chain is one *key account*, a large customer with its own team, and its sales are *sell out*, meaning what shoppers bought from the shop. Phase 5 turns this sell out forecast into the shipments a manufacturer would plan.

Everything below can be reproduced with `python -m src.ingest`, `python -m src.build_weekly` and the cells in `walkthroughs/01_data_understanding.py`. The first command converts the 4.7 GB sales file into a compact format called *Parquet*, and the second adds the daily lines into weeks and cleans them.

## Why this phase exists

A forecast learns from history. If the history has holes that look like zero sales, the forecast learns that products stop selling. Phase 1 finds the holes, decides what each one is, and marks it, so that later phases do not learn from mistakes in the records.

One rule runs through the whole phase. **A missing sale is not the same as a zero.** The records hold no line when nothing sold, so a blank could mean the store was closed, the product was not yet on the range, the data lost it, or nothing really sold. Each case needs a different treatment.

## Six findings that change how we forecast

**1. A quarter of the product range disappears from the sales data, four times, before June 2015.**
On four occasions between February 2014 and May 2015, roughly 730 established items showed no sales in any store for the same stretch of weeks (3, 12, 4 and 21 weeks, 40 in total). Produce, beverages and home care are the main categories. In a normal week 2% to 4% of regularly sold items are absent. In those weeks it was 23% to 28%.

A grocery chain does not stop selling hundreds of staples in every store at once, so these weeks are a gap in the data, which this project calls a *feed gap*. They are treated as unknown. If they were read as zero demand, every model would learn that produce collapses for months at a time.

![Share of regularly sold items missing by week](figures/p1_01_missing_items.png)

A related point: 647 items first appear in the single week of 30 December 2013, 241 of them produce. A first sale date in this extract cannot be used as a product launch date.

*What it means for a planner:* use the history from June 2015 onward to learn how sales behave, because that is where the records are complete.

**2. Volume grew 9% last year, and all of the growth came from new items and new stores.**
In the 12 months to August 2017 the chain sold 308 million units against 283 million the year before. The stores and items that were already trading in August 2015 sold 2.4% less. New items in existing stores added 28 million units and new stores added 3 million.

![Growth bridge for the last two clean years](figures/p1_02_growth_bridge.png)

*What it means for a planner:* a forecast that extends the total trend will overforecast every item already on the shelf. Range extensions and store openings are decisions the business makes, so they belong in the forecast as planned events.

**3. Six stores were dark for 3 to 15 weeks, and seven stores opened after 2014 began.**
Store 18 reported nothing for 15 weeks in late 2016. The transactions file, which counts customer visits, is empty on those days too, so no other source holds the missing sales. Those weeks are marked missing. Christmas Day and New Year's Day are planned closures, found from the data (fewer than half of the stores reported), and do not count as outages.

![Store outages](figures/p1_03_dark_stores.png)

*What it means for a planner:* a store that goes quiet is not a store whose customers vanished. The weeks are unknown, and a model should skip them and not learn from them.

**4. Promotions can only be studied from April 2014.**
The promotion flag is blank on every line before April 2014. Blank means not recorded. From April 2014 the share of sales on promotion grew from about 1% to about 12%, with a peak above 16% in December 2016. Promotion analysis in Phase 4 starts in April 2014, and the lift measured early in that window rests on a small, lightly promoted base.

![Share of sales on promotion](figures/p1_04_promotions.png)

**5. Demand follows a calendar rhythm that a yearly seasonal pattern will miss.**
Sunday sells 28% and Saturday 18% above an average day. Thursday sells about 20% below, in every year, and nothing in this data explains it. The first five days of a month run 8% to 21% above an average day, which looks like a pay cycle.

In weekly terms the week that holds the 1st of the month sits about 6 index points above other weeks. An *index* here compares a week with a normal week, where 100 is normal. That week moves by a day or two each year, so "same week last year" can land on the wrong week. Phase 3 tests how much that costs.

Christmas is the yearly peak (index 126, 112 and 129 in 2014, 2015 and 2016). The April 2016 earthquake produced a one week spike (index 140). It is not seasonal, and it is kept out of the category and regional profiles.

![Sales by weekday](figures/p1_05_weekdays.png)

![Sales by day of the month](figures/p1_06_month_cycle.png)

*What it means for a planner:* the calendar is known in advance, so paydays, holidays and Christmas go into every forecast as known inputs.

**6. Seasonality depends on the category and the region.**
The eight biggest categories stay within about 15% of normal in every month. A few smaller categories carry the December risk: frozen foods run at three times a normal month, liquor and wine at 1.7 times, and the second grocery class at 1.6 times. School and office supplies sell on two calendars. About 54% of coastal volume lands in April and May, and about 61% of highland volume in August and September.

![December against a normal month, by category](figures/p1_07_december_categories.png)

![School supplies, coast and highlands](figures/p1_08_school_supplies.png)

A single national seasonal profile averages two seasons into one blurry one. Forecasting at store level and adding up avoids that.

## What was changed in the data, and how much

Raw units are never overwritten. Each treatment adds a flag, and the original number stays beside the cleaned one, so any change can be checked or undone.

| Treatment | Store item weeks | Units in those weeks | Share of all units |
|---|---|---|---|
| Store dark, or the store's opening week, blanked | 160,236 | 0.94 million | 0.09% |
| Items missing from the data, blanked (includes one buffer week each side) | 1,017,872 | 7.74 million | 0.72% |
| One off spikes, capped at the item's normal busy week | 283 | 0.73 million removed | 0.07% |

A *store item week* is one item in one store for one week, the unit of the weekly table. The history holds 27.0 million of them. 4.4% are blanked by the first two treatments, and 10.2% of the remaining usable weeks are true zeros, meaning the store was open, the item was on the range and nothing sold. Returns are 7,795 lines in 125 million and are kept in their own column, so demand means gross sales.

The spike rule flags a week that is above 500 units and more than 20 times the larger of the item's usual busy week and its busiest neighbouring week. The biggest cuts cluster in the week of the April 2016 earthquake. A second cluster appears in the second week of December at stores 35 and 26, in 2014, 2015 and 2016 alike, which looks like recurring corporate or institutional gift orders. Those belong in a customer order process outside the statistical baseline.

Every change is listed in `outputs/anomaly_log.csv`, and every gap week in `outputs/feed_gap_log.csv`.

## Questions for the business

The data cannot answer these, and they would be the first questions in a real engagement.

* Why do about 650 produce, beverage and home care items disappear in blocks of weeks before mid 2015? A system migration, a category that moved between data sources, or a supplier arrangement would each point to a different fix.
* Was the 30 December 2013 wave a range launch or a change in what the extract captures?
* What were the store outages: renovations, closures or reporting failures? A renovation reopens with a new baseline and a reporting failure does not.
* Why is Thursday the weakest day in every year?
* Are the December bulk orders at stores 35 and 26 known accounts that someone already plans for?

## Limits of this history

* Inventory, stockouts, supplier lead times, prices and costs are not in the data. Phase 5 simulates lead times and stock on hand and labels them as simulated.
* There is no row for a zero sale, so a day with no sale cannot be told apart from a stockout. The project does not treat it as one.
* The extract may omit items that were delisted before 2017, so earlier years may understate what the range really was.
* The range covers many suppliers. For a manufacturer's view the whole range is treated as one portfolio sold through this account, which is a simplification.
* Oil prices, holidays and transactions are available. Oil is a weak driver for a weekly grocery forecast and will be tested before it is used.

## What this means for the next phases

* History for forecasting starts where coverage is complete. Items and stores with a clean record from June 2015 get full models. Items that only have the older, patchy history are modelled from whatever clean weeks they have.
* A "new item" is defined by weeks of clean history on file. The first sale date plays no part.
* Calendar effects (weekday mix, month start, Christmas, local holidays) go into every model as known inputs, since the calendar is known in advance.
* The first benchmarks to beat are simple rules, including same week last year. Phase 3 tests how much that rule loses on month start weeks.
* Forecasts are made at store and item level and added up, because regional calendars differ.

## How this connects

| Comes in | Goes out | Used by |
|---|---|---|
| Eight raw files in `data/raw_data/` | The weekly history, `data/processed/weekly_demand.parquet`, with 27,048,606 rows | Phase 2 sorts the items. Phase 3 trains and tests forecasts |
| | The change logs `outputs/anomaly_log.csv` and `outputs/feed_gap_log.csv` | Anyone auditing what was altered |
| | The finding that promotions start in April 2014 | Phase 4 starts its promotion study there |
| | The finding that stock, prices and lead times are absent | Phase 5 simulates lead times and stock, and labels them `sim_` |
