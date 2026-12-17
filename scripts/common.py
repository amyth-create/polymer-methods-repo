"""Shared loading code for the validator and the page generator."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SCHEMAS = ROOT / "schemas"
DOCS = ROOT / "docs"
FOUNDRY = ROOT / "foundry"


class _Loader(yaml.SafeLoader):
    """SafeLoader that keeps ISO dates as plain strings."""


_Loader.yaml_implicit_resolvers = {
    key: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_yaml(path: Path):
    with open(path, encoding="utf-8") as handle:
        return yaml.load(handle, Loader=_Loader)


@dataclass
class Repo:
    vocab: dict
    solvents_doc: dict
    phases_doc: dict
    units_doc: dict = field(default_factory=dict)
    polymers: list = field(default_factory=list)       # [(path, doc)]
    interactions: list = field(default_factory=list)   # [(path, doc)]
    methods: list = field(default_factory=list)        # [(path, doc)]
    references: list = field(default_factory=list)     # [(path, doc)]
    work_orders: list = field(default_factory=list)    # [(path, doc)]
    runs: list = field(default_factory=list)           # [(path, doc)]

    @property
    def all_records(self) -> dict:
        """Every behaviour record by id, with its polymer id added under '_polymer'."""
        out = {}
        for _, doc in self.interactions:
            if isinstance(doc, dict):
                for record in doc.get("records") or []:
                    if isinstance(record, dict) and "id" in record:
                        out[record["id"]] = {**record, "_polymer": doc.get("polymer")}
        return out

    @property
    def solvents(self) -> dict:
        return {s["id"]: s for s in self.solvents_doc.get("solvents", []) if isinstance(s, dict) and "id" in s}

    @property
    def phases(self) -> dict:
        return {p["id"]: p for p in self.phases_doc.get("stationary_phases", []) if isinstance(p, dict) and "id" in p}

    @property
    def repeat_units(self) -> dict:
        return {u["id"]: u for u in self.units_doc.get("repeat_units", []) if isinstance(u, dict) and "id" in u}

    def by_id(self, kind: str) -> dict:
        return {doc["id"]: doc for _, doc in getattr(self, kind) if isinstance(doc, dict) and "id" in doc}

    def records_for(self, polymer_id: str) -> list:
        for _, doc in self.interactions:
            if isinstance(doc, dict) and doc.get("polymer") == polymer_id:
                return doc.get("records") or []
        return []


REVIEW_FIELDS = ("reviewed_by", "reviewed_on", "review_hash")


def person(text) -> str:
    """Name part of an extractor or reviewer entry: the text before the first comma.

    Case and spacing are ignored, so 'Claude, from the abstract' and 'claude' are the same person.
    """
    return " ".join(str(text or "").split(",")[0].split()).casefold()


def _plain(node):
    """Make 50 and 50.0 hash alike, so a cosmetic rewrite of a number does not void a review."""
    if isinstance(node, dict):
        return {key: _plain(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_plain(item) for item in node]
    if isinstance(node, float) and node.is_integer():
        return int(node)
    return node


def review_hash(record: dict, references: dict) -> str:
    """Fingerprint of the content a reviewer signs for a behaviour record or a method.

    Covers every field except the status, the review fields themselves and laboratory validations
    added later, plus the DOI and URL of each cited reference. Any other change gives a new hash,
    which marks the review as stale.
    """
    content = {key: value for key, value in record.items()
               if key not in ("curation_status", "validations") and not key.startswith("_")}
    content["provenance"] = {key: value for key, value in (record.get("provenance") or {}).items()
                             if key not in REVIEW_FIELDS}
    content["_sources"] = {
        citation["key"]: [(references.get(citation["key"]) or {}).get("doi"),
                          (references.get(citation["key"]) or {}).get("url")]
        for citation in record.get("references") or []}
    canonical = json.dumps(_plain(content), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def _load_dir(folder: Path) -> list:
    return [(path, load_yaml(path)) for path in sorted(folder.glob("*.yaml"))] if folder.exists() else []


def load_repo() -> Repo:
    return Repo(
        vocab=load_yaml(DATA / "vocab.yaml"),
        solvents_doc=load_yaml(DATA / "solvents.yaml") or {},
        phases_doc=load_yaml(DATA / "stationary_phases.yaml") or {},
        units_doc=(load_yaml(DATA / "repeat_units.yaml") or {}) if (DATA / "repeat_units.yaml").exists() else {},
        polymers=_load_dir(DATA / "polymers"),
        interactions=_load_dir(DATA / "interactions"),
        methods=_load_dir(DATA / "methods"),
        references=_load_dir(DATA / "references"),
        work_orders=_load_dir(FOUNDRY / "work_orders"),
        runs=_load_dir(FOUNDRY / "runs"),
    )
