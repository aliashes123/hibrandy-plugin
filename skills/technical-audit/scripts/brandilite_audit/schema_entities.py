"""Bounded source-JSON-LD inspection. Vocabulary is bundled, so this has no network dependency."""
import json
import re
from pathlib import Path

with Path(__file__).with_name("schema-families.json").open(encoding="utf-8") as resource:
    _FAMILIES = {name: family for family, names in json.load(resource)["types"].items() for name in names}
_SCHEMA = re.compile(r"https?://(?:www\.)?schema\.org/?(?:docs/jsonldcontext\.jsonld)?$", re.I)
_IRI = re.compile(r"https?://(?:www\.)?schema\.org/([^/#]+)$", re.I)
_RULES = {
    "Organization": [("name", ("name", "legalName")), ("url or @id", ("url", "@id"))],
    "Person": [("name", ("name", "givenName", "familyName"))],
    "ContactPoint": [("contactType", ("contactType",)), ("email, telephone or url", ("email", "telephone", "url"))],
}
_FIELDS = {field for rules in _RULES.values() for _, fields in rules for field in fields}


def _term(value, context):
    if not isinstance(value, str):
        return None
    uri = _IRI.fullmatch(value)
    if uri:
        return uri[1]
    if ":" in value:
        prefix, name = value.split(":", 1)
        return name if prefix in context[1] else None
    return value if context[0] and value not in context[2] else None


def _context(definition, inherited):
    if definition is None:
        return (False, frozenset(), frozenset()), False
    definitions = definition if isinstance(definition, list) else [definition]
    active, prefixes, remapped = inherited[0], set(inherited[1]), set(inherited[2])
    limited = len(definitions) > 12
    for piece in definitions[:12]:
        if isinstance(piece, str):
            active = bool(_SCHEMA.fullmatch(piece))
            limited |= not active
        elif isinstance(piece, dict):
            for key, value in list(piece.items())[:32]:
                if key == "@vocab":
                    active = isinstance(value, str) and bool(_SCHEMA.fullmatch(value))
                elif isinstance(value, str) and _SCHEMA.fullmatch(value):
                    prefixes.add(key)
                elif key not in ("@language", "@version"):
                    prefixes.discard(key)
                    remapped.add(key)
                    limited = True
            limited |= len(piece) > 32
        else:
            limited = True
    return (active, frozenset(prefixes), frozenset(remapped)), limited


def _present(value):
    values = value if isinstance(value, list) else [value]
    for item in values:
        candidates = (item.get("@value"), item.get("@id")) if isinstance(item, dict) else (item,)
        if any(isinstance(v, str) and v.strip() for v in candidates):
            return True
    return False


def inspect_entities(blocks):
    nodes = {}
    pending = []
    budget = 600
    limited = len(blocks) > 30
    root = (False, frozenset(), frozenset())
    for block in blocks[:30]:
        if block.get("valid") is True and "value" in block:
            pending.append((block["value"], root))
        else:
            limited = True
    while pending and budget:
        value, ctx = pending.pop()
        budget -= 1
        if isinstance(value, list):
            children = iter(value)
        elif isinstance(value, dict):
            if "@context" in value:
                ctx, uncertain = _context(value["@context"], ctx)
                limited |= uncertain
            identity = value.get("@id")
            key = identity if isinstance(identity, str) and identity.strip() else id(value)
            types, fields = nodes.setdefault(key, (set(), set()))
            raw = value.get("@type", [])
            for item in raw if isinstance(raw, list) else [raw]:
                term = _term(item, ctx)
                if term in _FAMILIES:
                    types.add(_FAMILIES[term])
                elif not term and isinstance(item, str) and item in _FAMILIES:
                    limited = True
            for prop, data in value.items():
                normalized = "@id" if prop == "@id" else _term(prop, ctx)
                if normalized in _FIELDS and _present(data):
                    fields.add(normalized)
            children = (child for k, child in value.items() if k not in ("@type", "@context", "@value"))
        else:
            continue
        for child in children:
            if isinstance(child, (dict, list)):
                if len(pending) >= budget:
                    limited = True
                else:
                    pending.append((child, ctx))
    summary = {}
    for types, fields in nodes.values():
        for family in types:
            check = summary.setdefault(family, {"nodes": 0, "missing": []})
            check["nodes"] += 1
            for label, choices in _RULES[family]:
                if not fields.intersection(choices) and label not in check["missing"]:
                    check["missing"].append(label)
    return {"partial": bool(limited or pending), "entities": summary}
