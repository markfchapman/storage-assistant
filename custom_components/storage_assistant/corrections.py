"""Propose a single spoken alias for an existing inventory record."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from .inventory import (
    Ambiguous,
    Inventory,
    Problem,
    address,
    cell_label,
    close_spelling,
    key,
    name,
    spoken,
    spoken_key,
)

ALIAS_SECONDS = 120
YES = {
    "yes",
    "yes please",
    "yes, please",
    "yeah",
    "yep",
    "correct",
    "that's right",
    "yes remember it",
}
NO = {"no", "no thanks", "no, thanks", "cancel", "stop", "never mind"}


@dataclass(frozen=True)
class Correction:
    kind: str
    identifier: str
    alias: str

    def title(self, inv):
        if self.kind == "items":
            return inv.items[self.identifier]["name"]
        return inv.say(self.identifier)

    def question(self, inv, action, item="", destination="", quantity=None, tags=None):
        title = self.title(inv)
        operation = ""
        if action in ("store", "store_many", "add", "move", "take", "return"):
            verb = {
                "add": "store",
                "store_many": "store",
                "take": "temporarily move",
            }.get(action, action)
            where = ""
            if destination:
                word = "in" if verb == "store" else "to"
                where = f" {word} {destination}"
            count = f"{quantity} " if quantity else ""
            pronoun = "them all" if action == "store_many" else "it"
            tagging = f" and tag {pronoun} with {spoken(tags)}" if tags else ""
            operation = f"I'll {verb} {count}{title if self.kind == 'items' else item}{where}{tagging} if you confirm. "
        return f'{operation}Did you mean {title} and should I remember "{self.alias}" as another name for it?'

    def save(self, inv):
        record = inv.data[self.kind][self.identifier]
        if key(self.alias) in inv.labels(record):
            raise Problem("That name is already saved.")
        inv.edit(
            self.kind,
            self.identifier,
            record["name"],
            [*record["aliases"], self.alias],
            record.get("parent"),
        )
        record.setdefault("learned_aliases", {})[self.alias] = {
            "at": datetime.now(UTC).isoformat(timespec="seconds")
        }
        return f'I saved "{self.alias}" as another name for {self.title(inv)}.'


def recover_learned_aliases(inv):
    """Recognise unambiguous 0.10.0 confirmations still present in history."""
    if not any(
        r["aliases"] and "learned_aliases" not in r and not r.get("catch_all")
        for group in (inv.items, inv.places)
        for r in group.values()
    ):
        return
    events = [
        e for e in inv.data.get("history", []) if e["text"].startswith('I saved "')
    ]
    if not events:
        return
    matches = {}
    for kind in ("items", "places"):
        for identifier, record in inv.data[kind].items():
            if record.get("catch_all"):
                continue
            for alias in record["aliases"]:
                title = Correction(kind, identifier, alias).title(inv)
                message = f'I saved "{alias}" as another name for {title}.'
                matches.setdefault(message, []).append((kind, identifier, alias))
    recovered = {}
    for event in events:
        text = event["text"]
        candidates = [
            message
            for message in matches
            if text == message or text.startswith(message + " ")
        ]
        if len(candidates) != 1 or len(matches[candidates[0]]) != 1:
            continue
        kind, identifier, alias = matches[candidates[0]][0]
        recovered.setdefault((kind, identifier), {}).setdefault(
            alias, {"at": event["at"], "from_history": True}
        )
    for (kind, identifier), aliases in recovered.items():
        inv.data[kind][identifier].setdefault("learned_aliases", aliases)


def _heard(phrase, transcript):
    return bool(
        re.search(r"(?<!\w)" + re.escape(key(phrase)) + r"(?!\w)", key(transcript))
    )


def _spelling(text, record, *, unit=False):
    """Extract a single candidate, never an entire sentence or a grid path."""
    parts = re.findall(r"[\w'-]+", text)
    candidates = set()
    for label in Inventory.labels(record):
        if unit:
            label = label.removesuffix(" unit")
        size = len(label.split())
        for i in range(len(parts) - size + 1):
            phrase = " ".join(parts[i : i + size])
            if key(phrase) == label:
                return None
            left, right = spoken_key(key(phrase)), spoken_key(label)
            if left == right or close_spelling(left, right):
                candidates.add(phrase)
    return candidates.pop() if len(candidates) == 1 else None


def proposal(inv, action, *, item="", location="", transcript):
    """Only offer unique matches and spellings present in the user's own words."""
    iid = inv.item_id(item) if item else None
    # The AI may have normalised a spelling before calling the tool. In that
    # case only consider a variant of that same record in the actual transcript.
    spelling = item
    if iid and not _heard(item, transcript):
        spelling = _spelling(transcript, inv.items[iid])
    if spelling and not inv.item_id(spelling) and _heard(name(spelling), transcript):
        matches = inv.similar_items(spelling)
        if len(matches) == 1:
            if iid and inv.items[iid] is not matches[0]:
                return None
            match_id = next(
                k for k, record in inv.items.items() if record is matches[0]
            )
            return Correction("items", match_id, name(spelling))
        if matches:
            return None
    if action == "find" and not iid:
        location = item
    if not location:
        return None
    try:
        pid = inv.lookup_place(location)
    except Ambiguous:
        return None
    except Problem:
        suggestions = inv.suggested_place_ids(location)
        if len(suggestions) != 1:
            return None
        pid = suggestions[0]
    if cell_label(key(inv.places[pid]["name"])):
        pid = inv.places[pid]["parent"]
    if not pid:
        return None
    place = inv.places[pid]
    if place.get("area_id") or place.get("catch_all"):
        return None
    alias = _spelling(address(location), place, unit=True)
    if (
        not alias
        and _heard(place["name"], location)
        and not _heard(place["name"], transcript)
    ):
        alias = _spelling(transcript, place, unit=True)
        if alias:
            try:
                if inv.lookup_place(alias) != pid:
                    return None
            except Problem:
                return None
    if alias and _heard(alias, transcript) and key(alias) not in inv.labels(place):
        return Correction("places", pid, alias)
    return None
