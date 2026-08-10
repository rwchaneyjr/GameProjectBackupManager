"""Tkinter desktop UI for Game Project Backup Manager."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from game_backup_manager import __version__
from game_backup_manager.backup import (
    BackupInfo,
    create_backup,
    delete_backup,
    list_backups,
    project_name_from_path,
    prune_backups,
    restore_backup,
)
from game_backup_manager.config import (
    DEFAULT_BACKUP_DIRNAME,
    AppSettings,
    compose_backup_folder,
    default_backup_location,
    ensure_backup_folder,
    load_settings,
    sanitize_folder_name,
    save_settings,
)


class BackupManagerApp(ttk.Frame):
    def __init__(self, master: tk.Tk, *, settings: AppSettings | None = None):
        super().__init__(master, padding=12)
        self.master = master
        self.settings = (settings or load_settings()).validate()
        self._backups: list[BackupInfo] = []
        self._busy = False

        master.title(f"Game Project Backup Manager v{__version__}")
        master.minsize(720, 520)
        master.geometry("900x580")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self.grid(sticky="nsew")
        master.columnconfigure(0, weight=1)
        master.rowconfigure(0, weight=1)

        self._build_path_section()
        self._build_options_section()
        self._build_actions_section()
        self._build_backup_list()
        self._build_status_bar()

        self._sync_backup_path_preview()
        self.refresh_backup_list()
        master.protocol("WM_DELETE_WINDOW", self._on_close)

    # ----- UI construction -------------------------------------------------

    def _build_path_section(self) -> None:
        frame = ttk.LabelFrame(self, text="Folders", padding=8)
        frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Project folder:").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.project_var = tk.StringVar(value=self.settings.project_folder)
        ttk.Entry(frame, textvariable=self.project_var).grid(row=0, column=1, sticky="ew")
        ttk.Button(frame, text="Browse…", command=self._browse_project).grid(
            row=0, column=2, padx=(8, 0)
        )

        ttk.Label(frame, text="Backup name:").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=(6, 0)
        )
        # Start blank so the user types the folder name; default is used if left empty.
        self.backup_name_var = tk.StringVar(value="")
        ttk.Entry(frame, textvariable=self.backup_name_var).grid(
            row=1, column=1, sticky="ew", pady=(6, 0)
        )
        ttk.Label(frame, text="(type a folder name)").grid(
            row=1, column=2, sticky="w", padx=(8, 0), pady=(6, 0)
        )

        ttk.Label(frame, text="Save on drive:").grid(
            row=2, column=0, sticky="w", padx=(0, 8), pady=(6, 0)
        )
        self.backup_location_var = tk.StringVar(
            value=self.settings.backup_location or str(default_backup_location())
        )
        ttk.Entry(frame, textvariable=self.backup_location_var).grid(
            row=2, column=1, sticky="ew", pady=(6, 0)
        )
        loc_btns = ttk.Frame(frame)
        loc_btns.grid(row=2, column=2, padx=(8, 0), pady=(6, 0), sticky="w")
        ttk.Button(loc_btns, text="Browse…", command=self._browse_location).pack(side="left")
        ttk.Button(loc_btns, text="Create folder", command=self._create_backup_folder).pack(
            side="left", padx=(6, 0)
        )

        ttk.Label(frame, text="Full path:").grid(
            row=3, column=0, sticky="w", padx=(0, 8), pady=(6, 0)
        )
        self.backup_path_var = tk.StringVar(value="")
        path_entry = ttk.Entry(frame, textvariable=self.backup_path_var, state="readonly")
        path_entry.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(6, 0))

        hint = ttk.Label(
            frame,
            text="Type a backup folder name, choose where on your drive to put it, "
            "then Create Backup makes that folder automatically.",
            wraplength=760,
        )
        hint.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self.backup_name_var.trace_add("write", lambda *_: self._sync_backup_path_preview())
        self.backup_location_var.trace_add("write", lambda *_: self._sync_backup_path_preview())

    def _build_options_section(self) -> None:
        frame = ttk.LabelFrame(self, text="Options", padding=8)
        frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        ttk.Label(frame, text="Keep last").grid(row=0, column=0, sticky="w")
        self.keep_var = tk.StringVar(value=str(self.settings.keep_last))
        keep_spin = ttk.Spinbox(
            frame,
            from_=1,
            to=999,
            width=6,
            textvariable=self.keep_var,
        )
        keep_spin.grid(row=0, column=1, sticky="w", padx=(8, 4))
        ttk.Label(
            frame,
            text="backups per project (older ones are deleted after create / prune)",
        ).grid(row=0, column=2, sticky="w")

        self.filter_project_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frame,
            text="Show only backups for the selected project",
            variable=self.filter_project_var,
            command=self.refresh_backup_list,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

    def _build_actions_section(self) -> None:
        frame = ttk.Frame(self)
        frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        self.btn_create = ttk.Button(frame, text="Create Backup", command=self._on_create)
        self.btn_create.pack(side="left")
        self.btn_restore = ttk.Button(frame, text="Restore Selected", command=self._on_restore)
        self.btn_restore.pack(side="left", padx=(8, 0))
        self.btn_delete = ttk.Button(frame, text="Delete Selected", command=self._on_delete)
        self.btn_delete.pack(side="left", padx=(8, 0))
        self.btn_prune = ttk.Button(frame, text="Prune Old", command=self._on_prune)
        self.btn_prune.pack(side="left", padx=(8, 0))
        self.btn_refresh = ttk.Button(frame, text="Refresh", command=self.refresh_backup_list)
        self.btn_refresh.pack(side="left", padx=(8, 0))

    def _build_backup_list(self) -> None:
        frame = ttk.LabelFrame(self, text="Backups", padding=8)
        frame.grid(row=3, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = ("filename", "project", "date", "size", "modified")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("filename", text="Filename")
        self.tree.heading("project", text="Project")
        self.tree.heading("date", text="Date")
        self.tree.heading("size", text="Size")
        self.tree.heading("modified", text="Modified")
        self.tree.column("filename", width=280, anchor="w")
        self.tree.column("project", width=140, anchor="w")
        self.tree.column("date", width=100, anchor="center")
        self.tree.column("size", width=80, anchor="e")
        self.tree.column("modified", width=150, anchor="center")

        scroll_y = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll_y.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")

    def _build_status_bar(self) -> None:
        bar = ttk.Frame(self)
        bar.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        bar.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(bar, textvariable=self.status_var).grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(bar, mode="determinate", length=220)
        self.progress.grid(row=0, column=1, sticky="e", padx=(8, 0))

    # ----- Helpers ---------------------------------------------------------

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        for btn in (
            self.btn_create,
            self.btn_restore,
            self.btn_delete,
            self.btn_prune,
            self.btn_refresh,
        ):
            btn.configure(state=state)

    def _composed_backup_path(self) -> Path:
        name = self.backup_name_var.get().strip() or DEFAULT_BACKUP_DIRNAME
        location = self.backup_location_var.get().strip() or str(default_backup_location())
        return compose_backup_folder(location, name)

    def _sync_backup_path_preview(self) -> None:
        path = self._composed_backup_path()
        self.backup_path_var.set(str(path))

    def _persist_settings(self) -> None:
        try:
            keep = int(self.keep_var.get())
        except ValueError:
            keep = self.settings.keep_last
        self.settings.project_folder = self.project_var.get().strip()
        self.settings.backup_name = sanitize_folder_name(
            self.backup_name_var.get().strip() or DEFAULT_BACKUP_DIRNAME
        )
        self.settings.backup_location = (
            self.backup_location_var.get().strip() or str(default_backup_location())
        )
        self.settings.backup_folder = str(
            compose_backup_folder(self.settings.backup_location, self.settings.backup_name)
        )
        self.settings.keep_last = keep
        self.settings.validate()
        self.keep_var.set(str(self.settings.keep_last))
        # Keep UI name as typed if user cleared it; still persist a safe default.
        if not self.backup_name_var.get().strip():
            pass
        else:
            self.backup_name_var.set(self.settings.backup_name)
        self.backup_location_var.set(self.settings.backup_location)
        self._sync_backup_path_preview()
        save_settings(self.settings)

    def _browse_project(self) -> None:
        path = filedialog.askdirectory(title="Select game project folder")
        if path:
            self.project_var.set(path)
            self._persist_settings()
            self.refresh_backup_list()

    def _browse_location(self) -> None:
        """Choose the drive/folder where the named backup folder will be created."""
        initial = self.backup_location_var.get().strip() or str(default_backup_location())
        path = filedialog.askdirectory(
            title="Choose where on your drive to put the backup folder",
            initialdir=initial if Path(initial).exists() else str(Path.home()),
        )
        if path:
            self.backup_location_var.set(path)
            self._persist_settings()
            self.refresh_backup_list()

    def _create_backup_folder(self) -> None:
        """Create location\\backup_name now."""
        folder = self._resolve_backup_folder()
        if folder is None:
            return
        messagebox.showinfo(
            "Backup folder ready",
            f"Created / using:\n{folder}",
            parent=self.master,
        )

    def _resolve_backup_folder(self) -> Path | None:
        """Build location\\name and create that folder automatically."""
        if not self.backup_name_var.get().strip():
            self.backup_name_var.set(DEFAULT_BACKUP_DIRNAME)
        if not self.backup_location_var.get().strip():
            self.backup_location_var.set(str(default_backup_location()))

        target = self._composed_backup_path()
        try:
            created = ensure_backup_folder(target)
        except OSError as exc:
            messagebox.showerror("Could not create backup folder", str(exc), parent=self.master)
            return None

        self.backup_name_var.set(created.name)
        self.backup_location_var.set(str(created.parent))
        self._persist_settings()
        self.refresh_backup_list()
        return created

    def _selected_backup(self) -> BackupInfo | None:
        selection = self.tree.selection()
        if not selection:
            return None
        index = self.tree.index(selection[0])
        if 0 <= index < len(self._backups):
            return self._backups[index]
        return None

    def _progress_ui(self, current: int, total: int, detail: str) -> None:
        def update() -> None:
            self.progress["maximum"] = max(total, 1)
            self.progress["value"] = current
            self._set_status(detail)

        self.master.after(0, update)

    def _run_async(self, work, on_success=None, on_error=None) -> None:
        if self._busy:
            return

        def runner() -> None:
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001 — surface to UI
                self.master.after(0, lambda: self._finish_error(exc, on_error))
            else:
                self.master.after(0, lambda: self._finish_ok(result, on_success))

        self._set_busy(True)
        threading.Thread(target=runner, daemon=True).start()

    def _finish_ok(self, result, on_success) -> None:
        self._set_busy(False)
        self.progress["value"] = 0
        if on_success:
            on_success(result)

    def _finish_error(self, exc: Exception, on_error) -> None:
        self._set_busy(False)
        self.progress["value"] = 0
        if on_error:
            on_error(exc)
        else:
            messagebox.showerror("Error", str(exc), parent=self.master)
            self._set_status(f"Error: {exc}")

    def refresh_backup_list(self) -> None:
        backup_folder = self._composed_backup_path()
        project_filter = None
        if self.filter_project_var.get() and self.project_var.get().strip():
            project_path = Path(self.project_var.get().strip())
            if project_path.name:
                project_filter = project_name_from_path(project_path)

        self.tree.delete(*self.tree.get_children())
        if not backup_folder.exists():
            self._backups = []
            self._set_status(
                f"Backup folder will be created at: {backup_folder}"
            )
            return

        self._backups = list_backups(backup_folder, project_name=project_filter)
        for info in self._backups:
            self.tree.insert(
                "",
                "end",
                values=(
                    info.filename,
                    info.project_name,
                    info.backup_date.isoformat(),
                    info.display_size(),
                    info.modified.strftime("%Y-%m-%d %H:%M"),
                ),
            )
        scope = f" for {project_filter}" if project_filter else ""
        self._set_status(f"{len(self._backups)} backup(s){scope}.")

    # ----- Actions ---------------------------------------------------------

    def _on_create(self) -> None:
        self._persist_settings()
        project = Path(self.project_var.get().strip())
        if not project.is_dir():
            messagebox.showwarning("Missing project", "Select a valid project folder.", parent=self.master)
            return

        backup_dir = self._resolve_backup_folder()
        if backup_dir is None:
            return

        keep = self.settings.keep_last

        def work():
            info = create_backup(project, backup_dir, progress_callback=self._progress_ui)
            deleted = prune_backups(
                backup_dir,
                keep,
                project_name=project_name_from_path(project),
            )
            return info, deleted

        def ok(result):
            info, deleted = result
            msg = f"Created {info.filename}\nSaved in:\n{backup_dir}"
            if deleted:
                msg += f"\nPruned {len(deleted)} older backup(s)"
            self._set_status(f"Created {info.filename}")
            self.refresh_backup_list()
            messagebox.showinfo("Backup created", msg, parent=self.master)

        self._run_async(work, on_success=ok)

    def _on_restore(self) -> None:
        info = self._selected_backup()
        if info is None:
            messagebox.showinfo("Restore", "Select a backup from the list.", parent=self.master)
            return

        default_dir = self.project_var.get().strip() or str(Path.home())
        dest = filedialog.askdirectory(
            title="Restore backup into folder",
            initialdir=default_dir,
        )
        if not dest:
            return

        clear = messagebox.askyesno(
            "Clear destination?",
            "Delete existing contents of the destination folder before restoring?\n\n"
            "Choose No to merge/overwrite files into the folder as-is.",
            parent=self.master,
        )

        dest_path = Path(dest)

        def work():
            return restore_backup(
                info.path,
                dest_path,
                clear_destination=clear,
                progress_callback=self._progress_ui,
            )

        def ok(path: Path):
            self._set_status(f"Restored {info.filename} → {path}")
            messagebox.showinfo(
                "Restore complete",
                f"Restored:\n{info.filename}\n\nInto:\n{path}",
                parent=self.master,
            )

        self._run_async(work, on_success=ok)

    def _on_delete(self) -> None:
        info = self._selected_backup()
        if info is None:
            messagebox.showinfo("Delete", "Select a backup from the list.", parent=self.master)
            return
        if not messagebox.askyesno(
            "Delete backup",
            f"Permanently delete:\n{info.filename}?",
            parent=self.master,
        ):
            return
        try:
            delete_backup(info.path)
        except OSError as exc:
            messagebox.showerror("Delete failed", str(exc), parent=self.master)
            return
        self._set_status(f"Deleted {info.filename}")
        self.refresh_backup_list()

    def _on_prune(self) -> None:
        self._persist_settings()
        backup_dir = self._resolve_backup_folder()
        if backup_dir is None:
            return
        project_filter = None
        if self.filter_project_var.get() and self.project_var.get().strip():
            project_filter = project_name_from_path(Path(self.project_var.get().strip()))

        keep = self.settings.keep_last
        if not messagebox.askyesno(
            "Prune backups",
            f"Keep the newest {keep} backup(s)"
            + (f" for {project_filter}" if project_filter else "")
            + " and delete the rest?",
            parent=self.master,
        ):
            return

        deleted = prune_backups(backup_dir, keep, project_name=project_filter)
        self._set_status(f"Pruned {len(deleted)} backup(s).")
        self.refresh_backup_list()
        if deleted:
            messagebox.showinfo(
                "Prune complete",
                f"Deleted {len(deleted)} older backup(s).",
                parent=self.master,
            )
        else:
            messagebox.showinfo("Prune complete", "Nothing to prune.", parent=self.master)

    def _on_close(self) -> None:
        self._persist_settings()
        self.master.destroy()


def run_app() -> None:
    root = tk.Tk()
    try:
        style = ttk.Style(root)
        for theme in ("vista", "xpnative", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
    except tk.TclError:
        pass
    BackupManagerApp(root)
    root.mainloop()


if __name__ == "__main__":
    run_app()
