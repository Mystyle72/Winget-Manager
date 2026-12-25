[🇮🇹 Leggi in Italiano](README.it.md)

# Winget Manager v1.3.1

A desktop graphical interface in Python (**CustomTkinter**) for managing Windows packages via **winget** without using the command line. It supports viewing installed apps, checking and running updates, managing package *pins*, searching/installing online packages, and exporting lists, with instant **Italian / English** language switching.

![Winget Manager v1.3.1](assets/screenshot.png)

## Requirements & Launch

* **Operating System:** Windows 10 / 11 with **App Installer** (`winget`) installed.
* **Python:** 3.10 or higher.
* **Dependencies:** `customtkinter`.

```powershell
pip install -r requirements.txt
python main.py
```

---

## Interface Overview

The application is organized into four main areas from top to bottom:

### 1. Top Bar (Online Catalog & Language)
Used to search for and install **new software** from Winget's online repositories:
* **Search field:** accepts an app name or package ID (e.g., `VLC`, `7zip.7zip`). Press `Enter` to start the search immediately.
* **Search:** runs `winget search` and displays the results in the central table.
* **Reset:** clears the search field and, if the table is showing search results, clears the table.
* **Install:**
  * If you are in search mode and have checked/selected one or more apps in the table, it installs them sequentially using `--id <ID> --exact`.
  * Otherwise, it searches for the entered text: if an exact match or a single result is found, it installs it; if multiple packages are found, they are shown in the table so you can pick the right one.
* **Language selector (`IT` / `EN`):** instantly translates all buttons, columns, and interface messages.

### 2. Main Action Bar
* **Installed Apps:** loads all programs detected on the PC (`winget list`).
* **Check Updates:** lists apps with an available newer version (`winget upgrade`).
* **Pin List:** displays pinned apps (`winget pin list`) that are excluded from updates.
* **Export:** saves the current view (respecting active filters) as a **JSON** or **TXT** file.
* **Cancel:** enabled while a command is running; immediately terminates the active `winget` process and all of its child processes.
* **Include unknown versions:**
  * In *Installed Apps*, instantly shows or hides packages with an unknown version (e.g., `Unknown`, `Sconosciuto`).
  * In *Check Updates*, reloads the list by passing the `--include-unknown` flag to `winget`.
* **Status counter (right):** shows the current status or the count of visible, total, and checked apps.

### 3. Local Filter & Central Table
* **Filter bar:** filters the currently loaded rows in real time by Name, ID, Version, or Available/Source. The **Clear** button removes the filter.
* **Multi-selection (`☐` / `☑`):** click the box on the left of a row to check it, or click the `☐` column header to select/deselect all visible rows.
* **Visual row legend:**
  * **Green:** update available.
  * **Orange bold:** **pinned** app (loaded automatically in the background at startup).
  * **Bold:** app with an unknown version.

### 4. Row Action Bar & Log Area
Actions apply to **checked and visible** apps (or the single highlighted row if nothing is checked):
* **Select All:** checks or unchecks all currently visible rows.
* **Update Selected:** updates the selected apps sequentially (with confirmation prompt).
* **Pin Selected / Unpin:** adds or removes the update lock (`winget pin add` / `remove`) on the selected app.
* **Remove Selected:** uninstalls the selected apps sequentially (with confirmation prompt).
* **Log area (bottom):** displays the executed command, progress, and full `winget` output.

---

## Security & Reliability

The internal architecture of v1.3.1 includes several built-in safeguards and stability improvements:

| Feature | Behavior |
| :--- | :--- |
| **Executable resolution** | `winget.exe` and `taskkill.exe` are resolved to absolute paths while excluding the current working directory and script directory, preventing *CWD hijacking*. |
| **Input validation** | Arguments passed to `winget` are validated (no `shell=True`, blocking injected flags starting with `-` and control characters). |
| **Exact matching** | Every install, update, uninstall, or pin uses `--id <ID> --exact` to avoid ambiguity or wrong matches. |
| **Confirmations & filters** | Updates and removals require explicit confirmation and only act on visible rows (warning you if checked apps are hidden by the filter). |
| **Timeouts & threading** | All commands run on background threads with automatic timeouts (`30s` pin refresh, `300s` single commands, `900s` per batch item) to keep the UI responsive. |

---

## License & Support

Released under the [MIT License](LICENSE).

Personal project shared as-is; issues and pull requests are welcome, with no guarantee of maintenance.