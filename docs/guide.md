# Storage Assistant user guide

[Installation](../README.md#install-with-marketplace) · [Set up Assist](#set-up-assist) · [Voice commands](#talking-to-storage-assistant) · [Rooms](#rooms-and-locations) · [Aliases](#review-and-correct-aliases) · [Labels](#printable-labels) · [Backups](#managing-the-inventory) · [Automations](#automations)

Storage Assistant runs on Home Assistant 2026.12 or newer. The examples use English, and you can try them in the sidebar before setting up a speaker. The sidebar command box and local agent make real changes to the household inventory. Use **Undo last edit** within four minutes to reverse your latest change before another edit or restart.

## Set up Assist

Add **Storage Assistant** under **Settings → Devices & services → Add integration** if the setup dialog did not open automatically. You can change the permissions at any time.

### Use Storage Assistant as the main agent

For local handling of the English commands below, choose **Storage Assistant** as the conversation agent under **Settings → Voice assistants**. The agent selected in the integration settings handles other questions. Leave the AI permissions off if only the local agent should manage your inventory.

Say **“Storage Assistant status”** to check the connection and assigned room in this mode. Try **“Add an item”** and answer with the item name, then the location. The sidebar command box always uses local handling and bypasses the speaker.

### Keep ChatGPT as the main assistant

1. Go to **Settings → Voice assistants** and edit the assistant used by your speaker. Keep **OpenAI Conversation** as its conversation agent. Leave your wake word, voice and speech recognition as they are.
2. Open [Agent settings → AI tools](https://www.home-assistant.io/voice_control/assist_create_open_ai_personality/) and select **Device control**. Leave the administrator-only **Home Assistant** tool set off for speakers.
3. Go to **Settings → Devices & services → Storage Assistant** and open the configuration cog. Select the **same conversation agent**. Enable **Search inventory**, **Add items** and **Move items**. Set up your locations with [Quick setup](#quick-setup). Also enable **Create locations** if you want to create missing locations by voice.
4. Save and start a fresh Assist conversation. Use an existing location. For example, say **“Store resistors in Parts Rack D1”**, then **“Find resistors.”** The first command can create the item. You do not need to enter it in the sidebar first.

### Agent permissions

All optional permissions are off on a new installation. Everyone using the selected agent shares its permissions. To keep storage units under manual control, leave **Create locations** off.

| Permission | What the selected agent can do |
| --- | --- |
| Search inventory | Find items and counts, list items by tag, check saved storage units and compartments including empty ones, see their contents, check low stock and list things to put away. |
| Search item descriptions | Search the saved notes for keywords. Also requires **Search inventory**. Returns matching names, counts and locations. |
| Change item descriptions | Add a note to an existing description or replace its text. Enable **Add items** too to store a new item and its description in one request. |
| Learn confirmed aliases | Offer to remember another spelling of an existing item or storage location. AI agents also need **Search inventory**. This switch applies to the local agent and sidebar command box too. |
| Add items | Record an item, a list of items at one location or another batch. Each item can have an initial count. If an item is already elsewhere, the agent receives a follow-up question. |
| Create locations | Create storage locations and compartment grids, including missing locations during an add or move. Leave this off to restrict those operations to existing locations. |
| Move items | Move a batch to a new home, take it somewhere temporarily or put it back. |
| Change quantities | Set a positive count for an existing batch. Report amounts used or bought for consumables, including using the last one. This can trigger the item's optional alerts. |
| Change item tags | Add or remove named tags. Enable **Add items** as well to store and tag in one request. This switch also controls tag edits in local voice commands and the sidebar command box. |
| Delete items with confirmation | Delete an entire item from every location after a separate confirmation. |

For deletion, say the requested phrase, for example **“Confirm delete resistors”**, as the very next message in the same conversation on the same device within two minutes. A simple “yes” cannot delete anything. An intervening inventory change cancels the request.

If ChatGPT says it can only look things up, check **Add items**, the selected agent and **Device control** above. Start a new conversation after changing permissions so Assist refreshes the list of tools. To check the transcript and agent, open **Settings → Voice assistants → ⋮ → Debug** for that assistant. [Sentence triggers](https://www.home-assistant.io/triggers/conversation/) and **Prefer handling commands locally** can intercept a request before it reaches the agent.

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
| “Store twelve AA batteries in the kitchen drawer as a consumable.” | Starts tracking a supply. |
| “I used four AA batteries from the kitchen drawer.” | Reduces the recorded count to eight. |
| “I bought another eight AA batteries.” | Adds eight, bringing the count to sixteen. |
| “How many AA batteries do I have?” | Totals the known counts and mentions uncounted stock. |
| “No, I said B four.” | Corrects a recent single location in the same conversation. |
| “Undo that.” | Reverses the latest change from this speaker or session, within four minutes. |

Use **in** between the item and the location when possible. It helps separate unfamiliar names. The local agent can create missing locations. An AI agent needs **Create locations** to do this. If the same name matches multiple locations, include the cabinet or room. In a cabinet labelled A1–D4, you can usually say just “D1”.

### More than one location

When you say **“Store resistors in drawer D2”** and some are already in D1, Assist asks **“Move or add another location?”**

- **Move** changes that batch’s usual home and current location together. If there are several batches, give the source when asked.
- **Add** keeps the original batch and records another. A quantity is optional for reusable items. Consumables need a count at every location.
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

## Item descriptions

Under **Items**, open an item or choose **Add item**. Enter up to 1,000 characters in **Description** and select **Save item**. You can use several lines for details such as a part number, compatible devices or which accessories belong with a tool.

For example, give your CR2032 batteries the description “Fits the kitchen scales and car key”. Search for **kitchen scales** under **Items** or **Locations** to find them later. Open the item to read the full text. To remove the description, clear the field and save.

Descriptions are included in the administrator’s JSON export. They stay out of household QR scans and sensor attributes. Use **Other names for voice searches** for names you want Assist to recognise.

### Use descriptions with ChatGPT

1. Follow [Keep ChatGPT as the main assistant](#keep-chatgpt-as-the-main-assistant) to enable **Device control**.
2. Open **Settings → Devices & services → Storage Assistant** and select the configuration cog. Choose the OpenAI Conversation agent used by your speaker.
3. Turn on **Search inventory** and **Search item descriptions** for keyword searches. Enable **Change item descriptions** to dictate notes. The two description switches start off, including when upgrading.
4. Save and start a new Assist conversation.

| Try saying | What happens |
| --- | --- |
| “Set the description of CR2032 to ‘Fits the kitchen scales’.” | Sets the entire description on the saved item. |
| “Add a note to CR2032 saying ‘Also fits the car key’.” | Keeps the existing text and adds a new line. |
| “Replace the description of the torch with ‘Rechargeable, USB-C, blue case’.” | Replaces the existing text. Use the saved name or an alias. |
| “Which batteries have ‘kitchen scales’ in their description?” | Finds matching items and reports their locations and counts. |
| “Store the head torch in Kallax A1 with the description ‘Takes three AAA batteries’.” | Saves one new item and its description together. Requires **Add items** and **Change item descriptions**. |

The search looks for all the supplied keywords in any order, ignoring case. It returns up to ten matches. Try specific words or a model number to narrow the results. A match means the description mentions those words. It does not verify that a part fits a device.

Anyone using the selected agent can use its enabled permissions. Your provider may receive what you say, including dictated notes. Storage Assistant searches locally and returns matches without quoting the saved descriptions. Voice edits apply to the whole item across locations, with a 1,000-character limit including existing text. Clear a description in the item editor.

## Consumables and low stock

Existing items start as **Reusable**. Keep this setting for tools, keys and other things you move around. Choose **Consumable** for supplies such as batteries, coffee pods or printer paper. This keeps the item, photo, aliases and storage locations even when you use the last one.

1. In **Storage Assistant → Items**, open the supply or select **Add item**. Choose **Consumable** under **Item type**.
2. Enter a whole count at each location. Zero is valid for empty stock. Use **−** and **+** for small adjustments and press **Save item** to apply them.
3. Optionally enter a unit such as *packs*, *metres* or *litres*. Count in that same unit everywhere. If you count paper in packs, buying two packs adds two. Changing the label does not convert counts.
4. Set **Low stock at** to the total you want to be warned about. At 4, two in the kitchen and two in the office count as low. The default of 0 flags empty stock only.
5. Choose any alerts and save. Select **Low stock** on the inventory page to see everything at or below its threshold.

![Editing AA batteries with Camping and Prepping tags, 12 in the kitchen drawer, a threshold of 4 and Shopping List enabled](consumables.png)

### Adjust a count on the Items page

Use **−** to check out one unit or **+** to add one. Each location has a separate pair of buttons. If you have 12 batteries in the kitchen and 3 in the office, tapping **−** next to the office leaves 12 in the kitchen and 2 in the office. At zero you can still tap **+** to restock.

Each tap saves immediately and updates the household total, any enabled sensors and low-stock alerts. You can use **Undo last edit** within four minutes, before the next change. The buttons work for administrators even when dashboard sensors are off. Reusable items still open in the editor for count changes.

### See how quickly you use a supply

Open **Storage Assistant → Stock history** and choose a consumable, or press the **Consumable** label beside an item on the Items page. The chart starts with the last 30 days. Choose 7, 30, 90 or 365 days, **All history**, or set **From** and **To** for a custom period. Both dates are included, using your phone or computer’s local time.

For example, if you start with 12 AA batteries, use 5 and buy 8, the chart ends at 15. **Used** still shows 5. It combines every storage location, so moving batteries to a different drawer leaves the chart unchanged.

- Use the Items page or dashboard **−** and **+** buttons, or tell Assist what you used or bought. These changes count towards **Used** and **Restocked**.
- Enter a corrected count in the item editor after a recount. The graph updates and lists the correction separately. Undoing a change also undoes its effect on the chart.
- Tap or drag across the line, or focus it and use the arrow keys. Expand **stock changes** to check the individual entries. The dashed line shows today’s reorder level when it is above zero.

Tracking begins with the first count saved as a consumable, or the current count when upgrading to 0.23.0. Earlier activity messages cannot provide reliable opening counts. If a period starts before the first available count, the chart begins at that count. Otherwise it carries the previous balance forward.

Storage Assistant keeps the latest 5,000 readings per consumable locally, including the opening balance. History is included in the administrator’s JSON export and works with dashboard sensors switched off. Deleting an item or saving it as Reusable clears its series. Changing a unit label does not rescale the stored numbers.

### Report use and purchases to ChatGPT

Keep **OpenAI Conversation** as your main assistant. Follow [the Assist setup](#keep-chatgpt-as-the-main-assistant), turn on **Change quantities** and **Search inventory** for the selected agent, save and start a new conversation. **Add items** lets you start a new supply by voice. You can leave **Create locations** and **Delete items** off. Manage the alert switches and thresholds in the sidebar.

| Try saying | What to expect |
| --- | --- |
| “Store 12 AA batteries in Parts Rack A1 as a consumable.” | Creates a new supply with 12. For an existing item, change its type in the sidebar first. |
| “I used two AA batteries.” | Subtracts two and reports 10 remaining. |
| “I bought six more AA batteries.” | Adds six to the existing 10. |
| “How many AA batteries do I have left?” | Reports the household total. |
| “I used three AA batteries from Parts Rack A1.” | Chooses that batch if you store batteries in several places. |
| “What am I running low on?” | Reads up to ten low items and their counts. Use the filter for the full list. |

If you leave out the amount, the assistant can ask how many. Specify a current location if there are several. A purchase increases an existing batch. To put a new batch elsewhere, say **“Also store six AA batteries in the hall cupboard.”** Using more than the recorded count leaves the inventory unchanged. To correct a count, edit it in **Items** or tell ChatGPT the new positive total for that location.

At zero the supply stays in **Items** and **Low stock**. Empty batches disappear from compartment contents and QR scans. You can restock without re-entering the name or location.

### Optional alerts

Both switches start off for each supply. They work independently. Enabling a switch while the item is already low triggers it when you save.

- **Show a Home Assistant notification** creates one persistent notification for the item. The count updates while stock is low. Restocking above the threshold dismisses it.
- **Add to Shopping List when low** uses Home Assistant's built-in [Shopping list](https://www.home-assistant.io/integrations/shopping_list/). If the switch is unavailable, set up that integration and refresh the inventory. Only the saved item name goes on the list. Storage Assistant skips an existing open entry with the same name. Tick it off yourself after shopping. An item can be added again after its total rises above the threshold and then falls back to it.

Stock tracking works with both switches off. An unavailable shopping list cannot prevent a count from being saved. A missed addition is not queued. Restocking or undoing an inventory change leaves existing shopping entries alone. People who can see the list or notifications can see the item names you opted to share.

The **Storage Assistant low stock** sensor (normally `sensor.storage_assistant_low_stock`) reports how many different consumables are low. It only publishes a count. For a single reminder when the first supply runs low, use a Home Assistant numeric state trigger above 0.

## Consumables dashboard

Storage Assistant includes an interactive Home Assistant card for tracking and adjusting supplies. The integration registers it automatically. After an update, restart Home Assistant and refresh the dashboard in your browser or reopen the Companion app.

1. In **Settings → Devices & services → Storage Assistant**, open the configuration cog. Enable **Expose consumables as sensors** and save. The setting applies to all existing and future consumables. Shopping List, notifications and AI permissions are independent.
2. Open **Storage Assistant** in the sidebar and select **Dashboard card** next to the stock count. If the link is missing, refresh the panel. Choose **Copy card**. If clipboard access is unavailable, use your device's **Copy** command on the selected text. You can also copy [the card YAML](../custom_components/storage_assistant/consumables-card.yaml) directly.
3. Edit the dashboard where you want the table. For a separate page, add a view named **Supplies**. Choose **Add card → Manual**, paste the configuration and save. You can also look for **Storage Assistant consumables** in the card picker.

**Upgrading from 0.15.0.** Your existing Markdown card remains read-only. Replace its entire configuration once in the card code editor or add a new Manual card using these two lines.

```yaml
type: custom:storage-assistant-consumables
title: Consumables
```

### Check out and restock supplies

- Press **−** to check out one unit. This records it as used and subtracts it from stock. For a supply counted in packs, a tap uses one pack.
- Press **+** to add one unit. Changes save immediately. Use the opposite button at the same location to correct a tap.
- If a supply is in multiple locations, choose the one to adjust. Each choice shows the count there. **Cancel** leaves all counts unchanged.
- For larger amounts, say **“Check out two AA batteries from the office drawer”**, **“I used two AA batteries”** or **“I bought eight more AA batteries.”** Enable **Change quantities** for ChatGPT. To move a whole batch temporarily and keep the total unchanged, say **“Take the AA batteries to the workshop.”**

Only Home Assistant administrators see and can use these controls. Everyone else sees a read-only table for the sensors they can access. To hide the buttons for administrators too, add `read_only: true` to the card. You can also keep using [the original Markdown card](../custom_components/storage_assistant/consumables-readonly.yaml).

![Dashboard card in dark mode with a choice between two storage locations for AA batteries](dashboard.png)

| Item | In stock | Reorder at | Status |
| --- | ---: | ---: | --- |
| AA batteries | 3 | 4 | **Low** |
| Printer paper (packs) | 0 | 1 | **Out** |
| Bin liners (rolls) | 4 | 2 | OK |

The table uses the sum across all locations. **Reorder at** is the item's **Low stock at** setting. **Out of stock** means zero, which disables **−**. **Low stock** means the remaining count is at or below the threshold. Both appear before **OK** items. The buttons use the same rules for low stock, notifications and Shopping List as voice commands. Restocking never checks off a shopping entry automatically.

### Use one supply in an automation

Each consumable has a read-only sensor. Search **Settings → Devices & services → Entities** for the item to find its actual entity ID. For example, the state of `sensor.storage_assistant_aa_batteries` is the quantity, including zero. The sensor keeps its identity when you move or rename the item.

| Value | Example | Meaning |
| --- | --- | --- |
| State | `3` | Current household quantity |
| `reorder_level` | `4` | Threshold for this supply |
| `low_stock` | `true` | At or below the threshold |
| `item_name` | AA batteries | Name in Storage Assistant |
| `unit_of_measurement` | packs | Optional counting unit |

For a reminder about just one supply, use a state trigger on its **low_stock** attribute changing to true. For a household count, use the existing **Storage Assistant low stock** sensor.

**Privacy.** Individual sensors are off by default. Enabling them shares the above details with anyone who can read those entities, independently of label scanning or dashboard visibility. They exclude locations, aliases and photos. Deleting a supply or switching it to **Reusable** removes its sensor. Turning off **Expose consumables as sensors** removes the individual sensors and keeps the inventory and aggregate count. Home Assistant may retain previously recorded history.

## Rooms and locations

Open **Storage Assistant → Locations** to browse Home Assistant rooms. Use **Add sublocation** to nest storage inside a unit, or store items directly in a room. **View all items** includes everything below the selected location.

### Quick setup

1. Select **Quick setup** and choose a Home Assistant room. If you opened a room first, it is already selected. Give the unit a name and optionally add comma-separated voice aliases.
2. Select **Compartment grid** or **Single space**. To reuse another unit, select it under **Layout → Copy layout from**. Only its dimensions, letter direction and compartment types are copied. The new unit starts empty.
3. Set the width and depth from 1 to 26. For a rack five wide and seven deep, choose **5 columns**, **7 rows** and **Across the columns**. The preview shows **A1–E7**, with 35 compartments.
4. Choose **Drawer**, **Cupboard**, **Box**, **Basket** or **Custom** and tap each matching compartment. For example, enter “Pull-out bin” under **Custom**. Tap a cell again with the same type to clear it, or use **Clear** and tap several cells. Leave open spaces untyped.
5. Select **Create unit**. The unit opens immediately. You can tap a compartment to add an item or say **“Store resistors in Parts Rack drawer D2.”**

![Quick setup showing a five-column, seven-row rack with several compartment types in the Office](quick-setup.png)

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

### More ways to set up compartments

1. When adding a location, expand **Create labelled compartments**. On an existing unit, open **Edit → Compartment layout**.
2. Choose whether letters run **Across the columns** or **Down the rows**. Enter the physical width in columns and depth in rows, from 1 to 26 each. Check the address preview before saving.
3. Open a compartment and tap **Add item** to store something there. Use **Edit → Compartment type** to describe it in your own words, such as “Drawer”, “Cupboard” or “Pull-out bin”. Use **Add sublocation** for separate boxes or drawers that share one compartment.

With the local agent or an AI agent allowed to create locations, **“Create a grid called Parts Rack five wide and seven deep”** creates 35 compartments, with A1 to E1 across the first row and A7 to E7 across the last. Substitute your own name and dimensions. To choose another room, say **“Create a grid called Seed Trays in the greenhouse three wide and four deep.”**

![A user-defined parts rack with lettered columns, numbered rows and optional labels](compartments.png)

A complete rectangle starting at A1 appears as a grid. Other locations appear in a list. Entering dimensions fills missing compartments and preserves existing ones. To change the display direction without adding compartments, leave both dimensions blank. Existing labels and stored items stay together.

Room names and voice aliases come from Home Assistant. Storage Assistant links a matching top-level location by name, ignoring case, and keeps its contents, photos and local aliases. Renaming a room in Home Assistant updates the paths automatically. When you delete an area, a room with stored items, usual homes, child locations or local details stays under **Other locations**. Empty rooms disappear. Adding storage locations never changes your Home Assistant areas.

The sidebar follows your active Home Assistant theme, including dark mode. You can switch themes without reloading the panel.

### Filter by location source

In the administrator panel, use **All sources** on the **Items** or **Locations** tab. Combine it with search or choose a room to narrow the results.

| Source | Locations | Items |
| --- | --- | --- |
| All sources | The usual hierarchy of rooms, units and compartments. | All current locations. |
| Created locations | Storage units and standalone locations created in Storage Assistant. Each unit shows its room. Open it or search to find nested compartments. | Batches stored in those locations, including drawers inside a room. |
| Home Assistant rooms | Rooms currently linked to Home Assistant areas. | Batches stored directly in a room. |

If 13 cables are directly in the office and 7 are in a drawer, the room filter shows 13 and the created filter shows 7. Filtering leaves the saved records unchanged.

![Created locations with the room shown below each unit](location-filter.png)

### Delete a unit and keep its items

In **Locations**, open a unit or compartment and choose **Edit → Delete**. Review the number of nested locations and the affected items. Choose **Delete and keep items** to remove the unit and its sublocations. Their QR labels stop working. To reverse the deletion, use **Undo last edit** in the same account within four minutes, before another change or restart.

![Deletion preview for a unit with 35 nested locations and three affected items](catch-all.png)

Storage Assistant creates a protected **Catch-all** location the first time it needs one. It replaces only the current locations and usual homes that were deleted. For example, if you took a multimeter to the kitchen and deleted its usual drawer, it still shows up in the kitchen. If you already have a location called Catch-all, the automatic one gets a separate name.

Select **to reassign** at the top of the inventory to review the affected items. Open an item to choose its new home or current location, or say **“Move multimeter to the toolbox.”** Counts, photos and aliases stay with each item. Multiple batches stay separate under Catch-all, with extra entries such as **Batch 2** so you can move each independently.

## Names and aliases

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

### Give a compartment a display alias

Open **Locations**, choose a unit, select a compartment and choose **Edit**. Leave **Name** as its grid reference, for example **C6**. Enter `Battery Drawer` under **Other names for voice searches**, choose it under **Display alias** and save the location.

The grid keeps **C6** and shows **Battery Drawer** above the compartment type and item count. The location picker shows **Office / Kallax / C6 · Drawer [Battery Drawer]**. The original address and printed QR codes still work.

Ask **“Where are my AA batteries?”** and you might hear “Your AA batteries are in the Battery Drawer (Office, Kallax, C6).” If an item is away from home, the answer uses the display alias for each location that has one. ChatGPT receives the same names and addresses and may phrase its answer differently.

Select **Usual home**, **Current location** or the location filter and type part of a room, unit, code, type or alias. Try `Office battery`, `Kallax drawer` or `C6`. Select a match, or use the arrow keys and Enter. Escape cancels without changing the selection. **Same as home** is still available for the current location.

You can also choose a display alias when adding or editing a location alias on the **Aliases** tab. Only one name is shown. All saved names still work for searches and voice commands, including learned corrections. Choose **No display alias** to hide it without removing the alias. Renaming the selected alias on the **Aliases** tab updates the display, and removing it clears the choice.

### Review and correct aliases

Open **Storage Assistant → Aliases** as an administrator. You can add names in advance, even with **Learn confirmed aliases** switched off.

1. Choose **Add alias**. Search by name or room and optionally filter by **Items** or **Locations**.
2. Select an existing item, room, storage unit or compartment. Check the full path if two compartments have the same label.
3. Enter one name or separate several names with commas. For example, select Kallax, enter `Calax, Kalax, Hobby rack` and choose **Save 3 aliases**.

Each item or location can have up to 16 aliases, including learned names. Extra spaces and empty entries are ignored. If a name conflicts or is invalid, the list stays open for corrections and nothing is saved. **Undo last edit** reverses the whole batch. You can still edit or remove each saved name separately.

You can also enter `Rotary tool, Mini drill` for the item “Dremmel”. Then say **“Move the rotary tool to Hobby rack B2.”** An alias on a unit works across its compartments. Room aliases added here stay in Storage Assistant.

Choose **Other aliases** to see manual entries and older names of unknown origin. Choose **Learned** to see confirmed voice corrections, newest first.

![The Aliases tab with learned corrections, their dates and the items or locations they refer to](aliases.png)

- **Edit** changes one spelling. The original learning date stays with it.
- **Remove** asks for confirmation and leaves the item or location and its other names intact. A similar spelling may still be suggested in a future search.
- **Undo last edit** reverses the latest change within four minutes, before another change or restart.

Version 0.10.0 stored learned and manual names together. Where a saved confirmation in the last 200 changes uniquely identifies a current alias, the tab shows **Learned** with **From history**. Use **All aliases** to include manual names and older aliases without a matching history entry. Home Assistant area aliases remain in Home Assistant's area settings.

## Printable labels

Open **Storage Assistant → Locations**, open a unit and select **Print labels**. All of its immediate compartments are selected in their physical order. Tap individual addresses to toggle them, or use **Clear** to start a smaller batch. You can include a label for the unit itself. For a single replacement, open that compartment and choose **Print labels**.

Choose A4 or US Letter and a label size. If you chose a [display alias](#give-a-compartment-a-display-alias), the preview and printed label show it in bold above the address and type, for example **Medical Cupboard** above **A1 · Cupboard**. Other search aliases stay off the label. Turning off **Show location path** hides the parent rooms and units but keeps the alias and address. Use the arrows to check longer names. The sheet has dashed cutting guides for plain paper or full-sheet adhesive stock.

| Label size | A4 labels per sheet | US Letter labels per sheet |
| --- | ---: | ---: |
| Compact, 45 × 25 mm | 40 | 36 |
| Standard, 60 × 30 mm | 24 | 24 |
| Large, 90 × 40 mm | 12 | 12 |

Select **Print / Save PDF** and use the browser's print dialog. Match the paper size, use **100%** scale and switch off headers and footers. If the Companion app has no print dialog, open Home Assistant in a desktop browser.

![Print labels dialog for a five by seven rack using a sample Home Assistant address](labels.png)

### Scan a compartment

Turn on **Include QR codes** if you want a phone scan to open current contents. Scan the preview before printing a whole sheet. Under **Open with**, choose a destination. If you switch destinations, print fresh labels because the link is part of the QR code.

This browser remembers **Include QR codes** and **Open with** for your Home Assistant account as soon as you change them, even if you close the dialog without printing. Turn QR codes off to print plain labels. When you turn them back on, your last destination is still selected. Custom server addresses and compartment selections apply only to the current batch. Clearing site data resets the two preferences.

- **Phone browser** uses your current Home Assistant address by default. Enter an address your phone can reach, such as `http://homeassistant.local:8123` on your home network or your existing remote access address. Use just the server address and port. A browser code depends on that address staying usable.
- **Home Assistant app** uses a [Companion app navigation link](https://companion.home-assistant.io/docs/integrations/url-handler/). This requires the app and a scanner that opens `homeassistant://` links. If your camera only recognises web links, choose **Phone browser**.

Your phone must be signed in to the same Home Assistant instance. By default, only administrators can open label links. To share with regular accounts, follow the steps below.

The browser generates the QR code locally. It contains the destination and the permanent location ID. Anyone who scans a web code can read the server address. The code contains no login token, item names, quantities or photos.

If the scanned location has a [display alias](#give-a-compartment-a-display-alias), it becomes the page heading, for example **Battery Drawer** with **Office / Kallax / C6 · Drawer** above it. With no display alias, the heading stays **C6 · Drawer**. Changing or clearing the alias updates the next scan or refresh, even on labels you already printed.

The contents page includes nested locations. If you have several batches of one item, only the batches currently in the scanned location appear. Changing the contents, moving a unit or renaming it preserves the link. Deleting and recreating a compartment gives it a new ID, so print a new label for it.

![Example phone scan showing only the stock in one drawer and its nested pouch](label-scan.png)

### Share labels with the household

1. As an administrator, go to **Settings → Devices & services → Storage Assistant** and select the configuration cog.
2. Enable **Allow household label scans** and save. This option is off by default. Your AI permissions stay the same.
3. Have household members sign in on their phones with their own Home Assistant accounts and scan a label. Existing printed labels work without reprinting.

Anyone signed in to this Home Assistant instance who has a label link can read the names and quantities currently there. A copied link works like a scan. Room and unit labels include all nested contents, so share individual compartment labels when that is all you intend to show.

The household view shows only the scanned location’s selected display alias. Other aliases, descriptions, photos, batches elsewhere, usual homes and history stay private. Household members can refresh the contents but cannot browse, edit or export the inventory. Opening the sidebar without a link prompts the user to scan a label. To stop sharing, turn off **Allow household label scans**. This blocks further requests. It cannot recall information someone has already seen.

![A household member viewing the contents of drawer D2 on a phone](household-scan.png)

## Managing the inventory

Open **Storage Assistant** in the sidebar with an administrator account. Search by name, alias, tag or location, filter by things to put away, and select a row to edit. The **?** button shows voice examples. Create a location with rows and columns for a labelled grid of compartments. Four rows and four columns generate A1 through D4. Use **Inside** to place a cabinet in a room.

The **Type** column shows **Reusable** or **Consumable**. On phones, the type appears under the item name. Older items without a saved type appear as **Reusable**, even if they have a count. To change the type, open the item, choose **Item type** and save.

Use **All types** to show only **Reusable** or **Consumable** items. For example, choose **Consumable**, select **Office** under **All locations** and search for “batteries”. Choosing **All types** again clears just the type filter.

![Inventory with tags, item types and quantity controls per location](inventory.png)

Photos are optional. The browser makes a small JPEG locally and the inventory stores the thumbnail. The download button exports the inventory, recent history and photos as JSON. Treat the file as private. The history holds the last 200 changes. The inventory lives in Home Assistant's `.storage/storage_assistant`. Include the configuration directory in backups. Removing the integration leaves the inventory available for reinstallation. The JSON export is for inspection and portability. Use a Home Assistant backup for restoration.

### Find items by tag

1. In **Items**, select an item or choose **Add item**. Enter `Camping, Prepping` under **Tags**. You can also tap a saved tag to add it or tap again to remove it. Choose **Save item**.
2. Choose **All tags → Camping** to see the matching items and their locations. Use **All types → Consumable** to narrow the list to supplies. Selecting **All tags** clears just the tag filter.
3. Ask **“List items tagged camping”** or **“Where are my prepping items?”** in the sidebar or through Assist. For ChatGPT, enable **Search inventory** and start a new conversation after updating.

Tags group items across locations. An item can have up to 32 tags of 60 characters each. Capitalisation does not affect matches. The tag filter matches whole tags, while the search box also finds partial words. Tagging two items with *Camping* keeps both names and voice aliases intact.

### Store several items together

Say **“Store the torch, tent pegs and camping stove in Parts Rack A1 and tag them all as camping.”** You’ll get three separate items in A1. Ask **“List items tagged camping”** to hear where they are.

For ChatGPT, enable **Add items** and start a new conversation. Enable **Change item tags** for shared tags and **Search inventory** for lookups. You can keep **Create locations** off for existing locations. The local Storage Assistant agent and sidebar command box understand the same examples.

- **“Store a tent and a sleeping bag in the hall cupboard.”** Tags are optional.
- **“Store two torches and twelve tent pegs in the blue box and tag them both as camping and travel.”** Each item keeps its own count. Both get both tags.
- **“Store the torch and tent pegs and camping stove in Parts Rack A1.”** Say “and” between names if your speaker misses the pauses.

Give up to 20 distinct items followed by one shared destination. If an item is already elsewhere, choose **move** or **add** for that item. Moving with ChatGPT requires **Move items**. If a count is missing for a consumable, give the count when asked. The list saves together after the last answer. Say **cancel** to leave the items as they were.

Repeating the command keeps existing counts at the destination and adds only missing tags. To change the stock of a consumable already there, report how many you used or bought.

### Change item tags by voice

In **Settings → Devices & services → Storage Assistant**, open the configuration cog. For ChatGPT, select your OpenAI Conversation agent and enable **Device control** in the [agent settings](#keep-chatgpt-as-the-main-assistant). Turn on **Change item tags** in Storage Assistant, save and start a new Assist conversation. Leave **Search inventory** enabled if you also want to list the items in a group.

| Say | Result |
| --- | --- |
| “Store the torch in Parts Rack A1 and tag it as camping and prepping.” | Stores the torch in A1 and adds both tags in a single change. |
| “Store six batteries in the hall cupboard as a consumable and tag them with camping and first aid.” | Records the count and the two tags together. |
| “Tag the torch as camping and prepping.” | Adds both tags to the saved torch, keeping its other tags. |
| “Remove the camping tag from the torch.” | Removes *camping* from the torch. *Prepping* stays on it. |
| “List items tagged prepping.” | Lists the matching items and their locations with **Search inventory** enabled. |

For combined commands with ChatGPT, enable both **Add items** and **Change item tags**. Existing locations work with **Create locations** off. If the item is already at the destination, only missing tags are added. Its count stays the same. If it is elsewhere, choose whether to add another location or move the item. Moving with ChatGPT requires **Move items**. The tags apply when the placement succeeds.

For tag edits alone, use the saved item name or a voice alias. You can change several tags in one request. The change applies to every location of that item. Repeating the same request leaves the inventory unchanged. Removing a tag keeps the item, all stock counts and the same tag on other items.

**Change item tags** is off by default. It covers the selected agent, the local Storage Assistant agent, the sidebar command box and the command action. Editing tags alone works without permission to add, move or delete items. Administrators can still edit tags in the item editor with voice edits switched off.

## Voice, AI and privacy

- The custom agent recognises English storage phrases and controls changes directly. It sends unrelated requests to the conversation agent chosen during setup. This integration has no separate API key or online service.
- The [OpenAI conversation agent](https://www.home-assistant.io/integrations/openai_conversation/) and other compatible Assist agents can use the tools enabled for the selected agent. The provider may receive item names, tags, locations, counts and results of changes, including when search is off. The tools never return photos.
- Cloud speech services process speech as configured in Assist. An external agent can receive conversational context including earlier turns. Use local speech and a local fallback for a fully local setup.
- The household shares one inventory. Anyone who can use the selected AI agent can use its enabled tools. The local Storage Assistant agent and command action can manage the inventory independently of AI tools. **Change item tags** and **Learn confirmed aliases** also apply locally. The management panel, photos and export require an administrator. The optional read-only label viewer has its own permission. Avoid storing secrets.

## Automations

Call `storage_assistant.command` with an English sentence in `text`. Choose a `session` for each independent conversation and reuse it for follow-up replies. A script can read the response with `response_variable`.

```yaml
alias: Find the multimeter
sequence:
  - action: storage_assistant.command
    data:
      text: Find the multimeter
      session: workshop
    response_variable: result
  - action: persistent_notification.create
    data:
      title: Storage Assistant
      message: "{{ result.speech }}"
```

The response also includes `continue_conversation`. If it is true, a follow-up reply is expected. Automation commands have no speaker area, so give the full room and unit when a name is ambiguous.

## Manual installation

Download the installation ZIP named `storage-assistant-<version>.zip` from the [release page](https://github.com/markfchapman/storage-assistant/releases/latest) and extract it into your Home Assistant configuration directory. Check that `/config/custom_components/storage_assistant/manifest.json` exists. Restart Home Assistant and follow [Set up Assist](#set-up-assist). Back up your configuration before replacing an existing installation.

The separate `storage_assistant.zip` is for Marketplace. It contains the files that go **inside** the integration folder.

### Moving to Marketplace

Open **Settings → Marketplace** and find **Storage Assistant** by **markfchapman**.

- If you see **Installed** or **Update**, Marketplace already manages it. This includes installations originally added through HACS or **Add from link**. [Catalogue updates are automatic](https://contributors.home-assistant.io/marketplace/guides/releases/).
- If you copied the files yourself and see **Install**, take a Home Assistant backup first. Choose **Install** on that listing and restart Home Assistant if prompted. Keep the existing entry in **Devices & services** so it retains its settings. Check your inventory after the restart.

## Download and installation counts

The README badges link to [the latest figures by version](https://markfchapman.github.io/storage-assistant/stats.json). GitHub Pages refreshes them twice a day.

- **Marketplace ZIP downloads** counts downloads of `storage_assistant.zip` across stable releases starting with v0.21.1. Updates, repeat downloads and automated requests can all count. Manual ZIPs, video downloads and older repository archives are excluded.
- **Reported installations** counts Home Assistant installations that share usage data and report `storage_assistant` in [Home Assistant Analytics](https://contributors.home-assistant.io/data/guides/public-data/). “Awaiting data” means the public dataset has no entry yet. The count covers only participating installations.

Storage Assistant sends no usage reports of its own.

[Back to Storage Assistant](../README.md)
