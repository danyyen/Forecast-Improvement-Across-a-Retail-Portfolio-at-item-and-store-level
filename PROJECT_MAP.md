# Where everything lives

This page is a map of the project folder. If you have just opened it and wonder what a folder is for, start here. For the story of the project and its findings, read `README.md`.

A quick way to hold it all in your head: the project takes raw sales records, cleans them, studies them, predicts the next 12 weeks, works out how much stock to hold, and ends with advice for leadership. The folders follow that order. Things go in on the left (data), get worked on in the middle (src), and come out on the right (outputs, reports, powerbi).

```
Project No Retreat No Surrender
├── data/            the sales records, raw and cleaned
├── src/             the code that does the work
├── tests/           checks that the code gives the right answer
├── walkthroughs/    step by step scripts that show the work
├── outputs/         result tables saved as CSV files
├── reports/         written findings, charts, the case study
├── powerbi/         tables and instructions for the dashboard
├── docs/            decisions, guides and reference notes
├── README.md        the project summary
├── data description.md   what each raw data file contains
├── requirements.txt      the Python packages to install
└── pytest.ini            settings for the checks
```

## data

The sales records the whole project rests on. They come from a public grocery sales set from an Ecuadorian chain. The raw file alone is 4.7 GB, so none of this folder is uploaded to GitHub. Anyone can rebuild it by following the steps in `data/README.md`.

| Folder | What it holds | Why it exists |
|---|---|---|
| `data/zip_file/` | The original downloads, compressed | The untouched starting point. If anything goes wrong, you start again from here |
| `data/raw_data/` | The same eight files unpacked as CSV: daily sales, stores, items, transactions, oil prices, holidays, a test file that carries the promotion plan for the next two weeks, and a sample submission | The code reads these. They are never edited, so the original numbers can always be checked |
| `data/interim/` | The same files converted to Parquet, a format that is much smaller and faster to read | The sales file is too big to work with comfortably as a CSV. This is the same data in a quicker form, nothing changed |
| `data/processed/` | The cleaned weekly history, the item and shelf groupings, the 12 week forecast and the forecast tests | The cleaned, finished versions that every later step uses. Rebuilding them takes a few commands |

Inside `data/processed/` there is a `backtest/` folder. It holds the results of testing each forecasting method on past dates, plus the saved ranges and settings around each forecast. It is kept apart because it is a working area for the forecast tests and a reader would rarely need to open it.

## src

Short for source. This is the code, one file for one job, written so that each step can be run on its own. The names say what each does.

| Group | Files | What they do |
|---|---|---|
| Getting the data ready | `ingest.py`, `build_weekly.py`, `config.py`, `data_profile.py` | Convert the files, add daily sales into weeks, clean them, and count what is missing or odd |
| Understanding the range | `segment.py` | Groups items by how big, how steady and how seasonal they are |
| Forecasting | `forecast_models.py`, `forecast_data.py`, `backtest.py`, `backtest_full.py`, `backtest_analysis.py`, `champions.py`, `forecast_next.py`, `intervals.py`, `metrics.py`, `metric_check.py`, `forecast_scores.py`, `strict_validation.py` | Build the methods, test them on past dates, pick the winner, forecast the next 12 weeks and add a low and high range |
| Promotions | `promo_uplift.py`, `promo_split.py`, `forecast_promo_plan.py`, `forecast_value.py`, `plan_visibility.py`, `planner_queue.py`, `planner_sim.py`, `adjustment_log.py` | Measure how much a promotion adds, split the forecast, rank the items a planner should check, and test when a manual change helps |
| Stock | `safety_stock.py`, `calendar_value.py`, `inventory_inputs.py`, `inventory_sim.py`, `order_rules.py` | Work out safety stock, simulate 12 weeks of orders and deliveries, and test what if cases |
| Decisions and sharing | `sop_options.py`, `sop_sensitivity.py`, `sop_breakeven.py`, `powerbi_export.py`, `proof_pack.py` | Size the options for leadership, prepare the dashboard tables, gather the charts for each question |
| Drawing | `viz.py` | The shared chart style, so every chart looks like it belongs to the same set |

Code is kept in separate files and not in one long script so that a change in one place does not break another, and so a reader can open only the part they care about.

## tests

One test file for most code files. A test gives the code a tiny made up dataset where the right answer is already known, and checks that the code gets it. For example, one test plants a known promotion lift in invented data and checks that the method finds it. They are the reason the numbers in the reports can be trusted. Run them all with `python -m pytest`.

## walkthroughs

Thirteen scripts, numbered in the order the work was done. Each one asks a question, shows the query that answers it, and draws the chart. They are meant to be read and run one block at a time in VS Code. If you want to see how a chart in a report was made, the matching walkthrough is the place to look.

## outputs

The result tables, saved as CSV so anyone can open them in Excel or load them into Power BI. They are grouped by the phase that produced them.

