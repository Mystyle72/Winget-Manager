import io
import json
import os
import re
import subprocess
import threading
import time
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

APP_VERSION = "1.3"

# Timeout (secondi) per evitare che winget blocchi l'app all'infinito
REFRESH_TIMEOUT = 30
COMMAND_TIMEOUT = 300
BATCH_ITEM_TIMEOUT = 900

# Versioni considerate "sconosciute" in varie localizzazioni di winget
UNKNOWN_VERSIONS = {
    "unknown", "sconosciuto", "unbekannt", "inconnu", "desconocido",
    "desconhecido", "desconegut", "onbekend", "nieznana", "неизвестно",
    "不明", "알 수 없음", "không rõ", "bilinmiyor",
}


def console_creation_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def resolve_executable(name: str) -> str | None:
    """Risolve un eseguibile in percorso assoluto evitando la directory corrente
    (su Windows CreateProcess cerca prima la cwd: potenziale hijack)."""
    exe_name = name + ".exe"
    candidate_dirs = []

    local_appdata = os.environ.get("LOCALAPPDATA", "")
    if local_appdata:
        candidate_dirs.append(os.path.join(local_appdata, "Microsoft", "WindowsApps"))
    windir = os.environ.get("SystemRoot", os.environ.get("WINDIR", ""))
    if windir:
        candidate_dirs.append(os.path.join(windir, "System32"))
    candidate_dirs.extend(os.environ.get("PATH", "").split(os.pathsep))

    forbidden = {
        os.path.normcase(os.path.abspath(p))
        for p in (os.getcwd(), os.path.dirname(os.path.abspath(__file__)))
    }

    seen = set()
    for folder in candidate_dirs:
        folder = folder.strip().strip('"')
        if not folder:
            continue
        try:
            folder_abs = os.path.abspath(folder)
        except OSError:
            continue
        key = os.path.normcase(folder_abs)
        if key in forbidden or key in seen:
            continue
        seen.add(key)
        exe_path = os.path.join(folder_abs, exe_name)
        if os.path.isfile(exe_path):
            return exe_path
    return None


def is_safe_winget_arg(value: str, max_len: int = 512) -> bool:
    """Valida un argomento testuale passato a winget (senza shell): niente
    opzioni iniettate (prefisso '-'), niente caratteri di controllo."""
    if not value or len(value) > max_len:
        return False
    if value.startswith("-") or value in (".", ".."):
        return False
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return False
    return True


def is_valid_package_id(pkg_id: str) -> bool:
    """Valida un ID pacchetto. Gli ID ARP di winget possono contenere spazi e
    backslash (es. 'ARP\\Machine\\X64\\Mozilla Firefox'), quindi sono ammessi."""
    return is_safe_winget_arg(pkg_id) and any(ch.isalnum() for ch in pkg_id)


