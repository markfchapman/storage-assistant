"""Household inventory. No Home Assistant imports, so speech rules can be tested offline."""

from __future__ import annotations

import re
from contextlib import suppress
from uuid import uuid4

MAX_ALIASES = 16
MAX_TAGS = 32

SMALL = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = [
    "zero",
    "ten",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
]
NUMBERS = {name: i for i, name in enumerate(SMALL)}
NUMBERS.update({name: i * 10 for i, name in enumerate(TENS)})
NUMBERS.update({"a hundred": 100, "one hundred": 100, "a dozen": 12})
NUMBERS.update(
    {
        f"{t} {u}": i * 10 + j
        for i, t in enumerate(TENS)
        if i > 1
        for j, u in enumerate(SMALL[:10])
        if j
    }
)
LABEL = re.compile(
    r"\b([a-z])(?:[- ](" + "|".join(SMALL[:11]) + r")|[- ]?(\d+))\b", re.IGNORECASE
)


class Problem(ValueError):
    """A request needs a clearer instruction."""


def clean(text: str) -> str:
    return " ".join(text.replace("’", "'").strip(" \t.,!?").split())


def item_description(text, *, required=False):
    """Use the same plain text limits for the editor and dictation."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if required and not text:
        raise Problem("Please provide the text for the item description.")
    if len(text) > 1000:
        raise Problem("Use up to 1,000 characters for the description.")
    return text


def item_tags(values):
    """Keep display spelling and order without creating duplicate group names."""
    tags = {}
    for value in values:
        tag = clean(value)
        if not tag:
            continue
        if len(tag) > 60 or "," in tag:
            raise Problem(
                "Use up to 60 characters per tag and separate tags with commas."
            )
        tags.setdefault(tag.lower(), tag)
        if len(tags) > MAX_TAGS:
            raise Problem(f"Use up to {MAX_TAGS} tags per item.")
    return list(tags.values())


def requested_tags(values):
    """Reject incomplete voice edits instead of applying a partial list."""
    if not values or any(not clean(value) for value in values):
        raise Problem("Please name each tag to change.")
    return item_tags(values)


def name(text: str) -> str:
    text = re.sub(
        r"^(?:(?:the|my|our|some|a|an)\s+)+", "", clean(text), flags=re.IGNORECASE
    )
    if not text or len(text) > 120:
        raise Problem("Please use a name between 1 and 120 characters.")
    return text


class Ambiguous(Problem):
    """Several locations are a match."""


def location(text: str) -> str:
    def label(m):
        number = (m[2] or m[3]).lower()
        return m[1].upper() + str(NUMBERS.get(number, number))

    return name(LABEL.sub(label, clean(text)))


def key(text: str) -> str:
    return clean(text).casefold()


def cell_label(text: str) -> str:
    """Use the same grid address for A1, drawer A1 and compartment A1."""
    match = re.fullmatch(
        r"(?:(?:drawer|cupboard|shelf|box|compartment) )?([a-z]\d+)", text
    )
    return match[1] if match else ""


def address(text: str) -> str:
    """Accept spoken grid positions and a path copied from the sidebar."""
    text = location(text)
    if re.search(r"\s[/›>]\s", text):
        text = re.sub(r"^home\s+[/›>]\s+", "", text, flags=re.I)
        text = re.sub(r"\s+[/›>]\s+", " ", text)
    text = re.sub(
        r"\b(?:(?:in|at|on)\s+)?(?:position|slot|cell|compartment)\s+(?=[a-z]\d+\b)",
        "",
        text,
        flags=re.I,
    )
    text = re.sub(r"\s+at\s+(?=[a-z]\d+\b)", " ", text, flags=re.I)
    return re.sub(
        r"^((?:(?:drawer|shelf|cupboard|box) )?[a-z]\d+) (?:of|on) ",
        r"\1 in ",
        text,
        flags=re.I,
    )


def spoken_key(text: str) -> str:
    """Fold repeated letters in words without changing part codes such as AAA."""
    return re.sub(r"\b[a-z]{4,}\b", lambda m: re.sub(r"([a-z])\1+", r"\1", m[0]), text)


def close_spelling(first: str, second: str) -> bool:
    """A single edit or transposition in a longer word, for suggestions only."""
    if min(len(first), len(second)) < 5 or abs(len(first) - len(second)) > 1:
        return False
    if not first.isalpha() or not second.isalpha():
        return False
    if len(first) < len(second):
        first, second = second, first
    for i, char in enumerate(second):
        if first[i] != char:
            if len(first) > len(second):
                return first[i + 1 :] == second[i:]
            return first[i + 1 :] == second[i + 1 :] or (
                first[i : i + 2] == second[i : i + 2][::-1]
                and first[i + 2 :] == second[i + 2 :]
            )
    return True


def short_match(target, cell, title, labels):
    """Allow shorter spoken names while keeping exact names available."""
    if cell:
        return any(cell_label(label) == cell for label in labels)

    # Speech recognition can drop a doubled consonant or transcribe a hard
    # initial C as K. Leave short labels and alphanumeric codes untouched.
    def spoken_form(text):
        folded = spoken_key(text.removesuffix(" unit"))
        return re.sub(r"\bc(?=[aou][a-z]{2,}\b)", "k", folded)

    query = spoken_form(target)
    if len(query) >= 4 and any(
        spoken_form(label) == query or spoken_form(label).endswith(" " + query)
        for label in labels
    ):
        return True
    prefix = r"^(?:drawer|cupboard|shelf|box|compartment) "
    return re.sub(prefix, "", title) == target or re.sub(prefix, "", target) == title


def item_key(text: str) -> str:
    text = key(text)
    if text.endswith("ies"):
        return text[:-3] + "y"
    if text.endswith(("xes", "ches", "shes")):
        return text[:-2]
    if text.endswith("s") and not text.endswith(("ss", "is", "us")):
        return text[:-1]
    return text


def counted(raw: str, *, allow_bare=False) -> tuple[str, int | None]:
    """A leading count is optional. Preserve part numbers like 3D and 10k."""
    text = re.sub(r"^(?:some|the|my|our)\s+", "", clean(raw), flags=re.IGNORECASE)
    parts = text.split()
    for i in (2, 1):
        if len(parts) < i or (len(parts) == i and not allow_bare):
            continue
        prefix = " ".join(parts[:i]).lower().replace("-", " ")
        count = int(prefix) if re.fullmatch(r"\d{1,9}", prefix) else NUMBERS.get(prefix)
        if count is not None:
            if not count:
                raise Problem("Please give a positive quantity.")
            return name(" ".join(parts[i:])) if parts[i:] else "", count
    return name(text), None


def spoken(values):
    values = list(values)
    return (
        ", ".join(values[:-1]) + (" and " if len(values) > 1 else "") + values[-1]
        if values
        else ""
    )


MAX_COUNT = 999_999_999


def stock_total(item):
    """Never infer a total from a partial count."""
    counts = [spot["qty"] for spot in item["spots"]]
    return None if None in counts else sum(counts)


def is_low(item):
    return bool(
        item.get("consumable")
        and (total := stock_total(item)) is not None
        and total <= item.get("minimum", 0)
    )


def amount(item, count):
    unit = item.get("unit")
    return f"{count} {unit} of {item['name']}" if unit else f"{count} {item['name']}"


def blank():
    return {"places": {}, "items": {}, "history": [], "revision": 0}


def new_id():
    return uuid4().hex


class Inventory:
    def __init__(self, data, area_id=None):
        self.data = data
        self.places = data["places"]
        self.items = data["items"]
        self.stock_operation = None
        # Scoped to this utterance. Standalone commands retain household-wide lookup.
        self.room = (
            next(
                (pid for pid, p in self.places.items() if p.get("area_id") == area_id),
                None,
            )
            if area_id
            else None
        )

    def in_speaker_room(self, pid):
        if not self.room:
            return True
        while pid and pid != self.room:
            pid = self.places[pid]["parent"]
        return pid == self.room

    def sync_areas(self, areas: dict[str, tuple[str, list[str]]]) -> None:
        """Link HA areas to roots without changing IDs or moving existing contents."""
        linked = {p["area_id"]: pid for pid, p in self.places.items() if "area_id" in p}
        used = {p["parent"] for p in self.places.values()}
        for item in self.items.values():
            for spot in item["spots"]:
                used.update((spot["at"], spot["home"]))

        for area_id in linked.keys() - areas.keys():
            pid = linked[area_id]
            p = self.places[pid]
            # Keep removed rooms as ordinary locations if the user has data there.
            if pid in used or p["aliases"] or p.get("photo"):
                p.pop("area_id")
                p.pop("area_aliases", None)
            else:
                del self.places[pid]

        for area_id, (title, aliases) in areas.items():
            pid = linked.get(area_id)
            if not pid:
                # Only adopt a unique root with the same name. An alias or a
                # similarly named drawer inside another room isn't a match.
                roots = [
                    k
                    for k, p in self.places.items()
                    if not p["parent"]
                    and not p.get("area_id")
                    and not p.get("catch_all")
                    and key(p["name"]) == key(title)
                ]
                if len(roots) == 1:
                    pid = roots[0]
                else:
                    pid = new_id()
                    self.places[pid] = {"parent": None, "aliases": []}
            self.places[pid].update(name=title, area_id=area_id, area_aliases=aliases)
        for pid, place in self.places.items():
            if place.get("catch_all") == 1:
                self._name_catch_all(pid)

    def _name_catch_all(self, pid):
        """Keep this system location distinct from existing rooms and voice aliases."""
        used = {
            label
            for other, place in self.places.items()
            if other != pid and not place["parent"]
            for label in self.labels(place)
        }
        root = self.places[pid]
        title = root["name"]
        number = 1
        while key(title) in used or key(title.replace("-", " ")) in used:
            number += 1
            title = f"Catch-all {number}"
        root.update(name=title, aliases=[title.replace("-", " ")])

    def _check_storage(self, pid):
        if pid and self.places[pid].get("catch_all"):
            raise Problem("Catch-all is managed automatically. Move its items instead.")

    def path(self, pid):
        parts = []
        while pid:
            place = self.places[pid]
            parts.append(place["name"])
            pid = place["parent"]
        return " / ".join(reversed(parts))

    def say(self, pid):
        """Speak the selected name first without changing the storage address."""
        place = self.places[pid]
        alias = place.get("display_alias")
        parent = self.path(place["parent"]).replace(" / ", ", ")
        title = place["name"]
        if (label := place.get("compartment_label")) and (
            code := cell_label(key(title))
        ):
            # Don't repeat the type in "the Battery Drawer (Office, Kallax, C6)".
            if alias and key(alias).endswith(" " + key(label)):
                alias = f"the {alias}"
                title = code.upper()
            else:
                title = f"{label} {code.upper()}"
        address = f"{parent}, {title}" if parent else title
        return f"{alias} ({address})" if alias else address

    def descendants(self, pid):
        ids = {pid}
        while new := {k for k, p in self.places.items() if p["parent"] in ids} - ids:
            ids |= new
        return ids

    def label_contents(self, pid):
        """Share the scanned label's display name and the item names and counts below it."""
        place = self.places[pid]
        subtree = self.descendants(pid)
        prefix = self.path(pid) + " / "
        rows = []
        for item in self.items.values():
            spots = [
                {
                    "location": self.path(s["at"]).removeprefix(prefix)
                    if s["at"] != pid
                    else "",
                    "qty": s.get("qty"),
                }
                for s in item["spots"]
                if s["at"] in subtree and s.get("qty") != 0
            ]
            if spots:
                row = {"name": item["name"], "spots": spots}
                if item.get("unit"):
                    row["unit"] = item["unit"]
                rows.append(row)
        return {
            "name": place["name"],
            "compartment_label": place.get("compartment_label"),
            "display_alias": place.get("display_alias"),
            "parent": self.path(place["parent"]),
            "items": sorted(rows, key=lambda row: row["name"].casefold()),
        }

    def add_place(self, title, parent=None):
        title = location(title)
        if parent and parent not in self.places:
            raise Problem("I couldn't find the parent location.")
        self._check_storage(parent)
        if any(
            p["parent"] == parent and key(title) in self.labels(p)
            for p in self.places.values()
        ):
            raise Problem("That location already exists here.")
        return self._insert_place(title, parent)

    def _insert_place(self, title, parent):
        if parent and self.path(parent).count(" / ") >= 10:
            raise Problem("That location is nested too deeply.")
        pid = new_id()
        self.places[pid] = {"name": title, "parent": parent, "aliases": []}
        return pid

    def add_grid(self, pid, rows, columns, *, letters_across=None):
        """Fill missing cells without renaming or replacing an occupied drawer."""
        self._check_storage(pid)
        if self.places[pid].get("area_id"):
            raise Problem("Create a shelving unit inside the room first.")
        if not 1 <= rows <= 26 or not 1 <= columns <= 26:
            raise Problem("Use 1 to 26 rows and columns.")
        if letters_across is not None:
            self.places[pid]["letters_across"] = letters_across
        if self.places[pid].get("letters_across"):
            rows, columns = columns, rows
        existing = {}
        for child_id, place in self.places.items():
            if place["parent"] == pid:
                for title in self.labels(place):
                    if code := cell_label(title):
                        existing.setdefault(code, set()).add(child_id)
        added = 0
        for row in range(rows):
            for col in range(1, columns + 1):
                label = f"{chr(65 + row)}{col}"
                matches = existing.get(label.casefold(), ())
                if len(matches) > 1:
                    raise Problem(f"More than one compartment matches {label}.")
                if not matches:
                    self._insert_place(label, pid)
                    added += 1
        return added

    @staticmethod
    def labels(record):
        labels = {key(record["name"]), *(key(n) for n in record["aliases"])}
        if label := record.get("compartment_label"):
            for title in list(labels):
                if code := cell_label(title):
                    labels.add(key(f"{label} {code}"))
        if record.get("area_id"):
            # Areas keep their original display names. Match them using the
            # same spoken form as a local location (e.g. "The Office").
            for title in [record["name"], *record.get("area_aliases", [])]:
                with suppress(Problem):
                    labels.add(key(location(title)))
        return labels

    def place_matches(self, text, parent=None):
        target = key(location(text))
        cell = cell_label(target)
        full, short = [], []
        for pid, p in self.places.items():
            if parent and parent != p["parent"]:
                continue
            # Explicit room names and aliases always override speaker context.
            if not parent and self.room:
                if p.get("area_id"):
                    if target in self.labels(p):
                        return [pid]
                    continue
                if not p.get("catch_all") and not self.in_speaker_room(pid):
                    continue
            labels = self.labels(p)
            if target in labels:
                full.append(pid)
            elif short_match(target, cell, key(p["name"]), labels):
                short.append(pid)
            elif not parent:
                path = key(self.path(pid)).replace(" / ", " ")
                if path == target or path.endswith(" " + target):
                    full.append(pid)
        if cell and target in (cell, "compartment " + cell):
            return full + short
        return full or short

    def resolve(self, text, *, create=False, parent=None):
        """Prefer known paths. Infer hierarchy only from explicit nesting or labelled compartments."""
        text = location(text)
        matches = self.place_matches(text, parent)
        if not matches and (normalized := address(text)) != text:
            text = normalized
            matches = self.place_matches(text, parent)
        if len(matches) > 1:
            raise Ambiguous(
                "Please include the room or cabinet. I have "
                + spoken(self.say(p) for p in matches[:4])
                + "."
            )
        if matches:
            return matches[0]
        if not parent and (m := re.fullmatch(r"(.+?) in (.+?) ([a-z]\d+)", text, re.I)):
            rooms = [
                pid
                for pid in self.place_matches(m[2])
                if self.places[pid].get("area_id")
            ]
            if len(rooms) == 1:
                return self.resolve(f"{m[1]} {m[3]}", create=create, parent=rooms[0])
        if not parent and (
            m := re.fullmatch(r"(.+?) (?:in|inside|within) (.+)", text, re.IGNORECASE)
        ):
            parent = self.resolve(m[2], create=create)
            return self.resolve(m[1], create=create, parent=parent)
        if not parent:
            # A known cabinet prefix is useful even when the drawer is new.
            words = text.split()
            for cut in range(len(words) - 1, 0, -1):
                base = " ".join(words[:cut])
                if self.place_matches(base):
                    parent = self.resolve(base)
                    return self.resolve(
                        " ".join(words[cut:]), create=create, parent=parent
                    )
        if parent and re.fullmatch(r"[a-z]", text, re.I):
            codes = [
                p["name"]
                for p in self.places.values()
                if p["parent"] == parent
                and re.fullmatch(re.escape(text) + r"\d+", p["name"], re.I)
            ]
            if codes:
                raise Ambiguous(
                    f"Which compartment in {self.say(parent)}? Please include the number, for example {codes[0]}."
                )
        if not re.fullmatch(
            r"(?:drawer|cupboard|shelf|box|compartment) [A-Z]?\d+", text, re.I
        ) and (
            m := re.fullmatch(
                r"(.+?) ((?:drawer|shelf|cupboard|compartment) [A-Z]?\d+|[A-Z]\d+)",
                text,
                re.IGNORECASE,
            )
        ):
            parent = self.resolve(m[1], create=create, parent=parent)
            return self.resolve(m[2], create=create, parent=parent)
        if create:
            return self.add_place(text, parent or self.room)
        raise Problem(f"I don't have a location called {text}.")

    def lookup_place(self, text):
        """Prefer the speaker's room, then a uniquely named unit elsewhere."""
        try:
            return self.resolve(text)
        except Ambiguous:
            raise
        except Problem:
            target = address(text)
            if not self.room or cell_label(key(target)):
                raise
            # A missing compartment on a local unit must not select a namesake
            # in a different room. Explicit rooms already override the speaker.
            words = target.split()
            if any(
                self.place_matches(" ".join(words[:i])) for i in range(1, len(words))
            ):
                raise
            return Inventory(self.data).resolve(target)

    def location_info(self, text=None):
        """Show the AI agent actual storage locations, including empty units."""
        if text:
            try:
                pid = self.lookup_place(text)
            except Ambiguous as err:
                return {"result": str(err), "ask_user": True}
            except Problem:
                suggestions = self.suggest_places(text)
                if not suggestions:
                    raise
                return {
                    "result": "Did you mean " + spoken(suggestions) + "?",
                    "ask_user": True,
                }
            children = [
                self.say(child)
                for child, p in self.places.items()
                if p["parent"] == pid
            ]
            return {
                "result": self.say(pid),
                "exists": True,
                "children": children[:40],
                "child_count": len(children),
            }
        units = [
            self.path(pid)
            for pid, p in self.places.items()
            if not p["parent"] or self.places[p["parent"]].get("area_id")
        ]
        return {
            "result": "Rooms and storage units",
            "locations": sorted(units)[:40],
            "total": len(units),
        }

    def suggested_place_ids(self, text):
        """Suggest similar unit names, always requiring the exact requested cell."""
        target = key(address(text))
        code = ""
        if m := re.fullmatch(
            r"(.+?) (?:(?:drawer|cupboard|box|shelf) )?([a-z]\d+)", target
        ):
            target, code = key(m[1]), m[2]
        units = {
            pid
            for pid, place in self.places.items()
            if any(
                close_spelling(spoken_key(target), spoken_key(label))
                for label in self.labels(place)
            )
        }
        matches = (
            [
                pid
                for pid, p in self.places.items()
                if p["parent"] in units
                and any(cell_label(label) == code for label in self.labels(p))
            ]
            if code
            else units
        )
        return list(matches)

    def suggest_places(self, text):
        return sorted(self.say(pid) for pid in self.suggested_place_ids(text))[:4]

    def item_id(self, text):
        target = item_key(name(text))
        for iid, item in self.items.items():
            if any(item_key(n) == target for n in self.labels(item)):
                return iid
        return None

    def similar_items(self, text):
        """Return saved names for a read-only search. Never select a write target."""
        target = spoken_key(item_key(name(text)))
        folded, near = [], []
        for item in self.items.values():
            labels = {spoken_key(item_key(label)) for label in self.labels(item)}
            if target in labels:
                folded.append(item)
            elif any(close_spelling(target, label) for label in labels):
                near.append(item)
        return folded or near

    def item(self, text, *, lookup=False):
        iid = self.item_id(text)
        if iid is None:
            if lookup and (hits := self.similar_items(text)):
                if len(hits) == 1:
                    return hits[0]
                raise Ambiguous(
                    "Which item do you mean? I found "
                    + spoken(i["name"] for i in hits[:5])
                    + "."
                )
            raise Problem(f"I don't have a record of {name(text)}.")
        return self.items[iid]

    def adjust_stock(self, item, spot, action, quantity):
        """Apply one stock delta to a previously resolved consumable batch."""
        if not item.get("consumable") or action not in ("use", "restock"):
            raise Problem("Choose a consumable to use or restock.")
        if type(quantity) is not int or not 1 <= quantity <= MAX_COUNT:
            raise Problem("Please give a positive whole quantity.")
        if spot["qty"] is None:
            raise Problem("Set a starting count before adjusting stock.")
        new = spot["qty"] + (quantity if action == "restock" else -quantity)
        if new < 0:
            raise Problem(f"Only {spot['qty']} recorded there. Nothing changed.")
        if new > MAX_COUNT:
            raise Problem("That would exceed the maximum count. Nothing changed.")
        spot["qty"] = new
        self.stock_operation = (item, action)
        verb = "Used" if action == "use" else "Added"
        message = (
            f"{verb} {amount(item, quantity)}. {new} left in {self.say(spot['at'])}."
        )
        total = stock_total(item)
        if len(item["spots"]) > 1:
            message += f" {total} in total."
        if is_low(item):
            message += " Out of stock." if total == 0 else " Stock is low."
        return message

    def current_spots(self, item, source):
        """Resolve one current storage address or the batches under a named parent."""
        if not source:
            return item["spots"]
        try:
            ids = self.descendants(self.lookup_place(source))
        except Problem:
            return []
        return [spot for spot in item["spots"] if spot["at"] in ids]

    def low_stock(self):
        items = sorted(
            (item for item in self.items.values() if is_low(item)),
            key=lambda item: key(item["name"]),
        )
        if not items:
            return "No tracked items are low."
        lines = [amount(item, stock_total(item)) for item in items[:10]]
        extra = f" Plus {len(items) - 10} more." if len(items) > 10 else ""
        return f"Low stock. You have {spoken(lines)} left." + extra

    def describe(self, item):
        title = item["name"]
        spots = item["spots"]

        def spot(s):
            if self.places[s["home"]].get("catch_all") and s["at"] != s["home"]:
                return self.say(s["at"]) + ", awaiting a new home"
            home = f", usually in {self.say(s['home'])}" if s["at"] != s["home"] else ""
            return self.say(s["at"]) + home

        if item.get("consumable"):
            total = stock_total(item)
            if total == 0:
                homes = spoken(self.say(p["home"]) for p in spots)
                return f"You're out of {title}. Usual storage is in {homes}."
            if total is not None:
                parts = spoken(f"{p['qty']} in {spot(p)}" for p in spots if p["qty"])
                locations = (
                    f"in {spot(spots[0])}" if len(spots) == 1 else f"in total, {parts}"
                )
                return f"You have {amount(item, total)} {locations}." + (
                    " Stock is low." if is_low(item) else ""
                )
        if len(spots) == 1 and spots[0]["qty"] is not None:
            return f"I have {spots[0]['qty']} {title} in {spot(spots[0])}."
        if any(p["qty"] is not None for p in spots):
            parts = [
                (str(p["qty"]) if p["qty"] is not None else "an unknown quantity")
                + " in "
                + spot(p)
                for p in spots
            ]
            return f"For {title}, I have {spoken(parts)}."
        verb = (
            "are"
            if key(title).endswith("s") and not key(title).endswith("ss")
            else "is"
        )
        return f"Your {title} {verb} in {spoken(spot(s) for s in spots)}."

    def update_description(self, text, operation, description):
        """Write only to an exact saved name or alias. Never echo private notes."""
        item = self.item(text)
        current = item.get("description", "")
        description = item_description(description, required=True)
        if operation == "append":
            # A repeated tool call must not append the same line twice.
            if current == description or current.endswith("\n" + description):
                return f"That text is already in the description for {item['name']}."
            description = item_description(current + "\n" + description)
        elif operation != "set":
            raise Problem("Choose whether to set or append to the description.")
        if description == current:
            return f"The description for {item['name']} is unchanged."
        item["description"] = description
        return f"Updated the description for {item['name']}."

    def search_descriptions(self, query):
        """Match spoken keywords locally, returning only normal inventory results."""

        def words(text):
            # Match 18V and 18 V alike, keeping AA distinct from AAA and 18 from 180.
            return set(re.findall(r"[^\W\d_]+|\d+", text.casefold()))

        terms = words(query)
        if not terms:
            raise Problem("Give a word or model number to search for.")
        matches = [
            item
            for item in self.items.values()
            if item.get("description") and terms <= words(item["description"])
        ]
        if not matches:
            return "No item descriptions matched those words."
        matches.sort(key=lambda item: key(item["name"]))
        result = " ".join(self.describe(item) for item in matches[:10])
        if len(matches) > 10:
            result += (
                f" Plus {len(matches) - 10} more matches. Try more specific words."
            )
        return result

    def update_tags(self, text, operation, values):
        """Apply only the named changes to one saved item, never a spelling guess."""
        if operation not in ("add", "remove"):
            raise Problem("Choose whether to add or remove tags.")
        requested = requested_tags(values)
        item = self.item(text)
        title = item["name"]
        current = item.get("tags", [])
        if operation == "add":
            existing = {tag.lower() for tag in current}
            added = [tag for tag in requested if tag.lower() not in existing]
            if not added:
                return f"{title} is already tagged with {spoken(requested)}.", False
            item["tags"] = item_tags([*current, *added])
            return f"Tagged {title} with {spoken(added)}.", True

        targets = {tag.lower() for tag in requested}
        removed = [tag for tag in current if tag.lower() in targets]
        if not removed:
            return f"No matching tags on {title}. Nothing changed.", False
        item["tags"] = [tag for tag in current if tag.lower() not in targets]
        return f"Removed {spoken(removed)} from the tags on {title}.", True

    def tagged(self, text):
        """List each tagged item once, with all its current locations."""
        tag = clean(text)
        target = tag.lower()
        matches = [
            item
            for item in self.items.values()
            if any(label.lower() == target for label in item.get("tags", ()))
        ]
        if not matches:
            return f"No items are tagged {tag}."
        matches.sort(key=lambda item: key(item["name"]))
        return " ".join(self.describe(item) for item in matches)

    def find(self, text):
        target = name(text)
        if iid := self.item_id(target):
            return self.describe(self.items[iid])
        try:
            pid = self.lookup_place(target)
        except Ambiguous:
            raise
        except Problem:
            pass
        else:
            return f"{target} is at {self.say(pid)}."
        # Match whole words inside longer names. A raw substring would find
        # AA batteries inside AAA batteries or X10 inside X100.
        phrase = re.compile(r"(?<!\w)" + re.escape(item_key(target)) + r"(?!\w)")
        hits = [
            i
            for i in self.items.values()
            if any(phrase.search(item_key(n)) for n in self.labels(i))
        ]
        if not hits:
            if candidates := self.similar_items(target):
                if len(candidates) == 1:
                    return "I found a close match. " + self.describe(candidates[0])
                return (
                    "Which item do you mean? I found "
                    + spoken(i["name"] for i in candidates[:5])
                    + "."
                )
            return f"I don't have a record of {target}."
        return " ".join(self.describe(i) for i in hits[:5]) + (
            f" Plus {len(hits) - 5} more matches." if len(hits) > 5 else ""
        )

    def contents(self, text):
        pid = self.lookup_place(text)
        ids = self.descendants(pid)
        titles = [
            i["name"]
            for i in self.items.values()
            if any(s["at"] in ids and s["qty"] != 0 for s in i["spots"])
        ]
        if not titles:
            return f"Nothing's recorded in {self.say(pid)}."
        return f"In {self.say(pid)} you'll find {spoken(titles[:10])}." + (
            f" And {len(titles) - 10} more." if len(titles) > 10 else ""
        )

    def away(self):
        lines, unassigned = [], []
        for item in self.items.values():
            for s in item["spots"]:
                if s["qty"] == 0:
                    continue
                if self.places[s["home"]].get("catch_all"):
                    unassigned.append(f"{item['name']} in {self.say(s['at'])}")
                elif s["at"] != s["home"]:
                    lines.append(
                        f"{item['name']} from {self.say(s['at'])} back to {self.say(s['home'])}"
                    )
        reply = []
        if lines:
            reply.append("Put " + spoken(lines) + ".")
        if unassigned:
            reply.append("Choose a new home for " + spoken(unassigned) + ".")
        return " ".join(reply) or "Everything is in its usual place."

    def edit(self, kind, identifier, title, aliases, parent=None, photo=None):
        records = self.items if kind == "items" else self.places
        if identifier not in records:
            raise Problem("That entry no longer exists.")
        if records[identifier].get("area_id") and (
            parent or title != records[identifier]["name"]
        ):
            raise Problem(
                "Rename rooms in Home Assistant. Only storage locations can be moved."
            )
        normal = name if kind == "items" else location
        fields = {
            "name": title if records[identifier].get("area_id") else normal(title),
            "aliases": list(dict.fromkeys(normal(n) for n in aliases)),
        }
        if len(fields["aliases"]) > MAX_ALIASES:
            raise Problem(f"Please use {MAX_ALIASES} aliases or fewer.")
        if kind == "places":
            self._check_storage(identifier)
            if parent and (
                parent not in records or parent in self.descendants(identifier)
            ):
                raise Problem("A location can't go inside itself.")
            self._check_storage(parent)
            fields["parent"] = parent

        # Keep the submitted spelling so a conflict identifies the name to fix.
        label_key = item_key if kind == "items" else key
        proposed = {label_key(n): n for n in (fields["name"], *fields["aliases"])}
        for other_id, other in records.items():
            if other_id == identifier or (
                kind == "places" and other["parent"] != parent
            ):
                continue
            for existing in self.labels(other):
                if conflict := proposed.get(label_key(existing)):
                    raise Problem(f'"{conflict}" is already in use.')
        record = records[identifier]
        if fields["aliases"] or "learned_aliases" in record:
            learned = {
                key(n): info for n, info in record.get("learned_aliases", {}).items()
            }
            fields["learned_aliases"] = {
                n: learned[key(n)] for n in fields["aliases"] if key(n) in learned
            }
        record.update(fields)
        if kind == "places" and (display := record.pop("display_alias", None)):
            # Editing a location may change case or remove the chosen name.
            for alias in fields["aliases"]:
                if key(alias) == key(display):
                    record["display_alias"] = alias
                    break
        if photo is not None:
            if photo:
                if len(photo) > 160000 or not re.fullmatch(
                    r"data:image/jpeg;base64,[A-Za-z0-9+/]+=*", photo
                ):
                    raise Problem("Use a smaller JPEG photo.")
                record["photo"] = photo
            else:
                record.pop("photo", None)

    def set_display_alias(self, identifier, value):
        """Choose a local location alias explicitly, independently of speech learning."""
        record = self.places.get(identifier)
        if not record:
            raise Problem("That location no longer exists. Refresh the inventory.")
        self._check_storage(identifier)
        if not value.strip():
            record.pop("display_alias", None)
            return
        target = key(location(value))
        for alias in record["aliases"]:
            if key(alias) == target:
                record["display_alias"] = alias
                return
        raise Problem("Choose a display alias from this location’s other names.")

    def edit_alias(self, kind, identifier, alias, replacement):
        """Add a comma-separated batch, or change one existing local alias."""
        record = self.data[kind].get(identifier)
        if not record:
            raise Problem("That entry no longer exists. Refresh the inventory.")
        if alias is not None and alias not in record["aliases"]:
            raise Problem("That alias no longer exists. Refresh the inventory.")
        if kind == "places":
            self._check_storage(identifier)
        title = record["name"] if kind == "items" else self.path(identifier)
        displayed = alias is not None and record.get("display_alias") == alias
        if replacement is None:
            if alias is None:
                raise Problem("Enter an alias.")
            record["aliases"].remove(alias)
            if displayed:
                record.pop("display_alias")
            record.setdefault("learned_aliases", {}).pop(alias, None)
            return f'Removed "{alias}" from {title}.'
        if alias is not None and "," in replacement:
            raise Problem("Enter one alias without commas.")
        parts = [s.strip() for s in replacement.split(",") if s.strip()]
        if not parts:
            raise Problem("Enter an alias.")
        others = [n for n in record["aliases"] if n != alias]
        if len(others) + len(parts) > MAX_ALIASES:
            raise Problem(f"Please use {MAX_ALIASES} aliases or fewer in total.")
        normal = item_key if kind == "items" else key
        parse = name if kind == "items" else location
        used = {normal(n) for n in self.labels({**record, "aliases": others})}
        additions = []
        for index, part in enumerate(parts, 1):
            try:
                new = parse(part)
            except Problem as err:
                raise Problem(f"Alias {index} is invalid. {err}") from err
            if new == alias:
                raise Problem("Enter a different alias.")
            normalized = normal(new)
            if normalized in used:
                raise Problem(f'"{new}" is already in use.')
            used.add(normalized)
            additions.append(new)
        learned = record.get("learned_aliases", {}).get(alias)
        if alias is None:
            others.extend(additions)
        else:
            others.insert(record["aliases"].index(alias), additions[0])
        self.edit(kind, identifier, record["name"], others, record.get("parent"))
        if alias is None:
            if len(additions) == 1:
                return f'Added "{additions[0]}" as an alias for {title}.'
            return f"Added {len(additions)} aliases for {title}."

        new = additions[0]
        if displayed:
            record["display_alias"] = new
        if learned:
            record["learned_aliases"][new] = learned
        return f'Changed "{alias}" to "{new}" for {title}.'

    def _rescue_spots(self, spots, removed, slots):
        """Keep separate batches editable even when several lose their location."""
        used = {s[field] for s in spots for field in ("home", "at")}
        for spot in spots:
            lost = [field for field in ("home", "at") if spot[field] in removed]
            if not lost:
                continue
            # Reuse the other end of this batch if it is already in Catch-all.
            target = next(
                (pid for pid in slots if pid in (spot["at"], spot["home"])), None
            )
            if not target:
                target = next((pid for pid in slots if pid not in used), None)
            if not target:
                number = len(slots) + 1
                if slots:
                    target = self._insert_place(f"Batch {number}", slots[0])
                else:
                    target = self._insert_place("Catch-all", None)
                    self._name_catch_all(target)
                self.places[target]["catch_all"] = number
                slots.append(target)
            used.add(target)
            for field in lost:
                spot[field] = target

    def delete_location(self, identifier, *, confirm_contents=False):
        """Remove a whole storage unit and preserve affected inventory references."""
        if identifier not in self.places:
            raise Problem("That entry no longer exists.")
        removed = self.descendants(identifier)
        for pid in removed:
            self._check_storage(pid)
            if self.places[pid].get("area_id"):
                raise Problem("Manage this room in Home Assistant's area settings.")
        affected = [
            item
            for item in self.items.values()
            if any(s["at"] in removed or s["home"] in removed for s in item["spots"])
        ]
        if (affected or len(removed) > 1) and not confirm_contents:
            raise Problem(
                "Review the contents and confirm deletion in Storage Assistant."
            )
        message = f"Removed {self.path(identifier)}."
        for pid in removed:
            del self.places[pid]
        if affected:
            slots = sorted(
                (pid for pid, p in self.places.items() if p.get("catch_all")),
                key=lambda pid: self.places[pid]["catch_all"],
            )
            for item in affected:
                self._rescue_spots(item["spots"], removed, slots)
            count = len(affected)
            message += f" Review {count} item{'s' if count != 1 else ''} in {self.path(slots[0])}."
        return message

    def delete(self, kind, identifier):
        records = self.items if kind == "items" else self.places
        if identifier not in records:
            raise Problem("That entry no longer exists.")
        title = records[identifier]["name"]
        if kind == "places":
            self.delete_location(identifier)
        else:
            del records[identifier]
        return title
