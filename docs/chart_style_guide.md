# Chart style guide

Every chart in this project follows these rules. They exist so that someone who has never worked in supply chain can read a chart in a few seconds and say what it means.

## The rules

1. **One chart, one message.** If a chart needs two sentences to explain, it is two charts.
2. **The headline is the finding.** "Weekends are the busiest days, Thursday the quietest" is a headline. "Sales by weekday" is a topic label and says nothing. Aim for 12 words or fewer, and keep it to two lines at most.
3. **One line of plain context under the headline.** Say what is measured in everyday words. Technical method notes go in the report.
4. **One accent colour, everything else grey.** Blue marks the thing to look at. A second colour appears only when two groups must be told apart, such as coast and highlands.
5. **Label the data directly.** Put the value on the bar or at the end of the line. Drop the axis when every bar is labelled. Use a faint grid only when the reader needs to judge height.
6. **Mark only the points that matter.** One to three labels per chart. Never a number on every point.
7. **Plain words.** Write "average day" and "normal month" in place of "index" or "baseline". Write "Up 28%" and "Down 20%" in place of signed numbers. Spell out small numbers in headlines.
8. **Thin bars, big type.** Bars no wider than half their slot. Type at 12 points or larger. Plenty of white space.
9. **No second axis, no pie charts, no rainbow.** Two measures on different scales become two charts.
10. **A short source line at the foot.** Name the data and the period. Nothing else.

## Choosing the form

| The message is | Use |
|---|---|
| One number | A big number on its own |
| How things compare | Horizontal bars, sorted, the point in blue |
| A change over time | A line, the period that matters in blue |
| Where growth or loss came from | A bridge, totals in grey, steps in blue or orange |
| Who was affected and when | A short timeline with one row per item |
| Two groups that behave differently | Two lines with direct labels |

A grid of many small cells, three or more overlapping lines, or a chart with more than three annotations is a sign the message is not yet clear. Cut until it is.

## Colours

Blue `#2a78d6` for the point, orange `#eb6834` for a second group or a decrease, grey `#b9b8b0` for context, ink `#0b0b0b` and `#52514e` for text. The palette was checked for colour blind safety. The code lives in `src/viz.py`.

## Before a chart goes out

* Read the image at full size, not the code.
* Ask a colleague outside the field what the chart says. If the answer differs from the headline, fix the chart.
* Check every number in the headline against the data.
