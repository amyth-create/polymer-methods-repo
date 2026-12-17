# Data foundry

The production system that fills the repository. Full description:
[docs/methodology/foundry.md](../docs/methodology/foundry.md).

```
work_orders/   WO-NNNN.yaml   one unit of work: extract, review, replicate or develop
runs/          RUN-NNNN.yaml  one laboratory session on one column, with raw data location
```

Show the backlog of both lines:

```bash
python scripts/foundry.py
```

Open a work order:

```bash
python scripts/foundry.py new develop "Scout poly(methyl methacrylate) on bare silica"
```

A run file is written only for an experiment that was carried out. Templates are in
`templates/work_order.template.yaml` and `templates/run.template.yaml`.
