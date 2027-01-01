# How Storage Assistant works

Storage Assistant runs inside Home Assistant. The household shares one inventory.
It remembers the last location someone recorded, so a physical move only shows
up once someone reports it. The sidebar, Assist, automations and the stock card
all use the same records. A new conversation can find items stored months ago.

For installation, start with the [README](../README.md#install-with-marketplace).
For screenshots, settings and more examples, see the [user guide](guide.md).

## Where did I leave the multimeter?

The sidebar command box works without a speaker or an AI provider. These
English commands make real changes. This example starts with an empty inventory
and Home Assistant areas named Office, Garage and Workshop.

| Command | Current location | Usual home |
| --- | --- | --- |
| Store the multimeter in the red toolbox in the garage | Garage → red toolbox | Garage → red toolbox |
| Take the multimeter to the office | Office | Garage → red toolbox |
| I've put the multimeter back | Garage → red toolbox | Garage → red toolbox |
| Move the multimeter to the workshop | Workshop | Workshop |

After the second command, **Find the multimeter** reports “Your multimeter
is in Office, usually in Garage, red toolbox.” Ask **What needs putting away?**
to get the return instructions.
Use **take** when borrowing something and **move** when giving it a new home.

## How rooms, items and counts fit together

- **Places** form a tree. Home Assistant supplies rooms and room aliases.
  Storage Assistant adds units, compartments and containers beneath them.
  Moving a toolbox changes the path of everything inside it. Renaming a room
  keeps its ID. If Home Assistant removes a room with contents, it stays under
  **Other locations**.
- **Items** have names, optional photos, aliases and tags. An alias such as
  “meter” lets you find the multimeter. A tag such as “Camping” groups different
  items across the house. Tags apply to the item across all its locations.
- **Batches** let one item live in several places. Each entry in an item's
  `spots` list has a usual place ID (`home`), a current place ID (`at`) and a
  quantity (`qty`). A move normally affects one whole batch.

For example, in **Locations → Quick setup**, create **Parts Rack** in **Office**.
Choose five columns, seven rows and letters across the columns for A1–E7.
Try **Store resistors in Parts Rack D1**, then **Store resistors in Parts Rack D2**.
The second command asks whether to move or add. Answer **add** to keep both
batches. Storing the same item there again leaves its count unchanged.

**Reusables** can have an unknown quantity. **Consumables** need a whole count
at every location, including zero. With ten AA batteries in A1 and six in A2,
**I used two AA batteries from Parts Rack A2** leaves ten in A1, four in A2
and fourteen in total. If the low-stock threshold is four, the supply is
still above it because Storage Assistant checks the household total.
An empty batch stays available for restocking and disappears from QR contents.

## How commands reach the inventory

| Entry point | What happens |
| --- | --- |
| Sidebar | Administrators can edit records directly or type English commands into the local parser. |
| Storage Assistant as the Assist agent | The same parser handles commands. It can use the speaker's room. An explicit room takes priority and **Find** searches the household. Unrecognised requests go to the selected fallback agent. |
| ChatGPT or another compatible Assist agent | Enable **Device control**, select that same agent in Storage Assistant and grant it specific tools. Start a fresh conversation after changing permissions. |
| [Automation](guide.md#automations) | Call `storage_assistant.command` with `text`. Read `speech` and `continue_conversation` from the response. Reuse the same `session` for a follow-up. As in the sidebar, supply the room if needed. |

The selected conversation agent serves two purposes. It handles fallback
questions and is the only agent eligible for the inventory's AI tools. With
**Search inventory** enabled, the local agent can also pass an unknown-item
lookup to a selected external agent. External providers may receive inventory
details. Everyone using that agent shares its permissions.

Optional permissions start off. The local parser can still store items, create
places and move batches. **Change item tags** and **Learn confirmed aliases**
also govern local commands. The [permission table](guide.md#agent-permissions)
lists the individual switches. AI deletion requires the requested phrase,
such as “Confirm delete resistors”, as the next user message on the same
device in the same conversation within two minutes. An intervening inventory
change cancels it.

**If a speaker gets it wrong**, try the same wording in the sidebar. If the
sidebar works, check the speaker's transcript, room and selected agent. With
the local agent, say **Storage Assistant status** to check the room. With
ChatGPT, check that the agent in both settings matches and that it has the
[tools for the requested operation](guide.md#keep-chatgpt-as-the-main-assistant).

## What a save does

1. The manager handles one write at a time and works on a copy. If someone
   changes the inventory while you edit a form, refresh before saving. A single request to
   [store up to 20 items](guide.md#store-several-items-together) waits for all
   answers and saves the list together. In [tidying mode](guide.md#tidying-mode)
   each accepted turn saves immediately.
2. A successful edit increments the revision and records a history entry.
   Home Assistant saves the whole inventory in one atomic write. The manager
   then updates the active copy and tells the sensors and alert handlers.
3. The low-stock sensor counts distinct low supplies. Individual supply sensors
   are optional and feed the [dashboard card](guide.md#consumables-dashboard).
   Administrators can adjust one unit at a time. Notifications and Shopping List
   are separate per-item options. Restocking above the threshold dismisses a
   notification. Shopping entries stay on the list until someone checks them off.

## What survives

| Event | What to expect |
| --- | --- |
| New chat | Inventory, saved aliases, thumbnails and up to 200 history entries persist. Answer a pending question in the original conversation on the same device. |
| Integration reload or Home Assistant restart | Home Assistant reloads the saved inventory. Pending replies and the undo snapshot live in memory and are lost. |
| Mistaken edit | Only the latest change has an undo snapshot, for four minutes. Use the same admin account for sidebar or stock card edits, or the originating local session for commands. Another edit or a room sync that changes data invalidates it. The sidebar cannot undo an AI tool call. |
| Delete a storage unit | **Delete and keep items** redirects affected homes and current locations to **Catch-all**, preserving separate batches. Review **to reassign**. |
| Rename or move a compartment | [QR labels](guide.md#scan-a-compartment) use the place ID and still work. Recreating a deleted compartment gives it a new ID. Optional household scans let signed-in users see names and counts there and below. |

**For recovery, back up the Home Assistant configuration directory.** The
inventory lives in `.storage/storage_assistant` under that directory. The
repository and installation ZIPs contain the software. The sidebar's JSON
download includes private photos and history and has no matching import action.
Use a Home Assistant backup for restoration.

## Where to pick up development

Start in [custom_components/storage_assistant](../custom_components/storage_assistant/).

| Question | Files to follow |
| --- | --- |
| How does Home Assistant load it? | `config_flow.py` defines the single entry and its options. `__init__.py` loads the store, syncs rooms and registers the panel, action and WebSocket handlers. |
| How does it interpret speech? | `conversation.py` routes local Assist requests. `manager.py` tracks sessions and calls `speech.py`. `corrections.py` handles proposed aliases. |
| How does a model make a change? | `llm.py` checks tool permissions and arguments. `ai_inventory.py` handles confirmations and translates operations into inventory requests. |
| Why did a location, count or save change? | `inventory.py` resolves names and applies inventory rules. `manager.py` owns revisions, persistence and undo. |
| Where are the screens and stock updates? | `panel.js` and `labels.js` handle management and printing. `sensor.py`, `stock_alerts.py`, `dashboard.py` and `consumables-card.js` handle supplies. |

For the original Kallax examples, find `test_original_commands` in
[test_speech.py](../tests/test_speech.py). [test_boot.py](../tests/test_boot.py)
starts Home Assistant with a temporary configuration and exercises the integration
through setup, commands, tool calls and reload. See the [development commands](../README.md#development)
to run the checks or build both installation ZIPs.
