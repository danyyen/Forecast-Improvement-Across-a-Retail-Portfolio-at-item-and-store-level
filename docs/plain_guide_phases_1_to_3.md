# How this project works, step by step

A guide to phases 1, 2 and 3 in plain words. It follows the order the work was done, uses real rows from the data as examples, and shows how each piece feeds the next. Read it from the top once. After that, use the headings to find the piece you need.

## 0. The job in one sentence

A demand planner answers one question again and again: how many of each product will each store sell over the coming weeks, and how sure am I?

Everything in this project serves that question. To see why it is hard, picture a chain of 54 corner shops. A clerk in each shop writes a line in a notebook every time something sells. After four and a half years there are 125 million lines. The planner has to read those notebooks and say how many tins of tuna the shop on Main Street will sell in the week of 4 September.

Three things make it hard. The notebooks have gaps and mistakes. There are 174,595 shelves to guess for, far too many to think about one at a time. And a guess is only useful if you know how wrong it tends to be.

The three phases answer three questions a careful shopkeeper would ask.

| Phase | The shopkeeper's question | What gets made |
|---|---|---|
| 1 | Can I trust my notebooks? | A clean weekly record of sales |
| 2 | Which products deserve my attention, and what is each one like? | A label on every product and every shelf |
| 3 | How do I guess the coming weeks, and how do I know my guessing method is any good? | A 12 week forecast with a range |

![Seven files become one forecast in three steps](../reports/figures/guide_01_how_it_connects.png)

The picture is the map for the whole guide. Grey boxes are raw files. Light blue boxes are tables this project made. Each dark blue box is what one phase hands to the next.

## 1. The raw material

### 1.1 What a file is

A file here is a table. Each row is one thing, such as one sale. Each column is one fact about it, such as the date. Seven tables came with the project.

### 1.2 The seven files

| File | What one row is | Rows | Used for |
|---|---|---|---|
| Daily sales | One product, in one store, on one day, with units sold and a promotion flag | 125,497,040 | The heart of everything |
| Stores | One store: city, state, type, cluster | 54 | Phase 3 |
| Items | One product: category, class, perishable or not | 4,100 | Phases 2 and 3 |
| Holidays and events | One holiday or event, with where it applies | 350 | Phase 3 |
| Promotion plan (the "test" file) | One product, store and day in the 16 days after the history, with the promotion flag | 3,370,464 | Phase 3 |
| Customer transactions | One store and one day, with the number of customers | 83,488 | Checked once in Phase 1 |
| Oil price | One day, with the oil price | 1,218 | Not used |

An eighth file, the sample submission, only shows the format a competition wanted answers in. This project does not use it.

The promotion plan file has a story. The data came from a public forecasting competition. The organisers kept the real sales for the last two weeks secret, and published only the promotion flags for those days. So there are no answers to check against. That is why Phase 3 tests forecasts by hiding the recent past from itself.

### 1.3 One row of the sales file

This is a real row.

| id | date | store | item | units sold | on promotion |
|---|---|---|---|---|---|
| 123168842 | 2017-07-24 | 44 | 364606 | 69 | no |

Store 44 sold 69 units of item 364606 on Monday 24 July 2017. Four quirks matter.

* **There is no row when nothing sold.** The file holds 125 million rows, and not one of them has zero units. A missing row could mean no demand, a closed store, or a product that was not on the shelf.
* **Units can be kilos.** About 6.5% of rows hold fractions, such as 1.5 kilos of cheese.
* **A negative number is a return.** There are 7,795 of them.
* **The promotion flag is blank before April 2014.** Blank means nobody recorded it, so those years say nothing about promotions.

### 1.4 What merging means

A merge (also called a join) matches rows from two tables using a code they share.

The sales row says "store 44". The store list says "store 44 is in Quito, in the state of Pichincha, and is a type A store". Match the two on the store number, and the sales row now knows where it happened. Match on item number, and it knows the product's category. Match on date, and it knows whether that day was a holiday.

Three codes do all the matching in this project: the store number, the item number and the date.

### 1.5 Where files were matched

Phase 1 stands on the sales file alone. No other file is merged into the weekly history. Everything after that matches tables like this.

| Step | The two tables | Matched on |
|---|---|---|
| Phase 2 | Weekly history and the item list, to add category and perishable | Item number |
| Phase 2 | Weekly history and the daily sales file, to read promotion runs | Store, item and date |
| Phase 2 | Item level labels and the series table, to give every shelf its item's labels | Item number |
| Phase 3 | Series labels and the store list, to add city, state, type and cluster | Store number |
| Phase 3 | Series labels and the item list, to add category and class | Item number |
| Phase 3 | Holiday list and a calendar of weeks. National holidays match on date. Local ones match on a store's city, and regional ones on its state | Date, city, state |
| Phase 3 | The last two days of the sales file stacked under the promotion plan, to give the next two weeks of promotions | Store, item and date |

