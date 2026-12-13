# Food Base

**Your personal food database in an Obsidian Vault.**

| Module              | What You Can Do                                                                                                                          | Where Is It?                                                       |
| :------------------ | :--------------------------------------------------------------------------------------------------------------------------------------- | :----------------------------------------------------------------- |
| **Food Base**       | Synchronize your MacroFactor food log with Obsidian notes/bases, recursively manage ingredients, and query foods.                        | ✅ Food Base Template UI commands (`Food Base`, `Sync Macrofactor`) |
| **Food Base Diets** | Manage your diets' foods, macronutrient, and micronutrient targets with a weight coach.                                                  | ✅ Food Base Template UI commands (`Food Base Diets`)               |
| **Food Base Bank**  | Manage your food as an asset, your food cost, and your food storage locations.                                                           | Starter Kit                                                        |
| **Food Base Route** | Generate food-asset restock-routes optimized to save you energy, time, money, or any other customized cost value when you shop for food. | Starter Kit                                                        |

_Food Base doesn't require AI yet structures all the information your AI assistant needs for even more food workflows!_

![Food Base User Interfaces for each module](/preview/food-base-ui-preview.png)

---

> **Where are the Food Bank and Food Route features in the OSS Obsidian Vault?**  
> You get Food Bank and Food Route features in the FULL STARTER KIT at **[SwitchUpCB (Food)](https://switchupcb.com/food/checkout)**.
>
> This kit includes
> - **FULL SETUP GUIDE.md** which saves you time setting up your personal food database.
> - **Pre-Configured Obsidian Vault (50+ files)**: Ready to open on Desktop, iOS, and Android with plugins pre-installed and configured.
> - **All Template UI Commands (Mobile/Desktop Supported)** used to synchronize your MacroFactor CSV data on a phone or computer.
>   - Includes `Food Base Template UI commands (Food Base, Food Base Diets, Sync Macrofactor)` plus
>   - `Food Bank` UI commands
>   - `Generate Restock Route` UI commands
> - **All Database Views** used to manage the
>   - `Food Database.base`
>   - `Food Diet Database.base`
>   - `Food Bank Database.base`
>   - `Food Route Database.base`
> **56-nutrient properties and formulas**
>   - `_template.base` food query saves you time creating food queries.
>   - `.base` views contain 56-nutrient formulas with custom serving quantity scaling.
>   - `properties.md` frontmatter autofill-configuration file for property-value autocompletion in every `.md` and `.base` file.
>
> ![Dropdown with Obisidian Template Options](/preview/food-base-templater-commands.png)

## Table of Contents

| Section                                        | Description                                                                                                                      |
| :--------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------- |
| **[Quickstart](#quickstart-60-seconds)**       | 3-step setup guide for installing dependencies, exporting your food log from Macrofactor, and running `Sync Macrofactor Log.md`. |
| **[Dashboards](#2-dashboards-database-views)** | Database Views in Obsidian Bases.                                                                                                |
| **[Customization](#3-customization)**          | Customize Food Base to support your features and workflow.                                                                       |
| **[LICENSE](#license)**                        | MIT open-source licensing and contribution guidelines.                                                                           |

## Quickstart (60 Seconds)

### 1. Download the Obsidian Vault

1. Scroll to the top of this webpage → click the `<> Code` Button (Green) → select `Download ZIP`.
2. Extract the `food-main.zip` anywhere on your computer.

### 2. Open the Vault in Obsidian

1. Open **Obsidian (`v1.9+`)** → click `Open folder as vault` in the [Vault Switcher](https://obsidian.md/help/manage-vaults).
2. Find the extracted `food-main` folder (from step 1.2) and select `food-base-vault-template-oss`. _Obsidian does not load `.obsidian` settings and plugins unless you select the correct folder (so do not select `food-main`)._
3. When Obsidian asks *"Do you trust the author of this vault?"*
   - Click **Trust author and enable plugins**
   - Or go to **Settings → Community plugins → Turn on community plugins**

### Step 3: `Sync MacroFactor`

1. Open Obsidian's Command Palette.
	- Desktop: `Ctrl/Cmd + P` → `Templater: Create new note from template` → `Sync Macrofactor`
	- Mobile: tap `≡ (menu)` → `>_ Open command palette` → `Templater: Create new note from template` → `Sync Macrofactor`

2. Click `Import Multiple CSVs`→`Choose Files`.
	1. Select all exported MacroFactor `.csv` files in your file explorer.
	2. Confirm each step has detected a file upload.

3. Press `Sync` to run the synchronization which imports your MacroFactor data into this private, offline vault.

---

## 2. Dashboards (Database Views)

### **[[1 - Food Database.base]]** — Your food knowledge base.

![Spreadsheet with Obsidian Base Views and Food Macronutrients, Micronutrients, and Minerals](/preview/food-database-preview.png)

| View                       | What It Is Used For                                                                                                                                            |
| :------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Latest Foods**           | Browse current foods (`version_status: latest`).                                                                                                               |
| **Allowed Foods**          | View allowed foods (`ban_status: allowed` or `override`) which do not contain banned ingredients (`ban_status: banned`).                                       |
| **Food Ingredients**       | Manage the ingredients of each food (`ingredients`). Food bans are resolved the next time you synchronize the food log.                                        |
| **Same Name, Diff Macros** | Resolve foods logged with the same name, but different nutrition numbers. Actions _(explained below)_ are resolved the next time you synchronize the food log. |
| **Custom Foods (Manual)**  | Manage foods or ingredients created manually (`source: manual`) via the `Create Food (Manual)` template.                                                       |
| **All Nutrients (Scaled)** | Inspect all 42+ scaled vitamins, minerals, fatty acids, and electrolytes side-by-side for deep micronutrient auditing.                                         |
| **Archived Foods**         | View archived foods with superseded macro variants (`previous`) and older foods no longer present in your latest MacroFactor CSV export (`unlogged`).          |

#### How do you resolve foods with the same name, but different macronutrients?

![](/preview/food-database-sndm-resolution-preview.png)

| Property                     | Type     | Effect on Next Sync                                                                                                                                         |
| :--------------------------- | :------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `reviewed: true`             | Checkbox | Check to dismiss the warning and keep both `previous` and `latest` versions.                                                                                |
| `set_as_final_version: true` | Checkbox | Check to set the note's macros as `latest` and stop creating versions of this food during CSV synchronization.                                              |
| `set_as_only_version: true`  | Checkbox | Check to move the macros of this onto a clean base filename, delete all other versions, and stop creating versions of this food during CSV synchronization. |
| `set_as_unique: "New Name"`  | Text     | Check to split the food variation into a unique food while preserving the original food name (from the CSV) in frontmatter property `aliases`.              |
| `duplicate_of: "[[Target]]"` | Link     | Set to merge the note's `food_name` into the target's `aliases` frontmatter property and remove the duplicate food during the next CSV synchronization.     |

### [[1 - food-base-queries/_template.base|_template.base]] — Your food query template.

This food query template can be copied (`file menu → Make a copy`) and renamed (`file menu → rename`) to save you time creating the basic view of your custom queries.

_Food queries are further customized using [Obsidian Base Views (click to read more)](https://obsidian.md/help/bases/views) which is a built-in feature of the Obsidian app._
### [[2 - Food Diet Database.base]] — Your diet knowledge base.

| View                  | What It Is Used For                                                                                                                                                |
| :-------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **All Diets**         | Manage all diets.<br><br>Use the `templater` command `Create Diet` or `Manage Diet Foods` to create and edit a diet.                                               |
| **Weight Objectives** | View your weight objectives and progress.                                                                                                                          |
| **Diet Foods**        | **DO NOT EDIT**<br><br>Shows a diet's macronutrient sum (e.g., all calories, protein, potassium) in a diet's note, which is located in `2 - food-base-diets/*.md`. |

---

## 3. Customization

### How do you add a property?

You add properties using the note's frontmatter using the documentation [here](https://obsidian.md/help/glossary#Frontmatter).

### How do you autocomplete property-values?

You add autocomplete options for properties (i.e. custom dropdown options) by editing the properties (e.g., `ban_status`, `status, `storage`).

_Obsidian automatically suggests the values across the vault._

### How do you customize template commands?

You customize templates in `_app/_templater` using the documentation [here](https://silentvoid13.github.io/Templater/).

### How is the vault organized?

```txt
food-base-vault/
├── _app/
│   ├── _logs/                                   # Timestamped sync & route logs [0.1.4]
│   ├── _properties/
│   │   └── properties.md                        # Frontmatter autocomplete & property definitions [0.1.4]
│   ├── _templater/
│   │   ├── (-) Food Base.md                     # Unified hub launcher & inline Sync All [0.1.4]
│   │   ├── (1) Log Food.md                      # Create/log foods & manage 56 nutrients [0.1.4]
│   │   ├── (2) Food Base Diets.md               # Diets, daily biometrics, objectives & auto-sync [0.1.4]
│   │   └── (csv) Sync Macrofactor.md            # Unified batch importer for MacroFactor CSVs [0.1.4]
│   └── _templater_lib/
│       ├── algo.mjs                             # Winsorized EMA Trend Weight & 1D Kalman TDEE [0.1.4]
│       ├── critical.mjs                         # Deterministic IDs, YAML & CSV utilities [0.1.4]
│       ├── food-base-diets-coach.mjs            # Adaptive TDEE & weekly check-in target engine [0.1.4]
│       ├── macrofactor.mjs                      # Consolidated MacroFactor CSV parsers [0.1.4]
│       └── modal.mjs                            # Shared native Obsidian modal UI components [0.1.4]
├── 1 - food-base/                               # Food notes (type: "food") [0.1.4]
├── 1 - food-queries/
│   └── _template.base                           # Boilerplate .base query file for custom food views [0.1.4]
├── 2 - food-base-diets/                         # Diet notes (type: "diet") [0.1.4]
├── 2 - food-base-diets-coach/
│   ├── _biometrics.csv                          # Daily scale weight, trend weight, TDEE & measurements [0.1.4]
│   ├── _settings.base                           # Active objective & progress dashboard [0.1.4]
│   ├── _settings.md                             # Diet Coach settings & active objective link [0.1.4]
│   ├── objectives/                              # Weight gain/loss/maintenance goal notes [0.1.4]
│   └── photos/                                  # Timestamped progress photos [0.1.4]
├── 1 - Food Database.base                       # Food Knowledge Base UI [0.1.4]
├── 2 - Food Diet Database.base                  # Diet & Coach Knowledge Base UI [0.1.4]
└── GUIDE - START HERE.md                        # Vault quickstart & documentation [0.1.4]
```

### How do you fix an issue with the vault template?

**Report ideas, issues, or submit a pull-request to [SwitchUpCB's "food" repository on GitHub](https://github.com/switchupcb/food).**

Here are examples of issues with the vault template.
- You receive an error when running `Sync Macrofactor Log`, `Food Base`, or any other unmodified `templater` command file from the vault template.
- You receive an error when using an unmodified base view from the vault template.
- You find an issue with food-conflict resolution or recursive ingredient management (banned foods) after a synchronization.

**Do not report issues you find with Obsidian, Templater, or any other third-party code providers to the repository.**

You should report issues you experience with features implemented by third-parties to the third-party.

Here are examples of issues you experience with features implemented by third-parties.
- MacroFactor changes its export availability or fails to generate a CSV file inside the MacroFactor app. 
- Your mobile OS (iOS/Android) restricts file picker permissions or cloud drive access outside of Obsidian.
- The Templater plugin fails to load, register hotkeys, or execute standard built-in Templater functions (`tp.date`, `tp.system`, etc.).
- Obsidian crashes, fails to sync across devices, or has rendering bugs in core features (such as Graph View, Properties, or Bases UI).

---

## LICENSE

[MIT License - Copyright (c) 2026 SwitchUpCB](/LICENSE)

_PRs for Cronometer, MyFitnessPal, and other food-tracking adapters are accepted._
