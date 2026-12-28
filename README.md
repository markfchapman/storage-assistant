# Storage Assistant

[![Licence Apache 2.0](https://img.shields.io/badge/licence-Apache%202.0-blue.svg)](LICENSE)

Remember where you put things with Home Assistant Assist. Say **“Store resistors in Parts Rack drawer D1”** and later **“Find resistors.”** A single household inventory holds locations, quantities, photos and recent changes on your Home Assistant server.

**Version 0.13.0** · English · Home Assistant Core 2026.12 or newer · Tested with Core 2026.12.3

![Storage Assistant in dark mode showing rooms and storage locations](docs/inventory.png)

## Install with Marketplace

**[Open Storage Assistant in Marketplace](https://my.home-assistant.io/redirect/hacs_repository/?owner=markfchapman&repository=storage-assistant&category=integration)**

To [add the repository manually](https://www.home-assistant.io/integrations/marketplace/#custom-repositories), sign in as a Home Assistant administrator.

1. Open **Settings → Marketplace** and select **Add from link** in the upper right.
2. Connect your GitHub account if prompted.
3. Paste `https://github.com/markfchapman/storage-assistant` into **GitHub link** and select **Add**. If asked for the type, select **Integration**.
4. Open **Storage Assistant**, select **Install**, review the version, and confirm. Restart Home Assistant if prompted.

Already installed? Open **Marketplace → Installed → Storage Assistant**. Select **⋮ → Refresh information** to check for a new release. Choose **Update** when available, restart Home Assistant and refresh your browser.

## Set up Assist

Add **Storage Assistant** under **Settings → Devices & services → Add integration** if the setup dialog did not open automatically. You can change the permissions at any time.

### Keep ChatGPT as the main assistant

1. Go to **Settings → Voice assistants** and edit the assistant used by your speaker. Keep **OpenAI Conversation** as its conversation agent. Leave your wake word, voice and speech recognition as they are.
2. Open [Agent settings → AI tools](https://www.home-assistant.io/voice_control/assist_create_open_ai_personality/) and select **Device control**. Leave the administrator-only **Home Assistant** tool set off for speakers.
3. Go to **Settings → Devices & services → Storage Assistant** and open the configuration cog. Select the **same conversation agent**. Enable **Search inventory**, **Add items** and **Move items**. Set up your locations with [Quick setup](#quick-setup). Also enable **Create locations** if you want to create missing locations by voice.
4. Save and start a fresh Assist conversation. Use an existing location. For example, say **“Store resistors in Parts Rack D1”**, then **“Find resistors.”** The first command can create the item. You do not need to enter it in the sidebar first.

All permissions start off on a new installation. Upgrades keep the previous search setting and leave all write permissions off. Each switch works independently.

| Permission | What the selected agent can do |
| --- | --- |
| Search inventory | Find items and counts, check saved storage units and compartments including empty ones, see their contents and list things to put away. |
| Learn confirmed aliases | Offer to remember another spelling of an existing item or storage location. AI agents also need **Search inventory**. This switch applies to the local agent and sidebar command box too. |
| Add items | Record a new item or another batch with an optional initial count. If the item is already elsewhere, the agent receives a follow-up question. |
| Create locations | Create storage locations and compartment grids, including missing locations during an add or move. Leave this off to restrict those operations to existing locations. |
| Move items | Move a batch to a new home, take it somewhere temporarily or put it back. |
| Change quantities | Set a positive count for an existing batch. Specify which location if there are several. |
| Delete items with confirmation | Delete an entire item from every location after a separate confirmation. |

For deletion, say the requested phrase, for example **“Confirm delete resistors”**, as the very next message in the same conversation on the same device within two minutes. A simple “yes” cannot delete anything. An intervening inventory change cancels the request.

If ChatGPT says it can only look things up, check **Add items**, the selected agent and **Device control** above. Start a new conversation after changing permissions so Assist refreshes the list of tools. To check the transcript and agent, open **Settings → Voice assistants → ⋮ → Debug** for that assistant. [Sentence triggers](https://www.home-assistant.io/triggers/conversation/) and **Prefer handling commands locally** can intercept a request before it reaches the agent.

### Use Storage Assistant as the main agent

For local handling of the English commands below, choose **Storage Assistant** as the conversation agent under **Settings → Voice assistants**. The agent selected in the integration settings handles other questions. Leave the AI permissions off if only the local agent should manage your inventory.

Say **“Storage Assistant status”** to check the connection and assigned room in this mode. Try **“Add an item”** and answer with the item name, then the location. The sidebar command box always uses local handling and bypasses the speaker.

## Manual installation

Download the installation ZIP named `storage-assistant-0.13.0.zip` from the [release page](https://github.com/markfchapman/storage-assistant/releases/latest) and extract it into your Home Assistant configuration directory. Check that `/config/custom_components/storage_assistant/manifest.json` exists. Restart Home Assistant and follow the setup steps above. Back up your configuration before replacing an existing installation.

## Rooms and locations

Open **Storage Assistant → Locations** to browse Home Assistant rooms. Use **Add sublocation** to nest storage inside a unit, or store items directly in a room. **View all items** includes everything below the selected location.

### Quick setup

1. Select **Quick setup** and choose a Home Assistant room. If you opened a room first, it is already selected. Give the unit a name and optionally add comma-separated voice aliases.
2. Select **Compartment grid** or **Single space**. To reuse another unit, select it under **Layout → Copy layout from**. Only its dimensions, letter direction and compartment types are copied. The new unit starts empty.
3. Set the width and depth from 1 to 26. For a rack five wide and seven deep, choose **5 columns**, **7 rows** and **Across the columns**. The preview shows **A1–E7**, with 35 compartments.
4. Choose **Drawer**, **Cupboard**, **Box**, **Basket** or **Custom** and tap each matching compartment. For example, enter “Pull-out bin” under **Custom**. Tap a cell again with the same type to clear it, or use **Clear** and tap several cells. Leave open spaces untyped.
5. Select **Create unit**. The unit opens immediately. You can tap a compartment to add an item or say **“Store resistors in Workshop rack drawer D2.”**

![Quick setup showing a five-column, seven-row rack with several compartment types in the Office](docs/quick-setup.png)

On an existing grid, use **Edit types** to change several compartments in one save. Addresses, stored items and usual homes stay in place. **Undo last edit** can reverse a recent setup or type change in one step.

To keep location creation in the UI while using ChatGPT to manage items, enable **Search inventory**, **Add items** and **Move items** and leave **Create locations** off. If the speaker often mishears a unit's name, add the alternate spelling as a voice alias.

### Use the speaker's room

Assign the voice device to its room in Home Assistant. AI tools use the area of the device supplied by Assist. The local Storage Assistant agent also checks the Assist satellite's own area first. An explicitly named room or room alias takes priority.

- In the office, say **“Store resistors in Parts Rack D1.”** The speaker's area supplies **Office**.
- Say **“Store fuses in Parts Rack D1 in the garage”** to choose another room.
- **“What's in Parts Rack D1?”** checks the speaker's room. **“Find resistors”** searches the whole home.

The room comes from the speaker's configuration. If Assist supplies no assigned area, commands use household-wide location matching. The sidebar and command action also have no speaker context. Include a room when creating a location there. If more than one location matches, specify the room and storage unit.

With a compatible AI agent, a named unit can also be found outside the speaker's room if there is no local match and the address is unambiguous. A bare code such as **A1** stays in the speaker's room. When a local unit exists but lacks the requested compartment, specify another room explicitly.

**Already have a unit?** Open it under **Other locations** or in its current room. Choose **Edit** and set **Inside** to the correct room to move the unit and everything in it. Do this before using a room's speaker to store things there. New locations are created inside the speaker's room.

### When Assist hears a different spelling

Try **“Store the temperature probe in Parts Rack position A one”** and then ask **“What's in Parts Rack A1?”** You can leave **Create locations** off. **Search inventory** lets the agent check a unit and its compartments even when they are empty. The agent can request up to 40 locations at a time or look up a specific address.

Storage Assistant recognises common variations such as doubled letters and a hard initial C or K in a unit name. It prefers exact names and aliases. If several units match, include the room. You can [add another name](#review-and-correct-aliases) before using the unit with Assist.

**Find** also checks similar item spellings and reports the saved name with the location. A spelling suggestion alone cannot change an existing item, its count or its locations. Save the spelling as an alias to use it for changes.

### Learn from voice corrections

Open **Settings → Devices & services → Storage Assistant** and select the configuration cog. Enable **Learn confirmed aliases**. For ChatGPT, also enable **Search inventory** and start a fresh Assist conversation. You can leave **Create locations** off. Learning is off by default.

For example, suppose Assist hears “Calax” when you say “Kallax”.

1. Say **“Store the temperature probe in Calax A1.”**
2. Storage Assistant asks whether you mean the Kallax in the Office and want to remember “Calax”.
3. Say **“Yes.”** It saves “Calax” on the unit and finishes storing the probe in A1. The same alias works for other compartments, including **“What's in Calax B2?”**

The same process works for items. If you saved **Dremmel**, confirming **“Find Dremel”** adds **Dremel** to that item. You can then use either spelling to find or move it. Names, counts, photos and printed labels are preserved.

Only a single clear match is offered. Answer the specific question immediately, in the same conversation on the same device, within two minutes. **No**, a different request or an inventory edit cancels the offer. For AI conversations, the integration checks the transcribed words and the previous question. If the assistant changes the question or no transcript is available, you can still add an alias manually.

Aliases are shared by the household. Turning learning off stops new offers and keeps the names you already confirmed.

### Review and correct aliases

Open **Storage Assistant → Aliases** as an administrator. You can add names in advance, even with **Learn confirmed aliases** switched off.

1. Choose **Add alias**. Search by name or room and optionally filter by **Items** or **Locations**.
2. Select an existing item, room, storage unit or compartment. Check the full path if two compartments have the same label.
3. Enter one name or separate several names with commas. For example, select Kallax, enter `Calax, Kalax, Hobby rack` and choose **Save 3 aliases**.

Each item or location can have up to 16 aliases, including learned names. Extra spaces and empty entries are ignored. If a name conflicts or is invalid, the list stays open for corrections and nothing is saved. **Undo last edit** reverses the whole batch. You can still edit or remove each saved name separately.

You can also enter `Rotary tool, Mini drill` for the item “Dremmel”. Then say **“Move the rotary tool to Hobby rack B2.”** An alias on a unit works across its compartments. Room aliases added here stay in Storage Assistant.

Choose **Other aliases** to see manual entries and older names of unknown origin. Choose **Learned** to see confirmed voice corrections, newest first.

![The Aliases tab with learned corrections, their dates and the items or locations they refer to](docs/aliases.png)

- **Edit** changes one spelling. The original learning date stays with it.
- **Remove** asks for confirmation and leaves the item or location and its other names intact. A similar spelling may still be suggested in a future search.
- **Undo last edit** reverses the latest change within four minutes, before another change or restart.

Version 0.10.0 stored learned and manual names together. Where a saved confirmation in the last 200 changes uniquely identifies a current alias, the tab shows **Learned** with **From history**. Use **All aliases** to include manual names and older aliases without a matching history entry. Home Assistant area aliases remain in Home Assistant's area settings.

### More ways to set up compartments

1. When adding a location, expand **Create labelled compartments**. On an existing unit, open **Edit → Compartment layout**.
2. Choose whether letters run **Across the columns** or **Down the rows**. Enter the physical width in columns and depth in rows, from 1 to 26 each. Check the address preview before saving.
3. Open a compartment and tap **Add item** to store something there. Use **Edit → Compartment type** to describe it in your own words, such as “Drawer”, “Cupboard” or “Pull-out bin”. Use **Add sublocation** for separate boxes or drawers that share one compartment.

With the local agent or an AI agent allowed to create locations, **“Create a grid called Parts Rack five wide and seven deep”** creates 35 compartments, with A1 to E1 across the first row and A7 to E7 across the last. Substitute your own name and dimensions. To choose another room, say **“Create a grid called Seed Trays in the greenhouse three wide and four deep.”**

![A user-defined parts rack with lettered columns, numbered rows and optional labels](docs/compartments.png)

A complete rectangle starting at A1 appears as a grid. Other locations appear in a list. Entering dimensions fills missing compartments and preserves existing ones. To change the display direction without adding compartments, leave both dimensions blank. Existing labels and stored items stay together.

Room names and voice aliases come from Home Assistant. Storage Assistant links a matching top-level location by name, ignoring case, and keeps its contents, photos and local aliases. Renaming a room in Home Assistant updates the paths automatically. When you delete an area, a room with stored items, usual homes, child locations or local details stays under **Other locations**. Empty rooms disappear. Adding storage locations never changes your Home Assistant areas.

The sidebar follows your active Home Assistant theme, including dark mode. You can switch themes without reloading the panel.

### Delete a unit and keep its items

In **Locations**, open a unit or compartment and choose **Edit → Delete**. Review the number of nested locations and the affected items. Choose **Delete and keep items** to remove the unit and its sublocations. Their QR labels stop working. To reverse the deletion, use **Undo last edit** in the same account within four minutes, before another change or restart.

![Deletion preview for a unit with 35 nested locations and three affected items](docs/catch-all.png)

Storage Assistant creates a protected **Catch-all** location the first time it needs one. It replaces only the current locations and usual homes that were deleted. For example, if you took a multimeter to the kitchen and deleted its usual drawer, it still shows up in the kitchen. If you already have a location called Catch-all, the automatic one gets a separate name.

Select **to reassign** at the top of the inventory to review the affected items. Open an item to choose its new home or current location, or say **“Move multimeter to the toolbox.”** Counts, photos and aliases stay with each item. Multiple batches stay separate under Catch-all, with extra entries such as **Batch 2** so you can move each independently.

## Printable labels

Open **Storage Assistant → Locations**, open a unit and select **Print labels**. All of its immediate compartments are selected in their physical order. Tap individual addresses to toggle them, or use **Clear** to start a smaller batch. You can include a label for the unit itself. For a single replacement, open that compartment and choose **Print labels**.

Choose A4 or US Letter and a label size. The preview shows the address, the compartment type if set, and an optional location path. Use the arrows to check longer names. The sheet has dashed cutting guides for plain paper or full-sheet adhesive stock.

| Label size | A4 labels per sheet | US Letter labels per sheet |
| --- | ---: | ---: |
| Compact, 45 × 25 mm | 40 | 36 |
| Standard, 60 × 30 mm | 24 | 24 |
| Large, 90 × 40 mm | 12 | 12 |

Select **Print / Save PDF** and use the browser's print dialog. Match the paper size, use **100%** scale and switch off headers and footers. If the Companion app has no print dialog, open Home Assistant in a desktop browser.

![Print labels dialog for a five by seven rack using a sample Home Assistant address](docs/labels.png)

### Scan a compartment

Turn on **Include QR codes** if you want a phone scan to open current contents. Scan the preview before printing a whole sheet. Choose the destination that works with your phone.

- **Phone browser** uses your current Home Assistant address by default. Enter an address your phone can reach, such as `http://homeassistant.local:8123` on your home network or your existing remote access address. Use just the server address and port. A browser code depends on that address staying usable.
- **Home Assistant app** uses a [Companion app navigation link](https://companion.home-assistant.io/docs/integrations/url-handler/). This requires the app and a scanner that opens `homeassistant://` links. If your camera only recognises web links, choose **Phone browser**.

Your phone must be signed in to the same Home Assistant instance. By default, only administrators can open label links. To share with regular accounts, follow the steps below.

The browser generates the QR code locally. It contains the destination and the permanent location ID. Anyone who scans a web code can read the server address. The code contains no login token, item names, quantities or photos.

The contents page includes nested locations. If you have several batches of one item, only the batches currently in the scanned location appear. Changing the contents, moving a unit or renaming it preserves the link. Deleting and recreating a compartment gives it a new ID, so print a new label for it.

![Example phone scan showing only the stock in one drawer and its nested pouch](docs/label-scan.png)

### Share labels with the household

1. As an administrator, go to **Settings → Devices & services → Storage Assistant** and select the configuration cog.
2. Enable **Allow household label scans** and save. This option starts off, including after an upgrade. Your AI permissions stay the same.
3. Have household members sign in on their phones with their own Home Assistant accounts and scan a label. Existing printed labels work without reprinting.

Anyone signed in to this Home Assistant instance who has a label link can read the names and quantities currently there. A copied link works like a scan. Room and unit labels include all nested contents, so share individual compartment labels when that is all you intend to show.

The household view offers refresh and shows no photos, aliases, other batches, usual homes, history, inventory browser, edits or export. Opening the sidebar without a link prompts the user to scan a label. To stop sharing, turn off **Allow household label scans**. This blocks further requests. It cannot recall information someone has already seen.

![A household member viewing the contents of drawer D2 on a phone](docs/household-scan.png)

### Filter by location source

In the administrator panel, use **All sources** on the **Items** or **Locations** tab. Combine it with search or choose a room to narrow the results.

| Source | Locations | Items |
| --- | --- | --- |
| All sources | The usual hierarchy of rooms, units and compartments. | All current locations. |
| Created locations | Storage units and standalone locations created in Storage Assistant. Each unit shows its room. Open it or search to find nested compartments. | Batches stored in those locations, including drawers inside a room. |
| Home Assistant rooms | Rooms currently linked to Home Assistant areas. | Batches stored directly in a room. |

If 13 cables are directly in the office and 7 are in a drawer, the room filter shows 13 and the created filter shows 7. Filtering leaves the saved records unchanged.

![Created locations with the room shown below each unit](docs/location-filter.png)

## Talking to Storage Assistant

The local agent and sidebar support the full set of commands below. With an AI agent, the available commands depend on the enabled tools. Use the sidebar or local agent for tidying mode, manual aliases, undo and moving entire containers.

| Say | Result |
| --- | --- |
| “Create a storage location called Parts Rack in the office.” | Sets up the cabinet before you fill it. |
| “Store hard drives, Parts Rack cupboard A1.” | Saves the drives and creates any missing locations. |
| “Store resistors in Parts Rack drawer D one.” | Recognises D one as D1. |
| “Store batteries here.” | Uses the speaking device’s Home Assistant area when available. |
| “Store the multimeter in the red toolbox in the garage.” | Creates a location inside a location. |
| “Also call the multimeter the meter.” | Adds a name you can search for. |
| “Where did I put the meter?” | Reads the recorded location. |
| “What's in the garage?” | Includes items inside containers in the garage. |
| “Move the red toolbox to the shed.” | Moves the container with all its contents. |
| “Store twelve AA batteries in the kitchen drawer.” | Records an optional count. |
| “I used four AA batteries from the kitchen drawer.” | Reduces the recorded count to eight. |
| “How many AA batteries do I have?” | Totals the known counts and mentions uncounted stock. |
| “No, I said B four.” | Corrects a recent single location in the same conversation. |
| “Undo that.” | Reverses the latest change from this speaker or session, within four minutes. |

Use **in** between the item and the location when possible. It helps separate unfamiliar names. New locations are created directly and read back. If the same name matches multiple locations, include the cabinet or room. In a cabinet labelled A1–D4, you can usually say just “D1”.

### More than one location

When you say **“Store resistors in drawer D2”** and some are already in D1, Assist asks **“Move or add another location?”**

- **Move** changes that batch’s usual home and current location together. If there are several batches, give the source when asked.
- **Add** keeps the original batch and records another. A quantity is optional for each batch.
- **Cancel** leaves the pending change unapplied. Repeating the same location never duplicates a batch.

You can also say “Also store resistors in D2”, “Move resistors from D1 to D3”, “Move all resistors to the workshop” or “Remove resistors from D1”. Moving all combines known counts and refuses to combine counted and uncounted stock. To correct an existing quantity, edit it in the sidebar.

### Taking things out and putting them back

| Say | What happens |
| --- | --- |
| “Take the multimeter to the office.” | Only the current location changes. |
| “Find the multimeter.” | Assist reads both the office and the usual home. |
| “Where does the multimeter belong?” | Assist reads the usual home. |
| “What needs putting away?” | Lists away items and their return locations. |
| “I've put the multimeter back.” | Restores the current location to the usual home. |

Use **take** for a temporary move and **move** for a permanent one. These commands move one whole recorded batch at a time. Distinct batches of the same item need distinct homes and current locations.

### Tidying mode

Try the following exchange on a speaker that supports continued conversations.

> **You** — Let's organise the office.
>
> **Assist** — Which location are we starting with?
>
> **You** — Parts Rack drawer D1.
>
> **Assist** — Ready for office, Parts Rack, drawer D1. What are you storing?
>
> **You** — Resistors, capacitors and red LEDs.
>
> **Assist** — Added resistors. Added capacitors. Added red LEDs. What else?
>
> **You** — Next drawer D2.
>
> **You** — Arduino boards and jumper wires.
>
> **You** — Finished.

Or start directly with **“Start tidying in Parts Rack drawer D1.”** Use commas or “and” to separate items in this mode. An existing item can pause the list for a move-or-add decision. After your answer the list continues. Finish or cancel before switching to other requests. Each accepted turn is saved immediately. Cancelling discards only pending work.

Follow-ups use the same Assist conversation and device. They expire after four minutes of inactivity or a restart. If a speaker starts a new conversation instead, use an explicit single sentence such as “Also store resistors in D2”. The sidebar also supports follow-ups.

## Managing the inventory

Open **Storage Assistant** in the sidebar with an administrator account. Search by name, alias or location, filter by things to put away, and select a row to edit. The **?** button shows voice examples. Create a location with rows and columns for a labelled grid of compartments. Four rows and four columns generate A1 through D4. Use **Inside** to place a cabinet in a room.

Photos are optional. The browser makes a small JPEG locally and the inventory stores the thumbnail. The download button exports the inventory, recent history and photos as JSON. Treat the file as private. The history holds the last 200 changes. The inventory lives in Home Assistant's `.storage/storage_assistant`. Include the configuration directory in backups. Removing the integration leaves the inventory available for reinstallation. The JSON export is for inspection and portability. Use a Home Assistant backup for restoration.

## Voice, AI and privacy

- The custom agent recognises English storage phrases and controls changes directly. It sends unrelated requests to the conversation agent chosen during setup. This integration has no separate API key or online service.
- The [OpenAI conversation agent](https://www.home-assistant.io/integrations/openai_conversation/) and other compatible Assist agents can use the tools enabled for the selected agent. The provider may receive item names, locations, counts and results of changes, including when search is off. The tools never return photos.
- Cloud speech services process speech as configured in Assist. An external agent can receive conversational context including earlier turns. Use local speech and a local fallback for a fully local setup.
- The household shares one inventory. Anyone who can use the selected AI agent can use its enabled tools. These permissions apply only to the AI tools. The local Storage Assistant agent and command action retain full inventory access. The management panel, photos and export require an administrator. The optional read-only label viewer has its own permission. Avoid storing secrets.
- For automations, call the response-returning action `storage_assistant.command` with `text` and an optional `session` name. The response has `speech` and `continue_conversation`. Reuse the session for follow-up replies.

## Development

Use Python 3.14.2 or newer in the 3.14 series, with an isolated environment. Install `requirements-test.txt` and run `python -m pytest -q`, `ruff check custom_components tests tools`, `node --check custom_components/storage_assistant/panel.js` and `node --test tests/test_labels.mjs tests/test_panel.mjs` with Node.js 24. The boot test uses a temporary Home Assistant configuration with the HTTP listener disabled. It covers the configuration flow, agent, inventory persistence, tool discovery and reload. The tests exercise transcribed sentences without a microphone, cloud API or speaker. Run `python tools/package.py` to create the local installation and source archives.

## Licence

Copyright © 2026 Mark Chapman.

Storage Assistant is licensed under the [Apache License, Version 2.0](LICENSE). Marketplace and manual installations include a copy in `custom_components/storage_assistant/LICENSE`.

The bundled [uqr 0.1.2](https://www.npmjs.com/package/uqr/v/0.1.2) QR encoder is distributed under the MIT licence. Its copyright and licence text are included in [uqr.js](custom_components/storage_assistant/uqr.js).
