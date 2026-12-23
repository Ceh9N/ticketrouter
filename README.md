# TicketRouter

TicketRouter sends customer support tickets to the right queue, such as
delivery, returns or billing. It compares simple keyword rules with a machine
learning model on the same data. Tickets the model is unsure about will go to a
person.

> In progress. The data set, the keyword rules and the model are done. The
> API and the interface come next.

## Results

Both approaches on the test split, 600 tickets they never saw while being
built:

| | Keyword rules | Model |
| --- | ---: | ---: |
| **Macro-F1** | **0.784** | **0.599** |
| Accuracy | 0.703 | 0.620 |
| Tickets left without a queue | 148 | 0 |
| F1 delivery | 0.585 | 0.773 |
| F1 returns | 0.968 | 0.580 |
| F1 billing | 0.981 | 0.306 |
| F1 account | 0.910 | 0.727 |
| F1 product | 0.522 | 0.580 |
| F1 technical | 0.740 | 0.630 |

**The keyword rules win.** The model is TF-IDF over letter groups with logistic
regression. Its settings were chosen on the validation split, then it was
trained on train and validation together.

**Why the model loses.** It saw only eight phrasings per queue and learned them
perfectly: 100% right on its own training tickets. Faced with new wording it
guesses from surface similarity. No billing ticket in training mentions a
receipt or VAT, so all 54 test tickets of the form "My receipt shows the wrong
VAT amount" went elsewhere. The rules were written from the queue descriptions,
which mention receipts, so they got these right.

**Why the numbers are rough.** Test tickets come from only twelve templates. One
unfamiliar phrasing can sink a queue, for either approach. The rules also fell,
from 0.913 on validation to 0.784 on test.

**They fail in different places.** The rules are strong on billing and returns
but leave a quarter of tickets without a queue, mostly delivery and product
questions. There the model does better. The next phase uses the model's
confidence to send unsure tickets to a person.

**Macro-F1** is the average F1 over the six queues, so a small queue counts as
much as a large one. All numbers, the settings that were tried and the errors
of each approach are in [docs/RESULTS.md](docs/RESULTS.md).

## Data

3,000 made-up tickets in `data/tickets.csv`, all marked `is_simulated`. The
split is fixed by template: test tickets use wording that never appears in
training. The queues, the labelling rules and the limits of this data are
described in [docs/DATA.md](docs/DATA.md).

## How the rules work

Each queue has a list of phrases, for example `courier` and `tracking` for
delivery. A ticket goes to the queue with the most matching phrases. A tie goes
to the queue listed first, and a ticket without any match gets no queue. The
phrases are in `src/ticketrouter/rules.py`.

## Run with Docker

```bash
docker compose run --build --rm app
```

This prints the scores of the keyword rules on validation. For the full
comparison:

```bash
docker compose run --build --rm app python -m ticketrouter compare
```

It trains eight models, so it takes a few seconds. Python is not needed on your
computer.

## Run on Kubernetes

Requires Docker, kind and kubectl.

```bash
./k8s/local-up.sh
```

The script creates a local cluster named `portfolio` if needed, builds the
image and runs a job that checks the data and prints the comparison. Read the
result again with:

```bash
kubectl --context kind-portfolio -n ticketrouter logs job/ticketrouter-evaluate
```

To remove it:

```bash
kubectl --context kind-portfolio delete namespace ticketrouter
```

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m ticketrouter evaluate --split validation
uv run python -m ticketrouter generate   # rebuild data/tickets.csv
uv run python -m ticketrouter check      # confirm the file matches the generator
uv run python -m ticketrouter compare --write docs/RESULTS.md
```

## Tests

```bash
docker compose --profile test run --build --rm test
```

The tests check that the data file matches the generator, that no template or
text appears in two splits, the class sizes, the rules, the macro-F1
calculation against values worked out by hand, that choosing the model
settings never reads the test split, and that docs/RESULTS.md is current.

## Project layout

```text
src/ticketrouter/templates.py   Ticket templates, each tied to one split
src/ticketrouter/generate.py    Builds the data set from a fixed seed
src/ticketrouter/rules.py       Keyword rules, the baseline
src/ticketrouter/evaluate.py    Macro-F1, per-queue scores, confusion table
src/ticketrouter/model.py       TF-IDF and logistic regression, choice of settings
src/ticketrouter/compare.py     The final comparison on test
src/ticketrouter/__main__.py    Command line
data/tickets.csv                The data set
docs/DATA.md                    Queues, labelling rules, split, limits
docs/RESULTS.md                 Full comparison, written by the compare command
k8s/                            Kubernetes job and local-up.sh
```

## Tech stack

- Python 3.13, uv
- scikit-learn: TF-IDF, logistic regression and the scores
- pytest and Ruff
- Docker and Kubernetes (kind)
