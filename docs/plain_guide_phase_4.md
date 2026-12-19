# Phase 4 in plain words: promotions

A guide to Phase 4 for someone who has read `docs/plain_guide_phases_1_to_3.md`. It follows the order the work was done, gives the reason behind every decision, and explains each chart: what it shows, how to read it and why it was drawn that way. Read it from the top once. After that, use the headings to find the piece you need.

## 0. The job in one sentence

A demand planner who sees a promotion on the calendar asks two things: how many extra units will it sell, and how far can I trust next week's forecast?

Picture the shop on Main Street. Tuna normally sells 100 tins a week. The account has agreed a promotion on tuna for next week. If the planner orders for 100, the shelf is empty by Wednesday. If the planner orders for 300, tins are left over for months. The right number sits somewhere between, and Phase 4 is the work of finding where.

Phase 3 produced a forecast for every shelf. Phase 4 asks three further questions about it.

| Step | The shopkeeper's question | What gets made |
|---|---|---|
| 1 | What counts as a promotion, and how do I compare fairly? | Two measuring rules |
| 2 | How much extra does a promotion sell? | Lift tables and four charts |
| 3 | Of next week's forecast, how much is normal demand and how much is the promotion? | A split of the next two weeks |
| 4 | Which layers of the forecasting setup earn their keep, and where does it still miss? | A ladder of accuracy and four charts |
| 4b | What would knowing the promotion calendar earlier be worth? | A table of what changes and one chart |
| 5 | Which items does a planner look at first, and when does an override pay? | A queue, an adjustment log and a simulation |

The written Phase 4 report (step 6) is `reports/phase4_promotions.md`. It puts a chart under every finding. Section 10 lists what is open.

A word on who decided what. At each fork I laid out the options with a recommendation and a reason, and you chose. Those choices are in `docs/decision_log.md` as decisions D31 to D39. Small settings that nobody needed to argue about, such as which shelves are included, were set by me and written down as D33 so they can be challenged.

## 1. Words to know first

| Word | Plain meaning |
|---|---|
| Shelf | One item in one store. There are 174,595 of them. |
| Promoted day | A day the sales file flags as on promotion. |
| Light week | A week with 1 to 3 promoted days. |
| Heavy week | A week with 4 to 7 promoted days. |
| Normal week | A week with no promoted day. |
| Baseline | What a shelf would sell in a week with no promotion. It cannot be seen directly, so every method in this phase estimates it. |
| Lift (uplift) | How far a promoted week sits above the baseline, in percent. A lift of 57% means 157 units where the baseline is 100. |
| Promotion effect | The extra units a promotion adds. Baseline plus promotion effect equals the forecast. |
| Accuracy | 100% minus WAPE, the planner's usual score. Higher is better. |
| Lean | Whether a forecast sits above or below what sold, on average. "5% low" means the forecast was 5 units short for every 100 sold. |
| Daily seller | A shelf that sells on 6 or 7 days of the week in at least 85% of its weeks. |
| Forecast value added | The accuracy a layer of the forecasting setup gains over the layer before it. |

## 2. What the data already said about promotions

Phases 1 and 2 left four facts that shaped every choice here.

* **The promotion flag exists only from April 2014.** All the work here uses the clean window, 8 June 2015 to the week of 7 August 2017, which is 114 weeks.
* **Promotions come as runs and short deals.** 57% of promoted series use runs of 7 days or more and 43% use short deals. They cluster on Wednesdays and Fridays.
* **Promotions are staggered across stores.** An item that is promoted in a given week is on promotion in about 44% of its stores. So other stores give a natural comparison for the week. Promoted weeks also hold the 1st of a month 22.2% of the time against 22.9% for other weeks, so promotions are not timed to paydays.
* **Produce is flagged as promoted in 78% of its shelf weeks.** There are almost no normal produce weeks to compare against. This returns in section 4.

One more fact is a limit. The data holds no prices, costs or trade spend. So every answer is in units and percent. How much a promotion earns or costs is a question this project cannot answer, and it says so.

## 3. Step 1: decide how to measure

### 3.1 The problem

To say a promotion added 50 units, you need to know what the shelf would have sold without it. That world never happened, so nobody can look at it. Every method here builds a stand in for it and then checks the stand in against another one.

### 3.2 Three options, and the choice

| Option | In plain words | Verdict |
|---|---|---|
| Shelf regression with a before and after check | Compare each promoted week with the same shelf's normal level, after allowing for weeks that were busy for every shelf. Then check it with a simple comparison for single promotions. | Chosen |
| Before and after only | Compare each promotion with the weeks just before it. Easy to explain, but noisy. Only about 25,000 promotion starts qualify, and the first week of a promotion is often a part week. | Kept as the check |
| Model counterfactual only | Ask the Phase 3 model what it would forecast without the promotion. It links straight to the forecast, but the model learned from promoted weeks, so its baseline can already carry some lift. | Saved for step 3 |

You chose the first. The reason is that it uses every shelf with enough promotions, handles promotions placed in busy weeks, and still has a version a person can audit one promotion at a time.

How the regression thinks. Each shelf has its own usual level. Each week has a mood shared by every shelf, such as payday or Christmas. A promoted week's sales are the shelf's level, plus the week's mood, plus the promotion's lift. Take the level and the mood away and what remains is the lift. The numbers are worked on a log scale, so a lift reads as a percent.

Why the week's mood matters. Suppose promotions tended to land in the busiest weeks. A method that ignored the mood would give the promotion credit for demand that was coming anyway. The test file checks this on invented shelves where the true lift is planted. With promotions placed in busy weeks, the careless method overstates the lift and the careful method recovers the planted value. These checks live in `tests/test_promo_uplift.py`.

The before and after check works like this. For each heavy promotion, take the 4 most recent normal weeks before it (looking back at most 8 weeks, and needing all four) and average them. Compare the first promoted week with that average. A planner can do this on a single shelf with a calculator.

