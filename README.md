# TicketRouter

TicketRouter sends customer support tickets to the right queue, such as
delivery, returns or billing. It compares simple keyword rules with a machine
learning model on the same data. Tickets the model is unsure about will go to a
person.

![The home page: a form for a customer message, four example tickets and the six queues with their colours](docs/screenshots/home.png)

<p>
  <img src="docs/screenshots/review-phone.png" width="260" alt="The review page on a phone: an unclear ticket, the model's 30% confidence against the 45% threshold, and six queues to choose from, with Product questions picked">
  <img src="docs/screenshots/tickets-phone.png" width="260" alt="All tickets on a phone, filtered by status, each with its queue or an amber Waiting for a person label">
</p>

![A routed ticket: sent to Delivery because the rules and the model agree, with 94% confidence](docs/screenshots/ticket.png)

What it can and cannot be trusted with is summed up in the
[quality report](docs/QUALITY.md).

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
from 0.913 on validation to 0.784 on test. Drawing other templates from the
test split moves the rules between 0.705 and 0.844 and the model between 0.456
and 0.715 (95% of resamples). The rules still came out ahead every time.

**They fail in different places.** The rules are strong on billing and returns
but leave a quarter of tickets without a queue, mostly delivery and product
questions. There the model does better. The next phase uses the model's
confidence to send unsure tickets to a person.

## Routing with a person in the loop

The API sends a ticket straight to a queue only when it is sure enough. Every
other ticket waits in a review list until a person picks the queue.

Three policies were tried on the validation split:

| Policy | Ticket goes to a queue when | Validation: routed | Validation: right | Test: routed | Test: right |
| --- | --- | ---: | ---: | ---: | ---: |
| model | the model's confidence is at least 0.50 | 31.8% | 96.3% | 15.5% | 93.5% |
| rules_first | a rule matches, or else the model is confident | 99.2% | 91.4% | 83.3% | 92.8% |
| **agree** | rules and model name the same queue, or the model's confidence is at least 0.45 | **79.3%** | **95.6%** | **55.2%** | **87.3%** |

The aim was to route as many tickets as possible while at least 95% of routed
tickets land in the right queue. On validation only `agree` achieved that with
a useful share, so the API uses it.

**On test the aim was missed:** 87.3% of routed tickets were right, and only
55% were routed. Like the scores above, a promise measured on familiar wording
does not hold for new wording. In real use, the decisions people make in the
review list show how well routing works and give new training data.

The 95% aim is a business choice, not a fact. It can be changed with
`TICKETROUTER_TARGET_ACCURACY` before running the comparison.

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

## Web pages

Open the app in a browser to route a ticket by hand, see why it went where it
did, and decide the tickets that wait. The pages work on a phone and need no
JavaScript. The design is described in [docs/DESIGN.md](docs/DESIGN.md).

| Page | What it shows |
| --- | --- |
| `/` | A form for a message, four examples, the six queues and the latest tickets |
| `/tickets/{id}` | The queue, the reason, the rules' and the model's answer and the confidence |
| `/review` | Tickets waiting for a person, each with a choice of queue |
| `/tickets` | All tickets, filtered by status |

## API

| Method and path | What it does |
| --- | --- |
| `POST /api/tickets` | Routes a ticket. Body: `{"text": "..."}`, 1 to 2,000 characters |
| `GET /api/tickets/{id}` | One ticket with its decision |
| `GET /api/review?limit=50` | Tickets waiting for a person, oldest first, and how many wait |
| `POST /api/tickets/{id}/review` | A person picks the queue. Body: `{"queue": "billing"}` |
| `GET /api/settings` | Queues, policy and threshold in use |

A routed ticket:

```json
{
  "id": 1,
  "status": "routed",
  "queue": "delivery",
  "model_queue": "delivery",
  "rule_queue": "delivery",
  "confidence": 0.9154,
  "reason": "The rules and the model agree"
}
```