Oil prices were never merged. Customer transactions were looked at once by hand, to confirm that the days a store sold nothing also had no customers. Neither is a model input.

### 1.6 How big, and which dates

| Fact | Value |
|---|---|
| Sales lines | 125,497,040 |
| Dates | 1 January 2013 to 15 August 2017 |
| Stores | 54, in 16 states |
| Items that sold | 4,036, in 33 categories |
| Units sold | 1.07 billion |
| Shelves (one item in one store) | 174,595 |

After cleaning, the models learn from a window of 114 weeks, from the week of 8 June 2015 to the week of 7 August 2017. Section 2.3 explains why they ignore the older history.

## 2. Phase 1: can I trust the notebooks?

### 2.1 Make it quick to read

The sales file is 4.7 GB as a plain text file. Reading it takes half a minute every time you ask it a question. The first step converts it once into a compact format called Parquet (347 MB) and uses a fast tool called DuckDB to ask questions of it. Nothing is changed. Row counts match exactly, 125,497,040 in and 125,497,040 out.

Think of it as moving a pile of loose papers into a filing cabinet with labelled drawers.

### 2.2 Count in weeks, Monday to Sunday

Daily sales are noisy. A shelf can sell 109 on Saturday and 60 on Wednesday. Planners decide in weeks, so the 125 million daily lines are added up into weeks.

Here are seven real days for item 364606 in store 44.

| Mon | Tue | Wed | Thu | Fri | Sat | Sun | Week total |
|---|---|---|---|---|---|---|---|
| 69 | 69 | 60 | 89 | 65 | 109 | 82 | **543** |

That total becomes one row in the weekly table. The history starts at a Tuesday and ends on a Tuesday, so the half week at each end is dropped, because a half week looks like a sales crash. That leaves 240 whole weeks, from the week of 7 January 2013 to the week of 7 August 2017. The week of 7 August 2017 is the last complete week. It is the starting point for every forecast.

### 2.3 A blank is not always a zero

This is the most important idea in Phase 1. The notebook has no line when nothing sold, so a missing line has to be explained before anyone counts it as zero sales. There are four different reasons.

**Reason 1: the store was closed or not reporting.** Store 18 reported nothing for 15 weeks in late 2016. Here is item 364606 there.

| Week | Store status | Units |
|---|---|---|
| 1 Aug 2016 | ok | 138 |
| 8 Aug 2016 | ok | 96 |
| 15 Aug 2016 | closed or missing | unknown |
| 22 Aug 2016 | closed or missing | unknown |
| 29 Aug 2016 | closed or missing | unknown |

Customers still wanted the item. The notebook was blank, and the customer traffic file is empty on those days too. Those weeks are marked **unknown**. If they were counted as zero, a model would learn that stores randomly collapse. Six stores had gaps like this, from 3 to 15 weeks.

Christmas Day and New Year's Day are different. Most stores close on those two days every year, and the project finds them from the data (fewer than half of the live stores reported). They are planned closures and do not make a week unknown.

**Reason 2: the product did not exist yet, or no longer exists.** A product launched in March has no sales in January, and that is no reason to write zeros for January. The project fills zeros only from a product's first sale until its last sale, or until the end of the history when it is still selling. If a shelf has had no sale in the last 8 weeks, the product counts as stopped, and the weeks after its last sale stay empty. 20,050 shelves are stopped.

**Reason 3: the data lost a block of products.** This was the biggest surprise. On four occasions before June 2015, about 730 well established products showed no sales in any store for the same stretch of weeks (3, 12, 4 and 21 weeks, 40 in total). Produce, drinks and home care were the main groups. A normal week has 2% to 4% of regular products missing. In those weeks it was 23% to 28%. A grocery chain does not stop selling hundreds of staples everywhere at once, so the data failed, and those weeks are also marked unknown.

![A quarter of the product range disappeared from the sales data, four times](../reports/figures/p1_01_missing_items.png)

This is why the models learn from June 2015 on. From that week the data is complete.

**Reason 4: it really was zero.** Once a store was open and reporting, and the product was on the range, a week with no sale is a true zero. 10.2% of the usable weeks are true zeros.

Ask yourself: every time a number is missing, which of these four reasons is it?

### 2.4 Spikes

A few weeks hold absurd numbers. In the week of 18 April 2016, two days after the earthquake that hit Ecuador, store 20 sold 45,202 units of one item that normally sells about 400 a week.

| Week | Units sold |
|---|---|
| 28 Mar 2016 | 333 |
| 4 Apr 2016 | 377 |
| 11 Apr 2016 | 435 |
| **18 Apr 2016** | **45,202** |
| 25 Apr 2016 | 473 |
| 2 May 2016 | 425 |