### 3.3 Light and heavy (D32)

The sales file says how many days in a week were promoted. Three ways to use that were on the table: one flag for any promoted day, a separate lift for each number of days, or two levels. You chose two levels, 1 to 3 days and 4 to 7 days. A one day offer and a full week deal behave differently, and a flag would mix them. A separate lift for each day count would give a thin sample for the 6 and 7 day groups and a busier chart. Two levels also match the classes already used in Phase 2.

### 3.4 Which shelves, and the dip (D33)

These were my defaults, set because they are small and can be challenged.

* **Which shelves.** Established ones (26 weeks or more of history), with at least 80 usable weeks of the 114, at least 20 normal weeks, and an average of at least 3 units a week. Below that a log scale mostly measures noise. The earthquake weeks of April and May 2016 are left out. This gives 100,579 shelves and 10.6 million shelf weeks.
* **The dip.** Two extra terms mark the week before a heavy promotion starts and the week after one ends. Shoppers sometimes hold off before a promotion and stock up during it, so the weeks around it can look low. Without these terms that dip would be mistaken for normal demand and the lift would look too large.
* **How sure.** Every lift comes with a 95% range. The errors are counted by shelf, because the weeks of one shelf resemble each other, and treating them as independent would make the range look tighter than it is.

## 4. Step 2: measure the lift

### 4.1 The first answer, and why it was not trusted

The first full run gave a lift of 102% for a heavy week and 81% for a light week, with a 16% dip in the week after. That looked big. A planner who used it would roughly double the order for every heavy promotion. A number that large deserved a second look before it went on a slide.

### 4.2 The check that changed the answer

I split the shelves by how often they sell on 6 or 7 days of the week.

| Shelf sells on 6 or 7 days in | Shelves | Share of units | Heavy week lift | Light week lift | Week after |
|---|---|---|---|---|---|
| Under 30% of weeks (few days) | 31,108 | 7.2% | 200% | 113% | down 15% |
| 30 to 60% (some days) | 21,308 | 10.5% | 140% | 121% | down 21% |
| 60 to 85% (most days) | 20,180 | 18.2% | 98% | 61% | down 9% |
| 85% or more (daily sellers) | 27,983 | 64.1% | 57% | 15% | up 5% |

The 102% was an average of two different kinds of shelf. The reason is availability. A shelf that sells on a few days a week might be empty, poorly placed or not stocked on its normal days. A promotion brings stock and a display, so sales jump partly because the product is finally there. The sales file has no stock levels, so that part cannot be separated out and the data cannot prove it. A daily seller is on the shelf almost every day, so its lift is closest to a real change in demand. Daily sellers are 28% of shelves and 64% of units, which is where a planner's money is.

You chose between three options here (D34):

* **Four bands, with the headline on daily sellers.** Chosen. The slower bands stay in every chart, labelled as lifts that include stocking.
* **Daily sellers only.** One clean set of numbers, but 72% of shelves would have no lift at all.
* **All shelves, one number.** The simplest chart, and one a director could pick apart.

### 4.3 What daily sellers show

On daily sellers a heavy week lifts sales by about 57% and a light week by about 15%. The week before a promotion is about 1% below normal and the week after is about 5% above. There is no dip to plan around.

A round number example, for illustration only. A daily seller that normally sells 100 units a week sells about 157 in a heavy week, about 115 in a light week and about 105 in the week after.

Across all daily sellers, promotions add about 4.7% to the units sold, after the weeks around them are counted.

### 4.4 The two methods agree

For the first week of a heavy promotion on daily sellers, the regression gives 48% and the before and after check gives 43% on average. The typical single promotion, the median, is 33%, and 22% of promotions show no lift at all. That last number is worth remembering. A promotion is a bet, and about one in five does nothing on the shelf.

The first heavy week lifts about 48% and the later weeks of the same run about 61%. A promotion that starts part way through a week has fewer promoted days in its first week, which explains the gap.

### 4.5 Categories and kinds of demand

On daily sellers, heavy week lifts by category are: personal care 71%, home care 64%, cleaning 59%, beverages 59%, grocery I 58%, dairy 47%, frozen foods 38% and bread and bakery 37%.

Steady shelves lift 44% and variable shelves 126%. So the kind of demand matters as much as the category. Variable shelves have sales that jump around, and promotions explain much of the jumping. Sustained runs lift 59% and short deals 44%.

### 4.6 What cannot be read

Produce has 2 daily sellers out of 2,170 shelves. Deli has 5 out of 1,448 and home and kitchen I has none. They have no clean read. The first run showed a 957% lift for produce, which fits a category that is promoted almost all the time and so has almost no normal weeks to compare with. That number is never used. The report lists these categories as a limit and does not fill the gap with a guess.

### 4.7 The charts for step 2

Every chart in this phase follows the same rules from `docs/chart_style_guide.md`: one chart carries one message, the headline is the finding, there is one blue accent against grey, the numbers are written next to the marks, and a short source line sits at the bottom. After you said the first charts looked complicated, each one was opened and checked for crowding before it was kept.

**Chart 1, heavy promotions by how often a shelf sells** (`p4_01_uplift_by_selling_frequency.png`)

![Heavy promotions lift daily sellers by about 57%](../reports/figures/p4_01_uplift_by_selling_frequency.png)

* What you see. Four dots, one for each group of shelves, from daily sellers at the top to few days at the bottom. The blue dot is daily sellers at 57%. The grey dots run out to 200%.
* How to read it. The distance from the left edge is the lift. Under each name is that group's share of the units, so you can see that the top group carries most of the volume.
* Why it looks this way. The easy mistake is to quote the biggest number. Putting the share of units under each name shows which number matters, and the single blue dot tells the eye where the headline is.

**Chart 2, lift by category** (`p4_02_uplift_by_category.png`)

![Personal care lifts most, bread/bakery least](../reports/figures/p4_02_uplift_by_category.png)

