# Quality report

What TicketRouter can and cannot be trusted with, based on the measurements
in [RESULTS.md](RESULTS.md). Every number there is produced by
`python -m ticketrouter compare`, and a test fails if the file is out of date.

## What it is for

Sorting incoming customer messages into six queues so that clear ones skip a
manual step. It is not meant to answer customers, judge them or judge the
people who work the queues. Any ticket it is unsure about waits for a person.

## How it was measured

- **Data.** 3,000 made-up tickets from 60 templates, 10 per queue. Each
  template belongs to one split: 6 for training, 2 for validation, 2 for test.
  Test tickets therefore use wording the system never saw. See
  [DATA.md](DATA.md).
- **Two approaches.** Keyword rules written from the queue descriptions, and a
  model: TF-IDF over letter groups with logistic regression.
- **Choices on validation only.** The model settings, the routing policy and
  the threshold were picked on validation. The test split was used once, at
  the end. A test checks that changing test tickets does not change the
  choice.
- **Main score: macro-F1**, the average over the six queues, so small queues
  count as much as large ones. A ticket left without a queue counts as wrong.

## Results on test

| | Keyword rules | Model |
| --- | ---: | ---: |
| Macro-F1 | 0.784 | 0.599 |
| Range when other templates are drawn (95%) | 0.705 to 0.844 | 0.456 to 0.715 |
| Tickets left without a queue | 148 of 600 | 0 |

**The rules are better here, and the gap is real.** They came out ahead in
every one of 2,000 resamples of the test templates.

**The scores are rough.** Each queue has only two test templates, so one
phrasing can move a queue's score by half. The billing model score shows it:
0% on one template, 41% on the other.

## Routing

The app combines both. A ticket goes straight to a queue when the rules and
the model agree, or when the model's confidence is at least 0.45. Otherwise it
waits for a person.

| | Validation | Test |
| --- | ---: | ---: |
| Tickets routed without a person | 79.3% | 55.2% |
| Of those, sent to the right queue | 95.6% | 87.3% |

The aim was 95% right among routed tickets. It was met on validation and
missed on test. **About one routed ticket in eight lands in the wrong queue**
when the wording is new. In use, a wrong queue means a person has to move the
ticket, so the cost is delay, not loss.

## Where it goes wrong

- **Billing questions about receipts or VAT.** No training ticket mentions
  them, so the model sends them to returns or product questions.
- **Delivery and product questions without a keyword.** The rules leave about
  half of them without a queue. The model handles these better.
- **Technical faults that sound like delivery.** "Notifications arrive hours
  late" contains the delivery keyword "arrive", so the rules send it to
  delivery. The model gets only 13% of this template right.
- **Short or vague messages.** "Hello, I have a question about something."
  The model is unsure and the ticket waits, which is the right outcome.

## Speed

Measured on a laptop with a 12th gen Intel Core i7, one process:

| | Time |
| --- | ---: |
| Training at startup | 3.3 s |
| Routing one ticket, median | 0.5 ms |
| Routing one ticket, 95th percentile | 3.7 ms |

Speed is not a concern at this size. These numbers vary between runs and are
not checked by tests.

## Not tested

- **Real tickets.** All data is made up from 60 templates. Real messages are
  longer, mix topics, contain typos of their own kind and other languages.
- **Changes over time.** New products and campaigns bring new wording. Nothing
  here measures how fast quality drops.
- **Label mistakes.** Every made-up ticket is labelled correctly. Real labels
  are not.
- **Load.** Several users at once were tested only for deciding the same
  ticket twice, not for throughput.

## Before real use

1. Measure on a few hundred real tickets labelled by the team, split by time,
   not at random, so the test resembles next month's mail.
2. Set the target share of right routings with the team, then pick the
   threshold on that data.
3. Feed the decisions people make in the review list back as training data,
   and track the share of routed tickets that people move to another queue.
4. Add sign-in, a retention period for ticket text, and database migrations.