A ticket that waits has `"status": "review"` and `"queue": null`. After a
person decides, the status is `reviewed`. Only a waiting ticket can be decided:
when two people decide at once, one gets `409`.

Errors look like `{"code": "invalid_input", "detail": "...", "field": "text"}`.
Interactive documentation is at `/docs`.

The model is trained when the API starts. It takes a few seconds and needs
only `data/tickets.csv`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | SQLite file `ticketrouter.db` | Where tickets are stored |
| `TICKETROUTER_POLICY` | `agree` | `model`, `rules_first` or `agree` |
| `TICKETROUTER_THRESHOLD` | `0.45` | Minimum model confidence |

## Run with Docker

```bash
docker compose up --build
```

Open http://localhost:8083/ for the pages or http://localhost:8083/docs for
the API. Python is not needed on your computer.

To print the full comparison, which trains eight models in a few seconds:

```bash
docker compose run --build --rm app python -m ticketrouter compare
```

## Run on Kubernetes

Requires Docker, kind and kubectl.

```bash
./k8s/local-up.sh
```

The script creates a local cluster named `portfolio` if needed, builds the
image, starts PostgreSQL, creates the tables and deploys two API replicas.
Then:

```bash
kubectl --context kind-portfolio -n ticketrouter port-forward service/ticketrouter 8083:80
```

Open http://localhost:8083/. Stop the Docker version first, because both
use this port. The database password is generated on first deploy and never
stored in the repository.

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
uv run uvicorn ticketrouter.api:app --reload   # API on port 8000, SQLite
```

## Tests

```bash
docker compose --profile test run --build --rm test
```

The tests check that the data file matches the generator, that no template or
text appears in two splits, the class sizes, the rules, the macro-F1
calculation against values worked out by hand, the resampled ranges, that
choosing the model settings never reads the test split, that docs/RESULTS.md
is current, each routing policy, and the API. In Docker they run against PostgreSQL, including
two people deciding the same ticket at once, and every page with its empty
and error states.

## Project layout

```text
src/ticketrouter/templates.py   Ticket templates, each tied to one split
src/ticketrouter/generate.py    Builds the data set from a fixed seed
src/ticketrouter/rules.py       Keyword rules, the baseline
src/ticketrouter/evaluate.py    Macro-F1, per-queue scores, confusion table
src/ticketrouter/model.py       TF-IDF and logistic regression, choice of settings
src/ticketrouter/routing.py     Policies, confidence threshold, calibration
src/ticketrouter/compare.py     The final comparison on test
src/ticketrouter/quality.py     How much the test scores could move
src/ticketrouter/api.py         FastAPI app and the JSON API
src/ticketrouter/web.py         Web pages
src/ticketrouter/service.py     Creating, listing and deciding tickets, used by both
src/ticketrouter/templates/     Page templates
src/ticketrouter/static/        Styles and icon
src/ticketrouter/db.py          Ticket table and its checks
src/ticketrouter/__main__.py    Command line
data/tickets.csv                The data set
docs/DATA.md                    Queues, labelling rules, split, limits
docs/RESULTS.md                 Full comparison, written by the compare command
docs/QUALITY.md                 Quality report: results, errors, limits, next steps
docs/DESIGN.md                  Colours, layout, states and accessibility
docs/screenshots/               Pictures used in this README
k8s/                            Kubernetes manifests and local-up.sh
```

## Tech stack

- Python 3.13, uv
- scikit-learn: TF-IDF, logistic regression and the scores
- FastAPI, SQLAlchemy, PostgreSQL 17
- Jinja templates and plain CSS, no JavaScript
- pytest and Ruff
- Docker and Kubernetes (kind)

## Known limits

- **No sign-in.** Anyone who can reach the API can read and decide tickets.
- **Ticket text is stored as sent.** Real tickets contain personal data and
  would need a retention period. Use made-up text only.
- **Decisions do not retrain the model.** They are stored and could be used for
  that later.
- **Tables are created, not migrated.** A schema change needs a migration tool.