* What you see. Eight categories sorted from the highest lift to the lowest, each a dot with a short line for the 95% range. The top and bottom are blue.
* Why only eight. They are the categories with enough daily sellers for a clean read. The subtitle says that produce, deli and others are left out, so the gap is visible on the page.
* Why the labels sit in a column on the right. Putting each number in the same place lets the eye run down the list without hunting.

**Chart 3, the week after a promotion** (`p4_03_week_after_a_promotion.png`)

![Slower shelves sell less the week after a promotion](../reports/figures/p4_03_week_after_a_promotion.png)

* What you see. Four bars. Daily sellers are grey and slightly up at 5%. The three slower groups are blue and down by 9%, 21% and 15%.
* How to read it. A bar below the line means the shelf sold less than normal the week after the promotion ended.
* Why the blue sits on the slower groups. The finding is the dip, so the accent marks the dip. The source line states that the stock explanation is untested, because the data has no stock levels.

**Chart 4, two methods agree** (`p4_04_two_methods_agree.png`)

![Two methods land within 5 points of each other](../reports/figures/p4_04_two_methods_agree.png)

* What you see. Four tiles: 48%, 43%, 33% and 22%.
* How to read it. The first two are the two methods on the first week of a heavy promotion. The third is the typical single promotion, and the fourth is the share of promotions that show no lift.
* Why tiles. There are only four numbers, and each needs a plain label next to it. The headline says "within 5 points" because 48 and 43 are 5 apart. Saying "agree" would also cover the 33, which sits further away.

## 5. Step 3: split the next two weeks

### 5.1 Why only two weeks

The promotion plan file lists promotion flags for the 16 days after the history ends. That is what a planner would have from the account: the promotions already agreed for the next two weeks. Beyond that the plan is unknown. So the forecast knows about promotions in weeks 1 and 2 and nothing in weeks 3 to 12, and only weeks 1 and 2 can be split. Weeks 3 to 12 stay as one number for promotions not yet known. Inventing a plan for them would be making data up.

### 5.2 How the split works

Ask the same forecaster the same question twice. The first time, tell them about the agreed promotions. The second time, tell them there are none. The first answer is the forecast. The second is the baseline. The difference is the promotion effect.

In code, the Phase 3 champion model is run twice for weeks 1 and 2 with everything else the same. Once with the plan, which gives the production forecast. Once with every promoted day removed. You chose this over two other options (D35): applying one typical lift to every shelf, and running the counterfactual with no cross check.

### 5.3 Proof that it adds up

The run with the plan was compared with the stored production forecast for 279,902 series weeks. The largest difference was 0.0002 units. So baseline plus promotion effect equals the forecast exactly, and the split changes no number that was already published.

### 5.4 What it says

| | Week of 14 August 2017 | Week of 21 August 2017 |
|---|---|---|
| Series on a light promotion | 24,655 | 22,910 |
| Series on a heavy promotion | 7,244 | 6,854 |
| Forecast | 5,067,977 units | 5,080,908 units |
| Baseline | 4,740,778 units | 4,730,448 units |
| Promotion effect | 327,199 units (6.5%) | 350,460 units (6.9%) |

The split covers 139,951 series, which are 93% of the forecast units. The rest are new items on a flat average, and they have no split. Of 3,776 items, 1,973 carry a promotion. Grocery I and produce hold 48% of the promotion volume, and the 100 biggest items hold 39%.

### 5.5 Is it believable? Three measures

The model's baseline can already contain some promoted sales, because it learned from promoted weeks and reads recent sales. So the promotion effect is checked three ways, for a heavy promoted week.

| Shelf group | Shelf regression | Forecast model | Own normal level |
|---|---|---|---|
| Daily sellers | 57% | 55% | 54% |
| Most days | 98% | 58% | 67% |
| Some days | 140% | 60% | 74% |
| Few days | 200% | 61% | 92% |

The third column compares the forecast with each series' own normal level, which is the average of its last 26 weeks without a promoted day.

On daily sellers all three land within 3 points, and 90% of the 3,781 series weeks sit within half to double the regression lift. That is the agreement a planner can lean on. On slower shelves the measures spread apart, and the forecast carries the lowest of them. D34 explains why the regression runs high there, because stocking also moves those shelves. So the model's figure is the cautious one, and nothing here shows it is wrong. Only daily sellers are flagged against the regression for that reason.

A worry was that a promotion already running at the forecast date would leave its mark in the recent sales the model reads. 77% of promoted series weeks are of that kind. On daily sellers it did not distort the result: for heavy weeks the model gives 47% and the normal level 47% on running promotions, and 63% against 59% on new ones.

### 5.6 The short list for a planner

1,417 daily seller series weeks fall outside half to double the regression lift. 391 are heavy promotions and 1,026 are light. The list is sorted by unit gap and sits in `outputs/promo/forecast_promotion_check_list.csv`. It feeds the planner queue in step 5. Light weeks make most of the list because a typical lift of 15% leaves a narrow range.

### 5.7 The charts for step 3

**Chart 5, where the promotion volume sits** (`p4_05_promotion_volume_by_category.png`)

![Grocery I and produce hold 48% of the promotion volume](../reports/figures/p4_05_promotion_volume_by_category.png)

* What you see. Eight bars of promotion units for the next two weeks. Grocery I is 172,000 units and produce 155,000. Beside each bar is that category's promotion share of its own forecast.
* Why two things on the bar. The bar says where the volume sits. The percent says how promotion heavy the category is. Deli, at 14%, is small in units and big in share.
* Why the top two are blue. The headline is that they hold 48% of the volume.

**Chart 6, three ways to measure the lift** (`p4_06_three_measures_of_lift.png`)

![Three ways to measure the lift agree on daily sellers](../reports/figures/p4_06_three_measures_of_lift.png)

