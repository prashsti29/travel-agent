# Travel Agent

A learning-focused multi-agent travel planning prototype.

## Run Tests

```bash
source .venv/bin/activate
pytest -q
```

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
  --traveler-count 5 \
  --total-budget 60000
```

The traveler count is the group size. The trip uses one shared total budget; it does not ask for each person's name or individual budget. Individual traveler profiles are optional and only used when explicitly supplied.

Intake also offers numbered choices for interests, dietary needs, mobility needs, pace, and dealbreakers. Choose multiple numbered interests separated by commas, use `0` or a blank answer for no dietary/mobility/dealbreaker needs, or enter `other: your text` for an unlisted preference. Solo trips prioritize close preference matching; group trips use a more varied and flexible approach.

Invalid dates, budgets, traveler counts, and pace values are retried with a short explanation.

Omit any required fields to be prompted for them one at a time. At the preference prompts, enter option numbers separated by commas (for example, `1, 4`), `0` for none where offered, or `other: your text` for a custom choice. Press Enter to accept the default pace or leave optional preferences empty.

```bash
python -m app.cli plan --destination Jaipur
```

The current intake supports groups of one to six. Required search inputs are collected before the graph runs: flights need origin, destination, and dates; stays need destination, dates, group size, and budget; activities and dining need a destination. Searches run in parallel. Each mock search makes up to three total attempts, progressively broadening results when it returns fewer than the target (3 flights, 3 stays, 5 activities, and 5 dining options). The structured graph result includes per-tool status, attempt count, and any broadening applied. Flight, stay, activity, and booking implementations remain mock-only.
