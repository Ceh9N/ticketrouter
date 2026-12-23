# TicketRouter

TicketRouter sends customer support tickets to the right queue, such as
delivery, returns or billing. It compares simple keyword rules with a machine
learning model on the same data. Tickets the model is unsure about will go to a
person.

> In progress. The data set and the keyword rules are done. The model, the API
> and the interface come next.

## Results so far

Keyword rules on the validation split, 600 tickets:

| Queue | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| delivery | 0.797 | 0.955 | 0.869 |
| returns | 0.949 | 0.685 | 0.796 |
| billing | 0.956 | 1.000 | 0.977 |
| account | 0.974 | 0.905 | 0.938 |
| product | 0.975 | 0.929 | 0.951 |
| technical | 1.000 | 0.900 | 0.947 |
| **Macro-F1** | | | **0.913** |

10 tickets (1.7%) match no rule. The weak spot is returns: "Has my return
arrived?" also matches delivery words, and a tie goes to delivery.

**Macro-F1** is the average F1 over the six queues, so a small queue counts as
much as a large one. The test split stays unused until the final comparison.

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

This prints the scores of the keyword rules. Python is not needed on your
computer.

## Run on Kubernetes

Requires Docker, kind and kubectl.

```bash
./k8s/local-up.sh
```

The script creates a local cluster named `portfolio` if needed, builds the
image and runs a job that checks the data and prints the scores. Read the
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
```

## Tests

```bash
docker compose --profile test run --build --rm test
```

The tests check that the data file matches the generator, that no template or
text appears in two splits, the class sizes, the rules, and the macro-F1
calculation against values worked out by hand.

## Project layout

```text
src/ticketrouter/templates.py   Ticket templates, each tied to one split
src/ticketrouter/generate.py    Builds the data set from a fixed seed
src/ticketrouter/rules.py       Keyword rules, the baseline
src/ticketrouter/evaluate.py    Macro-F1, per-queue scores, confusion table
src/ticketrouter/__main__.py    Command line
data/tickets.csv                The data set
docs/DATA.md                    Queues, labelling rules, split, limits
k8s/                            Kubernetes job and local-up.sh
```

## Tech stack

- Python 3.13, uv
- scikit-learn for the scores
- pytest and Ruff
- Docker and Kubernetes (kind)