* What you see. Four rows. In each, a blue circle (regression), a grey square (own normal level) and a black diamond (the forecast model). On the daily sellers row the three sit on top of each other. On the other rows they fan out.
* How to read it. The label at the end of each row gives the range of the three. "54% to 57%" is close agreement. "61% to 200%" is wide disagreement.
* Why it looks this way. The point is how tightly the marks cluster, so a line joins them and the range is written out. The markers have different sizes so none of them hides another.

## 6. Step 4: how good is the forecast, layer by layer

### 6.1 The idea

Think of a house built in floors. Each floor costs money to build and to keep up, so each must earn its rent. Forecast value added is the rent a floor pays: how many points of accuracy it adds over the floor below. A planner uses it to decide which layers deserve to be kept.

### 6.2 The five layers

1. Repeat last week. The cheapest forecast there is.
2. The 13 week average with a calendar adjustment. This is the benchmark from Phase 3, a simple average with paydays and holidays taken out and put back.
3. Machine learning on sales history.
4. The same, with the calendar added.
5. The same, with the promotion plan added. This is the champion.

You chose this ladder with promoted and normal weeks read apart (D36). The alternatives were the same five layers over all weeks together, which dilutes the plan's effect across 12 weeks, and a three layer ladder, which cannot say what the calendar or plan adds.

### 6.3 A fair test

The numbers come from the Phase 3 backtest. Eight past forecast dates between October 2016 and May 2017 were each forecast 12 weeks ahead while hiding everything after the date, and the forecasts were scored on 25,426 series and 2.3 million shelf weeks. Every layer is scored on the same weeks. The all weeks row matches the Phase 3 scoreboard exactly (67.0% for the champion, 63.5% for the benchmark, 80.1% for one item across the account), which shows the ladder rests on the same numbers.

### 6.4 What each layer adds

| Reading | Repeat last week | Benchmark | ML history | ML calendar | ML plan |
|---|---|---|---|---|---|
| All weeks | 56.8% | 63.5% | 65.7% | 66.6% | 67.0% |
| Weeks 1 and 2, promoted | 65.5% | 69.0% | 71.2% | 71.6% | 73.1% |
| Weeks 1 and 2, heavy promoted | 55.5% | 52.2% | 56.1% | 56.8% | 61.9% |
| Weeks 1 and 2, light promoted | 69.5% | 75.9% | 77.3% | 77.6% | 77.6% |
| Weeks 1 and 2, normal | 62.6% | 65.5% | 68.9% | 69.7% | 70.8% |
| Weeks 3 to 12, promoted | 60.2% | 66.2% | 67.5% | 67.4% | 67.3% |
| Weeks 3 to 12, normal | 51.8% | 60.2% | 63.1% | 64.6% | 65.1% |

* **The benchmark adds the most.** A good simple average gains 6.7 points over repeating last week. The three machine learning layers add 3.5 points more (2.3, 0.9 and 0.4).
* **The plan helps in heavy weeks.** In weeks 1 and 2 it adds 5.1 points in heavy promoted weeks, 1.1 in normal weeks and nothing in light promoted weeks.
* **An average is bad in heavy weeks.** The benchmark scores 52.2% against 55.5% for repeating last week, probably because an average washes out a promoted jump, while last week is often inside the same promotion run.
* **Beyond week 2 the plan adds nothing**, because it is not known there.

Why promoted and normal weeks are read apart. The plan only changes weeks 1 and 2, and those are 7% of the units. Read over all weeks, a large gain in a small slice looks like 0.4 points. Reading the slices apart shows where the plan pays.

### 6.5 Lean

Accuracy says how big the misses are. Lean says which way they point. The champion forecasts promoted weeks 1 and 2 about 5% low even with the plan, and heavy promoted weeks 14% low. By how often the shelf sells, the lean is 4%, 6%, 6% and 15% low, from daily sellers down to few days. The benchmark leans 11% to 41% low. A forecast that is low in promoted weeks means shelves empty out in exactly the weeks a promotion drew customers in. This agrees with step 3, where the model's lift on slower shelves was the lowest of three.

### 6.6 The biggest gap

Promoted weeks after week 2 hold 34% of the units, and the champion forecasts them 17% low. Normal weeks in that range are forecast 7% high. The two roughly offset, so the overall lean of 3% low hides a real miss in promoted weeks. The model cannot see promotions that far ahead and averages them into every week, which the what if in section 7 supports.

### 6.7 The charts for step 4

**Chart 7, what each layer adds** (`p4_07_forecast_value_added.png`)

![Machine learning adds 3.5 points to a simple average](../reports/figures/p4_07_forecast_value_added.png)

* What you see. Five dots running down the page, from repeat last week (56.8%) to the promotion plan layer (67.0%). On the right, the points each layer added. The three machine learning layers are blue.
* Why the axis starts at 50%. A dot plot can start away from zero without misleading, because the eye reads the position of a dot. Starting at zero would squeeze 56.8% and 67.0% into the same lump.
* Why the headline is 3.5 points. That is the answer to the question a director asks, what does machine learning add on top of a good average.

**Chart 8, what the promotion plan adds** (`p4_08_what_the_promotion_plan_adds.png`)

![The promotion plan adds 5 points in heavy promoted weeks](../reports/figures/p4_08_what_the_promotion_plan_adds.png)

* What you see. Three rows. Each has a grey dot for the model without the plan and a blue dot for the model with it. Heavy weeks move 5.1 points, normal weeks 1.1 and light weeks 0.
* Why a grey dot sits large behind the blue on the light row. With a gain of zero the two dots land on the same spot. The grey one is drawn bigger so it still shows.
* Why the row labels show a share of units. Heavy promoted weeks are 2% of the units. The label stops a reader from thinking a 5 point gain applies to everything.

**Chart 9, promoted weeks are forecast low** (`p4_09_promoted_weeks_lean_low.png`)

![Promoted weeks are forecast low, most on slower shelves](../reports/figures/p4_09_promoted_weeks_lean_low.png)

