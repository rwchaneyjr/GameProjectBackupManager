"""Tkinter desktop UI for Game Project Backup Manager."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from backup_app import __app_name__, __version__
from backup_app.config import AppConfig, ConfigStore
from backup_app.core import (
    BackupError,
    BackupInfo,
    create_backup,
    delete_backup,
    list_backups,
    project_name_from_path,
    restore_backup,
)


# Visual direction: cool slate + forest teal utility — not purple, not cream/serif.
COLORS = {
    "bg": "#eef2f5",
    "panel": "#ffffff",
    "ink": "#1c2834",
    "muted": "#5b6b7c",
    "line": "#d0dae3",
    "accent": "#0f6b5c",
    "accent_hover": "#0c574b",
    "accent_text": "#ffffff",
    "danger": "#9b2c2c",
    "danger_hover": "#7f2424",
    "list_sel": "#d7efe9",
    "status": "#e4ebf1",
}


class BackupApp(tk.Tk):
    def __init__(self, store: ConfigStore | None = None) -> None:
        super().__init__()
        self.store = store or ConfigStore()
        self.config_data = self.store.load()

        self.title(f"{__app_name__}")
        self.minsize(640, 560)
        self.configure(bg=COLORS["bg"])

        if self.config_data.window_geometry:
            try:
                self.geometry(self.config_data.window_geometry)
            except tk.TclError:
                self.geometry("720x640")
        else:
            self.geometry("720x640")

        self._busy = False
        self._backups: list[BackupInfo] = []
        self._build_style()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self.refresh_backup_list)

    def _build_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("App.TFrame", background=COLORS["bg"])
        style.configure("Panel.TFrame", background=COLORS["panel"])
        style.configure(
            "Title.TLabel",
            background=COLORS["bg"],
            foreground=COLORS["ink"],
            font=("Segoe UI Semibold", 20),
        )
        style.configure(
            "Subtitle.TLabel",
            background=COLORS["bg"],
            foreground=COLORS["muted"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Field.TLabel",
            background=COLORS["panel"],
            foreground=COLORS["muted"],
            font=("Segoe UI Semibold", 9),
        )
        style.configure(
            "Path.TLabel",
            background=COLORS["panel"],
            foreground=COLORS["ink"],
            font=("Consolas", 10),
        )
        style.configure(
            "Section.TLabel",
            background=COLORS["bg"],
            foreground=COLORS["ink"],
            font=("Segoe UI Semibold", 12),
        )
        style.configure(
            "Status.TLabel",
            background=COLORS["status"],
            foreground=COLORS["muted"],
            font=("Segoe UI", 9),
            padding=(12, 8),
        )
        style.configure(
            "Card.TFrame",
            background=COLORS["panel"],
            relief="flat",
        )
        style.configure(
            "Accent.TButton",
            background=COLORS["accent"],
            foreground=COLORS["accent_text"],
            font=("Segoe UI Semibold", 11),
            padding=(16, 10),
            borderwidth=0,
        )
        style.map(
            "Accent.TButton",
            background=[("active", COLORS["accent_hover"]), ("disabled", "#8aa8a2")],
            foreground=[("disabled", "#e8f2ef")],
        )
        style.configure(
            "Secondary.TButton",
            background=COLORS["panel"],
            foreground=COLORS["ink"],
            font=("Segoe UI", 10),
            padding=(12, 8),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", COLORS["line"])],
        )
        style.configure(
            "Danger.TButton",
            background=COLORS["danger"],
            foreground="#ffffff",
            font=("Segoe UI", 10),
            padding=(12, 8),
        )
        style.map(
            "Danger.TButton",
            background=[("active", COLORS["danger_hover"]), ("disabled", "#c4a4a4")],
        )
        style.configure(
            "Browse.TButton",
            font=("Segoe UI", 9),
            padding=(10, 4),
        )
        style.configure(
            "Backup.Treeview",
            background=COLORS["panel"],
            fieldbackground=COLORS["panel"],
            foreground=COLORS["ink"],
            rowheight=28,
            font=("Consolas", 10),
            borderwidth=0,
        )
        style.configure(
            "Backup.Treeview.Heading",
            background=COLORS["status"],
            foreground=COLORS["muted"],
            font=("Segoe UI Semibold", 9),
            relief="flat",
        )
        style.map(
            "Backup.Treeview",
            background=[("selected", COLORS["list_sel"])],
            foreground=[("selected", COLORS["ink"])],
        )
        style.configure(
            "TCheckbutton",
            background=COLORS["bg"],
            foreground=COLORS["ink"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "TSpinbox",
            fieldbackground=COLORS["panel"],
            foreground=COLORS["ink"],
            padding=4,
        )

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, style="App.TFrame", padding=20)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="GAME PROJECT BACKUP", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Timestamped ZIP backups for Unity, Unreal, Godot, Defold, Roblox, or any folder.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 16))

        card = ttk.Frame(outer, style="Card.TFrame", padding=16)
        card.pack(fill="x")

        self.project_var = tk.StringVar(value=self.config_data.project_folder)
        self.backup_var = tk.StringVar(value=self.config_data.backup_folder)
        self.max_var = tk.IntVar(value=self.config_data.max_backups)
        self.skip_var = tk.BooleanVar(value=self.config_data.skip_regenerable)

        self._path_row(card, "Project Folder", self.project_var, self._browse_project)
        ttk.Separator(card, orient="horizontal").pack(fill="x", pady=12)
        self._path_row(card, "Backup Location", self.backup_var, self._browse_backup)

        actions = ttk.Frame(outer, style="App.TFrame")
        actions.pack(fill="x", pady=(16, 8))

        self.create_btn = ttk.Button(
            actions,
            text="CREATE BACKUP",
            style="Accent.TButton",
            command=self._on_create,
        )
        self.create_btn.pack(side="left")

        opts = ttk.Frame(actions, style="App.TFrame")
        opts.pack(side="right")

        ttk.Label(opts, text="Keep last", style="Subtitle.TLabel").pack(side="left", padx=(0, 6))
        self.max_spin = ttk.Spinbox(
            opts,
            from_=1,
            to=999,
            width=4,
            textvariable=self.max_var,
            command=self._persist,
        )
        self.max_spin.pack(side="left")
        ttk.Label(opts, text="backups", style="Subtitle.TLabel").pack(side="left", padx=(6, 14))

        ttk.Checkbutton(
            opts,
            text="Skip regenerable folders",
            variable=self.skip_var,
            command=self._persist,
        ).pack(side="left")

        ttk.Label(outer, text="Previous Backups", style="Section.TLabel").pack(
            anchor="w", pady=(18, 8)
        )

        list_frame = ttk.Frame(outer, style="Card.TFrame", padding=8)
        list_frame.pack(fill="both", expand=True)

        columns = ("name", "size", "when")
        self.tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
            style="Backup.Treeview",
        )
        self.tree.heading("name", text="Backup")
        self.tree.heading("size", text="Size")
        self.tree.heading("when", text="Created")
        self.tree.column("name", width=360, anchor="w")
        self.tree.column("size", width=80, anchor="e")
        self.tree.column("when", width=160, anchor="w")

        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_action_buttons())

        btn_row = ttk.Frame(outer, style="App.TFrame")
        btn_row.pack(fill="x", pady=(12, 0))

        self.restore_btn = ttk.Button(
            btn_row,
            text="RESTORE",
            style="Secondary.TButton",
            command=self._on_restore,
        )
        self.restore_btn.pack(side="left")

        self.delete_btn = ttk.Button(
            btn_row,
            text="DELETE",
            style="Danger.TButton",
            command=self._on_delete,
        )
        self.delete_btn.pack(side="left", padx=(8, 0))

        ttk.Button(
            btn_row,
            text="Refresh",
            style="Secondary.TButton",
            command=self.refresh_backup_list,
        ).pack(side="right")

        self.status_var = tk.StringVar(value=f"Ready · v{__version__}")
        status = ttk.Label(self, textvariable=self.status_var, style="Status.TLabel", anchor="w")
        status.pack(fill="x", side="bottom")

        self.project_var.trace_add("write", lambda *_: self._on_paths_changed())
        self.backup_var.trace_add("write", lambda *_: self._on_paths_changed())
        self._update_action_buttons()

    def _path_row(
        self,
        parent: ttk.Frame,
        label: str,
        variable: tk.StringVar,
        browse: Callable[[], None],
    ) -> None:
        row = ttk.Frame(parent, style="Panel.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text=label.upper(), style="Field.TLabel").pack(anchor="w")
        inner = ttk.Frame(row, style="Panel.TFrame")
        inner.pack(fill="x", pady=(4, 0))
        path_label = ttk.Label(inner, textvariable=variable, style="Path.TLabel")
        path_label.pack(side="left", fill="x", expand=True)
        ttk.Button(inner, text="Browse…", style="Browse.TButton", command=browse).pack(
            side="right", padx=(8, 0)
        )

    def _browse_project(self) -> None:
        initial = self.project_var.get() or str(Path.home())
        chosen = filedialog.askdirectory(title="Select Project Folder", initialdir=initial)
        if chosen:
            self.project_var.set(chosen)
            self._persist()
            self.refresh_backup_list()

    def _browse_backup(self) -> None:
        initial = self.backup_var.get() or str(Path.home())
        chosen = filedialog.askdirectory(title="Select Backup Location", initialdir=initial)
        if chosen:
            self.backup_var.set(chosen)
            self._persist()
            self.refresh_backup_list()

    def _on_paths_changed(self) -> None:
        self._persist()
        self.refresh_backup_list()

    def _persist(self) -> None:
        try:
            max_backups = int(self.max_var.get())
        except (tk.TclError, ValueError):
            max_backups = 10
        self.config_data = AppConfig(
            project_folder=self.project_var.get().strip(),
            backup_folder=self.backup_var.get().strip(),
            max_backups=max_backups,
            skip_regenerable=bool(self.skip_var.get()),
            window_geometry=self.geometry(),
        )
        try:
            self.store.save(self.config_data)
        except OSError:
            pass

    def _selected_backup(self) -> BackupInfo | None:
        selection = self.tree.selection()
        if not selection:
            return None
        index = self.tree.index(selection[0])
        if 0 <= index < len(self._backups):
            return self._backups[index]
        return None

    def _update_action_buttons(self) -> None:
        has_sel = self._selected_backup() is not None and not self._busy
        state = "normal" if has_sel else "disabled"
        self.restore_btn.configure(state=state)
        self.delete_btn.configure(state=state)
        self.create_btn.configure(state="disabled" if self._busy else "normal")

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def refresh_backup_list(self) -> None:
        backup_folder = Path(self.backup_var.get().strip()) if self.backup_var.get().strip() else None
        project = self.project_var.get().strip()
        project_name = None
        if project:
            try:
                project_name = project_name_from_path(Path(project))
            except BackupError:
                project_name = None

        for item in self.tree.get_children():
            self.tree.delete(item)

        if not backup_folder:
            self._backups = []
            self._update_action_buttons()
            return

        self._backups = list_backups(backup_folder, project_name)
        for backup in self._backups:
            self.tree.insert(
                "",
                "end",
                values=(
                    backup.display_name,
                    backup.size_label,
                    backup.created.strftime("%Y-%m-%d %H:%M"),
                ),
            )
        self._update_action_buttons()
        count = len(self._backups)
        self.set_status(f"{count} backup{'s' if count != 1 else ''} · v{__version__}")

    def _require_folders(self) -> tuple[Path, Path] | None:
        project = self.project_var.get().strip()
        backup = self.backup_var.get().strip()
        if not project:
            messagebox.showwarning(__app_name__, "Choose a project folder first.")
            return None
        if not backup:
            messagebox.showwarning(__app_name__, "Choose a backup location first.")
            return None
        return Path(project), Path(backup)

    def _run_background(self, work: Callable[[], None], *, done_status: str = "Ready") -> None:
        if self._busy:
            return
        self._busy = True
        self._update_action_buttons()

        def runner() -> None:
            error: Exception | None = None
            try:
                work()
            except Exception as exc:  # noqa: BLE001 - surface to UI
                error = exc

            def finish() -> None:
                self._busy = False
                self.refresh_backup_list()
                if error is None:
                    self.set_status(done_status)
                elif isinstance(error, BackupError):
                    self.set_status("Error")
                    messagebox.showerror(__app_name__, str(error))
                else:
                    self.set_status("Error")
                    messagebox.showerror(__app_name__, f"Unexpected error:\n{error}")
                self._update_action_buttons()

            self.after(0, finish)

        threading.Thread(target=runner, daemon=True).start()

    def _on_create(self) -> None:
        folders = self._require_folders()
        if not folders:
            return
        project, backup = folders
        self._persist()

        def work() -> None:
            def progress(msg: str) -> None:
                self.after(0, lambda m=msg: self.set_status(m))

            info = create_backup(
                project,
                backup,
                max_backups=int(self.max_var.get()),
                skip_regenerable=bool(self.skip_var.get()),
                progress=progress,
            )
            self.after(
                0,
                lambda: messagebox.showinfo(
                    __app_name__,
                    f"Backup created:\n{info.display_name}\n({info.size_label})",
                ),
            )

        self._run_background(work, done_status="Backup created")

    def _on_restore(self) -> None:
        selected = self._selected_backup()
        folders = self._require_folders()
        if not selected or not folders:
            return
        project, _backup = folders

        ok = messagebox.askyesno(
            __app_name__,
            "Restore will replace the contents of the project folder with this backup.\n\n"
            f"Backup:\n{selected.display_name}\n\n"
            f"Project folder:\n{project}\n\n"
            "Continue?",
            icon="warning",
        )
        if not ok:
            return

        def work() -> None:
            def progress(msg: str) -> None:
                self.after(0, lambda m=msg: self.set_status(m))

            restore_backup(selected.path, project, clear_destination=True, progress=progress)
            self.after(
                0,
                lambda: messagebox.showinfo(__app_name__, "Restore complete."),
            )

        self._run_background(work, done_status="Restore complete")

    def _on_delete(self) -> None:
        selected = self._selected_backup()
        if not selected:
            return
        ok = messagebox.askyesno(
            __app_name__,
            f"Delete this backup permanently?\n\n{selected.display_name}",
            icon="warning",
        )
        if not ok:
            return

        def work() -> None:
            delete_backup(selected.path)

        self._run_background(work, done_status="Backup deleted")

    def _on_close(self) -> None:
        self._persist()
        self.destroy()


def run_app() -> None:
    app = BackupApp()
    app.mainloop()
