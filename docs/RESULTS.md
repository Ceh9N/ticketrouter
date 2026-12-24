# Results

Written by `python -m ticketrouter compare`. Do not edit by hand.

## Test split, 600 tickets

| | Keyword rules | Model |
| --- | ---: | ---: |
| **Macro-F1** | **0.784** | **0.599** |
| Accuracy | 0.703 | 0.620 |
| No queue | 148 | 0 |
| F1 delivery | 0.585 | 0.773 |
| F1 returns | 0.968 | 0.580 |
| F1 billing | 0.981 | 0.306 |
| F1 account | 0.910 | 0.727 |
| F1 product | 0.522 | 0.580 |
| F1 technical | 0.740 | 0.630 |

The model uses characters, alpha 1, trained on train and validation together.

## How sure these numbers are

Macro-F1 on other test sets drawn the same way, 95% of 2,000 resamples:

| Resampling | Keyword rules | Model |
| --- | ---: | ---: |
| Single tickets | 0.753 to 0.815 | 0.561 to 0.636 |
| Whole templates | 0.705 to 0.844 | 0.456 to 0.715 |

Test tickets come from twelve templates, and tickets from one template are
not independent. Resampling single tickets ignores that and looks precise.
Resampling whole templates asks how the score changes with other wording,
and the range is much wider. The rules came out ahead in 100%
of template resamples. Even this range is too narrow: it can only reuse the
two templates each queue has, never wording that is not in the test split.

## Routing with a confidence threshold

A ticket goes straight to a queue only when the router is sure enough.
Otherwise it waits for a person. Each policy and threshold was tried on
validation. The aim: route as many tickets as possible while at least 95%
of routed tickets land in the right queue.

| Policy | Threshold | Validation: routed | Validation: right | Test: routed | Test: right |
| --- | ---: | ---: | ---: | ---: | ---: |
| model | 0.50 | 31.8% | 96.3% | 15.5% | 93.5% |
| rules_first | 0.35 | 99.2% | 91.4% | 83.3% | 92.8% |
| agree (chosen) | 0.45 | 79.3% | 95.6% | 55.2% | 87.3% |

A policy that never reaches the aim is shown at its most accurate threshold.

## Choosing the model settings

Each setting was trained on train and scored on validation. The test split
was not used.

| Features | alpha | Validation macro-F1 |
| --- | ---: | ---: |
| words | 1 | 0.806 |
| words | 0.3 | 0.794 |
| words | 0.1 | 0.799 |
| words | 0.03 | 0.795 |
| characters | 1 | 0.846 (chosen) |
| characters | 0.3 | 0.844 |
| characters | 0.1 | 0.838 |
| characters | 0.03 | 0.843 |

For reference, the keyword rules reach 0.913 on validation.

## Test accuracy per template

Test tickets come from 12 templates, two per queue. One unfamiliar phrasing
can sink a whole queue, so the scores above move a lot with the choice of
templates.

| Template | Tickets | Keyword rules | Model |
| --- | ---: | ---: | ---: |
| account-test-1 | 42 | 100% | 60% |
| account-test-2 | 42 | 69% | 55% |
| billing-test-1 | 54 | 96% | 0% |
| billing-test-2 | 54 | 100% | 41% |
| delivery-test-1 | 78 | 44% | 73% |
| delivery-test-2 | 78 | 49% | 88% |
| product-test-1 | 42 | 36% | 62% |
| product-test-2 | 42 | 36% | 81% |
| returns-test-1 | 54 | 98% | 52% |
| returns-test-2 | 54 | 98% | 100% |
| technical-test-1 | 30 | 97% | 100% |
| technical-test-2 | 30 | 27% | 13% |

## Where each approach goes wrong on test

Keyword rules:

| true \ predicted | delivery | returns | billing | account | product | technical | none |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| delivery | 72 | 2 | 0 | 1 | 1 | 2 | 78 |
| returns | 1 | 106 | 0 | 0 | 0 | 0 | 1 |
| billing | 1 | 0 | 106 | 0 | 0 | 0 | 1 |
| account | 0 | 0 | 2 | 71 | 0 | 0 | 11 |
| product | 2 | 2 | 0 | 0 | 30 | 1 | 49 |
| technical | 14 | 1 | 0 | 0 | 0 | 37 | 8 |

Model:

| true \ predicted | delivery | returns | billing | account | product | technical | none |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| delivery | 126 | 21 | 2 | 0 | 7 | 0 | 0 |
| returns | 0 | 82 | 0 | 0 | 16 | 10 | 0 |
| billing | 6 | 53 | 22 | 0 | 27 | 0 | 0 |
| account | 25 | 1 | 5 | 48 | 2 | 3 | 0 |
| product | 0 | 16 | 7 | 0 | 60 | 1 | 0 |
| technical | 13 | 2 | 0 | 0 | 11 | 34 | 0 |
