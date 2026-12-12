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

The current booking is mock-only and does not reserve flights or accommodation.