* What you see. For each of four shelf groups, two bars pointing left. The grey bar is the benchmark and the blue bar is the champion. The champion's bars are much shorter but still run longer for slower shelves, ending at 15% low.
* How to read it. A longer bar means the forecast fell further below what sold.
* Why two bars. The grey bar gives the reader something to compare with, so the blue bar reads as progress that is still unfinished.

**Chart 10, promotions beyond the plan** (`p4_10_promotions_beyond_the_plan.png`)

![Promotions beyond the two week plan are the biggest gap](../reports/figures/p4_10_promotions_beyond_the_plan.png)

* What you see. Two rows of two tiles. The top row is promoted weeks after week 2: 34% of units and 17% low. The bottom row is promoted weeks 1 and 2: 7% of units and 5% low.
* Why tiles. Four numbers, and the comparison between the two rows is the whole message: the weeks the forecast cannot see hold more volume and miss by more.

## 7. Step 4b: what if we knew the calendar earlier?

Section 6.6 points at a lever. If the promotion calendar were known further ahead, the forecast could see more promoted weeks. The backtest can size that. You chose to run it before step 5 (D37).

The champion was retrained in the backtest with the plan known 4, 8 and 12 weeks ahead instead of 2. The series, dates and training are the same. The backtest plan is the promoted days that really happened, so each run assumes promotions go ahead exactly as agreed. Real calendars change, so the gains are an upper bound.

A check came first. The two week run was repeated and compared with the stored forecasts: 99.5% of 2.29 million cells agree within 0.01 units, and the error is 32.999% in both. So retraining noise is far smaller than the differences below.

| Reading | Plan known 2 weeks | 4 weeks | 8 weeks | 12 weeks |
|---|---|---|---|---|
| Accuracy, all weeks | 67.0% | 67.2% | 67.4% | 67.8% |
| Promoted weeks 3 to 12, lean | 17.2% low | 15.1% low | 10.2% low | 5.3% low |
| Heavy promoted weeks 3 to 12, lean | 43.7% low | 36.5% low | 22.5% low | 9.7% low |
| Normal weeks 3 to 12, lean | 6.8% high | 5.3% high | 3.2% high | 0.3% high |

* The gain in accuracy is under one point. The gain in lean is large. A calendar known 12 weeks ahead cuts the low lean on promoted weeks from 17% to 5%, and on heavy promoted weeks from 44% to 10%. It also removes the high lean on normal weeks.
* Each block of weeks the plan adds cuts the low lean inside that block by about 11 to 13 points. An 8 week calendar captures about 60% of the full gain.
* The value is in stock decisions: fewer stockouts in promoted weeks and less stock built up in normal weeks. An accuracy score understates that, which is why lean is shown next to it.

**Chart 11, a longer calendar cuts the low lean** (`p4_11_plan_visibility.png`)

![A longer calendar cuts the low lean from 17% to 5%](../reports/figures/p4_11_plan_visibility.png)

* What you see. Two lines across four calendar lengths (2, 4, 8 and 12 weeks). The blue line is promoted weeks, which start 17% low and finish 5% low. The grey line is normal weeks, which start 7% high and finish level.
* How to read it. The black line in the middle is a forecast that sits exactly on what sold. Both lines move toward it as the calendar lengthens.
* Why it looks this way. The chart shows lean on purpose. Accuracy over all weeks moves only from 67.0% to 67.8%, which would look like nothing. The lean is where a longer calendar changes stock decisions, so the source line states the small accuracy move and the chart carries the big one.

## 8. Step 5: who looks at what, and when does an override pay?

### 8.1 The problem

There are 3,859 items in the forecast and a planner has a few hours a week. Which items deserve a person's eye first? And when a planner does change a forecast, how would anyone know the change helped?

Three things were built.

| Part | What it is | Real or simulated |
|---|---|---|
| The queue | A ranked list of 100 items for the next two weeks | Real, from the real forecast and real rules |
| The adjustment log | An empty table a planning tool would fill whenever a planner changes a forecast, with the scoring that goes with it | Structure only. The data holds no overrides |
| The simulation | What an override would have to get right to pay | Simulated. Every simulated column starts with `sim_` |

### 8.2 The queue (D38)

Each item gets five measures of exposure for the next two weeks, in units, because the data holds no prices.

| Exposure | The question | Comes from |
|---|---|---|
| Big promotion | How many units depend on the promotions agreed with the account? | Step 3 |
| Lift looks off | By how many units does the model's promotion lift sit outside the regression's range? | Step 3 |
| Leans | The item's forecast times how far it has leaned, when it leans the same way each time | Phase 3 |
| New item | Half the planning range of an item with under 26 weeks of history | Phase 2, new item watch |
| Retire review | The forecast of an item flagged for retirement review | Phase 2 |

An item's units at stake are the largest of the five. A planner looks at an item once, and the promotion exposure and the lift gap overlap, so a sum would count the same units twice. Items are ranked by units at stake and the top 100 go on the list. The number 100 is a setting chosen for this project, and no planner capacity was measured.

You chose this over two other designs: every item that trips a rule, unranked (about 2,000 items trip the promotion rule alone, so a planner would drown), and only items the automation owns with planner owned items apart (smaller, but a planner owned item with a large promotion problem would sit in a second list).

What it says. The top 100 items hold 36.0% of the units at stake and 12.2% of the forecast units. 61 are there mainly for a big promotion, 23 because the forecast has leaned the same way each time, and 16 because they are new items with low confidence. 46 are items the automation owns, 33 are planner owned items, 16 are on new item watch and 5 are fully automated. 18 of the 100 sit in a category with no clean read of promotion lift, such as produce, and their lines say so.

Rank 1 is item 1464218, a beverage. 10,862 units depend on its agreed promotions (88 store weeks of heavy promotion), and the model's lift looks off in several stores, by 5,714 units in all.

### 8.3 The adjustment log (D39)

