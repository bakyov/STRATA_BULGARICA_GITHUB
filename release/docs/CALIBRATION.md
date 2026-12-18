# Forecast evaluation and early warning

## Evidence from Bulgaria

**The trailing twelve-month frequency had the smallest overall error.** On this historical sample, a seasonal model reduced mean squared probability error by 17.476% against the expanding frequency. The trailing comparator beat both. In 2022 all twelve months met the event definition. The seasonal model then recorded a Brier score of 0.633629, compared with 0.075255 for the trailing comparator. A rule trained across calendar years can react slowly when conditions change.

| Historical replay, January 2016 to December 2025 | Mean Brier loss | Mean absolute calibration gap across weighted bands |
| --- | ---: | ---: |
| Same calendar month in prior years | 0.198270 | 0.099524 |
| All available months | 0.240257 | 0.153381 |
| Last twelve available months | 0.184014 | 0.104762 |

All three methods faced the same 120 monthly targets, including 39 positive outcomes. Smaller values indicate lower loss or smaller calibration gaps. The two measures order the methods differently. In the seasonal model's lowest band the average forecast was 8.457%, while six of sixteen events occurred. Sparse bands are unreliable. Inspect all annual results and denominators before relying on the aggregate.

**The model ranking depends on 2022.** Removing one calendar year at a time from the scoring sample leaves 108 matched targets. The seasonal model beats the trailing rate only when 2022 is omitted, with respective losses of 0.149897 and 0.196098. All ten sensitivity checks preserve the original training histories and forecasts. This isolates the contribution of a year's errors to the score. It cannot simulate how prices would have evolved in the absence of that year's shocks.

This is a retrospective, rolling-origin evaluation on a fixed snapshot. The model rules and the target were defined during development. They were never registered as historical STRATA predictions. Observations may have been revised, successive outcomes are dependent, and the sample includes major price shocks. No significance, general diplomatic forecasting ability, policy cause or commercial performance follows from this exercise. Test any proposed change on future pre-registered questions.

## Reproduce the results

From the release directory run these commands with Python 3.12. The replay uses the standard library, reads two pinned tables, issues no network requests and writes nothing to the forecast register.

```sh
python calibration.py
python calibration.py --detail
python -m unittest discover -s tests -p test_calibration.py -v
```

The detailed JSON includes each target month, last eligible observation, three estimates, realised outcome, contemporaneous diagnostic and data digests. Source changes fail validation, allowing line-ending conversion on Windows. To extend this benchmark, keep the old snapshot, record a new dated source and digest, verify the comparison series and rerun the tests. Keep the original result available for comparison.

## Question and timing

Will Bulgaria's all-items Harmonised Index of Consumer Prices (HICP) rise by at least 0.5% month on month? The threshold is a research choice. It has no legal significance. Use the published two-decimal index readings, expressed in hundredths. The event occurs when 200 times the difference between adjacent readings equals or exceeds the previous reading. Classification precedes rounding for display.

The initial series starts in December 2010. The first target is January 2016. At the start of target month t, the latest admissible value is t minus two months. This leaves a full month for reporting and excludes the immediately preceding month's change from every estimator. It approximates release timing without reconstructing the exact historical publication calendar. Each estimate uses (observed events + 1) divided by (eligible months + 2), with the same uniform prior for all three reference classes. As the target advances, each method gains access only to newly eligible observations. Regression tests replace all withheld values and verify that the probabilities do not change.

## Provenance and discrepancy

- [Eurostat via the Federal Reserve Bank of St. Louis, CP0000BGM086NEST](https://fred.stlouisfed.org/data/CP0000BGM086NEST). The table version used here reports an update on 17 July 2026. The extract in [bulgaria_hicp.csv](../benchmark/bulgaria_hicp.csv) comprises 181 consecutive monthly index readings from December 2010 through December 2025. The base is 2025 = 100, without seasonal adjustment. Dates have been shortened to year and month. Source credit belongs to Eurostat, © European Union. See [Eurostat methodology](https://ec.europa.eu/eurostat/web/hicp/information-data) and [reuse terms](https://commission.europa.eu/legal-notice_en#copyright-notice). The online table can change.
- [Bulgarian National Statistical Institute, December 2025, Figure 2](https://www.nsi.bg/en/file/33557/inflation_and_consumer_price_indices.pdf#page=2). The [press release](https://www.nsi.bg/en/press-release/inflation-and-consumer-price-indices-8919) was issued on 15 January 2026 at 11:00. The comparison file [nsi_hicp_2025.csv](../benchmark/nsi_hicp_2025.csv) contains twelve monthly and twelve annual HICP changes in per cent. The NSI and Eurostat publications share an underlying statistical process. Comparing them checks transcription and consistency without establishing independent corroboration.
- The reconstruction matched all twelve monthly and eleven annual changes at one decimal place. For September 2025 the displayed levels 100.22 and 96.32 yield 4.0% year on year, whereas the NSI published 4.1%. The [September bulletin, HICP section and Table 2](https://www.nsi.bg/en/file/31877/inflation_and_consumer_price_indices.pdf#page=2) also gives 4.1%. Rounding of inputs and vintage differences are possible explanations. Retain the discrepancy. The scored event uses monthly changes only.

## Operational use

Use the [forecast register](FORECASTING_METHODOLOGY.md) to freeze the question and probability before observation. The dashboard recalculates performance when opened. Exclude linked revisions from original-event aggregates. Separate horizons and topics before comparing accuracy. The replay stays outside those aggregates.

The callable `score(pairs)` takes one numeric probability and binary outcome per original question. Use `None` for unresolved, indeterminate or unquantified values. It reports exclusions and returns null for empty means. Invalid probabilities and outcomes raise a validation error. Single-event Brier loss is the mean of (probability minus outcome) squared. Skill is one minus the ratio of seasonal to expanding loss for identical targets and is undefined when reference loss is zero. Calibration uses ten left-inclusive bands with 1 included in the last. Expected calibration error (ECE) weights each absolute difference between the band's mean estimate and observed rate by its share of eligible questions.

For new quantitative evidence call `anomaly(history, value)` with earlier observations of the same quantity and unit. The default review threshold is an absolute modified score of at least 3.5, calculated as 0.67448975 times the distance from the median divided by the median absolute deviation. Fewer than twelve prior values produce an indeterminate flag. With zero dispersion any departure from the median requests review and no numerical score is assigned.

The replay uses the previous 36 monthly changes for this diagnostic. Five observations triggered review after release, in September 2020, October 2021, March and April 2022 and April 2025. These flags describe unusual reported values. They have no verified lead time. Check seasonality, revisions, coverage, contrary sources and independent indicators before revising a risk or forecast. Record the reason for retaining any earlier judgement.

## What the next observation changes

For the same target month, calculate a smoothed twelve-month rate with information through three months earlier, then through two months earlier. The second window admits one observation and loses another. The event count increases, falls or stays constant. With the same denominator of fourteen, each change moves the estimate by one fourteenth. The 120 paired comparisons produced 17 increases, 15 decreases and 88 unchanged estimates. The machine receipt records the reason, earlier cut-off, entering month, departing month, source passage identifiers, held-out outcome and both estimates.

For December 2025, the new window admitted October 2025 and dropped October 2024. The former fell below the event threshold and the latter met it. The estimate moved from 4/14 to 3/14. For a fresh audit, compare each level to the preceding month's level in the same table. The timing rule is a reconstruction on one vintage. This exercise cannot show what a forecaster actually knew or issued at the time.
