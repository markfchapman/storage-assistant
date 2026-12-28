"""Household inventory. No Home Assistant imports, so speech rules can be tested offline."""

from __future__ import annotations

import re
from uuid import uuid4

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

    text = re.sub(
        r"\b(?:ikea\s+)?kal+ax+\b", "IKEA Kallax", clean(text), flags=re.IGNORECASE
    )
    return name(LABEL.sub(label, text))


def key(text: str) -> str:
    return clean(text).casefold()


def item_key(text: str) -> str:
    text = key(text)
    if text.endswith("ies"):
        return text[:-3] + "y"
    if text.endswith(("xes", "ches", "shes")):
        return text[:-2]
    if text.endswith("s") and not text.endswith(("ss", "is", "us")):
        return text[:-1]
    return text


def counted(raw: str) -> tuple[str, int | None]:
    """A leading count is optional. Preserve part numbers like 3D and 10k."""
    text = re.sub(r"^(?:some|the|my|our)\s+", "", clean(raw), flags=re.IGNORECASE)
    parts = text.split()
    for i in (2, 1):
        if len(parts) <= i:
            continue
        prefix = " ".join(parts[:i]).lower().replace("-", " ")
        count = int(prefix) if re.fullmatch(r"\d{1,9}", prefix) else NUMBERS.get(prefix)
        if count is not None:
            if not count:
                raise Problem("Please give a positive quantity.")
            return name(" ".join(parts[i:])), count
    return name(text), None


def spoken(values):
    values = list(values)
    return (
        ", ".join(values[:-1]) + (" and " if len(values) > 1 else "") + values[-1]
        if values
        else ""
    )


def blank():
    return {"places": {}, "items": {}, "history": [], "revision": 0}


def new_id():
    return uuid4().hex