Whenever a planner changes a forecast, a planning tool should record who changed what, when, by how much and why. `docs/adjustment_log.md` defines the 11 columns and `outputs/planner/adjustment_log_template.csv` is the empty table.

The log is empty because the data holds no overrides, and this project does not invent any. The structure still matters. The day real overrides exist, the scoring runs. It reports, by reason or by planner:

* the hit rate, which is the share of changes that moved toward what sold
* the error before and after the change
* the points of accuracy the planner added, which is the last layer of the forecast value added ladder
* the share of changes that made the forecast worse

A small example. The system forecast is 100, the planner raises it to 130 and 145 sell. The change moved toward what sold, and the error fell from 45 to 15, so it removed 30 units of error. If the planner raises it to 150 and 70 sell, the error grows from 30 to 80, and the change made the forecast worse.

### 8.4 The simulation: how often must an override be right?

With no real overrides nobody can say whether they help. Something can be said about what would have to be true.

Take a forecast and change it by 10%, 20% or 30%, up or down. Picture a perfect planner who moves every forecast toward what sold, and a hopeless one who moves every forecast away. A planner who is right 70% of the time lands 70% of the way along the line between the two. So the expected change in accuracy at any hit rate follows exactly, and no dice are needed. Where the line crosses "no change" is the break even.

| Override size | Hit rate needed in promoted weeks 1 and 2 |
|---|---|
| 10% | 60% |
| 20% | 73% |
| 30% | 87% |

A bigger change needs a better planner, because it overshoots when the forecast was already close. At a 20% change the break even is 65% in heavy promoted weeks, 76% in light promoted weeks, 70% in promoted weeks 3 to 12 and 69% in normal weeks.

The room is small. Promoted weeks 1 and 2 hold 7.3% of the units. A planner who was right every time with a 20% change would add 7.1 points of accuracy in those weeks and 0.5 points over all weeks. One who was right 80% of the time would add 1.8 points in those weeks and 0.1 over all weeks. Promoted weeks 3 to 12 hold 34% of the units, and there the ceiling is 2.0 to 2.5 points over all weeks. That is where there is more room, and it is also the room a longer promotion calendar gives the model without a person (section 7).

### 8.5 A blanket rule against the planner

The champion leans 5% to 15% low in promoted weeks. So why not multiply those forecasts up by the lean and be done?

That was tested fairly. A multiplier was learned for each kind of promoted week (heavy or light, daily seller or slower shelf) on the first four forecast dates and applied to the last four.

| Kind of promoted week | Multiplier learned early | Multiplier the later dates wanted | Lean before | Lean after | Error before | Error after |
|---|---|---|---|---|---|---|
| Heavy, daily seller | 1.12 | 1.12 | 10.5% low | 0.1% high | 33.3% | 36.4% |
| Heavy, slower shelf | 1.37 | 1.18 | 15.5% low | 16.0% high | 44.7% | 56.2% |
| Light, daily seller | 1.03 | 0.99 | 0.8% high | 3.3% high | 17.2% | 17.5% |
| Light, slower shelf | 1.02 | 1.02 | 1.7% low | 0.3% high | 34.6% | 34.8% |

Over all promoted weeks 1 and 2 on the last four dates, the rule moved error from 25.4% to 27.2%, which is 1.8 points of accuracy lost. It removed the lean and made the forecast worse.

The reason shows in the data. On heavy promoted weeks for daily sellers, the forecast sat above what sold in 57% of cases, and the typical forecast was 5% above. The worst 5% of cases hold 64% of all the units the forecast fell short by. The lean comes from a few big spikes the model could not foresee. A multiplier lifts every week, including the many that were already forecast high enough. On slower shelves it also overshot, because the early dates wanted 1.37 and the later dates wanted 1.18.

Simulated planners on the same cases, with a 20% change, who are right 60%, 70% and 80% of the time, change accuracy by 3.9 points down, 1.4 down and 1.2 up.

The lesson is about where judgement helps. An override pays when it is small, aimed at a spike the planner knows about and the model cannot, and tracked in the log against these break even rates. A blanket multiplier does not pay.

### 8.6 The charts for step 5

**Chart 12, the queue is concentrated** (`p4_12_queue_coverage.png`)

![100 items hold 36% of the units at stake](../reports/figures/p4_12_queue_coverage.png)

* What you see. Two curves. The blue one is the share of the units at stake held by the first N items on the list. The grey one is the share of all forecast units. At 100 items they read 36% and 12%.
* Why it looks this way. The gap between the lines is the point: the list is built around risk, so a short list covers three times more of the risk than of the sales. The axis runs to 500 items so a reader can see the returns shrink.

**Chart 13, what puts items on the list** (`p4_13_queue_reasons.png`)

![61 of the 100 items are there for a big promotion](../reports/figures/p4_13_queue_reasons.png)

* What you see. Three bars: big promotion 61, leans the same way each time 23, new item 16.
* Why only three. Those are the only main reasons in the top 100. The subtitle gives the split by treatment, 46 automation owned and 33 planner owned.

**Chart 14, how often an override must be right** (`p4_14_override_break_even.png`)

![A 20% override must be right 73% of the time to pay](../reports/figures/p4_14_override_break_even.png)

* What you see. Three straight lines for 10%, 20% and 30% changes. The vertical axis is the change in accuracy in points. Each line crosses "No change" at a marked point, 60%, 73% and 87%.
* How to read it. Find a hit rate on the bottom. If the line is above "No change" there, the override pays. Steeper lines belong to bigger changes, which gain more when right and lose more when wrong.
* Why the blue line is the 20% change. It is the one the headline names, and the other two give context.

**Chart 15, a blanket rule against simulated planners** (`p4_15_rule_versus_planner.png`)

![A blanket rule to fix the low lean loses 1.8 points](../reports/figures/p4_15_rule_versus_planner.png)