No forecast should try to repeat that week. The rule caps a week when it is above 500 units and more than 20 times the item's normal busy week. The week is capped at 496, and the original 45,202 stays in its own column. 283 weeks were capped, 0.07% of all units.

A second set of spikes recurs each December at stores 35 and 26, which looks like big corporate gift orders. A planner would handle those through a customer order, outside the statistical forecast.

### 2.5 Returns and promotions

Returns (negative lines) go into their own column, so demand means gross sales. The promotion flag is trusted only from April 2014, the first week where it was recorded.

### 2.6 The weekly table

Everything above ends in one table. One row is one shelf in one week. It has 27,048,606 rows. Here is the row for the week of 24 July 2017.

| Column | Value | What it means |
|---|---|---|
| week_start | 2017-07-24 | The Monday of the week |
| store_nbr, item_nbr | 44, 364606 | Which shelf |
| store_week_status | ok | The store reported on every day it should |
| item_feed_gap | False | The product was not lost from the data |
| units_raw | 543 | What the notebook says |
| units | 543 | What the models learn from. It is blank when the week is unknown, and capped when it was a spike |
| sale_days | 7 | Days with a sale |
| promo_days | 0 | Days on promotion |

The totals tie out exactly. 1,070,018,345 units in the daily file become 1,070,018,345 units in the weekly table.

### 2.7 How cleaning is checked

A set of small tests protects each rule. Each test builds a tiny fake shop where the right answer is known, such as one store that goes dark for a week, one product that vanishes with a crowd of others, and one product with a six week off season on its own. The test then checks that the rule treats each case correctly. The test suite has caught real mistakes along the way. For example, a first version of the spike rule hid its own spikes in short series, and a first version of the missing items rule blanked genuine zeros.

### 2.8 What Phase 1 taught us about the business

| Finding | Why a planner cares |
|---|---|
| Volume grew 9% last year, all of it from new items and new stores. The original range sold 2.4% less | A forecast that extends the total trend overforecasts every product already on the shelf. Growth belongs in the plan as launches and store openings |
| Weekends are the busiest days (Sunday up 28%, Saturday up 18%) and Thursday is the quietest (down 20%) | Replenishment and staffing follow the week, not the average |
| The first five days of a month sell 8% to 21% more than an average day | A pay cycle. The week that holds the 1st of a month moves a day or two each year, so "same week last year" lands on the wrong week |
| December moves a few categories hard. Frozen foods sell three times a normal month, and liquor 1.7 times | Season risk sits in a few categories |
| School supplies peak in April and May on the coast and in August and September in the highlands | One national season would blur two real ones |
| Promotions can only be studied from April 2014. They grew from about 1% to about 12% of sales | Uplift work starts there |

### 2.9 What Phase 1 hands over

Phase 1 hands over one table, the weekly history. Every later phase reads it.

## 3. Phase 2: which products deserve my attention?

### 3.1 Two views, the item and the shelf

* An **item** is a product across the whole chain, such as item 364606 in all 54 stores.
* A **series** (a shelf) is one item in one store, such as item 364606 in store 44.

Item 364606 is 54 series. In all there are 4,035 items and 174,595 series. A planner owns items and talks to the account about them. A computer forecasts shelves, because nobody can look at 174,595 of them. So each question below is asked twice, once for the item and once for the shelf.

All of Phase 2 is measured on the last 52 weeks, up to the week of 7 August 2017. A planner cares about how a product behaves now.

### 3.2 How important is it? (ABC)

Rank the items by how many units they sell in a year. Add them up from the top.

* **A**: the items that together make the first 80% of units.
* **B**: the next 15%.
* **C**: the last 5%.

Here 1,658 items (43%) are A, 1,081 (28%) are B and 1,157 (30%) are C. The few big sellers carry most of the volume. The item that crosses the 80% line counts as A.

Limit: the ranking uses units because the data holds no prices. A bottle of water and a bottle of olive oil count the same. A planner who ranks by sales value would get a different A list, and the project can rerun the day a price exists.

### 3.3 How steady is it? (XYZ)

Take two shops that both sell 100 units a week on average. Shop one sells 95, 105, 98, 102. Shop two sells 0, 200, 10, 190. The average is the same and the difference is huge. The coefficient of variation (CV) measures that difference: how big the typical swing is, compared with the average.

* **X**: a typical swing under half the average (CV up to 0.5). Steady.
* **Y**: a swing between half and the whole average (CV up to 1.0).
* **Z**: a swing bigger than the average. Moody.

I kept the usual cut offs, so the letters mean the same to any planner. Item 364606 has a CV of 0.16. It is an X.

### 3.4 What kind of demand is it? (four kinds)

Think about buses. Two questions describe a bus route. How often does a bus come? And how full is it when it comes? The same two questions describe a shelf. How often does it sell, and how even are the sale sizes?

