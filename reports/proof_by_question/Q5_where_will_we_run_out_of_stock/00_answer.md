# Where will we run out of stock?

## The answer

* In the base case the account fills 92.4% of demand over the 12 weeks, so 7.6% is lost. Simulated late deliveries cause 46% of that loss.
* Stockouts build from week 3: under 1% of items are short in week 1, 4% in week 2 and 12% to 15% from week 3.
* Grocery I and beverages hold 56% of the lost units. Variable and lumpy items lose the most: 14.6% and 19.6% of demand against 6.1% for steady items.
* The item list is in outputs/inventory/stockout_risk_by_item.csv. Lead times, late deliveries and starting stock are simulated, so levels move with those inputs.

## The visual proof

**1. Where lost sales come from**

![Where lost sales come from](01_p5_05_where_lost_sales_come_from.png)

**2. Stockout risk by week**

![Stockout risk by week](02_p5_06_stockout_risk_by_week.png)

**3. Lost units by category**

![Lost units by category](03_p5_07_lost_units_by_category.png)

**4. The items most at risk**

![The items most at risk](04_p5_08_items_most_at_risk.png)

**5. One promoted item projected over 12 weeks**

![One promoted item projected over 12 weeks](05_p5_09_one_item_projection.png)

## Where the detail sits

reports/phase5_inventory.md, outputs/inventory/
