# Design

TicketRouter looks like a sorting room. Every queue has its own pigeonhole
colour, and the name is always shown with it, so colour is never the only
clue. Amber means a person is needed.

## Screens

| Page | Purpose |
| --- | --- |
| `/` | Paste a message and route it. Four examples, the six queues, the latest tickets |
| `/tickets/{id}` | Where a ticket went and why: rules, model, confidence against the threshold |
| `/review` | Tickets waiting for a person, oldest first, each with a choice of six queues |
| `/tickets` | All tickets, filtered by status, 25 per page |

The pages use plain HTML forms and no JavaScript. A form sends, the server
answers with a redirect to the result, so reloading never sends twice.

## Colours

| Token | Value | Use |
| --- | --- | --- |
| `--ink` | `#1d2b2b` | Text and header |
| `--muted` | `#4f5d5d` | Secondary text |
| `--bg` | `#f3f1ec` | Page |
| `--accent` | `#0e6a63` | Links, buttons, confident model |
| `--amber` | `#8a5300` | Waiting for a person, unsure model |

| Queue | Text on background |
| --- | --- |
| Delivery | `#1c4a85` on `#e4eefa` |
| Returns | `#62287f` on `#f1e7f8` |
| Billing | `#1b6033` on `#e3f3e7` |
| Account | `#85350f` on `#fcebe2` |
| Product questions | `#634a00` on `#f8f0d3` |
| Technical | `#36424e` on `#e9edf1` |

Every text pair has a contrast of at least 4.5:1.

## Layout

- Up to 68rem wide. The home page has two columns from 56rem, one below.
- Ticket rows put the queue on the right and move it under the text below 40rem.
- The six queue choices fill as many columns as fit, one per row on a phone.

## States

- **Empty.** The list and the review page say that nothing is there yet and
  link to the form.
- **Refused text.** The form keeps what was typed, marks the field and says
  why. The page title starts with "Error:".
- **Decided twice.** The second person sees the ticket with the first
  decision and a note that it stays.
- **Errors.** 404, 422 and 500 get a page with a way back. A 500 page never
  shows details. The API keeps answering in JSON.

## Accessibility

- Skip link first, visible focus, the current page marked in the menu.
- The confidence bar is a picture for sighted users. The same numbers are in
  the text next to it.
- Queue choices are radio buttons in a fieldset, at least 44 px high.
- Pages set a strict Content Security Policy: no outside files, no inline
  styles or scripts.

The pages were checked with axe-core for WCAG 2.2 A and AA in Chromium at 1280
and 390 px, with no violations, and nothing scrolls sideways from 320 px.
Deciding a ticket was tried with the keyboard only. A screen reader and Safari
have not been tried.