| Kind | The bus | The shelf | Series | Share of series | Share of units |
|---|---|---|---|---|---|
| Steady | Every ten minutes, always a normal crowd | Sells nearly every week, in similar amounts | 104,280 | 60% | 80% |
| Variable | Every ten minutes, sometimes packed | Sells nearly every week, amounts swing | 21,738 | 12% | 12% |
| Occasional | Once an hour, normal crowd | Skips many weeks, amounts similar | 11,814 | 7% | 2% |
| Lumpy | Rarely, and sometimes a football team gets on | Skips many weeks, amounts swing | 7,269 | 4% | 1% |

"Often" means a sale in roughly three of every four weeks or more. "Even" means the swing in sale sizes is under about 70% of the average size. These are the standard cut offs for this classification, and I did not tune them to the data.

![The four kinds of demand](../reports/figures/p2_01_four_kinds_of_demand.png)

The kind matters because the right forecasting tool depends on it. A bus that comes every ten minutes can be predicted from its recent history. A bus that comes once a year cannot, and a better formula will not fix that.

### 3.5 Does it have a season?

Take an item's average sales for each month. Do it for June 2015 to May 2016, then for June 2016 to May 2017, leaving out the weeks after the earthquake. Ask two questions. Do the two yearly shapes look alike? And is the swing big enough to matter? If both are yes, the item is strongly seasonal.

Only 215 of 2,988 judged items are strongly seasonal, and 143 of them peak in December. 1,047 items could not be judged, because they are recent or sit among the items the data lost before mid 2015. They are treated as not seasonal until two clean years exist.

An earlier try used a fancier method and called 99% of items seasonal. With only two years of data it fits almost any wiggle, so I dropped it.

### 3.6 How often is it on promotion?

For each shelf, count the share of selling days flagged as on promotion. None means zero. Light means under 10%. Moderate means under 30%. Heavy means 30% or more. Also look at how the promotion comes. A **sustained** run lasts 7 days or more. Otherwise it is a **short deal**. Last year 12% of selling days were promoted. 57% of promoted shelves used runs and 43% used short deals, clustered on Wednesdays and Fridays.

A first look says a typical shelf sells 1.9 times as much in a week with four or more promoted days as in a week with none. That is a raw ratio and it overstates the real effect, because promotions are placed in busy periods and on items that already sell well. Phase 4 measures it properly.

### 3.7 Is it new, established or stopped?

* **New**: under 26 weeks on the range. Half a year is the shortest time in which a level can be estimated.
* **Established**: 26 weeks or more.
* **Stopped**: no sale in the last 8 weeks.

145,220 shelves are established, 9,325 are new and 20,050 are stopped.

### 3.8 Who owns the number? (treatments)

A hospital sorts patients the moment they arrive. Some need a doctor now, some can be seen by a nurse, and some only need to be told to go home and rest. The project sorts items the same way, using five rules in order. The first rule that matches wins.

| Order | Rule in words | Treatment | Items | Share of units |
|---|---|---|---|---|
| 1 | No store still sells it | Retire review | 139 | 0% |
| 2 | Under 26 weeks on the range | New item watch | 117 | 2% |
| 3 | An A item that swings (not X), or is heavily promoted, or has a strong season | Planner owned | 393 | 19% |
| 4 | Any other A or B item | Automated, exceptions reviewed | 2,299 | 74% |
| 5 | Everything else (C items) | Fully automated | 1,087 | 5% |

393 items, 10% of the range, carry 19% of the volume and need a human brain. The planner owns the forecast, agrees promotions with the account and reviews the item weekly. 74% of the volume runs on a computer forecast and a planner sees only the items the system flags. The slow tail runs untouched. A planner's attention is the scarcest resource in the building, and this sorting spends it where it pays.

![Share of items and units by planning treatment](../reports/figures/p2_05_planner_treatment.png)

Item 364606 is a good example. It is an A item (about 835,000 units a year), an X (steady), lightly promoted, with a mild season and a December peak. None of the planner owned rules applies, so it is "Automated, exceptions reviewed".

### 3.9 What Phase 2 hands over

Two tables. One row per item with its labels, and one row per shelf with its labels, including the kind of demand and the treatment of its item. Phase 3 reads both.

## 4. Phase 3: how do I guess, and how do I know the guess is good?

### 4.1 What a forecast is

A forecast is a guess with a range around it. The project forecasts every shelf for the next 12 weeks, starting from the week of 14 August 2017. That is 148,677 shelves, and 12 weeks each.

### 4.2 What we know in advance

Some things are known weeks ahead. The calendar is the main one. The project builds a weekly calendar from the holiday file and from simple date rules.

