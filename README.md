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
  --start-date 2027-02-10 \
  --end-date 2027-02-13 \
  --traveler-count 2 \
  --traveler-name Asha \
  --traveler-budget 25000 \
  --total-budget 60000
```

For multiple travelers, the CLI asks for the remaining traveler names and budgets. It then collects preferences such as interests, dietary needs, mobility needs, pace, dealbreakers, and other context.

Invalid dates, budgets, traveler counts, and pace values are retried with a short explanation.

Omit any fields to be prompted for them one at a time:

```bash
python -m app.cli plan --destination Jaipur
```

The current intake supports one to six travelers. Flight, stay, activity, and booking implementations remain mock-only.
