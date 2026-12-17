"""Data foundry planning tool: shows what the foundry should work on next, and opens work orders.

Usage:
  python scripts/foundry.py                          print the backlog of both lines
  python scripts/foundry.py new <type> "<title>"     create the next work order file
                                                     type: extract | review | replicate | develop

The backlog is computed from the repository itself, so it is always current:
  extract    sources registered or screened in, but not yet mined
  review     draft records waiting for a second reader
  replicate  published records and methods no foundry run has confirmed yet
  develop    polymer and stationary phase combinations with no record at all
"""
from __future__ import annotations

import csv
import sys
from datetime import date

import yaml

from common import FOUNDRY, ROOT, Repo, load_repo, load_yaml

QUEUE = ROOT / "literature" / "queue.csv"
LEADS = ROOT / "literature" / "leads" / "unsourced_seed_values.yaml"
CONFIRMING = ("confirmed", "confirmed_with_shift")
OPEN_STATES = ("open", "in_progress", "blocked")


def backlog(repo: Repo) -> dict:
    references = repo.by_id("references")
    methods = repo.by_id("methods")
    records = repo.all_records
    polymers = repo.by_id("polymers")

    # Literature line -------------------------------------------------------------------------
    registered_dois = {(ref.get("doi") or "").lower() for ref in references.values()}
    queue_rows = []
    if QUEUE.exists():
        with open(QUEUE, newline="", encoding="utf-8") as handle:
            queue_rows = list(csv.DictReader(handle))
    to_register = [row for row in queue_rows
                   if row["status"] in ("include", "include_review") and row["doi"].lower() not in registered_dois]
    to_mine = [ref for ref in references.values() if ref.get("mining_status") in ("not_started", "in_progress")]
    to_review = ([m for m in methods.values() if m["curation_status"] == "draft"]
                 + [r for r in records.values() if r["curation_status"] == "draft"])

    # Experimental line -----------------------------------------------------------------------
    def unconfirmed(item: dict) -> bool:
        return not any(v["outcome"] in CONFIRMING for v in item.get("validations") or [])

    published = [item for item in list(methods.values()) + list(records.values())
                 if item["evidence"] != "in_house" and unconfirmed(item)]
    ready = [item for item in published if item["curation_status"] != "draft"]
    covered = {(r["_polymer"], r["stationary_phase"]) for r in records.values()}
    gaps = [(pid, phase) for pid in polymers for phase in repo.phases if (pid, phase) not in covered]
    leads = (load_yaml(LEADS) or {}).get("behaviour_leads", []) if LEADS.exists() else []

    return {
        "to_screen": [row for row in queue_rows if row["status"] in ("to_screen", "maybe")],
        "to_register": to_register,
        "to_mine": to_mine,
        "to_review": to_review,
        "to_replicate": published,
        "to_replicate_ready": ready,
        "gaps": gaps,
        "polymers_without_records": [pid for pid in polymers if not any(p == pid for p, _ in covered)],
        "leads": leads,
        "open_orders": [doc for _, doc in repo.work_orders if doc.get("status") in OPEN_STATES],
    }


def print_backlog() -> None:
    repo = load_repo()
    b = backlog(repo)
    print("DATA FOUNDRY BACKLOG\n")
    print("Literature line")
    print(f"  screen     {len(b['to_screen']):>4}  queued papers not yet decided")
    print(f"  register   {len(b['to_register']):>4}  screened-in papers not yet under data/references")
    print(f"  extract    {len(b['to_mine']):>4}  registered sources not yet fully mined")
    print(f"  review     {len(b['to_review']):>4}  draft records and methods waiting for a second reader")
    print("\nExperimental line")
    print(f"  replicate  {len(b['to_replicate']):>4}  published records and methods without a confirming run "
          f"({len(b['to_replicate_ready'])} reviewed and ready)")
    print(f"  develop    {len(b['gaps']):>4}  polymer and stationary phase combinations with no record "
          f"({len(b['polymers_without_records'])} polymers with none at all)")
    print(f"  hypotheses {len(b['leads']):>4}  unsourced leads that can seed develop orders")
    print(f"\nOpen work orders: {len(b['open_orders'])}")
    for order in sorted(b["open_orders"], key=lambda o: (o["priority"], o["id"])):
        print(f"  {order['id']}  P{order['priority']}  {order['type']:<9}  {order['status']:<11}  {order['title']}")


def new_order(order_type: str, title: str) -> None:
    repo = load_repo()
    if order_type not in repo.vocab["work_order_type"]:
        sys.exit(f"unknown type '{order_type}'. Use one of: {', '.join(repo.vocab['work_order_type'])}")
    folder = FOUNDRY / "work_orders"
    folder.mkdir(parents=True, exist_ok=True)
    numbers = [int(path.stem.split("-")[1]) for path in folder.glob("WO-*.yaml")]
    order_id = f"WO-{max(numbers, default=0) + 1:04d}"
    hypothesis = "hypothesis: null       # expected outcome and where the expectation comes from. Never data\n" \
        if order_type == "develop" else ""
    text = (
        "# See templates/work_order.template.yaml for every field with comments.\n"
        f"id: {order_id}\n"
        f"type: {order_type}\n"
        f"title: {yaml.safe_dump(title, default_style=chr(34), width=1000).strip()}\n"
        "status: open\n"
        "priority: 2\n"
        "targets:\n"
        "  references: []\n"
        "  methods: []\n"
        "  records: []\n"
        "  gaps: []               # for example {polymer: polystyrene, stationary_phase: c18-silica, goal: ...}\n"
        f"{hypothesis}"
        "acceptance: To be written before work starts. Which records must exist or change when the order closes.\n"
        "depends_on: []\n"
        "blocked_by: null\n"
        "assigned_to: null\n"
        f'created_on: "{date.today().isoformat()}"\n'
        "closed_on: null\n"
        "outputs: {runs: [], methods: [], records: [], references: []}\n"
        "notes: null\n"
    )
    path = folder / f"{order_id}.yaml"
    path.write_text(text, encoding="utf-8")
    print(f"Created {path.relative_to(ROOT)}. Fill in targets and acceptance, then run scripts/validate.py")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print_backlog()
    elif len(sys.argv) == 4 and sys.argv[1] == "new":
        new_order(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
