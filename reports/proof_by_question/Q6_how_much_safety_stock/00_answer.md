# How much safety stock should we carry?

## The answer

* A 95% service target takes about 1.2 weeks of cover. Going to 99% takes 2.1 times that stock to win back about 4 points of sales, so the memo recommends keeping 95% for every item.
* Promoted weeks need about three times the buffer of normal weeks on variable items, and allowing for known promotions brings service in promoted windows back toward target.
* In the 12 week plan the base case holds 6.3 million units of safety stock (6.27 million). Without prices, stock is measured in units and weeks of cover.
* The trade off is also stated without a price. A 99% target holds 1.8 units of stock, counted as stock held on average over the 12 weeks, for each unit of sales won back, and across eight tests of the simulated inputs it stayed between 1.1 and 3.5.
* Orders in whole lots act like extra safety stock: a one week lot lifts average stock from 1.1 to 1.45 weeks of cover, so the stock figures are a floor for items ordered in cases.

## The visual proof

**1. Service level against stock**

![Service level against stock](01_p5_01_service_vs_stock.png)

**2. Promoted weeks need more stock**

![Promoted weeks need more stock](02_p5_02_promotion_needs_more_stock.png)

**3. Service in promoted windows**

![Service in promoted windows](03_p5_03_service_in_promoted_windows.png)

**4. The range misses on the high side in promoted weeks**

![The range misses on the high side in promoted weeks](04_p5_04_range_misses_promoted_weeks.png)

**5. 99% doubles the stock to win back 4 points of sales**

![99% doubles the stock to win back 4 points of sales](05_p6_04_service_target_trade_off.png)

**6. A 99% target costs 1.1 to 3.5 units of stock per unit won back**

![A 99% target costs 1.1 to 3.5 units of stock per unit won back](06_p6_11_sensitivity_of_simulated_inputs.png)

**7. Whole lot ordering trades fewer orders for more stock**

![Whole lot ordering trades fewer orders for more stock](07_p5_13_order_lots.png)

## Where the detail sits

reports/phase5_inventory.md, reports/phase6_sop_decision_memo.md (Ask 1), outputs/inventory/safety_factors.csv, outputs/sop/break_even_ratios.csv
