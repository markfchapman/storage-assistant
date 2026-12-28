"""English storage commands and short-lived, per-conversation follow-ups."""

import re
from copy import deepcopy
from dataclasses import dataclass, field

from .corrections import NO, YES, Correction, proposal
from .inventory import (
    MAX_COUNT,
    NUMBERS,
    Ambiguous,
    Inventory,
    Problem,
    amount,
    clean,
    counted,
    is_low,
    item_key,
    key,
    location,
    name,
    new_id,
    requested_tags,
    spoken,
)

MAX_STORE_ITEMS = 20


@dataclass
class Request:
    action: str
    item: str
    destination: str = ""
    source: str = ""
    qty: int | None = None
    consumable: bool = False
    tags: list[str] | None = None
    items: list[Request] | None = None


@dataclass
class Session:
    pending: Request | None = None
    correction: Correction | None = None
    correction_context: tuple | None = None
    question: str = ""
    item_index: int = 0
    queue: list[Request] = field(default_factory=list)
    tidy: bool = False
    room: str = ""
    target: str = ""
    total: int = 0
    visited: set[str] = field(default_factory=set)
    last_item: str = ""
    stock_item: str = ""
    last_at: str = ""
    last_action: str = ""
    revision: int = 0
    expires: float = 0


@dataclass
class Reply:
    text: str
    follow_up: bool = False
    unknown_item: bool = False


def match(pattern, text):
    return re.fullmatch(pattern, text, re.IGNORECASE)


def command_text(raw):
    """Strip common speech prefixes without turning general questions into actions."""
    text = re.sub(r"^(?:ok|okay|hey) nabu[, ]+", "", clean(raw), flags=re.I)
    text = re.sub(r"^please[, ]+", "", text, flags=re.I)
    text = re.sub(
        r"^(?:(?:ask|tell) storage assistant to |storage assistant[, ]+)"
        r"(?:please[, ]+)?(?=(?:also )?(?:store|add|find|locate|list|show|record|save|tag|remove)\b)",
        "",
        text,
        flags=re.I,
    )
    text = re.sub(r"[, ]+please$", "", text, flags=re.I)
    return re.sub(
        r"^(?:(?:can|could|would|will) you|i(?:'d| would) like to|i want to)[, ]+"
        r"(?:please[, ]+)?(?=(?:also )?(?:store|add|find|locate|list|show|record|save|tag|remove)\b)",
        "",
        text,
        flags=re.I,
    )


STORE_PREFIX = (
    r"(?:remember (?:that )?)?(?:i(?:'ve| have)? (?:just )?)?(also )?"
    r"(?:store|stored|put|keep|left|placed|add) "
)
TAG_CLAUSE = re.compile(
    r"(?:, *(?:and )?| and | then )(?:then )?tag "
    r"(?:it|them(?: all| both)?|all of them|both(?: of them)?)\b(.*)",
    re.I,
)


def storage_phrase(text):
    return (
        re.match(STORE_PREFIX + r"|(?:also )?(?:record|save) ", text, re.I) is not None
    )


def split_tags(text):
    return requested_tags(re.split(r", *(?:and )?| and ", text, flags=re.I))


def split_store_tags(text):
    """Separate the spoken tag instruction before interpreting the address."""
    suffix = TAG_CLAUSE.search(text)
    if not suffix:
        return text, None
    labels = re.sub(r"^(?:as|with)(?: |$)", "", suffix[1].strip(), flags=re.I)
    return text[: suffix.start()].strip(), split_tags(labels)


def item_request(text):
    """Recognise requests that explicitly mention an inventory or an item."""
    m = match(r"(also )?(?:add|store|record|save) (.+)", text)
    if not m:
        return None
    body = re.sub(
        r" (?:to|in|into) (?:(?:my|our|the) )?(?:household )?inventory(?=$|[, ]+(?:in|at|on|inside) )",
        "",
        m[2],
        flags=re.I,
    )
    item = match(
        r"(?:(?:a|an|the) )?(?:new )?item(?: (?:called|named))?(?:[, ]+(.+))?",
        body,
    )
    if item:
        body = item[1] or ""
    elif body == m[2]:
        return None
    return "add" if m[1] else "store", body


