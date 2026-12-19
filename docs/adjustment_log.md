# The planner adjustment log

A planning tool writes one row each time a planner changes a statistical forecast. The data in this project holds no such changes, so the log is empty and every result about overrides in this project is simulated. The structure is ready, and `src/adjustment_log.py` scores a real log the day one exists.

The empty template is `outputs/planner/adjustment_log_template.csv`.

## One row is one change to one week

| Column | Type | Meaning |
|---|---|---|
| `adjustment_id` | text | A unique id for the change. |
| `logged_at` | timestamp | When the planner made the change. |
| `planner` | text | An id for the planner, so results can be read by person without names. |
| `item_nbr` | integer | The item changed. |
| `store_nbr` | integer, optional | The store. Leave empty when the change is at item level, across the account. |
| `week_start` | date | The Monday of the week changed. |
| `statistical_forecast` | units | The system forecast at the moment of the change. |
| `adjusted_forecast` | units | The forecast after the change. |
| `reason_code` | text | One of `promotion`, `new_item`, `supply`, `market_news`, `correction`, `other`. |
| `queue_rank` | integer, optional | The item's rank on the planner queue that week, if it came from the queue. |
| `note` | text, optional | What the planner knew that the model did not. |

## Checks before scoring

`validate` returns a list of problems. It flags a duplicate id, an unknown reason code, a negative forecast, a row where the adjusted forecast equals the statistical one, a week that does not start on a Monday, and a missing item.

## How the log is scored

`score_rows` joins each change to what actually sold. A row with no store is scored against the item's units added up over stores. For each change it records the error before, the error after, the units of error removed, and whether the change moved toward what sold.

`summarise` reports, by reason code or by planner:

* overrides, the number of changes
* hit rate, the share that moved toward what sold
* WAPE before and after, over the overridden series weeks
* value added in points, the drop in WAPE (negative means the overrides made the forecast worse)
* the share of changes that made the error larger

Value added is the last layer of the forecast value added ladder: the planner.

## Reading it with the simulation

The simulation in `src/planner_sim.py` says how often an override must move the right way to pay (about 60% for a 10% change and 73% for a 20% change in promoted weeks 1 and 2). Once real rows exist, the hit rate from `summarise` can be set beside those break even points.