class Inventory:
    def __init__(self, data):
        self.data = data
        self.places = data["places"]
        self.items = data["items"]

    def path(self, pid):
        parts = []
        while pid:
            place = self.places[pid]
            parts.append(place["name"])
            pid = place["parent"]
        return " / ".join(reversed(parts))

    def say(self, pid):
        return self.path(pid).replace(" / ", ", ")

    def descendants(self, pid):
        ids = {pid}
        while new := {k for k, p in self.places.items() if p["parent"] in ids} - ids:
            ids |= new
        return ids

    def add_place(self, title, parent=None):
        title = location(title)
        if parent and parent not in self.places:
            raise Problem("I couldn't find the parent location.")
        if parent and self.path(parent).count(" / ") >= 10:
            raise Problem("That location is nested too deeply.")
        if any(
            p["parent"] == parent and key(title) in self.labels(p)
            for p in self.places.values()
        ):
            raise Problem("That location already exists here.")
        pid = new_id()
        self.places[pid] = {"name": title, "parent": parent, "aliases": []}
        return pid

    @staticmethod
    def labels(record):
        return {key(n) for n in [record["name"], *record["aliases"]]}

    def place_matches(self, text, parent=None):
        target = key(location(text))
        full, short = [], []
        for pid, p in self.places.items():
            if parent and parent != p["parent"]:
                continue
            if target in self.labels(p):
                full.append(pid)
            elif re.fullmatch(
                r"(?:drawer|cupboard|shelf|box) " + re.escape(target), key(p["name"])
            ) or re.fullmatch(
                r"(?:drawer|cupboard|shelf|box) " + re.escape(key(p["name"])), target
            ):
                short.append(pid)
            elif not parent:
                path = key(self.path(pid)).replace(" / ", " ")
                if path == target or path.endswith(" " + target):
                    full.append(pid)
        return full or short

    def resolve(self, text, *, create=False, parent=None):
        """Prefer known paths. Infer hierarchy only from explicit nesting or labelled compartments."""
        text = location(text)
        matches = self.place_matches(text, parent)
        if len(matches) > 1:
            raise Ambiguous(
                "Please include the room or cabinet. I have "
                + spoken(self.say(p) for p in matches[:4])
                + "."
            )
        if matches:
            return matches[0]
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
            return self.add_place(text, parent)
        raise Problem(f"I don't have a location called {text}.")

    def item_id(self, text):
        target = item_key(name(text))
        for iid, item in self.items.items():
            if any(item_key(n) == target for n in self.labels(item)):
                return iid
        return None

    def item(self, text):
        iid = self.item_id(text)
        if iid is None:
            raise Problem(f"I don't have a record of {name(text)}.")
        return self.items[iid]

    def describe(self, item):
        title = item["name"]
        spots = item["spots"]

        def spot(s):
            home = f", usually in {self.say(s['home'])}" if s["at"] != s["home"] else ""
            return self.say(s["at"]) + home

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

    def find(self, text):
        target = name(text)
        if iid := self.item_id(target):
            return self.describe(self.items[iid])
        if matches := self.place_matches(target):
            return f"{target} is at {spoken(self.say(p) for p in matches)}."
        hits = [
            i
            for i in self.items.values()
            if any(item_key(target) in item_key(n) for n in self.labels(i))
        ]
        if not hits:
            return f"I don't have a record of {target}."
        return " ".join(self.describe(i) for i in hits[:5]) + (
            f" Plus {len(hits) - 5} more matches." if len(hits) > 5 else ""
        )

    def contents(self, text):
        pid = self.resolve(text)
        ids = self.descendants(pid)
        titles = [
            i["name"]
            for i in self.items.values()
            if any(s["at"] in ids for s in i["spots"])
        ]
        if not titles:
            return f"Nothing's recorded in {self.say(pid)}."
        return f"In {self.say(pid)} you'll find {spoken(titles[:10])}." + (
            f" And {len(titles) - 10} more." if len(titles) > 10 else ""
        )

    def away(self):
        lines = [
            f"{i['name']} from {self.say(s['at'])} back to {self.say(s['home'])}"
            for i in self.items.values()
            for s in i["spots"]
            if s["at"] != s["home"]
        ]
        return (
            "Put " + spoken(lines) + "."
            if lines
            else "Everything is in its usual place."
        )

    def edit(self, kind, identifier, title, aliases, parent=None, photo=None):
        records = self.items if kind == "items" else self.places
        if identifier not in records:
            raise Problem("That entry no longer exists.")
        normal = name if kind == "items" else location
        fields = {
            "name": normal(title),
            "aliases": list(dict.fromkeys(normal(n) for n in aliases)),
        }
        if len(fields["aliases"]) > 16:
            raise Problem("Please use 16 aliases or fewer.")
        if kind == "places":
            if parent and (
                parent not in records or parent in self.descendants(identifier)
            ):
                raise Problem("A location can't go inside itself.")
            fields["parent"] = parent

        def labels(entry):
            return (
                {item_key(n) for n in self.labels(entry)}
                if kind == "items"
                else self.labels(entry)
            )

        for other_id, other in records.items():
            if (
                other_id != identifier
                and (kind == "items" or other["parent"] == parent)
                and labels(other) & labels(fields)
            ):
                raise Problem("That name or alias is already in use.")
        record = records[identifier]
        record.update(fields)
        if photo is not None:
            if photo:
                if len(photo) > 160000 or not re.fullmatch(
                    r"data:image/jpeg;base64,[A-Za-z0-9+/]+=*", photo
                ):
                    raise Problem("Use a smaller JPEG photo.")
                record["photo"] = photo
            else:
                record.pop("photo", None)

    def delete(self, kind, identifier):
        records = self.items if kind == "items" else self.places
        if identifier not in records:
            raise Problem("That entry no longer exists.")
        if kind == "places" and (
            len(self.descendants(identifier)) > 1
            or any(
                identifier in (s["home"], s["at"])
                for i in self.items.values()
                for s in i["spots"]
            )
        ):
            raise Problem("Move the contents and usual homes first.")
        return records.pop(identifier)["name"]