* What you see. Four bars of accuracy change on the same cases. Three grey bars are simulated planners right 60%, 70% and 80% of the time. The blue bar is the rule, 1.8 points worse.
* Why a blue bar for the rule. The headline is about the rule. The grey bars are there to show what a planner's hit rate would need to be to beat it.
* Every label in this chart and the one before is simulated, and the source line says so.

### 8.7 How step 5 connects

The queue is where Phase 2, Phase 3 and Phase 4 meet. It uses the Phase 2 treatments, the Phase 3 lean list and the step 3 split and check list, and turns them into one ordered list. In Phase 5 the queue shows where planner time goes: an item with thin cover will already be on it if the promotion is big. The log gives Phase 6 a way to show leadership, with real numbers, whether overrides add value.

## 9. How Phase 4 connects Phase 3 and Phase 5

Phase 3 made a forecast and an honest test of it. Phase 4 takes that forecast, opens it up and says where it can be trusted. Phase 5 turns it into stock. Each phase hands something to the next.

| What Phase 3 handed over | What Phase 4 did with it | What Phase 5 and 6 can use |
|---|---|---|
| The champion forecast and its planning range | Split weeks 1 and 2 into baseline and promotion effect, and checked the split three ways | The promotion effect is a known spike to build stock for, and the baseline is the steady flow |
| The rolling backtest | Read it layer by layer, for promoted and normal weeks apart | Evidence of where the forecast is weak, so cover can be wider in those weeks |
| The finding that weeks 3 to 12 have no promotion plan | Sized the cost (34% of units, 17% low) and what a longer calendar is worth | A scenario for Phase 5 ("calendar known 8 weeks ahead") and a lever for the Phase 6 decision memo |
| Segments (daily seller, slow, lumpy) | Showed the lift and the dip depend on how often a shelf sells | Different stock rules for a daily seller and a slow shelf, and days of cover after a promotion |
| Forecast accuracy by series | A short list of daily seller series weeks where the model's lift looks odd, which became part of the planner queue in step 5 | The planner queue (business question 4), and a log that shows whether overrides pay |

Phase 5 has since turned these plans into results, which are in `docs/plain_guide_phases_5_to_7.md`. In Phase 5 the forecast becomes stock: simulated lead times (every simulated input is labelled with `sim_`), safety stock from the forecast range, projected inventory, stockout risk, and scenarios such as demand up 20% or a longer lead time. The answers are in units and days of cover. The data holds no prices, so cost is a stated limit.

Three ways Phase 4 changes what Phase 5 does.

* **Safety stock for promoted weeks.** The champion leans 4% to 15% low in promoted weeks, so a safety stock built from the Phase 3 range alone is likely to be too thin exactly there. Phase 5 checked how often the range holds in promoted weeks. In weeks 3 to 12, where no promotion is known, 19% of promoted item weeks sold above the top of the range, so safety stock for promoted windows is larger.
* **Stock after a promotion.** Slower shelves sell 9% to 21% less the week after. Stock bought for the promotion lingers, which shows up as days of cover in Phase 5.
* **What to build for.** A daily seller's heavy week is about 1.6 times normal. Using 2 times would overstock it, and using 3 times, as the slow shelf figures suggest, would overstock it far more.

## 10. The questions this phase answers, and what is still open

The project answers eight business questions. Phase 4 speaks to five of them.

| Business question | What Phase 4 says | Status |
|---|---|---|
| How much extra demand do promotions create? | A heavy week lifts a daily seller about 57% and a light week about 15%. Slower shelves show more, which includes stocking. | Answered, with limits |
| Which items need a planner? | A ranked queue of 100 items for the next two weeks, with reasons. They hold 36% of the units at stake. | Answered for the next two weeks |
| Do planner overrides help? | Only if they are right about 60% to 73% of the time, depending on size. A blanket rule does not help. | Simulated. No real overrides exist |
| What should we sell over the next 4 to 12 weeks? | Weeks 1 and 2 are split into baseline and promotion. Weeks 3 to 12 carry no known promotion. | Partly |
| Which items are consistently underforecast? | Promoted weeks are forecast low, most on slower shelves | Partly |
| What should leadership approve this cycle? | A longer promotion calendar cuts lean sharply | Feeds Phase 6 |

Where to stock, how much safety stock, and what if demand rises are the questions of Phase 5.

What is still open in Phase 4.

* **Real planner overrides.** The data holds none. The adjustment log is built and scored on invented rows, and the simulation says what an override must get right. Real numbers need a log that is used.
* **Standing limits.** No prices, so no return on a promotion. Produce, deli and several small categories have no clean lift read. The lift on slower shelves includes stocking. The what if assumes promotions run exactly as agreed. The override results are simulated and assume a planner who picks the right direction a set share of the time.

## 11. What went wrong on the way, and how it was caught

Good work leaves a trail of checked mistakes. These are the ones in Phase 4.

* **The first lift was too big.** 102% for a heavy week looked plausible until the shelves were split by how often they sell. The split took the headline from 102% to 57%.
* **Produce showed 957%.** That came from a category that is promoted almost all the time. It was removed from the headline and listed as a limit.
* **The method gap.** The regression gave 102% and the before and after check gave 53%. A planted test showed the regression recovers a known lift, so the gap was a question about which shelves were in the sample. Read on daily sellers, both methods land within 5 points.
* **The top of the planner list looked odd.** One series had a baseline of exactly 0.0 and a forecast of 724 units. Checking showed these cases hold 0.3% of the promotion units, so the totals stand.
* **The blanket rule looked like a free fix.** The champion leans low in promoted weeks, so a multiplier seemed an easy gain. Tested on later dates it lost 1.8 points, and the data showed why: the lean comes from a few big spikes.
* **A "reproduces" claim needed proof.** The what if reran the two week setting and the first line of output showed a 54 unit maximum difference. Measuring it showed 99.5% of cells agree within 0.01 units and the error matches to three decimals, so the claim holds.

## 12. How to think like a demand planner about promotions

