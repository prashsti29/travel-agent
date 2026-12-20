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

The current intake supports groups of one to six. Group size is passed to accommodation and dining searches so real tools can later account for room occupancy and party size. Current mock tools return fixed sample options. Flight, stay, activity, and booking implementations remain mock-only.

The planned initial data sources and attribution requirements for Milestone 3
are documented in [DATA_SOURCES.md](DATA_SOURCES.md). Retrieval is not yet
implemented.