def split_location(raw, inv):
    """Handle explicit separators first, then known cabinets and labelled cells."""
    if m := match(r"(.+?)(?:, *| (?:in(?:to)?|inside|at|on|to) )(.+)", raw):
        return m[1], m[2]
    if m := match(r"(.+?) (under|above|behind|next to) (.+)", raw):
        return m[1], m[2] + " " + m[3]
    if m := match(
        r"(.+?) ((?:drawer|cupboard|shelf|box|compartment) .+|[a-z]\s?(?:\d+|one|two|three|four|five|six|seven|eight|nine))",
        raw,
    ):
        words = m[1].split()
        for cut in range(1, len(words)):
            unit = " ".join(words[cut:])
            if inv.place_matches(unit):
                return " ".join(words[:cut]), unit + " " + m[2]
        return m[1], m[2]
    words = raw.split()
    for i in range(1, len(words)):
        tail = " ".join(words[i:])
        if inv.place_matches(tail):
            return " ".join(words[:i]), tail
    return raw, ""


ITEM_SEPARATOR = re.compile(r",\s*(?:and )?|\s+and\s+", re.I)


def store_entries(parts, action="store"):
    entries = []
    for part in parts:
        title, qty = counted(part)
        entries.append(Request(action, title, qty=qty))
    return entries


def store_list(body, inv, action="store", tags=None, *, allow_missing=False):
    """Recognise a list before a shared destination, keeping comma-only addresses."""
    if address := match(r"(.+?) (?:in(?:to)?|inside|at|on|to) (.+)", body):
        titles, destination = address.groups()
    elif allow_missing and re.search(r" and [^,]+$", body, re.I):
        titles, destination = body, ""
    else:
        return None
    parts = ITEM_SEPARATOR.split(titles)
    if len(parts) < 2:
        return None
    if len(titles) <= 120 and inv.item_id(titles):
        return None
    # "Store keys, top drawer in Office" is an existing single-item shortcut.
    if len(parts) == 2 and "," in titles and not re.search(r"\band\b", titles, re.I):
        second = parts[1].strip()
        if second and (
            inv.place_matches(second)
            or re.search(
                r"\b(?:drawer|cupboard|cabinet|shelf|box|compartment|[a-z]\d+)\b",
                second,
                re.I,
            )
        ):
            return None
    if len(parts) > MAX_STORE_ITEMS:
        raise Problem(f"Please store up to {MAX_STORE_ITEMS} items at a time.")
    return Request(
        "store", "", destination, tags=tags, items=store_entries(parts, action)
    )


def split_source(raw):
    if m := match(r"(.+?) from (.+)", raw):
        return m[1], m[2]
    return raw, ""