* Ask who the shelf is. A daily seller and a slow seller respond differently, and one average hides both.
* Check a lift against a second method before you trust it.
* Ask what the promotion pulls from the weeks around it. On daily sellers nothing is pulled. On slow shelves the week after drops.
* Watch lean as well as error. A forecast can score well and still lean the same way every promoted week.
* Ask how far ahead the promotion calendar is known. Forecast quality in promoted weeks depends on it.
* One in five promotions shows no lift. Look at the typical promotion as well as the average.
* Never apply one lift to every shelf.
* Spend override time where you know something the model cannot, keep each change small, and log it. A blanket multiplier fixes the average and hurts the typical week.

## 13. Check yourself

1. A daily seller sells 100 units in a normal week. About how many units does it sell in a heavy promoted week, and in the week after?
2. Why did the headline lift move from 102% to 57%?
3. What does it mean that baseline plus promotion effect adds up to the forecast, and how was it proved?
4. Why can only the first two weeks be split?
5. What does a lean of 15% low mean, and why does it matter more in a promoted week?
6. Why does the plan add 5.1 points in heavy weeks and nothing in light weeks?
7. What would knowing the calendar 12 weeks ahead change, and why is that an upper bound?
8. Why are an item's units at stake its largest exposure?
9. A planner raises a promoted week forecast by 20%. How often must that be right before it helps, and why does a blanket multiplier not help?

Answers.

1. About 157 in the heavy week and about 105 the week after. The lift is 57%, and the week after is 5% above normal.
2. The 102% averaged all shelves. Slower shelves show larger lifts partly because a promotion brings stock and a display. Daily sellers, which carry 64% of the units, are the cleanest read.
3. The extra units from promotions plus the no promotion forecast equal the production forecast. The run with the plan was compared with the stored forecast on 279,902 series weeks and differed by at most 0.0002 units.
4. The promotion calendar is agreed about two weeks ahead, so the forecast sees promotions in weeks 1 and 2 and nothing after.
5. The forecast sits 15 units below what sold for every 100 sold. In a promoted week it means shelves empty when customers are drawn in.
6. The data does not say for sure. A likely reason is that a light promotion lifts sales only about 15%, small enough that history and the calendar already capture most of it, while a heavy promotion is a bigger jump that the plan helps the model catch.
7. It cuts the low lean on promoted weeks from 17% to 5% and removes the high lean on normal weeks, with under one point of accuracy. It is an upper bound because the backtest assumes every promotion runs exactly as agreed.
8. A planner looks at an item once, and the exposures overlap (the lift gap is part of the promotion volume), so a sum would count the same units twice.
9. About 73% of the time in promoted weeks 1 and 2. A blanket multiplier lifts every week, and the lean comes from a few big spikes, so most weeks were already forecast high enough and the multiplier raises their error. It cost 1.8 points of accuracy on later dates.

## 14. Glossary

| Word | Meaning |
|---|---|
| Adjustment log | The table a planning tool writes each time a planner changes a forecast. |
| Availability | Whether the product is on the shelf. It affects sales as well as demand. |
| Baseline | The sales a shelf would have without a promotion. |
| Before and after check | Compares a heavy promotion's first week with the average of 4 normal weeks before it. |
| Break even hit rate | How often an override must move the forecast the right way before it improves accuracy. |
| Check list | The daily seller series weeks where the model's lift is outside half to double the regression lift. |
| Counterfactual | Running the forecast again with something removed, such as the promotion plan, to see what changes. |
| Daily seller | A shelf that sells on 6 or 7 days in at least 85% of its weeks. |
| Exception queue | The ranked list of items a planner should look at first. |
| Forecast value added | The accuracy a layer gains over the one before it. |
| Heavy week | 4 to 7 promoted days. |
| Hit rate | The share of overrides that moved the forecast toward what sold. |
| Lean | Whether a forecast sits above or below what sold, on average. |
| Lift | How far a promoted week sits above the baseline, in percent. |
| Light week | 1 to 3 promoted days. |
| Normal level | A series' average over its last 26 weeks without a promoted day. |
| Promotion effect | The extra units a promotion adds. |
| Regression | A method that separates a shelf's own level, the week's shared mood and the promotion's lift. |
| `sim_` | The prefix for any simulated input, so it can never be taken for real data. |
| Units at stake | An item's largest exposure in the next two weeks, in units. |
| Upper bound | The best result a what if could give, because it assumes everything goes to plan. |

## 15. Where things live

| What | Where |
|---|---|
| Lift measurement | `src/promo_uplift.py`, tests in `tests/test_promo_uplift.py` |
| Split of the next two weeks | `src/promo_split.py`, tests in `tests/test_promo_split.py` |
| Forecast value added | `src/forecast_value.py`, tests in `tests/test_forecast_value.py` |
| Plan visibility what if | `src/plan_visibility.py`, tests in `tests/test_plan_visibility.py` |
| Planner queue | `src/planner_queue.py`, tests in `tests/test_planner_queue.py` |
| Adjustment log | `src/adjustment_log.py`, data dictionary in `docs/adjustment_log.md`, tests in `tests/test_adjustment_log.py` |
| Override simulation | `src/planner_sim.py`, tests in `tests/test_planner_sim.py` |
| Walkthroughs that draw the charts | `walkthroughs/07_promo_uplift.py`, `08_promo_split.py`, `09_forecast_value.py`, `10_planner.py` |
| Result tables | `outputs/promo/` and `outputs/planner/` |
| Charts | `reports/figures/p4_01` to `p4_10` and `p4_12` to `p4_15` |
| Why each choice was made | `docs/decision_log.md`, decisions D31 to D39 |

To rerun everything:

```
python -m src.promo_uplift
python -m src.promo_split
python -m src.forecast_value
python -m src.plan_visibility
python -m src.planner_queue
python -m src.adjustment_log
python -m src.planner_sim
python -m pytest
```
