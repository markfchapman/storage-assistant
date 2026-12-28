# Storage Assistant

[![Licence Apache 2.0](https://img.shields.io/badge/licence-Apache%202.0-blue.svg)](LICENSE)

Remember where you put things with Home Assistant Assist. Say **“Store resistors in Kallax drawer D1”** and later **“Find resistors.”** A single household inventory holds locations, quantities, photos and recent changes on your Home Assistant server.

**Version 0.3.0** · English · Home Assistant Core 2026.12 or newer · Tested with Core 2026.12.3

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

1. Continue in the setup dialog. If it did not open, go to **Settings → Devices & services → Add integration** and choose **Storage Assistant**.
2. Choose the conversation agent you normally use for other questions, such as **OpenAI Conversation** or **Home Assistant**. You can change this later in the integration options.
3. Under **Settings → Voice assistants**, edit your existing English assistant. Change its **conversation agent** to **Storage Assistant**. Keep your speech recognition, voice, language and wake word. Check that the speaker uses this assistant.
4. Try **“Store test keys in the hall drawer”**, then **“Find test keys”**. Say **“Remove test keys from the hall drawer”** to remove the test record. You can also type these commands in Assist or the Storage Assistant sidebar.

If Home Assistant handles a phrase before it reaches Storage Assistant, check your sentence automations and the **Prefer handling commands locally** setting. [Sentence triggers take precedence](https://www.home-assistant.io/triggers/conversation/). The sidebar command box sends a sentence directly to the inventory and never invokes the fallback agent.

## Manual installation

Download the installation ZIP named `storage-assistant-0.3.0.zip` from the [release page](https://github.com/markfchapman/storage-assistant/releases/latest) and extract it into your Home Assistant configuration directory. Check that `/config/custom_components/storage_assistant/manifest.json` exists. Restart Home Assistant and follow the setup steps above. Back up your configuration before replacing an existing installation.

## Rooms and locations

Open **Storage Assistant → Locations** to browse the areas you already have in Home Assistant. Select a room to see the storage inside it. For example, **Office → IKEA Kallax unit → D1** opens the contents of compartment D1. Use the path above the contents to go back up a level. **View all items** includes everything in the locations below you.

### Set up a Kallax in the office

1. Open **Office → Add sublocation** and name it **Kallax unit**.
2. Expand **Create labelled compartments**. Enter the number of rows and columns on your unit and save. A four-by-four unit has rows A to D and columns 1 to 4.
3. Open a compartment and tap **Add item**. The selected compartment becomes the item's usual home.

![Four by four Kallax in the Office, showing occupied and empty compartments](docs/compartments.png)

You can do the same by voice.

- “Create a four by four Kallax unit in the office.”
- “Store resistors in compartment D1 of the Kallax in the office.”
- “What's in compartment D1 in the Kallax in the office?”
- “Find resistors.”

The grid is optional. You can create individual locations as you go, or nest boxes and drawers inside compartments. A complete rectangle of labels starting at A1 appears as a grid. Other locations appear as a list.

**Already have a Kallax?** Open it under **Other locations** or in its current room. Choose **Edit**, set **Inside** to **Office** and save. This moves the unit with its contents. Use **Edit → Add missing compartments** to fill in a grid without replacing existing drawers. Smaller dimensions never remove existing compartments.

Room names and voice aliases come from Home Assistant. Storage Assistant links a matching top-level location by name, ignoring case, and keeps its contents, photos and local aliases. Renaming a room in Home Assistant updates the paths automatically. When you delete an area, a room with stored items, usual homes, child locations or local details stays under **Other locations**. Empty rooms disappear. Adding storage locations never changes your Home Assistant areas.

The sidebar follows your active Home Assistant theme, including dark mode. You can switch themes without reloading the panel.

## Talking to Storage Assistant

| Say | Result |
| --- | --- |
| “Create a storage location called IKEA Kallax in the office.” | Sets up the cabinet before you fill it. |
| “Store hard drives, IKEA Kallax cupboard A1.” | Saves the drives and creates any missing locations. |
| “Store resistors IKEA Kalax drawer D one.” | Treats Kalax and Kallax alike, and D one as D1. |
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
> **You** — Kallax drawer D1.
>
> **Assist** — Ready for office, IKEA Kallax, drawer D1. What are you storing?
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

Or start directly with **“Start tidying in Kallax drawer D1.”** Use commas or “and” to separate items in this mode. An existing item can pause the list for a move-or-add decision. After your answer the list continues. Finish or cancel before switching to other requests. Each accepted turn is saved immediately. Cancelling discards only pending work.

Follow-ups use the same Assist conversation and device. They expire after four minutes of inactivity or a restart. If a speaker starts a new conversation instead, use an explicit single sentence such as “Also store resistors in D2”. The sidebar also supports follow-ups.

## Managing the inventory

Open **Storage Assistant** in the sidebar with an administrator account. Search by name, alias or location, filter by things to put away, and select a row to edit. The **?** button shows voice examples. Create a location with rows and columns for a labelled grid of compartments. Four rows and four columns generate A1 through D4. Use **Inside** to place a cabinet in a room.

Photos are optional. The browser makes a small JPEG locally and the inventory stores the thumbnail. The download button exports the inventory, recent history and photos as JSON. Treat the file as private. The history holds the last 200 changes. The inventory lives in Home Assistant's `.storage/storage_assistant`. Include the configuration directory in backups. Removing the integration leaves the inventory available for reinstallation. The JSON export is for inspection and portability. Use a Home Assistant backup for restoration.

## Voice, AI and privacy

- The custom agent recognises English storage phrases and controls changes directly. It sends unrelated requests to the conversation agent chosen during setup. This integration has no separate API key or online service.
- **Allow inventory searches** is optional and initially off. With the [OpenAI conversation agent](https://www.home-assistant.io/integrations/openai_conversation/) configured for **Device control**, enabling it supplies a read-only item search tool. Descriptive queries and unmatched item searches can then go to the selected AI agent. The tool returns matches without photos. AI interpretation depends on the agent.
- Cloud speech services process speech as configured in Assist. An external agent can receive conversational context including earlier turns. Use local speech and a local fallback for a fully local setup.
- One inventory is shared by the household. Anyone with access to the configured speaker or command action can query and change it. The management panel, photos and export require an administrator. Avoid storing secrets.
- For automations, call the response-returning action `storage_assistant.command` with `text` and an optional `session` name. The response has `speech` and `continue_conversation`. Reuse the session for follow-up replies.

## Development

Use Python 3.14.2 or newer in the 3.14 series, with an isolated environment. Install `requirements-test.txt` and run `python -m pytest -q`, `ruff check custom_components tests` and `node --check custom_components/storage_assistant/panel.js`. The boot test uses a temporary Home Assistant configuration with the HTTP listener disabled. It covers the configuration flow, agent, inventory persistence, tool discovery and reload. The tests exercise transcribed sentences without a microphone, cloud API or speaker. Run `python tools/package.py` to create the local installation and source archives.

## Licence

Copyright © 2026 Mark Chapman.

Storage Assistant is licensed under the [Apache License, Version 2.0](LICENSE). Marketplace and manual installations include a copy in `custom_components/storage_assistant/LICENSE`.
