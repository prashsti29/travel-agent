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
  --traveler-name Asha \
  --traveler-budget 25000 \
  --total-budget 35000
```

Omit any fields to be prompted for them one at a time:

```bash
python -m app.cli plan --destination Jaipur
```

The current intake supports one traveler. Flight, stay, activity, and booking implementations remain mock-only.