| Folder | What it holds | Why it exists |
|---|---|---|
| `outputs/` (loose files) | Item segments, the 12 week forecast by item, the forecast accuracy by item, and the logs of cleaning changes | The main early results, kept at the top because they are used the most |
| `outputs/profile/` | Facts about the data and the forecast tests: what is missing, which dates are used, how each method scored | Lets a reviewer check the data quality and the method scores without running anything |
| `outputs/promo/` | How much promotions lift sales, how accurate each forecast layer is, the split of the next two weeks | Evidence for the promotion questions |
| `outputs/planner/` | The ranked list of items a planner should check, the empty log for manual changes, and the simulation of when a change pays | Evidence for the question of which items need a person |
| `outputs/inventory/` | Safety stock factors, the stock plan by item and week, stockout risk, and the scenario results | Evidence for the stock questions |
| `outputs/sop/` | The five options for leadership sized in units, supply against the recent run rate, and planner list coverage | Evidence for the decision memo |

## reports

The written results and the charts that go with them.

| Item | What it holds |
|---|---|
| `phase1_data_understanding.md` to `phase5_inventory.md` | One report per phase, each with its findings and a chart under every finding |
| `phase6_sop_decision_memo.md` | The decision memo for leadership: five asks, each with options, a recommendation and an owner |
| `data_profile_and_scope.md` | A note on the first questions a reviewer asks: how clean the data is, which dates, stores and items are used, and which kind of series gets which forecast |
| `figures/` | Every chart as a PNG. The file names start with the phase, for example `p5_01` is the first chart of phase 5. |
| `proof_by_question/` | One folder per business question, with its charts and a short page giving the answer. This is the quickest way to see that each question has an answer |
| `case_study/` | The 6 slide presentation, and the script that builds it |

## powerbi

What you need to build the dashboard in Power BI. A dashboard file cannot be made by code, so this folder holds the parts and the instructions.

| Item | What it holds |
|---|---|
| `powerbi/data/` | 29 clean tables ready to load, built from the results above. Small ones describe things (items, categories, weeks) and the rest hold the numbers |
| `powerbi/README.md` | How to load them, how they connect, the measures to type in with the value each should show, and what goes on each of the five pages |

The tables are rebuilt with `python -m src.powerbi_export`. That script also checks that every item, category and week matches across tables, so the dashboard filters work.

## docs

Notes about how and why the project was done, as opposed to what it found.

| File | What it holds |
|---|---|
| `decision_log.md` | Every choice that changed a number, with the options that were set aside and the reason. Numbered D1 onward |
| `chart_style_guide.md` | The rules every chart follows: one message per chart, a headline, one blue against grey, a source line |
| `adjustment_log.md` | The layout of the table a planning tool would fill whenever someone changes a forecast by hand |
| `sop_framework.md` | How the monthly planning meeting would run, who does what, and what is checked weekly |
| `plain_guide_phases_1_to_3.md`, `plain_guide_phase_4.md`, `plain_guide_phases_5_to_7.md` | The project explained step by step in everyday words, with a reading of each chart |
| `limitations_register.md` | Every limit of the project once, with its size, what the tests show and the real record that would remove it |
| `glossary.md` | Every technical term in plain words, with where it comes from and where the project uses it |
| `how_the_phases_connect.md` | The chain from raw sales to the decision memo, and what each phase hands to the next |

If you are new, the plain guides are the best place to begin.

## Files in the main folder

| File | What it is |
|---|---|
| `README.md` | The summary: recommendations, evidence, why it matters, method, data, limits and future work |
| `PROJECT_MAP.md` | This page |
| `data description.md` | What each raw data file contains and what each column means |
| `requirements.txt` | The Python packages needed. Install them with `pip install -r requirements.txt` |
| `pytest.ini` | Settings for the test runner |
| `.gitignore` | Tells Git not to upload the big data files or temporary files, since the code rebuilds them |

One hidden folder also sits here and can be ignored. `.claude/` holds settings for the coding assistant used in VS Code. The test runner also creates scratch folders (`.pytest_cache/`, `__pycache__/`) each time it runs, and they are safe to delete.

## How the folders work together

1. The files in `data/raw_data/` are turned into the cleaned history in `data/processed/` by code in `src/`.
2. More code in `src/` reads that history and writes result tables to `outputs/` and charts to `reports/figures/`.
3. The reports in `reports/` quote those results. The `walkthroughs/` show how each chart was drawn.
4. `tests/` checks the code along the way.
5. `src/powerbi_export.py` copies the results into `powerbi/data/`, and `src/proof_pack.py` copies the charts into `reports/proof_by_question/`.

Anything in `data/interim/`, `data/processed/`, `outputs/` and the charts can be deleted and rebuilt by running the code. The code, the tests and the written documents are the parts that cannot be rebuilt, so look after those.