* Paydays: how many of the first five days of the month, and the last two, fall in the week.
* Closure days (25 December and 1 January).
* National holidays and events, such as Christmas Eve. The holiday list handles awkward cases, for example a holiday moved to another day. In 2017 the New Year holiday was transferred from 1 January to 2 January, and the list says so.
* Christmas week, and how many weeks remain until it.
* Holidays that apply only to a store's city or state.

The second thing known in advance is the **promotion plan**. The account agrees promotions about two weeks ahead, and the test file holds exactly that: the promotion flags for the 16 days after the history. For the first two forecast weeks the plan is used. Beyond that it is unknown, and the models are told it is unknown, so a blank is never assumed to mean "no promotion".

### 4.3 How to score a guess

Two numbers carry everything. Here are made up numbers to see how they work. A forecast says 100, 100, 100 and the shop sells 120, 80, 100.

* **Error (WAPE).** Add up how far off each week was, 20 + 20 + 0 = 40. Divide by what really sold, 300. The error is 13%. In words, the forecast was off by 13 units for every 100 sold.
* **Lean (bias).** Add up the forecasts, 300, and subtract what sold, 300. The lean is 0%. The misses cancel.

Now take a second forecaster who says 90 every week, in a shop that sells 100 every week. Her error is 10%, and her lean is 10% low, in every single week. A forecast that is low week after week builds empty shelves, and one that is high builds stock in the back room. So lean is always shown next to error, and a method that leans 5% or more in one direction is not allowed to win.

Both numbers are weighted by volume, so a big seller counts for more than a slow seller, which matches how a stocking plan works.

**Why WAPE and not MAPE.** MAPE takes each week's miss as a share of that week's own sales and averages the percentages. A shelf that sells 2 and is forecast 4 is a 100% miss, and it counts as much as a 100% miss on a shelf that sells 1,000. MAPE has no answer at all for a week with zero sales, which is 6% of the tested weeks and almost a third of the lumpy ones. It also rewards a low forecast. Cutting our model's forecast by 20% makes MAPE look 10 points better, while the error gets worse and the forecast leans 22% low, which builds stockouts. WAPE adds all the misses and divides by all the sales, so it follows units, as a stocking plan does. On our data both measures rank the eight methods in the same order. The choice protects against a bad incentive and a blind spot, and the decision log (D30) has the numbers.

**Forecast accuracy** is 100% minus the error. One item across the account is 80% accurate, and one item in one store is 67%.

### What the error numbers mean here

For one item in one store in one week the best method here is off by 33 units for every 100 sold. Add the stores of an item together and the error is 20 for every 100. Stores average each other out. A manufacturer plans an item across the whole account, so the item level number is the planning number, and the store level number is for dividing stock between stores.

### 4.4 A fair test: the rolling backtest

Anyone can build a method that looks good on data it has already seen. A fair test works like an exam taken with an old question paper. Cover the answers, guess, then uncover and mark.

The project does this at eight past dates, four weeks apart, from 31 October 2016 to 15 May 2017. At each date:

1. Pretend today is that date. Hide everything after it.
2. Let each method forecast the next 12 weeks, using only what was known that day.
3. Reveal what really happened and score the guess.

That gives 2.3 million scored weeks per method. The eight dates cover Christmas, paydays and ordinary months.

Two rules keep the test honest.

* **No peeking.** If a method sees the answers, even by accident, it looks better than it is. A test scrambles every sales value and every promotion flag after the forecast date and checks that no model input changes. The test was proved by planting a deliberate leak and watching it fail.
* **Only series a planner would really have forecast.** A shelf joins the test on a date if it had at least 52 weeks of history then, nearly every week observed, and a sale in the last 8 weeks. Judging by data up to that date means a shelf that stops selling later is still included. Choosing shelves that were still alive at the end would flatter every method.

The test set is 650 whole items (300 A, 200 B and 150 C items) with every store that sells them, 25,426 shelves in all, and the results are weighted back to the whole range. History before June 2015 is not used, so every shelf is judged on the same footing.

![The date ranges used](../reports/figures/dp_05_dates_used.png)

### 4.5 The ladder of methods

The project starts with the simplest guesses and climbs. Every step has to earn its place. Think of guessing tomorrow's weather.

| Step | The weather version | In sales | Error for one item in one store |
|---|---|---|---|
| Repeat last week | Same as today | Next weeks look like this week | 43.2% |
| Same week last year | Same as this day last year | Next weeks look like the same weeks a year ago | 46.6% |
| 13 week average | The average of the last 13 days | The average of the last 13 weeks | 37.1% |
| Average with calendar adjustment | Same, after taking out the weekend effect and putting it back | The 13 week average, with paydays and holidays taken out and put back in the weeks ahead | 36.5% |
| Smoothing methods (SES, ETS, Theta) | A weighted average that can also follow a trend | Weights recent weeks more | 39.1% to 41.6% |
| Croston | A method for items that sell now and then | Guesses how often it sells and how much | 36.0% |
| ARIMA | A statistical model of how weeks relate to earlier weeks | A heavy model | 35.0% on a 300 shelf slice, against 35.1% for the calendar average |
| Machine learning | A student who has worked through a very large pile of old examples | One model learned from every shelf at once | 33.0% |

