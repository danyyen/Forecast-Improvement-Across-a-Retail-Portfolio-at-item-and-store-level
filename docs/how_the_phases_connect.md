# How the phases connect

The project answers eight business questions. It does so in six working phases, plus a dashboard spec and a case study. Each phase takes what the one before produced and adds one thing. This page shows the chain, so you can see why the order is what it is and where to look when a number needs tracing back.

Words you do not know are explained in `docs/glossary.md`.

## The chain in one picture

```
Raw daily sales (125 million lines)
   │  Phase 1: clean, add into weeks, flag what is unknown
   ▼
Weekly history (27 million rows)
   │  Phase 2: sort items by size, steadiness, kind of demand, season
   ▼
Labelled items and shelves
   │  Phase 3: forecast 12 weeks ahead, test on the past, add a range
   ▼
Forecast with a low and high end
   │  Phase 4: split out promotions, rank the items a planner should check
   ▼
Forecast, promotion effect, planner queue
   │  Phase 5: turn the forecast into stock, simulate orders and deliveries
   ▼
Safety stock, stockout risk, scenarios
   │  Phase 6: size options for leadership, write the decision memo
   ▼
Five asks for the S&OP meeting
   │  Phase 7: put the results in a dashboard   Phase 8: the case study
   ▼
Something people can use and read
```

## What each phase hands to the next

| Phase | Question it answers | Main thing it produces | Why the next phase needs it |
|---|---|---|---|
| 1. Data understanding | Can we trust the history, and what does it say? | The cleaned weekly table, plus a log of every change | A forecast learns from history. Holes that look like zeros would teach it the wrong thing |
| 2. Segmentation | Which products deserve a planner's attention? | Labels for every item and shelf: ABC, XYZ, kind of demand, season, planning treatment | The right forecasting method depends on the kind of demand, and a planner's time must go where it pays |
| 3. Forecasting | What will we sell, and how wrong might we be? | A 12 week forecast with ranges, tested on 8 past dates | Stock decisions need both the guess and the size of its error |
| 4. Promotions | How much do promotions add, and which items need a person? | Promotion lift, a split of the next two weeks, a ranked queue of 100 items | Promoted weeks are where the forecast leans low, so Phase 5 must hold more stock there |
| 5. Inventory | Where will we run out, and how much safety stock is right? | Safety stock, stockout risk by item, seven scenarios | Leadership needs the cost of each choice in units before it can decide |
| 6. S&OP memo | What should leadership approve this cycle? | Five ranked asks with numbers, owners and a recommendation | This is the answer the earlier phases were building toward |
| 7. Power BI | How do people explore the results themselves? | 29 tables and a build spec for a five page dashboard | Lets a planner filter by category or item without asking an analyst |
| 8. Case study | How do we explain it in six slides? | A deck and a README that open with the recommendations | Carries the story to people who will not read the reports |

## Which business question each phase answers

| Question | Answered mainly in |
|---|---|
| What should we sell over the next 4 to 12 weeks? | Phase 3, with the first two weeks split in Phase 4 |
| Which items are consistently underforecast? | Phase 3 (items that lean) and Phase 4 (promoted weeks) |
| How much extra demand do promotions create? | Phase 4 |
| Which items need a planner? | Phase 4 (the queue), with Phase 5 (the stockout list) |
| Where will we run out of stock? | Phase 5 |
| How much safety stock should we carry? | Phase 5 |
| What if demand rises 20% or lead times lengthen? | Phase 5 (scenarios), sized further in Phase 6 |
| What should leadership approve this cycle? | Phase 6 |

The charts for each question are collected in `reports/proof_by_question/`.

## Threads that run through every phase

* **Units, not money.** The data holds no prices or costs, so every result is in units, weeks of cover or points of demand. Nothing is priced.
* **Real and simulated are kept apart.** Demand, forecast errors and the promotion calendar are real. Lead times, late deliveries, starting stock and planner hit rates are simulated, and any column starting with `sim_` says so.
* **Nothing original is overwritten.** Cleaning adds flags. The raw number stays beside the cleaned one.
* **Every change that moves a number is logged** in `docs/decision_log.md`, with the options set aside and the reason.
* **Each rule is tested** on small invented data where the right answer is known (`tests/`).

## Where a finding in one phase changed another

These show why the order matters.

* Phase 1 found that the promotion flag exists only from April 2014 and that product data goes missing before June 2015. That set the history window for Phases 2 to 4.
* Phase 3 found that the forecast leans low in promoted weeks. Phase 4 measured how much, and Phase 5 raised safety stock for promoted windows because of it.
* Phase 4 found that the forecast sees promotions only two weeks ahead. Phase 5 and Phase 6 priced what a longer calendar would be worth in stock.
* Phase 5 found that late deliveries cause nearly half of the simulated lost sales. Phase 6 made delivery reliability one of the five asks.
