# Travel Agent

A learning-focused multi-agent travel planning prototype.

## Run Tests

```bash
source .venv/bin/activate
pytest -q
```

## Configure the LLM

The CLI uses Groq to generate simulated flight, stay, activity, and dining options.
Copy `.env.example` to `.env` and set `GROQ_API_KEY` before running the CLI. These
generated options are fictional learning data, not verified schedules, businesses,
prices, or availability. Automated tests use fixed providers and do not call Groq.

## Run the Milestone 1 Sample

```bash
source .venv/bin/activate
python -m app.cli sample
```

To simulate explicit human approval:

```bash
python -m app.cli sample --approved
```

## Run Conversational Intake

Supply all known fields as options:

```bash
python -m app.cli plan \
  --destination Jaipur \
  --origin Mumbai \
  --start-date 2027-02-10 \
  --end-date 2027-02-13 \
  --total-budget 60000
```

The planner currently supports individual trips only. The total budget applies to the complete trip.

Intake also offers numbered choices for interests, dietary needs, mobility needs, pace, and dealbreakers. Choose multiple numbered interests separated by commas, use `0` or a blank answer for no dietary/mobility/dealbreaker needs, or enter `other: your text` for an unlisted preference. Recommendations prioritize the individual traveler's stated preferences.

Invalid dates, budgets, and pace values are retried with a short explanation.

Omit any required fields to be prompted for them one at a time. At the preference prompts, enter option numbers separated by commas (for example, `1, 4`), `0` for none where offered, or `other: your text` for a custom choice. Press Enter to accept the default pace or leave optional preferences empty.

```bash
python -m app.cli plan --destination Jaipur
```

Required search inputs are collected before the graph runs: flights need origin, destination, dates, and budget; stays need destination, dates, and budget; activities and dining need a destination and budget context. The four independent specialist searches run in parallel through a shared LLM harness and validate responses against their Pydantic output models. Flight and stay options are displayed with prices. Each search can make up to three total attempts, progressively broadening its prompt when it returns fewer than the target (3 flights, 3 stays, 5 activities, and 5 dining options). Booking remains simulated and does not create a real reservation.
