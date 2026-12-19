# Dataset Description

The dataset contains daily sales by store and item, along with promotion information. Supporting files provide details about stores, products, transactions, oil prices, holidays, and events.

## `train.csv`

Historical sales data used to develop and evaluate forecasting models.

| Field | Description |
| --- | --- |
| `id` | Unique identifier for each row |
| `date` | Date of the recorded sale |
| `store_nbr` | Store identifier |
| `item_nbr` | Item identifier |
| `unit_sales` | Recorded sales quantity, which is the forecasting target |
| `onpromotion` | Whether the item was on promotion at that store on that date |

**Important details:**

* `unit_sales` can be a whole number, such as one bag of chips, or a decimal, such as 1.5 kg of cheese.
* Negative `unit_sales` values represent returns.
* Approximately 16% of `onpromotion` values are missing (`NaN`).
* Rows with zero sales for an item, store, and date are absent.
* Stock availability is unknown. A missing row does not establish whether the item had no sales or was unavailable.
* Some items appear in the training data but not in the test data.

## `test.csv`

Contains the combinations of `date`, `store_nbr`, and `item_nbr` for which sales must be predicted. It also includes `onpromotion` information.

**Important details:**

* Some test items have no sales history in the training data. Forecasting them may require information from similar products.
* The public and private leaderboard periods are separated by time.
* Every item in the public leaderboard period also appears in the private period.

## `sample_submission.csv`

An example showing the required submission format.

The dataset instructions recommend compressing the submission into a ZIP file before uploading.

## `stores.csv`

Describes each store.

| Field | Description |
| --- | --- |
| `store_nbr` | Store identifier |
| `city` | Store city |
| `state` | Store state |
| `type` | Store type |
| `cluster` | Group of similar stores |

## `items.csv`

Describes each product.

| Field | Description |
| --- | --- |
| `item_nbr` | Item identifier |
| `family` | Product family or category |
| `class` | Product class |
| `perishable` | Whether the item is classified as perishable |

**Competition scoring:** Perishable items receive a weight of **1.25**, while other items receive a weight of **1.0**. These weights apply to competition scoring.

## `transactions.csv`

Contains the number of customer transactions for each store and date.

| Field | Description |
| --- | --- |
| `date` | Transaction date |
| `store_nbr` | Store identifier |
| `transactions` | Number of transactions |

Transaction data covers only the training period.

## `oil.csv`

Contains daily oil prices covering both the training and test periods.

The dataset includes this information because Ecuador’s economy depends heavily on oil and may be affected by changes in oil prices.

## `holidays_events.csv`

Contains holidays and events, including information about their type and geographic scope.

### Transferred holidays

Pay attention to the `transferred` field. When a holiday is transferred, its original date generally behaves more like a normal day. The celebration takes place on another date, identified by an entry whose `type` is `Transfer`.

For example, **Independencia de Guayaquil** was transferred from **9 October 2012** to **12 October 2012**.

### Other calendar types

| Type | Meaning |
| --- | --- |
| `Bridge` | An extra day off that extends a holiday, often across a weekend |
| `Work Day` | A day normally treated as a day off, such as Saturday, designated as a working day to compensate for a bridge day |
| `Additional` | An extra holiday attached to a regular holiday, such as Christmas Eve |