TRANSLATIONS = {
    "it": {
        "title": "Winget Manager",
        "search_placeholder": "Nome pacchetto o ID per ricerca online/installazione (es. VLC, Screenbox, 7zip.7zip)",
        "btn_search": "Cerca",
        "btn_clear_search": "Azzera",
        "btn_install": "Installa",
        "btn_list": "App Installate",
        "btn_upgrades": "Controlla Aggiornamenti",
        "btn_pins": "Lista Pin",
        "btn_export": "Esporta",
        "btn_cancel": "Annulla",
        "chk_unknown": "Includi versioni sconosciute",
        "status_ready": "Pronto",
        "filter_placeholder": "Filtra per nome, ID o versione nella tabella corrente...",
        "btn_clear_filter": "Pulisci",
        "col_name": "Nome",
        "col_id": "ID Pacchetto",
        "col_version": "Versione",
        "col_available": "Disponibile / Origine",
        "btn_select_all": "Seleziona Tutto",
        "btn_upgrade_selected": "Aggiorna Selezionate",
        "btn_pin_selected": "Pin Selezionata",
        "btn_unpin_selected": "Sblocca (Unpin)",
        "btn_uninstall_selected": "Rimuovi Selezionata",
        "hint_checkbox": "Clicca su ☐ per spuntare più app",
        "log_welcome": "Premi 'App Installate', 'Controlla Aggiornamenti' o cerca un'app in alto per iniziare.\n",
        "status_count": "Mostrate {visible} di {total} app ({checked} spuntate)",
        "status_none": "Nessuna app trovata",
        "status_no_export": "Nessuna app da esportare",
        "export_title": "Esporta lista app",
        "export_ft_json": "File JSON",
        "export_ft_txt": "File di testo",
        "export_ft_all": "Tutti i file",
        "export_pin_legend": "* = App bloccata (pin)",
        "log_exported": "Esportate {count} app in: {path}",
        "status_exported": "Esportazione completata",
        "log_export_err": "Errore durante l'esportazione: {err}",
        "status_export_err": "Errore esportazione",
        "status_cancelling": "Interruzione in corso...",
        "status_cancelled": "Annullato",
        "log_cancelled": "\n[Operazione annullata dall'utente]",
        "status_running": "Esecuzione in corso...",
        "status_done": "Completato",
        "err_no_winget": "Errore: 'winget' non trovato. Verifica che App Installer sia installato.",
        "err_unexpected": "Errore imprevisto: {err}",
        "log_found_apps": "Trovate {count} app.",
        "log_found_pins": "Trovate {count} app bloccate (pin).",
        "status_sel_pin": "Seleziona un'app da bloccare (Pin)",
        "status_sel_unpin": "Seleziona un'app da sbloccare",
        "status_sel_uninstall": "Seleziona un'app da rimuovere",
        "status_sel_upgrade": "Seleziona almeno un'app nella tabella",
        "status_search_empty": "Inserisci un nome da cercare",
        "status_install_empty": "Inserisci un ID o seleziona un'app dalla tabella",
        "status_search_cleared": "Ricerca azzerata",
        "log_search_cleared": "Ricerca azzerata.",
        "status_search_field_cleared": "Campo di ricerca svuotato",
        "status_upgrading_n": "Aggiornamento di {count} app...",
        "log_batch_start": "Avvio aggiornamento batch: {ids}",
        "log_batch_item": "\n--- Aggiornamento {pid} ---",
        "log_batch_cancelled": "\n[Batch annullato dall'utente]",
        "status_batch_done": "Batch completato",
        "log_search_done": "Ricerca completata: trovati {count} pacchetti per '{query}'.",
        "status_installing_n": "Installazione di {count} app...",
        "log_install_start": "Avvio installazione: {ids}",
        "log_install_item": "\n--- Installazione {pid} ---",
        "log_install_cancelled": "\n[Installazione annullata dall'utente]",
        "status_install_done": "Installazione completata",
        "completed_fallback": "Completato.",
        "error_prefix": "Errore: {err}",
        "err_invalid_input": "Input non valido: non può iniziare con '-' né contenere caratteri di controllo.",
        "status_winget_missing": "winget non trovato nel sistema",
        "status_select_from_results": "Trovati più pacchetti: seleziona quello desiderato nella tabella",
        "status_no_results": "Nessun pacchetto trovato per '{query}'",
        "log_uninstall_start": "Avvio rimozione: {ids}",
        "log_uninstall_item": "\n--- Rimozione {pid} ---",
        "log_uninstall_cancelled": "\n[Rimozione annullata dall'utente]",
        "status_uninstalling_n": "Rimozione di {count} app...",
        "status_uninstall_done": "Rimozione completata",
        "confirm_title": "Conferma",
        "confirm_uninstall": "Rimuovere {count} app selezionate?\n\n{ids}",
        "confirm_upgrade": "Aggiornare {count} app selezionate?\n\n{ids}",
        "confirm_hidden_note": "\n\nNota: altre {count} app spuntate sono nascoste dal filtro e non saranno incluse.",
        "log_timeout": "\n[Timeout: processo interrotto]",
        "err_timeout": "Timeout: il processo winget non ha risposto in tempo.",
        "status_done_errors": "Completato con codice di errore {code}",
        "status_batch_done_errors": "Batch completato ({ok}/{total} riusciti, {failed} falliti)",
        "status_uninstall_done_errors": "Rimozione completata ({ok}/{total} riusciti, {failed} falliti)",
        "status_install_done_errors": "Installazione completata ({ok}/{total} riusciti, {failed} falliti)",
        "log_exit_code": "[Codice di uscita: {code}]",
        "log_pin_multi_note": "Nota: elaborato '{pid}'; le altre {count} app spuntate sono state ignorate (Pin/Unpin agisce su un'app alla volta).",
    },
    "en": {
        "title": "Winget Manager",
        "search_placeholder": "Package name or ID for online search/install (e.g. VLC, Screenbox, 7zip.7zip)",
        "btn_search": "Search",
        "btn_clear_search": "Reset",
        "btn_install": "Install",
        "btn_list": "Installed Apps",
        "btn_upgrades": "Check Updates",
        "btn_pins": "Pin List",
        "btn_export": "Export",
        "btn_cancel": "Cancel",
        "chk_unknown": "Include unknown versions",
        "status_ready": "Ready",
        "filter_placeholder": "Filter by name, ID or version in the current table...",
        "btn_clear_filter": "Clear",
        "col_name": "Name",
        "col_id": "Package ID",
        "col_version": "Version",
        "col_available": "Available / Source",
        "btn_select_all": "Select All",
        "btn_upgrade_selected": "Update Selected",
        "btn_pin_selected": "Pin Selected",
        "btn_unpin_selected": "Unpin",
        "btn_uninstall_selected": "Remove Selected",
        "hint_checkbox": "Click ☐ to check multiple apps",
        "log_welcome": "Click 'Installed Apps', 'Check Updates', or search for an app above to start.\n",
        "status_count": "Showing {visible} of {total} apps ({checked} checked)",
        "status_none": "No apps found",
        "status_no_export": "No apps to export",
        "export_title": "Export app list",
        "export_ft_json": "JSON files",
        "export_ft_txt": "Text files",
        "export_ft_all": "All files",
        "export_pin_legend": "* = Pinned app",
        "log_exported": "Exported {count} apps to: {path}",
        "status_exported": "Export completed",
        "log_export_err": "Error during export: {err}",
        "status_export_err": "Export error",
        "status_cancelling": "Cancelling...",
        "status_cancelled": "Cancelled",
        "log_cancelled": "\n[Operation cancelled by user]",
        "status_running": "Running...",
        "status_done": "Completed",
        "err_no_winget": "Error: 'winget' not found. Make sure App Installer is installed.",
        "err_unexpected": "Unexpected error: {err}",
        "log_found_apps": "Found {count} apps.",
        "log_found_pins": "Found {count} pinned apps.",
        "status_sel_pin": "Select an app to pin",
        "status_sel_unpin": "Select an app to unpin",
        "status_sel_uninstall": "Select an app to remove",
        "status_sel_upgrade": "Select at least one app in the table",
        "status_search_empty": "Enter a name to search",
        "status_install_empty": "Enter an ID or select an app from the table",
        "status_search_cleared": "Search reset",
        "log_search_cleared": "Search reset.",
        "status_search_field_cleared": "Search field cleared",
        "status_upgrading_n": "Updating {count} apps...",
        "log_batch_start": "Starting batch update: {ids}",
        "log_batch_item": "\n--- Updating {pid} ---",
        "log_batch_cancelled": "\n[Batch cancelled by user]",
        "status_batch_done": "Batch completed",
        "log_search_done": "Search completed: found {count} packages for '{query}'.",
        "status_installing_n": "Installing {count} apps...",
        "log_install_start": "Starting installation: {ids}",
        "log_install_item": "\n--- Installing {pid} ---",
        "log_install_cancelled": "\n[Installation cancelled by user]",
        "status_install_done": "Installation completed",
        "completed_fallback": "Completed.",
        "error_prefix": "Error: {err}",
        "err_invalid_input": "Invalid input: it cannot start with '-' or contain control characters.",
        "status_winget_missing": "winget not found on this system",
        "status_select_from_results": "Multiple packages found: select the one you want in the table",
        "status_no_results": "No packages found for '{query}'",
        "log_uninstall_start": "Starting removal: {ids}",
        "log_uninstall_item": "\n--- Removing {pid} ---",
        "log_uninstall_cancelled": "\n[Removal cancelled by user]",
        "status_uninstalling_n": "Removing {count} apps...",
        "status_uninstall_done": "Removal completed",
        "confirm_title": "Confirm",
        "confirm_uninstall": "Remove {count} selected apps?\n\n{ids}",
        "confirm_upgrade": "Upgrade {count} selected apps?\n\n{ids}",
        "confirm_hidden_note": "\n\nNote: {count} more checked apps are hidden by the filter and will be ignored.",
        "log_timeout": "\n[Timeout: process terminated]",
        "err_timeout": "Timeout: the winget process did not respond in time.",
        "status_done_errors": "Completed with exit code {code}",
        "status_batch_done_errors": "Batch completed ({ok}/{total} succeeded, {failed} failed)",
        "status_uninstall_done_errors": "Removal completed ({ok}/{total} succeeded, {failed} failed)",
        "status_install_done_errors": "Installation completed ({ok}/{total} succeeded, {failed} failed)",
        "log_exit_code": "[Exit code: {code}]",
        "log_pin_multi_note": "Note: processed '{pid}'; {count} other checked apps were ignored (Pin/Unpin handles one app at a time).",
    },
}


class WingetManagerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.lang = "it"  # Lingua predefinita: Italiano

        self.title(f"{self.tr('title')} v{APP_VERSION}")
        self.geometry("1120x700")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Stato della vista corrente
        self.current_mode = None      # "list", "upgrade", "pin", "search"
        self.current_process = None   # Riferimento al Popen attivo
        self.cancel_requested = False # Flag per fermare anche eventuali batch
        self.closing = False          # Flag per evitare self.after su finestra distrutta
        self.busy = False             # True mentre un comando winget è in esecuzione
        self.all_items = []           # Dati completi restituiti da winget
        self.visible_items = []       # Dati attualmente visibili dopo il filtro
        self.checked_ids = set()      # ID delle app spuntate
        self.pinned_ids = set()       # ID delle app con PIN attivo

        # Percorsi assoluti risolti una sola volta (no hijack tramite cwd/PATH)
        self.winget_path = resolve_executable("winget")
        self.taskkill_path = resolve_executable("taskkill")

        # --- Barra superiore: ricerca online, installazione e lingua ---
        top_frame = ctk.CTkFrame(self)
        top_frame.grid(row=0, column=0, padx=15, pady=(15, 5), sticky="ew")
        top_frame.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            top_frame,
            placeholder_text=self.tr("search_placeholder")
        )
        self.search_entry.grid(row=0, column=0, padx=(10, 5), pady=10, sticky="ew")
        self.search_entry.bind("<Return>", lambda _e: self.search_pkg())

        self.btn_search = ctk.CTkButton(top_frame, text=self.tr("btn_search"), width=95, command=self.search_pkg)
        self.btn_search.grid(row=0, column=1, padx=5, pady=10)

        self.btn_clear_search = ctk.CTkButton(
            top_frame, text=self.tr("btn_clear_search"), width=85,
            fg_color="gray35", hover_color="gray25",
            command=self.clear_search
        )
        self.btn_clear_search.grid(row=0, column=2, padx=5, pady=10)

        self.btn_install = ctk.CTkButton(
            top_frame, text=self.tr("btn_install"), width=95,
            fg_color="#2d7d46", hover_color="#236136", command=self.install_pkg
        )
        self.btn_install.grid(row=0, column=3, padx=5, pady=10)

        self.lang_var = ctk.StringVar(value="IT")
        self.lang_menu = ctk.CTkOptionMenu(
            top_frame,
            values=["IT", "EN"],
            width=68,
            variable=self.lang_var,
            command=self.change_language
        )
        self.lang_menu.grid(row=0, column=4, padx=(5, 10), pady=10)

        # --- Barra pulsanti principali ---
        action_frame = ctk.CTkFrame(self)
        action_frame.grid(row=1, column=0, padx=15, pady=5, sticky="ew")

        self.btn_list = ctk.CTkButton(
            action_frame, text=self.tr("btn_list"),
            command=lambda: self.load_table("list")
        )
        self.btn_list.pack(side="left", padx=(10, 5), pady=8)

        self.btn_upgrades = ctk.CTkButton(
            action_frame, text=self.tr("btn_upgrades"),
            command=lambda: self.load_table("upgrade")
        )
        self.btn_upgrades.pack(side="left", padx=5, pady=8)

        self.btn_pins = ctk.CTkButton(
            action_frame, text=self.tr("btn_pins"), width=85,
            fg_color="gray35", hover_color="gray25",
            command=self.list_pins
        )
        self.btn_pins.pack(side="left", padx=5, pady=8)

        self.btn_export = ctk.CTkButton(
            action_frame, text=self.tr("btn_export"), width=80,
            fg_color="gray35", hover_color="gray25",
            command=self.export_items
        )
        self.btn_export.pack(side="left", padx=5, pady=8)

        self.btn_cancel = ctk.CTkButton(
            action_frame, text=self.tr("btn_cancel"), width=90,
            fg_color="#a83232", hover_color="#822626",
            state="disabled",
            command=self.cancel_current
        )
        self.btn_cancel.pack(side="left", padx=5, pady=8)

        self.include_unknown_var = ctk.BooleanVar(value=False)
        self.chk_unknown = ctk.CTkCheckBox(
            action_frame,
            text=self.tr("chk_unknown"),
            variable=self.include_unknown_var,
            command=self.on_unknown_toggle
        )
        self.chk_unknown.pack(side="left", padx=(10, 5), pady=8)

        self.status_label = ctk.CTkLabel(action_frame, text=self.tr("status_ready"), text_color="gray")
        self.status_label.pack(side="right", padx=15)

        # --- Contenitore centrale (Filtro + Tabella Treeview + Barra Azioni Riga) ---
        center_frame = ctk.CTkFrame(self, fg_color="transparent")
        center_frame.grid(row=2, column=0, padx=15, pady=5, sticky="nsew")
        center_frame.grid_columnconfigure(0, weight=1)
        center_frame.grid_rowconfigure(1, weight=1)

        # Barra filtro in tempo reale
        filter_frame = ctk.CTkFrame(center_frame, fg_color="transparent")
        filter_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        filter_frame.grid_columnconfigure(0, weight=1)

        self.filter_var = ctk.StringVar()
        self.filter_entry = ctk.CTkEntry(
            filter_frame,
            textvariable=self.filter_var,
            placeholder_text=self.tr("filter_placeholder")
        )
        self.filter_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.filter_entry.bind("<KeyRelease>", lambda _e: self.apply_filter())

        self.btn_clear_filter = ctk.CTkButton(
            filter_frame, text=self.tr("btn_clear_filter"), width=75,
            fg_color="gray35", hover_color="gray25",
            command=self.clear_filter
        )
        self.btn_clear_filter.grid(row=0, column=1)

        # Stile scuro per Treeview
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Winget.Treeview",
            background="#242424",
            foreground="#e5e5e5",
            fieldbackground="#242424",
            rowheight=40,
            borderwidth=0,
            font=("Segoe UI", 13)
        )
        style.configure(
            "Winget.Treeview.Heading",
            background="#333333",
            foreground="white",
            font=("Segoe UI", 13, "bold"),
            relief="flat"
        )
        style.map(
            "Winget.Treeview",
            background=[("selected", "#1f6aa5")],
            foreground=[("selected", "white")]
        )

        # Contenitore Treeview + Scrollbar
        tree_container = ctk.CTkFrame(center_frame, fg_color="transparent")
        tree_container.grid(row=1, column=0, sticky="nsew")
        tree_container.grid_columnconfigure(0, weight=1)
        tree_container.grid_rowconfigure(0, weight=1)

        columns = ("check", "name", "id", "version", "available")
        self.tree = ttk.Treeview(
            tree_container,
            columns=columns,
            show="headings",
            selectmode="browse",
            style="Winget.Treeview"
        )
        self.tree.heading("check", text="☐")
        self.tree.heading("name", text=self.tr("col_name"))
        self.tree.heading("id", text=self.tr("col_id"))
        self.tree.heading("version", text=self.tr("col_version"))
        self.tree.heading("available", text=self.tr("col_available"))

        self.tree.column("check", width=48, anchor="center", stretch=False)
        self.tree.column("name", width=350, anchor="w")
        self.tree.column("id", width=300, anchor="w")
        self.tree.column("version", width=145, anchor="w")
        self.tree.column("available", width=145, anchor="w")

        # Tag colore e stile: verde per aggiornamenti, arancione grassetto per PIN, grassetto per Unknown
        self.tree.tag_configure("upgrade", foreground="#4ade80")
        self.tree.tag_configure("pinned", foreground="#d97706", font=("Segoe UI", 13, "bold"))
        self.tree.tag_configure("unknown", font=("Segoe UI", 13, "bold"))
        self.tree.tag_configure("even", background="#242424")
        self.tree.tag_configure("odd", background="#1d1d1d")

        scrollbar = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        # Clic singolo per checkbox (doppio clic disattivato per evitare avvii accidentali)
        self.tree.bind("<Button-1>", self.on_tree_click)

        # Barra azioni rapide per le righe selezionate
        row_action_frame = ctk.CTkFrame(center_frame)
        row_action_frame.grid(row=2, column=0, sticky="ew", pady=(6, 0))

        self.btn_select_all = ctk.CTkButton(
            row_action_frame, text=self.tr("btn_select_all"), width=115,
            fg_color="gray35", hover_color="gray25",
            command=self.toggle_select_all
        )
        self.btn_select_all.pack(side="left", padx=(10, 5), pady=6)

        self.btn_upgrade_selected = ctk.CTkButton(
            row_action_frame, text=self.tr("btn_upgrade_selected"), width=145,
            fg_color="#1f6aa5", hover_color="#144870",
            command=self.upgrade_selected
        )
        self.btn_upgrade_selected.pack(side="left", padx=5, pady=6)

        self.btn_pin_selected = ctk.CTkButton(
            row_action_frame, text=self.tr("btn_pin_selected"), width=120,
            fg_color="#4b5563", hover_color="#374151",
            command=self.pin_selected
        )
        self.btn_pin_selected.pack(side="left", padx=5, pady=6)

        self.btn_unpin_selected = ctk.CTkButton(
            row_action_frame, text=self.tr("btn_unpin_selected"), width=120,
            fg_color="#d97706", hover_color="#b45309",
            command=self.unpin_selected
        )
        self.btn_unpin_selected.pack(side="left", padx=5, pady=6)

        self.btn_uninstall_selected = ctk.CTkButton(
            row_action_frame, text=self.tr("btn_uninstall_selected"), width=135,
            fg_color="#a83232", hover_color="#822626",
            command=self.uninstall_selected
        )
        self.btn_uninstall_selected.pack(side="left", padx=5, pady=6)

        self.hint_label = ctk.CTkLabel(
            row_action_frame,
            text=self.tr("hint_checkbox"),
            text_color="gray60",
            font=("Segoe UI", 13)
        )
        self.hint_label.pack(side="right", padx=12)

        # Area log / output grezzo in basso
        self.log_box = ctk.CTkTextbox(self, height=130, font=("Consolas", 13))
        self.log_box.grid(row=3, column=0, padx=15, pady=(5, 15), sticky="ew")
        self.log_box.insert("0.0", self.tr("log_welcome"))

        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Carica in background la lista dei PIN all'avvio per colorare subito le app bloccate
        if self.winget_path:
            self.after(200, self.refresh_pinned_ids_silently)
        else:
            self.status_label.configure(text=self.tr("status_winget_missing"), text_color="red")
            self.log(self.tr("err_no_winget"))

    def tr(self, key: str, **kwargs) -> str:
        """Restituisce il testo tradotto nella lingua corrente."""
        text = TRANSLATIONS.get(self.lang, TRANSLATIONS["it"]).get(key, key)
        return text.format(**kwargs) if kwargs else text

    def change_language(self, choice: str):
        """Cambia lingua al volo (IT / EN) aggiornando tutti i widget."""
        self.lang = "en" if choice == "EN" else "it"
        self.apply_language()

    def apply_language(self):
        self.title(f"{self.tr('title')} v{APP_VERSION}")

        self.search_entry.configure(placeholder_text=self.tr("search_placeholder"))
        self.btn_search.configure(text=self.tr("btn_search"))
        self.btn_clear_search.configure(text=self.tr("btn_clear_search"))
        self.btn_install.configure(text=self.tr("btn_install"))

        self.btn_list.configure(text=self.tr("btn_list"))
        self.btn_upgrades.configure(text=self.tr("btn_upgrades"))
        self.btn_pins.configure(text=self.tr("btn_pins"))
        self.btn_export.configure(text=self.tr("btn_export"))
        self.btn_cancel.configure(text=self.tr("btn_cancel"))
        self.chk_unknown.configure(text=self.tr("chk_unknown"))

        self.filter_entry.configure(placeholder_text=self.tr("filter_placeholder"))
        self.btn_clear_filter.configure(text=self.tr("btn_clear_filter"))

        self.tree.heading("name", text=self.tr("col_name"))
        self.tree.heading("id", text=self.tr("col_id"))
        self.tree.heading("version", text=self.tr("col_version"))
        self.tree.heading("available", text=self.tr("col_available"))

        self.btn_select_all.configure(text=self.tr("btn_select_all"))
        self.btn_upgrade_selected.configure(text=self.tr("btn_upgrade_selected"))
        self.btn_pin_selected.configure(text=self.tr("btn_pin_selected"))
        self.btn_unpin_selected.configure(text=self.tr("btn_unpin_selected"))
        self.btn_uninstall_selected.configure(text=self.tr("btn_uninstall_selected"))
        self.hint_label.configure(text=self.tr("hint_checkbox"))

        if self.all_items:
            self.update_status_count()
        else:
            self.status_label.configure(text=self.tr("status_ready"), text_color="gray")

        # Aggiorna il messaggio iniziale nel log se non sono ancora stati eseguiti comandi
        current_log = self.log_box.get("0.0", "end").strip()
        if current_log in (
            TRANSLATIONS["it"]["log_welcome"].strip(),
            TRANSLATIONS["en"]["log_welcome"].strip()
        ):
            self.log_box.delete("0.0", "end")
            self.log_box.insert("0.0", self.tr("log_welcome"))

    def set_busy(self, busy: bool, msg: str = None):
        if msg is None:
            msg = self.tr("status_ready")
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (
            self.search_entry, self.lang_menu, self.btn_search, self.btn_clear_search,
            self.btn_install, self.btn_list, self.btn_upgrades, self.btn_upgrade_selected,
            self.btn_select_all, self.btn_pins, self.chk_unknown, self.btn_export,
            self.btn_pin_selected, self.btn_unpin_selected, self.btn_uninstall_selected
        ):
            widget.configure(state=state)
        self.btn_cancel.configure(state="normal" if busy else "disabled")
        self.status_label.configure(text=msg, text_color="orange" if busy else "gray")

    def winget_cmd(self, *args: str) -> list[str] | None:
        """Costruisce il comando winget usando il percorso assoluto risolto."""
        if not self.winget_path:
            self.status_label.configure(text=self.tr("status_winget_missing"), text_color="red")
            self.log(self.tr("err_no_winget"))
            return None
        return [self.winget_path, *args]

    def kill_process_tree(self, proc):
        """Termina il processo e i suoi figli (usato da cancel e timeout)."""
        if not proc or proc.poll() is not None:
            return
        if self.taskkill_path:
            try:
                subprocess.run(
                    [self.taskkill_path, "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    creationflags=console_creation_flags(),
                )
                # Se taskkill non ha chiuso il processo, prosegui con terminate()
                if proc.poll() is not None:
                    return
            except Exception:
                pass
        try:
            proc.terminate()
        except Exception:
            pass

    def schedule_ui(self, fn):
        """Esegue fn sul thread principale solo se la finestra non è in chiusura."""
        if self.closing:
            return
        try:
            self.after(0, fn)
        except Exception:
            pass

    def on_close(self):
        """Chiude in sicurezza eventuali processi winget attivi prima di distruggere la UI."""
        self.closing = True
        self.cancel_requested = True
        proc = self.current_process
        if proc and proc.poll() is None:
            self.kill_process_tree(proc)
        self.destroy()

    def refresh_pinned_ids_silently(self):
        """Aggiorna in background self.pinned_ids senza interferire con la vista corrente."""
        if not self.winget_path:
            return

        def worker():
            try:
                res = subprocess.run(
                    [
                        self.winget_path, "pin", "list",
                        "--accept-source-agreements", "--disable-interactivity"
                    ],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    creationflags=console_creation_flags(),
                    timeout=REFRESH_TIMEOUT,
                )
                pinned = {item["id"] for item in self.parse_winget_table(res.stdout or "")}

                def apply():
                    self.pinned_ids = pinned
                    if self.all_items:
                        self.apply_filter()

                self.schedule_ui(apply)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def export_items(self):
        if not self.all_items:
            self.status_label.configure(text=self.tr("status_no_export"), text_color="red")
            return

        # Esporta esattamente ciò che è visibile (rispetta filtro e opzione unknown)
        data_to_export = self.visible_items
        if not data_to_export:
            self.status_label.configure(text=self.tr("status_no_export"), text_color="red")
            return

        default_name = f"winget_{self.current_mode or 'export'}.json"
        file_path = filedialog.asksaveasfilename(
            title=self.tr("export_title"),
            defaultextension=".json",
            initialfile=default_name,
            filetypes=[
                (self.tr("export_ft_json"), "*.json"),
                (self.tr("export_ft_txt"), "*.txt"),
                (self.tr("export_ft_all"), "*.*"),
            ]
        )

        if not file_path:
            return

        try:
            def is_pinned(item: dict) -> bool:
                return self.current_mode == "pin" or item["id"] in self.pinned_ids

            if file_path.lower().endswith(".json"):
                json_data = [
                    {**item, "pinned": is_pinned(item)}
                    for item in data_to_export
                ]
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(json_data, f, indent=2, ensure_ascii=False)
            else:
                has_pinned = any(is_pinned(item) for item in data_to_export)
                lines = [
                    f"  {self.tr('col_name'):<40} {self.tr('col_id'):<35} {self.tr('col_version'):<15} {self.tr('col_available')}",
                    "-" * 107
                ]
                for item in data_to_export:
                    marker = "*" if is_pinned(item) else " "
                    lines.append(
                        f"{marker} {item['name'][:39]:<40} {item['id'][:34]:<35} "
                        f"{item['version'][:14]:<15} {item['available'] or '-'}"
                    )
                if has_pinned:
                    lines.append("")
                    lines.append(self.tr("export_pin_legend"))
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")

            self.log(self.tr("log_exported", count=len(data_to_export), path=file_path))
            self.status_label.configure(text=self.tr("status_exported"), text_color="#4ade80")
        except Exception as e:
            self.log(self.tr("log_export_err", err=e))
            self.status_label.configure(text=self.tr("status_export_err"), text_color="red")

    def log(self, text: str, clear: bool = False):
        if clear:
            self.log_box.delete("0.0", "end")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def log_stream(self, text: str, replace_last: bool = False):
        if replace_last:
            # Cancella l'ultima riga solo se esiste oltre l'intestazione del comando
            end_row = int(self.log_box.index("end-1c").split(".")[0])
            if end_row > 2:
                self.log_box.delete("end-2l linestart", "end-1c")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def cancel_current(self):
        """Interrompe il processo winget attivo e gli eventuali processi figli."""
        self.cancel_requested = True
        self.btn_cancel.configure(state="disabled")
        self.status_label.configure(text=self.tr("status_cancelling"), text_color="red")

        proc = self.current_process
        if proc and proc.poll() is None:
            self.kill_process_tree(proc)

    def reload_current_view(self, clear_log: bool = True):
        """Ricarica la vista corrente con il comando winget corretto per la modalità."""
        mode = self.current_mode
        if mode == "pin":
            self.list_pins(clear_log=clear_log)
        elif mode == "search":
            if self.search_entry.get().strip():
                self.search_pkg(clear_log=clear_log)
        elif mode == "list":
            self.load_table("list", clear_log=clear_log)
        elif mode == "upgrade":
            self.load_table("upgrade", clear_log=clear_log)

    def update_status_count(self):
        if self.all_items:
            visible_ids = {item["id"] for item in self.visible_items}
            self.status_label.configure(
                text=self.tr(
                    "status_count",
                    visible=len(self.visible_items),
                    total=len(self.all_items),
                    checked=len(self.checked_ids & visible_ids)
                ),
                text_color="gray"
            )
        else:
            self.status_label.configure(text=self.tr("status_none"), text_color="gray")

    def on_tree_click(self, event):
        """Clic sulla colonna checkbox attiva/disattiva la spunta."""
        region = self.tree.identify("region", event.x, event.y)
        col = self.tree.identify_column(event.x)
        row_id = self.tree.identify_row(event.y)

        # Clic sull'intestazione della prima colonna: seleziona/deseleziona tutto
        if region == "heading" and col == "#1":
            self.toggle_select_all()
            return

        # Clic su una cella della prima colonna (#1 = checkbox)
        if region == "cell" and col == "#1" and row_id:
            if row_id in self.checked_ids:
                self.checked_ids.remove(row_id)
                self.tree.set(row_id, "check", "☐")
            else:
                self.checked_ids.add(row_id)
                self.tree.set(row_id, "check", "☑")
            self.update_status_count()

    def get_selected_ids(self) -> list[str]:
        # Usa solo gli elementi visibili: evita di agire su righe nascoste dal filtro
        if self.checked_ids:
            return [item["id"] for item in self.visible_items if item["id"] in self.checked_ids]
        return list(self.tree.selection())

    def count_hidden_checked(self) -> int:
        visible_ids = {item["id"] for item in self.visible_items}
        return len([pid for pid in self.checked_ids if pid not in visible_ids])

    def confirm_destructive(self, key: str, ids: list[str]) -> bool:
        msg = self.tr(key, count=len(ids), ids=", ".join(ids))
        hidden = self.count_hidden_checked()
        if hidden:
            msg += self.tr("confirm_hidden_note", count=hidden)
        return messagebox.askyesno(self.tr("confirm_title"), msg, parent=self)

    def list_pins(self, clear_log: bool = True):
        if self.busy:
            return
        cmd = self.winget_cmd(
            "pin", "list", "--accept-source-agreements", "--disable-interactivity"
        )
        if cmd is None:
            return

        def handle_output(output: str):
            items = self.parse_winget_table(output)
            self.pinned_ids = {item["id"] for item in items}
            self.render_table(items, "pin")
            self.log(self.tr("log_found_pins", count=len(items)))

        self.run_command_async(cmd, on_done=handle_output, stream=False, clear_log=clear_log)

    def pin_selected(self):
        selected = self.get_selected_ids()
        if not selected:
            self.status_label.configure(text=self.tr("status_sel_pin"), text_color="red")
            return
        if len(selected) > 1:
            self.log(self.tr("log_pin_multi_note", pid=selected[0], count=len(selected) - 1))
        self.pin_single(selected[0])

    def unpin_selected(self):
        selected = self.get_selected_ids()
        if not selected:
            self.status_label.configure(text=self.tr("status_sel_unpin"), text_color="red")
            return
        if len(selected) > 1:
            self.log(self.tr("log_pin_multi_note", pid=selected[0], count=len(selected) - 1))
        self.unpin_single(selected[0])

    def uninstall_selected(self):
        selected = self.get_selected_ids()
        if not selected:
            self.status_label.configure(text=self.tr("status_sel_uninstall"), text_color="red")
            return
        if not self.confirm_destructive("confirm_uninstall", selected):
            return
        if not self.winget_path:
            self.winget_cmd()  # mostra errore winget mancante
            return
        self.run_batch(
            selected,
            make_cmd=lambda pid: self.winget_cmd("uninstall", "--id", pid, "--exact"),
            item_log_key="log_uninstall_item",
            start_log_key="log_uninstall_start",
            start_status_key="status_uninstalling_n",
            done_status_key="status_uninstall_done",
            done_errors_status_key="status_uninstall_done_errors",
            cancelled_log_key="log_uninstall_cancelled",
            reload_after=True,
        )

    def pin_single(self, pkg_id: str):
        """Blocca l'app alla versione attuale per escluderla dagli aggiornamenti."""
        if not is_valid_package_id(pkg_id):
            self.status_label.configure(text=self.tr("err_invalid_input"), text_color="red")
            return
        cmd = self.winget_cmd("pin", "add", "--id", pkg_id, "--exact")
        if cmd is None:
            return

        def on_done(_out: str):
            self.pinned_ids.add(pkg_id)
            self.reload_current_view(clear_log=False)

        self.run_command_async(cmd, on_done=on_done, strict_exit=True)

    def unpin_single(self, pkg_id: str):
        """Rimuove il blocco (pin) dall'app."""
        if not is_valid_package_id(pkg_id):
            self.status_label.configure(text=self.tr("err_invalid_input"), text_color="red")
            return
        cmd = self.winget_cmd("pin", "remove", "--id", pkg_id, "--exact")
        if cmd is None:
            return

        def on_done(_out: str):
            self.pinned_ids.discard(pkg_id)
            self.reload_current_view(clear_log=False)

        self.run_command_async(cmd, on_done=on_done, strict_exit=True)

    def parse_winget_table(self, raw_output: str) -> list[dict]:
        """Estrae righe strutturate dall'output tabellare di winget list / upgrade / pin / search."""
        lines = raw_output.splitlines()
        sep_idx = -1

        for i, line in enumerate(lines):
            if re.match(r"^\s*-{10,}", line):
                sep_idx = i
                break

        if sep_idx <= 0:
            return []

        header_line = lines[sep_idx - 1]
        col_starts = [m.start() for m in re.finditer(r"\S+", header_line)]
        if len(col_starts) < 3:
            return []

        spans = []
        for idx, start in enumerate(col_starts):
            end = col_starts[idx + 1] if idx + 1 < len(col_starts) else None
            spans.append((start, end))

        items = []
        seen_ids = set()
        for line in lines[sep_idx + 1:]:
            stripped = line.strip()
            if not stripped or (re.match(r"^\d+\s+", stripped) and "upgrade" in stripped.lower()):
                continue
            if re.match(r"^\d+\s+aggiornament", stripped.lower()):
                continue
            if len(line) < col_starts[1]:
                continue

            row_vals = [line[s:e].strip() if e else line[s:].strip() for s, e in spans]
            name = row_vals[0] if len(row_vals) > 0 else ""
            pkg_id = row_vals[1] if len(row_vals) > 1 else ""
            version = row_vals[2] if len(row_vals) > 2 else ""
            available = ""

            if len(row_vals) >= 4:
                available = row_vals[3]

            if name and not name.strip().isdigit() and is_valid_package_id(pkg_id) and pkg_id not in seen_ids:
                seen_ids.add(pkg_id)
                items.append({
                    "name": name,
                    "id": pkg_id,
                    "version": version,
                    "available": available
                })

        return items

    def render_table(self, items: list[dict], mode: str):
        self.current_mode = mode
        self.all_items = items
        self.checked_ids.clear()
        self.apply_filter()

    def apply_filter(self):
        query = self.filter_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        self.visible_items = []

        for idx, item in enumerate(self.all_items):
            is_unknown = item["version"].strip().lower() in UNKNOWN_VERSIONS

            # Se la casella è disattivata, nasconde subito le app con versione sconosciuta in list/upgrade
            if (
                self.current_mode in ("list", "upgrade")
                and not self.include_unknown_var.get()
                and is_unknown
            ):
                continue

            haystack = f"{item['name']} {item['id']} {item['version']} {item['available']}".lower()
            if not query or query in haystack:
                tags = ["even" if len(self.visible_items) % 2 == 0 else "odd"]
                self.visible_items.append(item)
                # Arancione + grassetto per app con PIN
                if self.current_mode == "pin" or item["id"] in self.pinned_ids:
                    tags.append("pinned")
                # Verde per aggiornamenti disponibili (solo viste list/upgrade)
                elif (
                    self.current_mode in ("list", "upgrade")
                    and item["available"]
                    and item["available"].lower() not in ("winget", "msstore")
                ):
                    tags.append("upgrade")

                # Grassetto per app con versione sconosciuta (es. Battle.net)
                if is_unknown:
                    tags.append("unknown")

                mark = "☑" if item["id"] in self.checked_ids else "☐"
                self.tree.insert(
                    "",
                    "end",
                    iid=item["id"],
                    values=(mark, item["name"], item["id"], item["version"], item["available"] or "-"),
                    tags=tuple(tags)
                )

        self.update_status_count()

    def clear_filter(self):
        self.filter_var.set("")
        self.apply_filter()

    def clear_search(self):
        """Azzera la casella di ricerca online e svuota la tabella se si è in modalità ricerca."""
        self.search_entry.delete(0, "end")
        if self.current_mode == "search":
            self.all_items = []
            self.visible_items = []
            self.checked_ids.clear()
            self.current_mode = None
            self.tree.delete(*self.tree.get_children())
            self.status_label.configure(text=self.tr("status_search_cleared"), text_color="gray")
            self.log(self.tr("log_search_cleared"), clear=True)
        else:
            self.status_label.configure(text=self.tr("status_search_field_cleared"), text_color="gray")

    def on_unknown_toggle(self):
        """Ricarica winget solo in 'upgrade'; in 'list' filtra istantaneamente le righe già caricate."""
        if self.current_mode == "upgrade":
            self.load_table("upgrade")
        else:
            self.apply_filter()

    def toggle_select_all(self):
        visible_ids = [item["id"] for item in self.visible_items]
        if not visible_ids:
            return
        all_checked = all(pid in self.checked_ids for pid in visible_ids)
        for pid in visible_ids:
            if all_checked:
                self.checked_ids.discard(pid)
                self.tree.set(pid, "check", "☐")
            else:
                self.checked_ids.add(pid)
                self.tree.set(pid, "check", "☑")
        self.update_status_count()

    def run_command_async(self, command: list[str], on_done=None, stream: bool = True,
                          timeout: float = COMMAND_TIMEOUT, strict_exit: bool = False,
                          clear_log: bool = True):
        if self.busy:
            return
        self.cancel_requested = False
        self.set_busy(True, self.tr("status_running"))
        self.log(f"> {' '.join(command)}", clear=clear_log)

        def worker():
            collected_output = []
            error_msg = None
            returncode = None
            timed_out_event = threading.Event()
            process = None
            timer = None
            try:
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    creationflags=console_creation_flags(),
                )
                self.current_process = process
            except FileNotFoundError:
                error_msg = self.tr("err_no_winget")
            except Exception as e:
                error_msg = self.tr("err_unexpected", err=e)

            if process is not None:
                def on_timeout():
                    if not self.cancel_requested and process.poll() is None:
                        timed_out_event.set()
                        self.kill_process_tree(process)

                timer = threading.Timer(timeout, on_timeout)
                timer.daemon = True
                timer.start()

                try:
                    stdout_text = io.TextIOWrapper(
                        process.stdout,
                        encoding="utf-8",
                        errors="replace",
                        newline="",
                    )
                    if stream:
                        buffer = []
                        pending_cr = False

                        def emit_line(is_cr_only: bool):
                            line = "".join(buffer).strip()
                            buffer.clear()
                            if line:
                                collected_output.append(line)
                                is_progress = is_cr_only or line in ("-", "\\", "|", "/")
                                self.schedule_ui(
                                    lambda l=line, p=is_progress: self.log_stream(l, replace_last=p)
                                )

                        while True:
                            if self.cancel_requested or timed_out_event.is_set():
                                break
                            ch = stdout_text.read(1)
                            if not ch:
                                if process.poll() is not None:
                                    break
                                time.sleep(0.01)
                                continue

                            if pending_cr:
                                pending_cr = False
                                if ch == "\n":
                                    emit_line(is_cr_only=False)
                                    continue
                                emit_line(is_cr_only=True)

                            if ch == "\r":
                                pending_cr = True
                            elif ch == "\n":
                                emit_line(is_cr_only=False)
                            else:
                                buffer.append(ch)

                        if buffer and not self.cancel_requested and not timed_out_event.is_set():
                            emit_line(is_cr_only=pending_cr)
                    else:
                        for raw_line in stdout_text:
                            if self.cancel_requested or timed_out_event.is_set():
                                break
                            for part in raw_line.replace("\r\n", "\n").split("\r"):
                                line = part.strip()
                                if line:
                                    collected_output.append(line)

                    returncode = process.wait()
                except Exception as e:
                    if not self.cancel_requested and not timed_out_event.is_set():
                        error_msg = self.tr("err_unexpected", err=e)
                finally:
                    if timer is not None:
                        timer.cancel()
                    if self.current_process is process:
                        self.current_process = None

            timed_out = timed_out_event.is_set()
            full_output = "\n".join(collected_output)

            if error_msg:
                self.schedule_ui(lambda msg=error_msg: self.log(msg))
            if timed_out:
                self.schedule_ui(lambda: self.log(self.tr("log_timeout")))

            def finish():
                if self.closing:
                    return
                if error_msg:
                    self.set_busy(False, error_msg)
                elif self.cancel_requested:
                    self.log(self.tr("log_cancelled"))
                    self.set_busy(False, self.tr("status_cancelled"))
                elif timed_out:
                    self.set_busy(False, self.tr("err_timeout"))
                elif strict_exit and returncode not in (0, None):
                    self.log(self.tr("log_exit_code", code=returncode))
                    self.set_busy(False, self.tr("status_done_errors", code=returncode))
                    self.status_label.configure(text_color="orange")
                else:
                    self.set_busy(False, self.tr("status_done"))
                    if on_done:
                        on_done(full_output)

            self.schedule_ui(finish)

        threading.Thread(target=worker, daemon=True).start()

    def load_table(self, mode: str, clear_log: bool = True):
        cmd = self.winget_cmd(mode, "--accept-source-agreements", "--disable-interactivity")
        if cmd is None:
            return
        # --include-unknown è valido SOLO per 'winget upgrade', NON per 'winget list'
        if mode == "upgrade" and self.include_unknown_var.get():
            cmd.append("--include-unknown")

        def handle_output(output: str):
            items = self.parse_winget_table(output)
            self.render_table(items, mode)
            self.log(self.tr("log_found_apps", count=len(items)))

        self.run_command_async(cmd, on_done=handle_output, stream=False, clear_log=clear_log)

    def run_batch(self, ids: list[str], make_cmd, item_log_key: str, start_log_key: str,
                  start_status_key: str, done_status_key: str, cancelled_log_key: str,
                  done_errors_status_key: str = "status_batch_done_errors",
                  reload_after: bool = True):
        """Esegue in sequenza comandi winget per più pacchetti, con cancel e timeout."""
        if self.busy:
            return
        self.cancel_requested = False
        self.set_busy(True, self.tr(start_status_key, count=len(ids)))
        self.log(self.tr(start_log_key, ids=", ".join(ids)), clear=True)

        def worker():
            ok_count = 0
            failed_count = 0
            for pid in ids:
                if self.cancel_requested:
                    break
                self.schedule_ui(lambda p=pid: self.log(self.tr(item_log_key, pid=p)))
                proc = None
                try:
                    proc = subprocess.Popen(
                        make_cmd(pid),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        creationflags=console_creation_flags(),
                    )
                    self.current_process = proc
                    timed_out = False
                    try:
                        out, _ = proc.communicate(timeout=BATCH_ITEM_TIMEOUT)
                    except subprocess.TimeoutExpired:
                        timed_out = True
                        self.kill_process_tree(proc)
                        out = ""

                    if timed_out:
                        failed_count += 1
                        self.schedule_ui(lambda: self.log(self.tr("log_timeout")))
                    else:
                        text = out.strip() or self.tr("completed_fallback")
                        self.schedule_ui(lambda o=text: self.log(o))
                        if proc.returncode == 0:
                            ok_count += 1
                        else:
                            failed_count += 1
                            rc = proc.returncode
                            self.schedule_ui(lambda code=rc: self.log(self.tr("log_exit_code", code=code)))
                except Exception as e:
                    failed_count += 1
                    self.schedule_ui(lambda err=e: self.log(self.tr("error_prefix", err=err)))
                finally:
                    if self.current_process is proc:
                        self.current_process = None

            def finish():
                if self.closing:
                    return
                if self.cancel_requested:
                    self.log(self.tr(cancelled_log_key))
                    self.set_busy(False, self.tr("status_cancelled"))
                elif failed_count > 0:
                    msg = self.tr(
                        done_errors_status_key,
                        ok=ok_count,
                        total=len(ids),
                        failed=failed_count,
                    )
                    self.set_busy(False, msg)
                    self.status_label.configure(text_color="orange")
                    if reload_after:
                        self.reload_current_view(clear_log=False)
                else:
                    self.set_busy(False, self.tr(done_status_key))
                    if reload_after:
                        self.reload_current_view(clear_log=False)

            self.schedule_ui(finish)

        threading.Thread(target=worker, daemon=True).start()

    def upgrade_selected(self):
        if self.busy:
            return
        selected = self.get_selected_ids()
        if not selected:
            self.status_label.configure(text=self.tr("status_sel_upgrade"), text_color="red")
            return
        if not self.winget_path:
            self.winget_cmd()
            return
        if not self.confirm_destructive("confirm_upgrade", selected):
            return

        include_unknown = self.include_unknown_var.get()

        def make_cmd(pid: str) -> list[str]:
            cmd = [
                self.winget_path, "upgrade", "--id", pid, "--exact",
                "--accept-package-agreements", "--accept-source-agreements"
            ]
            if include_unknown:
                cmd.append("--include-unknown")
            return cmd

        self.run_batch(
            selected,
            make_cmd=make_cmd,
            item_log_key="log_batch_item",
            start_log_key="log_batch_start",
            start_status_key="status_upgrading_n",
            done_status_key="status_batch_done",
            done_errors_status_key="status_batch_done_errors",
            cancelled_log_key="log_batch_cancelled",
            reload_after=True,
        )

    def search_pkg(self, clear_log: bool = True):
        if self.busy:
            return
        query = self.search_entry.get().strip()
        if not query:
            self.status_label.configure(text=self.tr("status_search_empty"), text_color="red")
            return
        if not is_safe_winget_arg(query):
            self.status_label.configure(text=self.tr("err_invalid_input"), text_color="red")
            return

        cmd = self.winget_cmd(
            "search", query, "--accept-source-agreements", "--disable-interactivity"
        )
        if cmd is None:
            return

        def handle_output(output: str):
            items = self.parse_winget_table(output)
            self.render_table(items, "search")
            self.log(self.tr("log_search_done", count=len(items), query=query))
            if not items:
                self.log(output)

        self.run_command_async(cmd, on_done=handle_output, stream=False, clear_log=clear_log)

    def install_pkg(self):
        if self.busy:
            return
        selected = self.get_selected_ids()

        # Se l'utente ha spuntato (o selezionato) una o più app dalla tabella di ricerca
        if self.current_mode == "search" and selected:
            self.install_selected(selected)
            return

        # Altrimenti: cerca il testo inserito e installa solo un pacchetto identificato
        # con --id --exact (niente match fuzzy che potrebbe installare l'app sbagliata)
        pkg = self.search_entry.get().strip()
        if not pkg:
            self.status_label.configure(text=self.tr("status_install_empty"), text_color="red")
            return
        if not is_safe_winget_arg(pkg):
            self.status_label.configure(text=self.tr("err_invalid_input"), text_color="red")
            return

        cmd = self.winget_cmd(
            "search", pkg, "--accept-source-agreements", "--disable-interactivity"
        )
        if cmd is None:
            return

        def handle_output(output: str):
            items = self.parse_winget_table(output)
            exact = [it["id"] for it in items if it["id"].lower() == pkg.lower()]
            if exact:
                self.install_selected([exact[0]])
            elif len(items) == 1:
                self.install_selected([items[0]["id"]])
            elif len(items) > 1:
                self.render_table(items, "search")
                self.status_label.configure(
                    text=self.tr("status_select_from_results"), text_color="orange"
                )
            else:
                self.status_label.configure(
                    text=self.tr("status_no_results", query=pkg), text_color="red"
                )

        self.run_command_async(cmd, on_done=handle_output, stream=True)

    def install_selected(self, selected: list[str]):
        """Installa in sequenza le app spuntate dalla tabella di ricerca."""
        if self.busy:
            return
        if not self.winget_path:
            self.winget_cmd()
            return
        ids = [pid for pid in selected if is_valid_package_id(pid)]
        if not ids:
            self.status_label.configure(text=self.tr("err_invalid_input"), text_color="red")
            return

        def make_cmd(pid: str) -> list[str]:
            return [
                self.winget_path, "install", "--id", pid, "--exact",
                "--accept-package-agreements", "--accept-source-agreements"
            ]

        self.run_batch(
            ids,
            make_cmd=make_cmd,
            item_log_key="log_install_item",
            start_log_key="log_install_start",
            start_status_key="status_installing_n",
            done_status_key="status_install_done",
            done_errors_status_key="status_install_done_errors",
            cancelled_log_key="log_install_cancelled",
            reload_after=False,
        )


if __name__ == "__main__":
    app = WingetManagerApp()
    app.mainloop()