![Error by method](../reports/figures/p3_01_method_ladder.png)

Three lessons from the ladder.

**A plain average beats last year's week and the fancy statistical models.** The reason is chance. How many units one product sells in one store in one week is mostly luck. A single week from last year carries that week's luck into the forecast on top of this year's. An average of 13 weeks cancels most of the luck. A better formula cannot remove luck. It can only avoid adding noise of its own, and trend methods such as ETS chase the noise.

**Heavy methods cost a lot and give nothing over an average.** One forecast for 1,000 shelves takes under a second for an average, 11 seconds for ETS, 37 for Theta and 430 for ARIMA, 39 times ETS. Seasonal Holt Winters needs two full years of history. It produced forecasts for only half of the shelves and dates, and scored 48.7% where it ran.

**Machine learning is better, by 3.5 points of error.** It removes 10% of the store level error and 15% of the item level error, at all eight dates.

### 4.6 How the machine learning model works

Picture a student working through a huge pile of old exercises. Each exercise reads: "standing at this week, here is what you knew, so what happened h weeks later?" The exercises are drawn from every shelf in the chain, and the student learns patterns such as "when sales spike last week they usually fall back" or "the week that holds the 1st of the month runs higher".

What it is shown for each exercise falls into four groups.

* **History:** the last four weeks, averages over 4, 8, 13 and 26 weeks, how much sales swing, how often the shelf sells zero, last year's matching weeks.
* **The shelf:** the product's category, the store's type and cluster, and whether the product is perishable.
* **The calendar:** the pay cycle days, holidays, Christmas week and local holidays.
* **The promotion plan:** promoted days in the target week (known for two weeks), and the promotion share over the last 13 weeks.

**Exactly what was fitted.** The method is gradient boosted decision trees, from the LightGBM library (version 4.6.0). A decision tree asks a chain of yes or no questions about a shelf, such as "did it sell more than its usual level last week?" and "is it Christmas week?", and ends at a number. Boosting builds 250 small trees one after another, and each new tree is trained to fix what the earlier trees still got wrong. The forecast is the sum of the trees. There is one model for all shelves and for all 12 weeks ahead, and the weeks ahead is one of the inputs. XGBoost (version 2.1.4) is a second library built on the same idea, used only as a cross check. No neural networks or deep learning were tried.

It was added in three steps so you can see where the gain comes from. History alone gives 34.3%. The calendar takes it to 33.4% and the promotion plan to 33.0%. A different tool (XGBoost) with the same inputs gives 33.8%, so the finding does not hang on one library.

![Machine learning in three steps](../reports/figures/p3_02_ml_steps.png)

The biggest part of the gain comes from learning across all shelves at once. A shelf with 26 weeks of history can borrow what the model learned from thousands of shelves like it.

### 4.7 How the winner is chosen

For each kind of demand (steady, variable, occasional, lumpy) the project picks a champion with two rules.

* A complicated method has to beat a simpler one by more than a point of error. Complexity costs something every cycle: more to maintain, harder to explain, more that can break.
* A method that leans 5% or more in one direction cannot win.

One model won all four kinds. The occasional kind shows why the second rule exists. A method for slow sellers, TSB, scored 52.7% and the model scored 55.3%. TSB leans 8% low, and a forecast that leans 8% low builds stockouts, so it was disqualified.

| Kind of demand | Model error | Calendar average error | Model lean |
|---|---|---|---|
| Steady (87% of tested volume) | 28.9% | 30.6% | 2.9% low |
| Variable | 58.4% | 79.6% | 4.2% low |
| Occasional | 55.3% | 55.5% | 1.6% low |
| Lumpy | 91.9% | 115.9% | 3.5% high |

Lumpy items are wrong by about as much as they sell, and no method changes that. A product that sells in a few big orders a year cannot be forecast one store and one week at a time. It needs a minimum and maximum stocking rule and a forecast at item level.

![Error by kind of demand](../reports/figures/p3_05_error_by_kind.png)

### 4.8 The range around the guess

Each forecast comes with a low and a high. The project measures how far off past forecasts of the same kind were, and uses the 10th and 90th percentile of those misses. About 8 outcomes in 10 should land inside. The range is set on the first five test dates and judged on the last three, which it had not seen. 82% of outcomes landed inside, against a target of 80%.

For a steady shelf the range for weeks 1 to 4 reaches about 57% of a normal week's sales below the forecast and the same above it. That width is the honest answer to "how sure am I?" for one store and one week. It is also the raw material for safety stock in Phase 5.