class Dialogue:
    def __init__(
        self,
        inv: Inventory,
        session: Session,
        area=None,
        *,
        learn=False,
        allow_tags=False,
    ):
        self.learn = learn
        self.allow_tags = allow_tags
        self.area = area
        self.inv = inv
        self.s = session
        self.changes = []

    def ask(self, request, reason, prompt):
        self.s.pending = request
        self.s.question = reason
        return Reply(prompt, True)

    def respond(self, text):
        if self.s.tidy:
            return Reply(text + " What else?", True)
        return Reply(text)

    def change_tags(self, item, operation, text):
        if not self.allow_tags:
            return self.respond("Enable Change item tags in Storage Assistant first.")
        tags = split_tags(text)
        message, changed = self.inv.update_tags(item, operation, tags)
        if changed:
            self.changes.append(message)
        return self.respond(message)

    def turn(self, raw):
        s = self.s
        text = command_text(raw)
        previous_stock = s.stock_item if s.revision == self.inv.data["revision"] else ""
        s.stock_item = ""
        if s.correction:
            correction, request = s.correction, s.pending
            s.correction = s.pending = None
            s.question = ""
            if key(raw) in NO or not self.learn:
                return Reply("Cancelled. Nothing changed.")
            if key(raw) in YES:
                saved = correction.save(self.inv)
                self.changes.append(saved)
                if request.destination:
                    self.inv.lookup_place(request.destination)
                result = self.run(request, confirmed=True)
                result.text = saved + " " + result.text
                return result
        if not text or len(text) > 500:
            raise Problem("Please use a shorter storage command.")
        if match(r"(?:check )?storage assistant (?:status|voice setup)", text):
            room = (
                f"This speaker is in {self.area}."
                if self.area
                else "No speaker room was supplied."
            )
            return Reply(f"Storage Assistant is ready to store and find items. {room}")
        tags = None
        if not s.pending and storage_phrase(text):
            text, tags = split_store_tags(text)
        if match(
            r"(?:store|add|put|take|move|i've (?:taken|put)) .+ (?:here|in this room)",
            text,
        ):
            if not self.area:
                return Reply(
                    "This device has no assigned room. Please include the location."
                )
            text = re.sub(
                r" (?:here|in this room)$",
                lambda _: " in " + self.area,
                text,
                flags=re.I,
            )
        if (s.tidy or s.pending) and match(
            r"(?:i'm |all )?(finished|done|stop|finish|cancel|no(?: thanks)?|that's (?:it|all)|end)(?: tidying| tidying mode)?",
            text,
        ):
            if s.tidy:
                total, places = s.total, len(s.visited)
                result = f"Finished. Recorded {total} item{'s' if total != 1 else ''} across {places} location{'s' if places != 1 else ''}."
            else:
                result = "Cancelled. Nothing changed."
            s.pending = None
            s.queue.clear()
            s.tidy = False
            s.room = s.target = ""
            return Reply(result)
        if s.pending:
            return self.follow_up(text)
        # Leave arithmetic and non-inventory additions to the normal assistant.
        if not s.tidy and (m := match(r"add (.+?) (?:to|and|on|in) (.+)", text)):
            if re.search(r"\b(?:calendar|timer|list|playlist|queue)\b", m[2], re.I):
                return None
            if all(
                t in NUMBERS or t.replace(".", "").isdecimal()
                for t in (key(m[1]), key(m[2]))
            ):
                return None
        # Do not intercept common media, shopping list and timer commands.
        if not s.tidy and match(
            r"(?:put on .+|(?:add|remove) .+ (?:to|from) (?:my |the )?.*list|(?:what's|what is) on .+|(?:take|use) (?:a |an )?(?:photo|picture|snapshot|note|timer|break).*)",
            text,
        ):
            return None
        if m := match(r"tag (.+?) (?:as|with) (.+)", text):
            return self.change_tags(m[1], "add", m[2])
        if m := match(r"remove (?:the )?(?:(.+?) tags?|tags? (.+?)) from (.+)", text):
            return self.change_tags(m[3], "remove", m[1] or m[2])
        if m := match(r"add (?:the )?(?:(.+?) tags?|tags? (.+?)) to (.+)", text):
            return self.change_tags(m[3], "add", m[1] or m[2])
        if m := match(r"(?:no[, ]+)?i (?:said|meant) (.+)", text):
            if not s.last_at or s.revision != self.inv.data["revision"]:
                return None
            old = self.inv.places[s.last_at]
            corrected = location(m[1])
            if match(r"[a-z]\d+", corrected) and (
                prefix := match(
                    r"(drawer|cupboard|shelf|box|compartment) .+", old["name"]
                )
            ):
                corrected = prefix[1] + " " + corrected
            return self.run(
                Request(
                    s.last_action,
                    s.last_item,
                    corrected,
                    self.inv.path(s.last_at).replace(" / ", " "),
                )
            )
        if m := match(
            r"(?:where (?:does|do) (.+) (?:belong|usually go|live)|what(?:'s| is) (?:the )?usual home (?:for|of) (.+))",
            text,
        ):
            item = self.inv.item(m[1] or m[2], lookup=True)
            homes = spoken(
                self.inv.say(p["home"])
                for p in item["spots"]
                if not self.inv.places[p["home"]].get("catch_all")
            )
            if not homes:
                return self.respond(f"Please choose a new home for {item['name']}.")
            return self.respond(f"I usually keep {item['name']} in {homes}.")
        if m := match(
            r"(?:also call|add an alias for) (.+?) (?:as |called )?(.+)", text
        ):
            # Match the longest saved name to split two spoken phrases.
            words = (m[1] + " " + m[2]).split()
            for i in range(len(words) - 1, 0, -1):
                original = " ".join(words[:i])
                iid = self.inv.item_id(original)
                places = self.inv.place_matches(original)
                if not iid and len(places) != 1:
                    continue
                kind, identifier = ("items", iid) if iid else ("places", places[0])
                record = self.inv.data[kind][identifier]
                alias = name(
                    re.sub(r"^(?:as |called )", "", " ".join(words[i:]), flags=re.I)
                )
                self.inv.edit(
                    kind,
                    identifier,
                    record["name"],
                    [*record["aliases"], alias],
                    record.get("parent"),
                )
                message = f"I'll also call {record['name']} {alias}."
                self.changes.append(message)
                return self.respond(message)
            return self.respond("Please give the saved name first, then the alias.")
        if m := match(
            r"(?:(?:start|begin|enter|open) (?:a )?(?:tidying(?: mode| session)?|tidy mode)|i'm organi[sz]ing|let's tidy)(?: (?:in )?(.+))?",
            text,
        ):
            return self.start(m[1])
        if m := match(r"let's organi[sz]e(?: (.+))?", text):
            return self.start(None, m[1])
        if s.tidy:
            if not s.target:
                return self.select(text)
            if m := match(
                r"(?:next (?:drawer|location|box|shelf|cupboard|compartment)|switch to|now in)[, ]+(.+)",
                text,
            ):
                target = m[1]
                prefix = match(
                    r"next (drawer|shelf|cupboard|box|compartment)[, ]+.+", text
                )
                if prefix and match(r"[a-z]?\d+", location(target)):
                    target = prefix[1] + " " + target
                return self.select(target, sibling=True)
            if match(r"next(?: drawer| compartment| location)?", text):
                s.target = ""
                return Reply("Which location next?", True)
        if match(
            r"(?:what (?:needs|do i need|have i got that needs) (?:to be |to )?put(?:ting)? (?:away|back)|what(?:'s| is) (?:out of place|away from home)|list (?:items )?away from home)",
            text,
        ):
            return self.respond(self.inv.away())
        if m := match(
            r"(?:what(?:'s| is| do i have) (?:stored )?(?:in|inside|on)|list (?:the )?(?:contents of|items in)) (.+)",
            text,
        ):
            return self.run(Request("contents", "", destination=m[1]))
        if m := match(
            r"(?:find|locate|list|show(?: me)?|where are|what are) (?:all )?(?:(?:the|my|our) )?"
            r"(?:(?:items |things )?(?:tagged(?: with| as)?|with (?:the )?tag) (.+)|(.+) items)",
            text,
        ):
            # Keep exact item names and aliases such as "Spare items" searchable.
            if m[2] and self.inv.item_id(f"{m[2]} items"):
                return self.run(Request("find", f"{m[2]} items"))
            return self.respond(self.inv.tagged(m[1] or m[2]))
        if m := match(
            r"(?:find|locate|where (?:are|is|did i (?:put|leave|store)|can i find|have i put)|where's|do i have(?: any)?) (.+)",
            text,
        ):
            return self.run(Request("find", m[1]))
        if match(
            r"(?:what(?:'s| is) (?:running |in )?low(?: on stock)?|what (?:am i|are we) (?:running )?low on|(?:list |show )?low stock|what (?:do i|do we) need to (?:buy|restock))",
            text,
        ):
            low = [iid for iid, item in self.inv.items.items() if is_low(item)]
            if len(low) == 1:
                s.stock_item = low[0]
            return self.respond(self.inv.low_stock())
        if m := match(
            r"how many (.+?) (?:do i have|are there)(?: left)?(?: in (.+))?", text
        ):
            item = self.inv.item(m[1], lookup=True)
            ids = (
                self.inv.descendants(self.inv.lookup_place(m[2]))
                if m[2]
                else self.inv.places
            )
            counts = [p["qty"] for p in item["spots"] if p["at"] in ids]
            if not counts:
                return self.respond("None recorded there.")
            total = sum(q for q in counts if q is not None)
            if None in counts:
                return self.respond(
                    (f"I've counted {total}. " if total else "")
                    + "Some quantities are unknown."
                )
            s.stock_item = self.inv.item_id(m[1]) or ""
            return self.respond(f"You have {amount(item, total)}.")
        if m := match(
            r"(?:when did i (?:last )?(?:move|store|put away)|show history for) (.+)",
            text,
        ):
            needle = key(name(m[1]))
            for event in self.inv.data["history"]:
                if " move " in key(text) and "moved " not in key(event["text"]):
                    continue
                if needle in key(event["text"]):
                    return self.respond(f"{event['at'][:10]}. {event['text']}")
            return self.respond("No recent changes found for that item.")
        wide = match(
            r"(?:create|define|add) (?:a |an )?(?:storage )?grid (?:called |named )?"
            r"(.+?)[, ]+(\w+) wide (?:and |by )?(\w+) (?:deep|high|tall)"
            r"( (?:in|inside|within) .+)?",
            text,
        )
        grid = match(
            r"(?:create|define|add) (?:a |an )?(\w+)(?: by | *[x×] *)(\w+) "
            r"(?:grid (?:called |named )?(.+)|(.+? (?:unit|cabinet|shelf|rack)|.+ (?:in|inside|within) .+))",
            text,
        )
        if wide or grid:

            def dimension(value):
                return int(value) if value.isdecimal() else NUMBERS.get(key(value), 0)

            if wide:
                title = wide[1] + (wide[4] or "")
                rows, columns = dimension(wide[3]), dimension(wide[2])
            else:
                title, rows, columns = (
                    grid[3] or grid[4],
                    dimension(grid[1]),
                    dimension(grid[2]),
                )
            if not wide and (not rows or not columns) and not grid[3]:
                return None
            pid = self.inv.resolve(title, create=True)
            was_across = self.inv.places[pid].get("letters_across", False)
            added = self.inv.add_grid(
                pid, rows, columns, letters_across=True if wide else None
            )
            where = self.inv.say(pid)
            if not added and wide and not was_across:
                message = f"Letters now run across {where}."
                self.changes.append(message)
                return self.respond(message)
            if not added:
                return self.respond(f"Those compartments already exist in {where}.")
            message = (
                f"Added {added} compartment{'s' if added != 1 else ''} in {where}."
            )
            self.changes.append(message)
            return self.respond(message)
        if m := match(
            r"(?:create|define|add) (?:a )?(?:storage )?location (?:called |named )?(.+)",
            text,
        ):
            count = len(self.inv.places)
            pid = self.inv.resolve(m[1], create=True)
            if len(self.inv.places) == count:
                return self.respond(f"{self.inv.say(pid)} is already defined.")
            message = f"Created {self.inv.say(pid)}."
            self.changes.append(message)
            return self.respond(message)
        if m := match(
            r"(?:i(?:'ve| have)? )?(?:put (.+) back(?: from (.+))?|return(?:ed)? (.+?)(?: home| to (?:its|their) usual (?:home|place))?(?: from (.+))?)",
            text,
        ):
            item = m[1] or m[3]
            if key(item) in ("it", "them") and s.last_item:
                item = s.last_item
            return self.run(Request("return", name(item), source=m[2] or m[4] or ""))
        if m := match(
            r"(?:i(?:'ve| have)? )?(?:just )?(used|use|consumed|check out|checked out|bought|purchased|restocked|restock) (.+)",
            text,
        ):
            checkout = key(m[1]) in ("check out", "checked out")
            action = (
                "use"
                if checkout or key(m[1]) in ("use", "used", "consumed")
                else "restock"
            )
            body, source = split_source(m[2])
            if (
                action == "restock"
                and not source
                and (dest := match(r"(.+?) (?:in|for|to|into) (.+)", body))
            ):
                body, source = dest[1], dest[2]
            body = re.sub("^another ", "", body, flags=re.I)
            words, qty = counted(body, allow_bare=True)
            title = re.sub(r"^more(?: |$)", "", words, flags=re.I)
            if key(title) in ("", "of them", "them", "it"):
                previous = self.inv.items.get(previous_stock)
                if not previous or not previous.get("consumable"):
                    raise Problem("Please say the item name and the quantity.")
                title = previous["name"]
            if (
                not self.inv.item_id(title)
                and (unit := match(r"(.+?) of (.+)", title))
                and (iid := self.inv.item_id(unit[2]))
                and item_key(self.inv.items[iid].get("unit", "")) == item_key(unit[1])
            ):
                title = unit[2]
            if checkout:
                iid = self.inv.item_id(title)
                if not iid:
                    return None
                if not self.inv.items[iid].get("consumable"):
                    raise Problem(
                        "Only consumables can be checked out. To borrow an item, say take it to a location."
                    )
            if qty is None and match(r"(?:a|an|another) .+", m[2]):
                qty = 1
            return self.run(Request(action, title, source=source, qty=qty))
        if m := match(r"store (.+?) in (.+) as (?:a )?consumables?", text):
            if group := store_list(f"{m[1]} in {m[2]}", self.inv, tags=tags):
                for entry in group.items:
                    entry.consumable = True
                return self.run(group)
            title, qty = counted(m[1])
            return self.run(
                Request("store", title, m[2], qty=qty, consumable=True, tags=tags)
            )
        if m := match(r"(?:forget|remove) (.+?) from (.+)", text):
            return self.run(Request("remove", name(m[1]), source=m[2]))
        if m := match(
            r"(?:i(?:'ve| have)? )?(?:taken|took|take|borrow|temporarily move) (.+)",
            text,
        ):
            item, dest = split_location(m[1], self.inv)
            item, source = split_source(item)
            return self.run(Request("take", name(item), dest, source))
        if m := match(
            r"(?:i(?:'ve| have)? )?move(?:d)? (all )?(.+?) (?:in(?:to)?|to) (.+)", text
        ):
            title, source = split_source(m[2])
            title = name(title)
            if not self.inv.item_id(title) and self.inv.place_matches(title):
                pid = self.inv.resolve(title)
                p = self.inv.places[pid]
                parent = self.inv.resolve(m[3], create=True)
                self.inv.edit("places", pid, p["name"], p["aliases"], parent)
                message = f"Moved {title} and its contents to {self.inv.say(parent)}."
                self.changes.append(message)
                return self.respond(message)
            return self.run(Request("all" if m[1] else "move", title, m[3], source))
        if request := item_request(text):
            action, body = request
            if not body or match(r"(?:in|inside|at|to|on) .+", body):
                dest = body.partition(" ")[2]
                return self.ask(
                    Request(action, "", dest, tags=tags),
                    "item",
                    "What item would you like to store?",
                )
            if group := store_list(body, self.inv, action, tags, allow_missing=True):
                return self.run(group)
            item, dest = split_location(body, self.inv)
            title, qty = counted(item)
            return self.run(Request(action, title, dest, qty=qty, tags=tags))
        if m := match(STORE_PREFIX + r"(.+)", text):
            action = "add" if m[1] else "store"
            if group := store_list(
                m[2],
                self.inv,
                action,
                tags,
                allow_missing=not s.tidy and bool(match(r"(?:also )?store .+", text)),
            ):
                return self.run(group)
            item, dest = split_location(m[2], self.inv)
            if (
                not s.tidy
                and not dest
                and not match(r"(?:please )?(?:also )?store .+", text)
            ):
                return None
            if s.tidy and not dest and not tags:
                return self.batch(item)
            title, qty = counted(item)
            return self.run(Request(action, title, dest, qty=qty, tags=tags))
        if s.tidy:
            return self.batch(text)
        return None

    def start(self, target, room=None):
        s = self.s
        s.tidy = True
        s.total = 0
        s.visited.clear()
        s.room = name(room) if room else ""
        s.target = ""
        if target:
            return self.select(target)
        return Reply("Which location are we starting with?", True)

    def select(self, text, sibling=False):
        s = self.s
        old = len(self.inv.places)
        parent = None
        if (
            sibling
            and s.target
            and match(r"(drawer|shelf|box|cupboard|compartment) .+", text)
        ):
            parent = self.inv.places[s.target]["parent"]
        if not parent and s.room:
            parent = self.inv.resolve(s.room, create=True)

        s.target = self.inv.resolve(text, create=True, parent=parent)
        if old != len(self.inv.places):
            self.changes.append(f"Created {self.inv.say(s.target)}.")
        return Reply(f"Ready for {self.inv.say(s.target)}. What are you storing?", True)

    def batch(self, text):
        text = re.sub(r"^(?:yes[, ]+|and )", "", text, flags=re.IGNORECASE)
        requests = store_entries(ITEM_SEPARATOR.split(text))
        self.s.queue.extend(requests[1:])
        return self.run(requests[0])

    def follow_up(self, text):
        s = self.s
        pending = s.pending
        r = (
            pending.items[s.item_index]
            if pending.items and s.question != "destination"
            else pending
        )
        if r.action in ("store", "add") and s.question in ("item", "destination"):
            text, tags = split_store_tags(text)
            if tags:
                r.tags = requested_tags([*(r.tags or []), *tags])
        if s.question == "item":
            answer = re.sub(
                r"^(?:(?:it is|it's) )?(?:called |named )?", "", text, flags=re.I
            )
            if group := store_list(
                answer, self.inv, r.action, r.tags, allow_missing=True
            ):
                group.destination = group.destination or r.destination
                s.pending = None
                s.question = ""
                return self.run(group)
            item, dest = split_location(answer, self.inv)
            r.item, r.qty = counted(item)
            r.destination = dest or r.destination
        elif s.question == "move_add":
            if match(r"(?:also |just )?(?:add|another|keep both|both)(?: .*)?", text):
                r.action = "add"
            elif match(r"move(?: .*)?", text):
                r.action = "move"
                if m := match(r"move (?:them |it )?from (.+)", text):
                    r.source = m[1]
            else:
                return Reply("Please say move, add, or cancel.", True)
        elif s.question == "source":
            r.source = re.sub(r"^(?:from|in|to) ", "", text, flags=re.IGNORECASE)
        elif s.question == "quantity":
            tail, qty = counted(text, allow_bare=True)
            if qty is None or tail:
                return Reply("How many? Say a whole number or cancel.", True)
            r.qty = qty
        elif s.question == "destination":
            if match(r"here|in this room", text):
                if not self.area:
                    return Reply(
                        "This device has no assigned room. Which location should I use?",
                        True,
                    )
                r.destination = self.area
            else:
                r.destination = re.sub(r"^(?:in|to) ", "", text, flags=re.IGNORECASE)
        s.pending = None
        s.question = ""
        return self.run(pending)

    def run(self, request, *, confirmed=False):
        if request.tags and not self.allow_tags:
            raise Problem(
                "Enable Change item tags in Storage Assistant first. Nothing changed."
            )
        if (
            self.learn
            and not confirmed
            and not self.s.tidy
            and request.action
            in ("store", "add", "move", "take", "return", "find", "contents")
        ):
            correction = proposal(
                self.inv,
                request.action,
                item=request.item,
                location=request.destination,
                transcript=f"{request.item} {request.destination}",
            )
            if correction:
                self.s.correction = correction
                return self.ask(
                    request,
                    "alias",
                    correction.question(
                        self.inv,
                        "store_many" if request.items else request.action,
                        spoken(entry.item for entry in request.items)
                        if request.items
                        else request.item,
                        request.destination,
                        request.qty,
                        request.tags,
                    ),
                )
        if request.items:
            return self.store_many(request)
        if request.action == "contents":
            return self.respond(self.inv.contents(request.destination))
        if request.action == "find":
            answer = self.respond(self.inv.find(request.item))
            self.s.stock_item = self.inv.item_id(request.item) or ""
            answer.unknown_item = answer.text.startswith("I don't have a record of ")
            return answer
        messages = []
        while True:
            response = self.apply(request)
            if isinstance(response, Reply):
                if messages:
                    response.text = " ".join(messages) + " " + response.text
                return response
            messages.append(response)
            # Only tag a completed placement. Clarifications retain the request,
            # and a failed tag edit discards the entire draft.
            if request.tags:
                note, changed = self.inv.update_tags(request.item, "add", request.tags)
                messages.append(note)
                if changed:
                    self.changes.append(note)
            if not self.s.queue:
                break
            request = self.s.queue.pop(0)
        return self.respond(" ".join(messages))

    def store_many(self, request):
        """Stage the whole list until every location, move and count is settled."""
        # A correction may already have been confirmed on this turn. Keep the
        # placements separate so saving that alias cannot save part of the list.
        trial = deepcopy(self.inv)
        target = self.s.target
        if request.destination:
            try:
                target = trial.lookup_place(request.destination)
            except Ambiguous as err:
                return self.ask(request, "destination", str(err))
            except Problem:
                target = trial.resolve(request.destination, create=True)
        if not target:
            return self.ask(request, "destination", "Where should I put these items?")

        dialogue = Dialogue(trial, Session(target=target))
        seen = set()
        titles = []
        for index, entry in enumerate(request.items):
            if trial.item_id(entry.item) in seen:
                raise Problem(f"Please list {entry.item} only once.")
            response = dialogue.apply(entry)
            if isinstance(response, Reply):
                self.s.item_index = index
                return self.ask(request, dialogue.s.question, response.text)
            iid = trial.item_id(entry.item)
            seen.add(iid)
            item = trial.items[iid]
            title = item["name"]
            if entry.qty and any(
                p["at"] == target and p["qty"] == entry.qty for p in item["spots"]
            ):
                titles.append(f"{entry.qty} {title}")
            else:
                titles.append(title)
            if request.tags:
                trial.update_tags(title, "add", request.tags)

        message = f"I have {spoken(titles)} in {trial.say(target)}."
        if request.tags:
            message += f" All tagged with {spoken(request.tags)}."
        if trial.data != self.inv.data:
            self.inv.items.update(trial.items)
            self.inv.places.update(trial.places)
            self.changes.append(message)
        else:
            message += " Nothing changed."
        self.s.last_item = self.s.last_at = ""
        if self.s.tidy:
            self.s.total += len(dialogue.changes)
            self.s.visited.add(target)
        return self.respond(message)

    def apply(self, r):
        inv, s = self.inv, self.s
        iid = inv.item_id(r.item)
        item = inv.items.get(iid)
        spots = item["spots"] if item else []
        action = r.action
        if action not in ("store", "add") and not item:
            raise Problem(
                f"I don't have a record of {r.item}. Store it at its usual home first."
            )
        pid = None
        if action in ("store", "add", "move", "take", "all"):
            if not r.destination and not s.target:
                return self.ask(r, "destination", f"Where should I put {r.item}?")
            if r.destination:
                try:
                    pid = (
                        inv.lookup_place(r.destination)
                        if self.learn
                        else inv.resolve(r.destination)
                    )
                except Ambiguous as err:
                    return self.ask(r, "destination", str(err))
                except Problem:
                    pass
            else:
                pid = s.target
            if action in ("store", "add"):
                if any(p["at"] == pid for p in spots):
                    return f"I already have {item['name']} in {inv.say(pid)}."
                if action == "store" and spots:
                    return self.ask(
                        r,
                        "move_add",
                        f"I already have {item['name']} in {spoken(inv.say(p['at']) for p in spots)}. Move or add another location?",
                    )
                if any(p["home"] == pid for p in spots):
                    raise Problem("That's already a usual home. Say put the item back.")
        spot = None
        if action in ("use", "restock"):
            if action == "restock" and not item.get("consumable"):
                raise Problem(
                    "Set the item type to Consumable in Storage Assistant before restocking."
                )
            if r.qty is None:
                if item.get("consumable"):
                    return self.ask(r, "quantity", f"How many {item['name']}?")
                r.qty = 1
        if action in ("move", "take", "return", "use", "restock", "remove"):
            choices = spots
            if action == "return":
                choices = [p for p in spots if p["at"] != p["home"]]
                if not choices:
                    if any(inv.places[p["home"]].get("catch_all") for p in spots):
                        raise Problem(f"Please choose a new home for {item['name']}.")
                    return f"{item['name']} is already home."
            if action in ("use", "restock") and item.get("consumable"):
                choices = inv.current_spots(item, r.source)
            elif r.source:
                try:
                    ids = inv.descendants(inv.lookup_place(r.source))
                except Ambiguous:
                    ids = set()
                except Problem:
                    # "from the kitchen" may refer to a single "kitchen drawer".
                    prefix = key(location(r.source)) + " "
                    ids = {
                        p["at"]
                        for p in choices
                        if key(inv.places[p["at"]]["name"]).startswith(prefix)
                    }
                choices = [p for p in choices if p["at"] in ids]
            if len(choices) != 1:
                options = spoken(inv.say(p["at"]) for p in spots)
                return self.ask(
                    r, "source", f"Which location should I use for {r.item}? {options}?"
                )
            spot = choices[0]
        if action in ("store", "add", "move", "take", "all") and not pid:
            parent = None
            # D2 following D1 means a sibling when the cabinet is unambiguous.
            if spots and match(
                r"(?:(?:drawer|cupboard|shelf|box|compartment) )?[a-z]\d+",
                location(r.destination),
            ):
                parents = {
                    inv.places[p["at"]]["parent"] for p in ([spot] if spot else spots)
                }
                if len(parents) == 1:
                    candidate = parents.pop()
                    if inv.in_speaker_room(candidate):
                        parent = candidate
            pid = inv.resolve(r.destination, create=True, parent=parent)
        if action in ("store", "add"):
            if (r.consumable or (item and item.get("consumable"))) and r.qty is None:
                return self.ask(r, "quantity", f"How many {r.item} should I store?")
            if not item:
                item = {"name": r.item, "aliases": [], "spots": spots}
                if r.consumable:
                    item["consumable"] = True
                inv.items[new_id()] = item
            spots.append({"home": pid, "at": pid, "qty": r.qty})
            desc = f"{r.qty} " if r.qty is not None else ""
            message = f"Stored {desc}{item['name']} in {inv.say(pid)}."
        elif action in ("take", "return", "move"):
            if action == "return":
                pid = spot["home"]
                if inv.places[pid].get("catch_all"):
                    raise Problem(f"Please choose a new home for {item['name']}.")
            if any(p != spot and pid in (p["at"], p["home"]) for p in spots):
                raise Problem(
                    "Another batch already uses that location. Please choose a different one."
                )
            old = spot["at"]
            spot["at"] = pid
            if action == "move":
                if r.qty is not None and spot["qty"] not in (None, r.qty):
                    raise Problem(
                        "That count differs from the stored quantity. To move the whole batch, leave out the count."
                    )
                if r.qty is not None:
                    spot["qty"] = r.qty
                spot["home"] = pid
            verb = {"take": "Took", "return": "Returned", "move": "Moved"}[action]
            message = f"{verb} {item['name']} from {inv.say(old)} to {inv.say(pid)}."
        elif action == "all":
            if any(p["qty"] is None for p in spots) and any(
                p["qty"] is not None for p in spots
            ):
                raise Problem(
                    "Some quantities are unknown. Please move each batch separately."
                )
            qty = sum(p["qty"] for p in spots) if spots[0]["qty"] is not None else None
            if qty is not None and qty > MAX_COUNT:
                raise Problem("The combined count would be too large.")
            spots[:] = [{"at": pid, "home": pid, "qty": qty}]
            message = f"Moved all {item['name']} to {inv.say(pid)}."
        elif action in ("use", "restock") and item.get("consumable"):
            message = inv.adjust_stock(item, spot, action, r.qty)
        elif action in ("remove", "use"):
            if action == "use":
                if spot["qty"] is None:
                    raise Problem("I don't have a quantity for that item.")
                if r.qty > spot["qty"]:
                    raise Problem(f"Only {spot['qty']} recorded there.")
                spot["qty"] -= r.qty
                message = f"{spot['qty']} {item['name']} left in {inv.say(spot['at'])}."
            else:
                message = f"Removed {item['name']} from {inv.say(spot['at'])}."
            if action == "remove" or not spot["qty"]:
                spots.remove(spot)
                if not spots:
                    del inv.items[iid]
        self.changes.append(message)
        s.last_item = item["name"]
        if item.get("consumable") and action != "remove":
            s.stock_item = inv.item_id(item["name"])
        s.last_at = (
            pid
            if action in ("store", "add", "move", "take") and not self.s.tidy
            else ""
        )
        s.last_action = "take" if action == "take" else "move"
        if s.tidy and pid:
            s.total += 1
            s.visited.add(pid)
            return f"Added {item['name']}."
        return message
