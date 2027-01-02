# Storage Assistant

**“Where did I put the multimeter?”** It’s in the garage. It usually lives in drawer C1 in the office.

Tell Home Assistant where you put things and ask where they are. Storage Assistant keeps a shared household inventory with a current location and a usual home for each item. Give drawers familiar names, search notes to find the right spare part and see how quickly you use supplies.

**Home Assistant 2026.12 or newer** · English commands · Optional photos and quantities

<!-- ha-marketplace:exclude-start -->

[![Marketplace ZIP downloads](https://markfchapman.github.io/storage-assistant/downloads.svg)](https://markfchapman.github.io/storage-assistant/stats.json)
[![Reported installations from Home Assistant Analytics](https://markfchapman.github.io/storage-assistant/installations.svg)](https://markfchapman.github.io/storage-assistant/stats.json)
· [What the numbers mean](docs/guide.md#download-and-installation-counts)

**Install Storage Assistant directly from the Home Assistant Marketplace.** No custom repository or GitHub account is needed.

[![Open Storage Assistant in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=markfchapman&repository=storage-assistant&category=integration)

[Install](#install-with-marketplace) · [User guide](docs/guide.md) · [Releases](https://github.com/markfchapman/storage-assistant/releases) · [Report an issue](https://github.com/markfchapman/storage-assistant/issues) · [Apache 2.0](LICENSE)

## Watch Storage Assistant in action

Start with the guided tour or pick a story. Each demo uses a sample inventory and comes in [widescreen](https://markfchapman.github.io/storage-assistant/#tour) and [vertical format](https://markfchapman.github.io/storage-assistant/#shorts-tour).

| [![Guided tour, 1 minute 48 seconds](docs/demos/tour.png)](https://markfchapman.github.io/storage-assistant/#tour) | [![What are these batteries for? 1 minute 24 seconds](docs/demos/batteries.png)](https://markfchapman.github.io/storage-assistant/#batteries) |
| --- | --- |
| **Guided tour · 1:48**<br>Set up a unit, find a multimeter and check how many batteries you used in 30 days. | **What are these batteries for? · 1:24**<br>Find the right cell for the kitchen scales, then check 90 days of stock history. |
| [![Camping trip, 1 minute](docs/demos/camping.png)](https://markfchapman.github.io/storage-assistant/#camping) | [![Zombie apocalypse, 1 minute 20 seconds, English captions](docs/demos/zombies.png)](https://markfchapman.github.io/storage-assistant/#zombies) |
| **Camping trip · 1:00**<br>Store three items with one command and find them again by tag when it’s time to pack. | **Zombie apocalypse · 1:20 · English captions**<br>Find emergency supplies and update the shopping list before the zombies get in. |

[Download all four Shorts (ZIP, 46 MB)](https://github.com/markfchapman/storage-assistant/releases/download/v0.25.0/Storage-Assistant-YouTube-Shorts.zip) · Editable HyperFrames projects for the [tour and battery film](https://github.com/markfchapman/storage-assistant/releases/download/v0.25.0/Storage-Assistant-Editable-Projects.zip) and [all four Shorts](https://github.com/markfchapman/storage-assistant/releases/download/v0.25.0/Storage-Assistant-Shorts-Editable.zip)

## Install with Marketplace

1. As a Home Assistant administrator, open **Settings → Marketplace**.
2. Search for **Storage Assistant** and open the integration by **markfchapman**. You can also [open the listing directly](https://my.home-assistant.io/redirect/marketplace_repository/?owner=markfchapman&repository=storage-assistant&category=integration).
3. Select **Install**, review the version and confirm. Follow the setup prompts and restart Home Assistant if asked.

If setup doesn’t open automatically, follow [Quick setup](#quick-setup).

**Already installed through HACS or Add from link?** Keep your existing installation. Marketplace picks up this repository automatically when its catalogue refreshes. If you copied the files yourself, see [Moving to Marketplace](docs/guide.md#moving-to-marketplace).

For updates, open **Marketplace → Installed → Storage Assistant**. Use **⋮ → Refresh information** if needed, select **Update**, restart Home Assistant and refresh your browser. See the [manual installation instructions](docs/guide.md#manual-installation) if you prefer a ZIP.

<!-- ha-marketplace:exclude-end -->

![The Items page shows descriptions, tags, named drawers and quantity controls for consumables](docs/inventory.png)

## Quick setup

1. If setup didn't open after installation, go to **Settings → Devices & services → Add integration** and choose **Storage Assistant**. Leave the optional permissions off to try the sidebar first.
2. Open **Storage Assistant** in the sidebar as an administrator. Under **Locations → Quick setup**, choose a Home Assistant room and name a unit. Try **Parts Rack** in the **Office**.
3. Choose **Single space** for a box or **Compartment grid** for shelves. For a grid labelled A1 to E7, set **5 columns**, **7 rows** and **Across the columns**. Select **Create unit**.
4. In the sidebar command box, enter **“Store resistors in Parts Rack D1”**, then **“Find resistors.”** The first command creates the item. If another batch is already elsewhere, you can move it or add a second location.

![Quick setup previews a rack with five columns, seven rows and several types of compartment](docs/quick-setup.png)

## Find a drawer by name

In **Locations**, open a compartment and choose **Edit**. Keep its grid reference, such as **C6**. Enter `Battery Drawer` under **Other names for voice searches**, choose it under **Display alias** and save.

Type `battery` in **Usual home**, **Current location** or the location filter to jump to **Office / Kallax / C6 · Drawer [Battery Drawer]**. Printed labels and voice replies lead with **Battery Drawer** and keep the **C6** reference. You can still say “C6” or scan the original QR code. [How display aliases work](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#give-a-compartment-a-display-alias)

If you [delete a storage unit](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#delete-a-unit-and-keep-its-items), **Catch-all** takes the place of any deleted homes or current locations. Items keep their counts and any other locations. Select **to reassign** at the top of the inventory to give them new homes.

## Set up Assist

- **Local commands.** Under **Settings → Voice assistants**, choose **Storage Assistant** as your assistant's conversation agent. It handles English inventory commands and passes other questions to the agent chosen in the integration settings.
- **ChatGPT or another compatible agent.** Keep your existing agent and enable **Device control** in its AI tools. Choose the same agent in Storage Assistant's settings. Enable **Search inventory**, **Add items** and **Move items**. Leave **Create locations** off to keep setup in the sidebar. Start a new conversation after changing permissions.

Assign a speaker to its Home Assistant area to leave the room out of commands. You can still name another room explicitly. **Find** searches the whole household.

## Talking to Storage Assistant

| Try saying | What happens |
| --- | --- |
| “Store the multimeter in Parts Rack C1 in the office.” | Records C1 as its usual home. |
| “Store the torch, tent pegs and camping stove in Parts Rack A1 and tag them all as camping.” | Saves three separate items with a shared location and tag. |
| “Take the multimeter to the garage.” | Changes its current location and remembers where it belongs. |
| “What needs putting away?” | Lists items away from home and where to return them. |
| “I've put the multimeter back.” | Marks it as back in C1. |
| “How many AA batteries do I have?” | Adds the recorded counts across locations. |

Use **move** for a permanent change. You can also type local commands in the sidebar. Try **“Start tidying in Parts Rack D1”** to list several items in one go. See the [voice commands and examples](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#talking-to-storage-assistant).

## Find an item by what it’s for

Can’t remember which battery fits your kitchen scales? Open **CR2032** in **Items** and save the [description](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#item-descriptions) “Fits the kitchen scales and the car key.” Search for `kitchen scales` in **Items** or **Locations** to find the batteries and their drawer. You can save up to 1,000 characters per item. To remove the note, clear the field and save.

For [descriptions with ChatGPT](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#use-descriptions-with-chatgpt), choose the permissions you want in Storage Assistant’s settings, then start a new Assist conversation. Both description permissions start off.

| Try saying | Enable |
| --- | --- |
| “Which batteries mention kitchen scales in their description?” | **Search inventory** and **Search item descriptions** |
| “Set the description of CR2032 to ‘Fits the kitchen scales’.” | **Change item descriptions** |
| “Add a note to CR2032 saying ‘Also fits the car key’.” | **Change item descriptions** |
| “Store the head torch in Parts Rack A1 with the description ‘Takes three AAA batteries’.” | **Add items** and **Change item descriptions** |

Search matches keywords in your own notes. Your voice provider may receive what you dictate. Storage Assistant searches locally and returns matching items, counts and locations to ChatGPT without quoting the saved notes.

## Find a group of items

Open an item in **Items**, enter tags such as `Camping, Prepping` or tap existing tags, then choose **Save item**. Select **All tags → Camping** to see every item with that tag and where it is. You can also ask **“List items tagged camping.”** ChatGPT uses the **Search inventory** permission.

**“Store the torch in Parts Rack A1 and tag it as camping and prepping.”** With ChatGPT, enable **Add items** and **Change item tags** in Storage Assistant’s settings, then start a new conversation. You can also [store several items together](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#store-several-items-together). The list and any shared tags save in one change. You can leave **Create locations** off when using an existing compartment.

For an existing item, try **“Tag the torch as camping and prepping”** or **“Remove the camping tag from the torch.”** Other tags stay in place. [Voice tag guide](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#change-item-tags-by-voice)

## Track consumables

On **Items**, use **All types** to filter by **Reusable** or **Consumable**. You can combine it with a search, location or source.

To track batteries, choose **AA batteries** and set **Item type → Consumable**. Enter a count for each location and set **Low stock at**, for example 4. With ChatGPT, enable **Change quantities** in Storage Assistant's settings and start a new conversation.

On the **Items** page, tap **−** to use one or **+** to restock one beside the relevant location. Each tap saves immediately, even with dashboard sensors turned off.

- “I used two AA batteries.” Subtracts two and tells you how many remain.
- “I bought eight more AA batteries.” Adds eight to the existing count. If you keep them in several places, specify the drawer or wait for the question.
- “What am I running low on?” Checks totals across all locations, including items at zero.

**Shopping List** and **Home Assistant notifications** are optional for each item. Both start off. The [consumables guide](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#consumables-and-low-stock) explains units, alerts and the low-stock sensor.

### See how much you’ve used

Open **Stock history** or tap the **Consumable** label beside an item. Choose the last 7, 30, 90 or 365 days, **All history** or your own date range. The chart combines all locations. The dashed line marks the current reorder level.

![90 days of CR2032 stock history showing 12 at the start, eight used and four left at the reorder level](docs/stock-history.png)

Here, eight of the original 12 batteries have been used. Buying eight more brings the count back to 12 and **Used** still shows eight. Use **−** and **+** or voice commands for usage and purchases. Editing a count after a recount records a correction.

[Stock history](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#see-how-quickly-you-use-a-supply) starts with the first saved consumable count, or the count at upgrade for items already tracked before v0.23.0.

## Put supplies on a Home Assistant dashboard

In **Settings → Devices & services → Storage Assistant**, open the configuration cog and enable **Expose consumables as sensors**. Then open **Storage Assistant → Dashboard card → Copy card** in the sidebar. Add a **Manual** card to a dashboard and paste the code.

The card lists current totals, reorder levels and status, with low supplies first. New consumables appear automatically. If you already use the older Markdown card, replace its configuration once to get the buttons.

**Check out** one unit with **−** or restock one with **+**. If you keep the item in several places, select the location to change. Only Home Assistant administrators get the buttons. Other users can still view the sensors they have access to. For several units at once, say **“Check out two AA batteries”** or **“I used two AA batteries.”**

| Item | In stock | Reorder at | Status |
| --- | ---: | ---: | --- |
| AA batteries | 3 | 4 | **Low** |
| Printer paper (packs) | 0 | 1 | **Out** |
| Bin liners (rolls) | 4 | 2 | OK |

This option starts off. Enabling it makes all consumable names, counts, units and thresholds visible to people with access to those entities. See [dashboard setup and sensor attributes](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md#consumables-dashboard).

## Review and correct aliases

If your speaker hears “Calax” for “Kallax”, open **Aliases → Add alias**, select the unit and enter `Calax, Kalax, Hobby rack`. Those names work across its compartments. You can also enable **Learn confirmed aliases** to save a spelling after a spoken confirmation. Review, edit or remove individual aliases for items and locations in the same tab.

## Printable labels

Open a unit in **Locations** and choose **Print labels**. Add optional QR codes to open the current contents in a browser or the Home Assistant Companion app. Test the preview on your phone before printing. Scanning a compartment shows its **Display alias**, such as **Battery Drawer**, along with the full address. Changing the alias or contents keeps the same QR code.

Your browser remembers **Include QR codes** and **Open with** for your Home Assistant account across print sessions.

## Access and privacy

Home Assistant stores the inventory locally. Administrators manage it in the sidebar. **Allow household label scans** lets other signed-in users see the linked location’s display alias and read item names and quantities there and in its sublocations.

Anyone using your selected AI agent can use its enabled tools. External speech and AI providers may receive spoken requests or inventory details. The local agent and the `storage_assistant.command` action can manage the inventory independently of AI tools. **Change item tags** and **Learn confirmed aliases** also control those features locally.

Read the [user guide](https://github.com/markfchapman/storage-assistant/blob/main/docs/guide.md) for permissions, troubleshooting, label sharing, backups and automation examples. For help, [open an issue](https://github.com/markfchapman/storage-assistant/issues) with your Home Assistant and Storage Assistant versions. Remove private details from examples and screenshots.

<!-- ha-marketplace:exclude-start -->

## Development

See [How Storage Assistant works](docs/how-it-works.md) for a walkthrough of the inventory, voice commands, saves, recovery and the files behind each feature.

Use Python 3.14.2 or newer in the 3.14 series and Node.js 24. In a Python virtual environment, run

```sh
python -m pip install -r requirements-test.txt
ruff check custom_components tests tools
node --check custom_components/storage_assistant/panel.js
node --test tests/test_labels.mjs tests/test_panel.mjs
python -m pytest -q
python tools/package.py
```

The tests use a temporary Home Assistant configuration and transcribed commands. They run without a microphone, cloud API or live home. [GitHub Actions](https://github.com/markfchapman/storage-assistant/actions/workflows/validate.yml) also runs Hassfest and Marketplace validation.

For each release, attach both `dist/storage_assistant.zip` and `dist/storage-assistant-<version>.zip` to the draft before publishing. Marketplace needs the first filename on every version. The second ZIP is for manual installation.

## Licence

Copyright © 2026 Mark Chapman.

Storage Assistant is licensed under the [Apache License, Version 2.0](LICENSE). Marketplace and manual installations include a copy in `custom_components/storage_assistant/LICENSE`.

The bundled [uqr 0.1.2](https://www.npmjs.com/package/uqr/v/0.1.2) QR encoder is distributed under the MIT licence. Its copyright and licence text are included in [uqr.js](custom_components/storage_assistant/uqr.js).

<!-- ha-marketplace:exclude-end -->