### 4.9 The forecast itself

Here is the real forecast for item 364606 in store 44.

| Week starting | Forecast | Low | High |
|---|---|---|---|
| 14 Aug 2017 | 535 | 214 | 855 |
| 21 Aug 2017 | 535 | 214 | 855 |
| 28 Aug 2017 | 604 | 282 | 924 |
| 4 Sep 2017 | 601 | 280 | 921 |
| 11 Sep 2017 | 552 | 229 | 914 |
| 2 Oct 2017 | 641 | 318 | 1,003 |
| 30 Oct 2017 | 649 | 326 | 1,016 |

(Seven of the twelve weeks are shown.) The weeks that hold the start of a month, 28 August, 2 October and 30 October, run higher. That is the pay cycle the model learned from the history. The last eight weeks of real sales averaged about 573.

Across the range the forecast is 68 million units over 12 weeks, 6% above the same weeks last year and 4% below the last 12 weeks.

### 4.10 Where the forecast is weak

* **Christmas.** There is only one Christmas in the clean window, and no model can learn a season from one example. In Christmas week, same week last year was the best rule. Forecasts that reach into December need a planner's check against last year.
* **New items.** With under 26 weeks of history a shelf gets only a flat recent average, marked low confidence. 8,726 shelves are in that group.
* **Lean.** The model leans about 3% low on average. 120 items (3% of items, 7% of volume) are forecast too low by more than 10% at six or more of the eight dates. They go on a list for a planner.
* **5,248 shelves** have too many blank weeks, and **620** have under four weeks of history, so they get no forecast.

### 4.11 What Phase 3 hands over

A forecast for every shelf with a range and a method label, a rolled up forecast for each item, a list of items that lean, and the accuracy tables behind every number.

## 5. One shelf's journey

Item 364606 in store 44, from the first notebook line to a forecast.

1. **Daily sales.** On 24 July 2017, a row says 69 units. Six more rows cover the rest of the week.
2. **Phase 1.** The seven days add up to a weekly row, 543 units. The store was open and reporting, the item was not lost from the data and the week is not a spike, so it is a usable week.
3. **Phase 2, the item.** The item sells in all 54 stores. It is an A item, steady (X), lightly promoted and mildly seasonal, and it runs on automation with exceptions reviewed.
4. **Phase 2, the shelf.** Store 44 sells it every week in similar amounts, so the shelf is a steady series.
5. **Phase 3, the calendar and plan.** The model knows the holidays, the pay cycle and the promotion plan for the next two weeks.
6. **Phase 3, the test.** The same model forecast shelves like this one at eight past dates and scored 28.9% error for steady shelves.
7. **Phase 3, the forecast.** The shelf gets 535 units for the week of 14 August with a range of 214 to 855.
8. **Rolled up.** The 54 store forecasts add up to an item forecast, and the item gets its own range, set from past misses at item level.

## 6. The chain of tables

| Step | Reads | Makes | Code |
|---|---|---|---|
| Convert | The raw files | Compact copies | `src/ingest.py` |
| Weekly history | Daily sales | `weekly_demand`, `store_week_status`, `pair_summary` | `src/build_weekly.py` |
| Segments | Weekly history, items, daily sales | `segments_item`, `segments_series` | `src/segment.py` |
| Forecast data | Segments, weekly history, stores, items, holidays | The series by week matrix and the calendar | `src/forecast_data.py` |
| Promotion plan | Daily sales and the test file | Promoted days per shelf for the next two weeks | `src/forecast_promo_plan.py` |
| Methods | The matrix and the calendar | Forecasts from each method | `src/forecast_models.py` |
| Backtest | All of the above | Scores for every method at eight dates | `src/backtest.py` |
| Champions and ranges | Backtest scores | The chosen method and the planning ranges | `src/champions.py`, `src/intervals.py` |
| Production forecast | The champion and the ranges | `forecast_next12.parquet` and `forecast_item_next12.csv` | `src/forecast_next.py` |
| Profile | All the tables | The summary tables in `outputs/profile` | `src/data_profile.py` |

Every arrow points forward. No later step changes an earlier table, so any step can be rerun on its own.

## 7. How to think like a demand planner

1. **Ask what a blank means.** Zero, unknown, not launched, stopped, or lost? Each has a different answer.
2. **Compare like with like.** Compare the same window, the same stores and the same items before you call anything growth.
3. **Find where growth really comes from.** The base, new products or new stores each need a different plan.
4. **Spend attention where it pays.** About 10% of items carry the judgement calls. The rest should run on rules.
5. **Beat the simple method first.** A 13 week average is the benchmark. A complicated method has to earn its keep by more than a point, and it must not lean.
6. **Read error and lean together.** Error says how far off. Lean says which way, which is where stockouts and overstock come from.
7. **Plan at the level where you decide.** The item across the account for planning, the store for allocation.
8. **Never peek.** Test on dates the method could not see.
9. **Give a range, not a number.** A planner who says "535, and anywhere from 214 to 855 would not surprise me" can set stock. A planner who says "535" cannot.
10. **Say what you assumed.** No prices were assumed. Units are a mix of counts and kilos. Oil was not used. Say so out loud.

