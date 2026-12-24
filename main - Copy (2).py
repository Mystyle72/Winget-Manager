import re
import subprocess
import threading
import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class WingetManagerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Winget Manager")
        self.geometry("1080x680")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Stato della vista corrente
        self.current_mode = None  # "list", "upgrade" o "raw"
        self.row_vars = {}        # pkg_id -> ctk.BooleanVar
        self.current_process = None   # Riferimento al Popen attivo
        self.cancel_requested = False # Flag per fermare anche eventuali batch
        self.all_items = []    # Dati completi restituiti da winget
        self.row_widgets = {}  # pkg_id -> CTkFrame della riga

        # --- Barra superiore: ricerca e azione manuale ---
        top_frame = ctk.CTkFrame(self)
        top_frame.grid(row=0, column=0, padx=15, pady=(15, 5), sticky="ew")
        top_frame.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            top_frame,
            placeholder_text="Nome pacchetto o ID per ricerca/installazione rapida (es. VLC, 7zip.7zip)"
        )
        self.search_entry.grid(row=0, column=0, padx=(10, 5), pady=10, sticky="ew")

        self.btn_search = ctk.CTkButton(top_frame, text="Cerca", width=95, command=self.search_pkg)
        self.btn_search.grid(row=0, column=1, padx=5, pady=10)

        self.btn_install = ctk.CTkButton(
            top_frame, text="Installa", width=95,
            fg_color="#2d7d46", hover_color="#236136", command=self.install_pkg
        )
        self.btn_install.grid(row=0, column=2, padx=(5, 10), pady=10)

        # --- Barra pulsanti principali ---
        action_frame = ctk.CTkFrame(self)
        action_frame.grid(row=1, column=0, padx=15, pady=5, sticky="ew")

        self.btn_list = ctk.CTkButton(
            action_frame, text="App Installate",
            command=lambda: self.load_table("list")
        )
        self.btn_list.pack(side="left", padx=(10, 5), pady=8)

        self.btn_upgrades = ctk.CTkButton(
            action_frame, text="Controlla Aggiornamenti",
            command=lambda: self.load_table("upgrade")
        )
        self.btn_upgrades.pack(side="left", padx=5, pady=8)

        self.btn_upgrade_selected = ctk.CTkButton(
            action_frame, text="Aggiorna Selezionate",
            fg_color="#1f6aa5", hover_color="#144870",
            command=self.upgrade_selected
        )
        self.btn_upgrade_selected.pack(side="left", padx=5, pady=8)

        self.btn_select_all = ctk.CTkButton(
            action_frame, text="Seleziona Tutto", width=110,
            fg_color="gray35", hover_color="gray25",
            command=self.toggle_select_all
        )
        self.btn_select_all.pack(side="left", padx=5, pady=8)

        self.btn_cancel = ctk.CTkButton(
            action_frame, text="Annulla", width=90,
            fg_color="#a83232", hover_color="#822626",
            state="disabled",
            command=self.cancel_current
        )
        self.btn_cancel.pack(side="left", padx=5, pady=8)


        self.status_label = ctk.CTkLabel(action_frame, text="Pronto", text_color="gray")
        self.status_label.pack(side="right", padx=15)

        # --- Contenitore centrale (Tabella + Log in basso) ---
        center_frame = ctk.CTkFrame(self, fg_color="transparent")
        center_frame.grid(row=2, column=0, padx=15, pady=5, sticky="nsew")
        center_frame.grid_columnconfigure(0, weight=1)
        center_frame.grid_rowconfigure(1, weight=1)

        # Intestazione colonne
        self.header_frame = ctk.CTkFrame(center_frame, height=32)
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        self.build_header()

        # Tabella scorrevole
        self.table_frame = ctk.CTkScrollableFrame(center_frame)
        self.table_frame.grid(row=1, column=0, sticky="nsew")
        self.table_frame.grid_columnconfigure(0, weight=1)

        # Area log / output grezzo in basso
        self.log_box = ctk.CTkTextbox(self, height=130, font=("Consolas", 12))
        self.log_box.grid(row=3, column=0, padx=15, pady=(5, 15), sticky="ew")
        self.log_box.insert("0.0", "Premi 'App Installate' o 'Controlla Aggiornamenti' per caricare la tabella.\n")

    def build_header(self):
        for w in self.header_frame.winfo_children():
            w.destroy()

        cols = [
            ("Sel.", 45),
            ("Nome", 280),
            ("ID Pacchetto", 230),
            ("Versione", 115),
            ("Disponibile", 115),
            ("Azioni", 170),
        ]
        for text, width in cols:
            lbl = ctk.CTkLabel(
                self.header_frame, text=text, width=width, anchor="w",
                font=("Segoe UI", 12, "bold")
            )
            lbl.pack(side="left", padx=6, pady=4)

    def set_busy(self, busy: bool, msg: str = "Pronto"):
        state = "disabled" if busy else "normal"
        for btn in (
            self.btn_search, self.btn_install, self.btn_list,
            self.btn_upgrades, self.btn_upgrade_selected, self.btn_select_all
        ):
            btn.configure(state=state)
        self.btn_cancel.configure(state="normal" if busy else "disabled")
        self.status_label.configure(text=msg, text_color="orange" if busy else "gray")

    def log(self, text: str, clear: bool = False):
        if clear:
            self.log_box.delete("0.0", "end")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def log_stream(self, text: str, replace_last: bool = False):
        if replace_last:
            # Elimina l'ultima riga non vuota prima di scrivere la nuova
            self.log_box.delete("end-2l linestart", "end-1c")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def clear_table(self):
        for w in self.table_frame.winfo_children():
            w.destroy()
        self.row_vars.clear()

    def cancel_current(self):
        """Interrompe il processo winget attivo e gli eventuali processi figli."""
        self.cancel_requested = True
        self.btn_cancel.configure(state="disabled")
        self.status_label.configure(text="Interruzione in corso...", text_color="red")

        proc = self.current_process
        if proc and proc.poll() is None:
            try:
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                # /T termina anche i sottoprocessi (es. installer lanciati da winget), /F forza la chiusura
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    creationflags=creation_flags
                )
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass

    def parse_winget_table(self, raw_output: str) -> list[dict]:
        """Estrae righe strutturate dall'output tabellare di winget list / upgrade."""
        lines = raw_output.splitlines()
        sep_idx = -1

        # Trova la riga separatrice fatta di trattini (es. ----------------)
        for i, line in enumerate(lines):
            if re.match(r"^\s*-{10,}", line):
                sep_idx = i
                break

        if sep_idx <= 0:
            return []

        header_line = lines[sep_idx - 1]
        # Trova dove inizia ogni colonna usando gli spazi multipli nell'intestazione
        col_starts = [m.start() for m in re.finditer(r"\S+", header_line)]
        if len(col_starts) < 3:
            return []

        # Raggruppa parole vicine dell'intestazione (es. "Available" / "Disponibile")
        headers = []
        spans = []
        for idx, start in enumerate(col_starts):
            end = col_starts[idx + 1] if idx + 1 < len(col_starts) else None
            name = header_line[start:end].strip()
            headers.append(name)
            spans.append((start, end))

        items = []
        for line in lines[sep_idx + 1:]:
            stripped = line.strip()
            # Ferma il parsing sulle righe finali di riepilogo
            if not stripped or re.match(r"^\d+\s+", stripped) and "upgrade" in stripped.lower():
                continue
            if re.match(r"^\d+\s+aggiornament", stripped.lower()):
                continue
            if len(line) < col_starts[1]:
                continue

            row_vals = [line[s:e].strip() if e else line[s:].strip() for s, e in spans]
            # Gestione base: almeno Nome, ID, Versione
            name = row_vals[0] if len(row_vals) > 0 else ""
            pkg_id = row_vals[1] if len(row_vals) > 1 else ""
            version = row_vals[2] if len(row_vals) > 2 else ""
            available = ""

            if len(row_vals) >= 4:
                # In 'winget upgrade' la quarta colonna è la versione disponibile
                # In 'winget list' la quarta colonna può essere 'Disponibile' oppure 'Origine'
                cand = row_vals[3]
                if cand.lower() not in ("winget", "msstore"):
                    available = cand

            if name and pkg_id:
                items.append({
                    "name": name,
                    "id": pkg_id,
                    "version": version,
                    "available": available
                })

        return items

    def render_table(self, items: list[dict], mode: str):
        self.clear_table()
        self.current_mode = mode

        if not items:
            lbl = ctk.CTkLabel(
                self.table_frame,
                text="Nessuna app trovata o nessun aggiornamento disponibile.",
                text_color="gray"
            )
            lbl.pack(pady=20)
            return

        for idx, item in enumerate(items):
            bg = "gray17" if idx % 2 == 0 else "gray14"
            row = ctk.CTkFrame(self.table_frame, fg_color=bg, corner_radius=4)
            row.pack(fill="x", padx=2, pady=2)

            var = ctk.BooleanVar(value=False)
            self.row_vars[item["id"]] = var

            chk = ctk.CTkCheckBox(row, text="", variable=var, width=45)
            chk.pack(side="left", padx=6, pady=6)

            lbl_name = ctk.CTkLabel(row, text=item["name"], width=280, anchor="w")
            lbl_name.pack(side="left", padx=6)

            lbl_id = ctk.CTkLabel(row, text=item["id"], width=230, anchor="w", text_color="gray75")
            lbl_id.pack(side="left", padx=6)

            lbl_ver = ctk.CTkLabel(row, text=item["version"], width=115, anchor="w")
            lbl_ver.pack(side="left", padx=6)

            avail_color = "#4ade80" if item["available"] else "gray55"
            lbl_avail = ctk.CTkLabel(
                row, text=item["available"] or "-", width=115, anchor="w", text_color=avail_color
            )
            lbl_avail.pack(side="left", padx=6)

            actions = ctk.CTkFrame(row, fg_color="transparent", width=170)
            actions.pack(side="left", padx=6)

            if mode == "upgrade" or item["available"]:
                btn_up = ctk.CTkButton(
                    actions, text="Aggiorna", width=78, height=26,
                    fg_color="#1f6aa5", hover_color="#144870",
                    command=lambda pid=item["id"]: self.upgrade_single(pid)
                )
                btn_up.pack(side="left", padx=(0, 4))

            btn_un = ctk.CTkButton(
                actions, text="Rimuovi", width=78, height=26,
                fg_color="#a83232", hover_color="#822626",
                command=lambda pid=item["id"]: self.uninstall_single(pid)
            )
            btn_un.pack(side="left")

    def toggle_select_all(self):
        if not self.row_vars:
            return
        all_checked = all(v.get() for v in self.row_vars.values())
        for v in self.row_vars.values():
            v.set(not all_checked)

    def run_command_async(self, command: list[str], on_done=None, stream: bool = True):
        self.cancel_requested = False
        self.set_busy(True, "Esecuzione in corso...")
        self.log(f"> {' '.join(command)}", clear=True)

        def worker():
            collected_output = []
            try:
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=creation_flags,
                )
                self.current_process = process

                buffer = []
                while True:
                    if self.cancel_requested:
                        break
                    ch = process.stdout.read(1)
                    if not ch and process.poll() is not None:
                        break
                    if not ch:
                        continue

                    if ch in ("\n", "\r"):
                        line = "".join(buffer).strip()
                        buffer.clear()
                        if line:
                            collected_output.append(line)
                            if stream:
                                is_progress = ch == "\r" or line in ("-", "\\", "|", "/")
                                self.after(0, lambda l=line, p=is_progress: self.log_stream(l, replace_last=p))
                    else:
                        buffer.append(ch)

                if buffer and not self.cancel_requested:
                    line = "".join(buffer).strip()
                    if line:
                        collected_output.append(line)
                        if stream:
                            self.after(0, lambda l=line: self.log_stream(l))

                process.wait()
                full_output = "\n".join(collected_output)

            except FileNotFoundError:
                full_output = "Errore: 'winget' non trovato. Verifica che App Installer sia installato."
                self.after(0, lambda: self.log(full_output))
            except Exception as e:
                full_output = f"Errore imprevisto: {e}"
                self.after(0, lambda: self.log(full_output))
            finally:
                self.current_process = None

            def finish():
                if self.cancel_requested:
                    self.log("\n[Operazione annullata dall'utente]")
                    self.set_busy(False, "Annullato")
                else:
                    self.set_busy(False, "Completato")
                    if on_done:
                        on_done(full_output)

            self.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def load_table(self, mode: str):
        cmd = ["winget", mode, "--accept-source-agreements"]

        def handle_output(output: str):
            items = self.parse_winget_table(output)
            self.render_table(items, mode)
            self.log(f"Trovate {len(items)} app.")

        # stream=False evita di inondare il log con il testo grezzo della tabella
        self.run_command_async(cmd, on_done=handle_output, stream=False)

    def upgrade_single(self, pkg_id: str):
        cmd = [
            "winget", "upgrade", "--id", pkg_id, "--exact",
            "--accept-package-agreements", "--accept-source-agreements"
        ]
        self.run_command_async(cmd, on_done=lambda out: (self.log(out), self.load_table("upgrade")))

    def uninstall_single(self, pkg_id: str):
        cmd = ["winget", "uninstall", "--id", pkg_id, "--exact"]
        self.run_command_async(cmd, on_done=lambda out: (self.log(out), self.load_table(self.current_mode or "list")))

    def upgrade_selected(self):
        selected = [pid for pid, var in self.row_vars.items() if var.get()]
        if not selected:
            self.status_label.configure(text="Nessuna app selezionata", text_color="red")
            return

        self.set_busy(True, f"Aggiornamento di {len(selected)} app...")
        self.log(f"Avvio aggiornamento batch: {', '.join(selected)}", clear=True)

        def worker():
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            for pid in selected:
                self.after(0, lambda p=pid: self.log(f"\n--- Aggiornamento {p} ---"))
                cmd = [
                    "winget", "upgrade", "--id", pid, "--exact",
                    "--accept-package-agreements", "--accept-source-agreements"
                ]
                try:
                    res = subprocess.run(
                        cmd, capture_output=True, text=True,
                        encoding="utf-8", errors="replace", creationflags=creation_flags
                    )
                    out = res.stdout.strip() or res.stderr.strip() or "Completato."
                    self.after(0, lambda o=out: self.log(o))
                except Exception as e:
                    self.after(0, lambda err=e: self.log(f"Errore: {err}"))

            self.after(0, lambda: (self.set_busy(False, "Batch completato"), self.load_table("upgrade")))

        threading.Thread(target=worker, daemon=True).start()

    def search_pkg(self):
        query = self.search_entry.get().strip()
        if not query:
            self.status_label.configure(text="Inserisci un nome da cercare", text_color="red")
            return
        self.run_command_async(["winget", "search", query, "--accept-source-agreements"])

    def install_pkg(self):
        pkg = self.search_entry.get().strip()
        if not pkg:
            self.status_label.configure(text="Inserisci un ID o nome", text_color="red")
            return
        self.run_command_async([
            "winget", "install", pkg,
            "--accept-package-agreements", "--accept-source-agreements"
        ])


if __name__ == "__main__":
    app = WingetManagerApp()
    app.mainloop()