A planner's week with these outputs looks like this.

* Open the list of items that lean and the series with blank weeks. Fix the data or the forecast.
* Open the planner owned items. Check the promotions agreed with the account and the planning range.
* Check the new item watch list.
* Look at the next 12 weeks against last year and against the last 12 weeks.
* Use the planning ranges to set stock levels (Phase 5).
* Record every override and track whether it helped (Phase 4).

## 8. Check yourself

1. A store has no sales rows for three weeks. Is the demand zero? *No. The weeks are unknown until you know why. A dark store is unknown, and a real zero needs an open, reporting store.*
2. Volume grew 9%. What do you check before extending that trend? *Where the growth came from. Here it all came from new items and new stores, so the original range was flat to down.*
3. Why does a 13 week average beat last year's week? *One week carries its own luck, and an average of 13 weeks cancels most of it.*
4. A forecast is off by 10% and leans 8% low every week. What happens? *Stockouts build, because the forecast is low in the same direction week after week.*
5. Why hide the recent past when testing? *To avoid peeking. A method that sees the answers looks better than it is.*
6. Why was TSB not the champion for occasional demand, when it scored better? *It leans 8% low, which breaks the 5% lean limit.*
7. Which items need a stocking rule rather than trust in a store week forecast? *Lumpy and occasional items. They are wrong by about as much as they sell.*
8. Why is the item level error (20%) lower than the store level error (33%)? *The stores average each other out when you add them up.*

## 9. Glossary

* **Accuracy.** 100% minus the error (WAPE). An error of 20% is an accuracy of 80%.
* **ABC.** Ranking of items by importance. A carries the first 80% of units, B the next 15%, C the last 5%.
* **Backtest.** Forecasting from a past date and scoring against what really happened.
* **Bias or lean.** Which way a forecast tends to miss. Low builds stockouts and high builds stock.
* **Champion.** The method chosen for a kind of demand.
* **CV (coefficient of variation).** How big the typical swing is compared with the average.
* **Demand.** What customers want. Sales are what the shop recorded, which can differ when a shelf was empty or a store was closed.
* **Forecast.** A guess about future demand, with a range.
* **Horizon.** How many weeks ahead a forecast looks. Here 12.
* **Item.** A product across the whole chain. Also called a SKU.
* **Join or merge.** Matching rows from two tables with a shared code.
* **Leakage or peeking.** Letting a method see information from after the date it is forecasting from.
* **Lumpy.** A shelf that sells rarely and in swinging amounts.
* **MAPE.** Each week's miss as a share of that week's own sales, averaged. It cannot score a zero week and it rewards low forecasts, so the project uses WAPE.
* **Outlier or spike.** A week far above anything normal for that shelf.
* **Parquet.** A compact file format for big tables.
* **Planning range.** The low and high end around a forecast, from past misses.
* **Run rate.** Units per week, scaled to a year.
* **Sell out.** What shoppers buy at the retailer's shelf. Sell in is what the manufacturer ships to the retailer.
* **Seasonality.** A pattern in the year that repeats.
* **Segment.** A group of items or shelves that behave alike.
* **Series.** One item in one store, also called a shelf in this guide.
* **Treatment.** Who owns the forecast for an item: a planner, a planner with exceptions reviewed, or automation.
* **WAPE.** Total miss in units divided by total units sold.
* **XYZ.** Ranking of items by steadiness. X is steady, Z is moody.

## 10. Where things live

| Folder | What is in it |
|---|---|
| `data/raw_data` | The raw files as downloaded |
| `data/interim` | Compact copies of the raw files |
| `data/processed` | The weekly history, segments, backtest results and the forecast |
| `src` | The code for each step |
| `tests` | Small tests with known answers for each rule |
| `walkthroughs` | Cell by cell scripts that show the question, the query and the chart |
| `reports` | One written report per phase, and the figures |
| `docs` | The decision log, the chart style guide and this guide |
| `outputs` | Audit logs, planner lists and the profile tables |

To rebuild everything, run `python -m src.ingest`, `python -m src.build_weekly`, `python -m src.segment`, the backtest stages, `python -m src.champions`, `python -m src.forecast_next` and `python -m src.data_profile`, then `python -m pytest`. The README lists the order.

For the full reasoning behind each rule, read `docs/decision_log.md`. Each entry says what was chosen, what the alternative was and what it costs.
