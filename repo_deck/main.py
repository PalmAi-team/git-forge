"""CustomTkinter interface for repo-deck."""

from __future__ import annotations

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from collections.abc import Callable
from typing import TypeVar

import customtkinter as ctk

from . import git_manager

T = TypeVar("T")


class RepoDeckApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("repo-deck")
        self.geometry("1040x680")
        self.minsize(820, 560)
        self.configure(fg_color="#111318")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.repositories: list[Path] = []
        self.selected_repository: Path | None = None
        self.repo_buttons: list[ctk.CTkButton] = []
        self.folder_label = tk.StringVar(value="Choose a folder to get started")
        self.branch_label = tk.StringVar(value="—")
        self.changes_label = tk.StringVar(value="—")
        self.latest_commit_label = tk.StringVar(value="No repository selected")
        self._build_layout()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=280, corner_radius=0, fg_color="#191c23")
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(2, weight=1)
        sidebar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            sidebar, text="repo-deck", font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(22, 14))
        ctk.CTkButton(
            sidebar, text="Choose folder", command=self._choose_folder
        ).grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.repo_list = ctk.CTkScrollableFrame(
            sidebar, label_text="Repositories", fg_color="transparent"
        )
        self.repo_list.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 12))

        content = ctk.CTkFrame(self, corner_radius=0, fg_color="#111318")
        content.grid(row=0, column=1, sticky="nsew", padx=30, pady=26)
        content.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            content,
            textvariable=self.folder_label,
            text_color="#9ba3b4",
            anchor="w",
            wraplength=680,
        ).grid(row=0, column=0, sticky="ew", pady=(0, 22))
        ctk.CTkLabel(
            content,
            text="Repository overview",
            font=ctk.CTkFont(size=25, weight="bold"),
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", pady=(0, 18))

        stats = ctk.CTkFrame(content, fg_color="transparent")
        stats.grid(row=2, column=0, sticky="ew", pady=(0, 22))
        for column in range(2):
            stats.grid_columnconfigure(column, weight=1)
        self._stat_card(stats, 0, "CURRENT BRANCH", self.branch_label)
        self._stat_card(stats, 1, "UNCOMMITTED FILES", self.changes_label)

        ctk.CTkLabel(
            content,
            text="Latest commit",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        ).grid(row=3, column=0, sticky="ew", pady=(4, 8))
        self.commit_panel = ctk.CTkFrame(content, fg_color="#191c23", corner_radius=10)
        self.commit_panel.grid(row=4, column=0, sticky="ew", pady=(0, 22))
        self.commit_panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.commit_panel,
            textvariable=self.latest_commit_label,
            anchor="w",
            justify="left",
            wraplength=650,
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=16)

        ctk.CTkLabel(
            content,
            text="Commit changes",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        ).grid(row=5, column=0, sticky="ew", pady=(0, 8))
        self.commit_entry = ctk.CTkEntry(
            content, placeholder_text="Commit message"
        )
        self.commit_entry.grid(row=6, column=0, sticky="ew", pady=(0, 12))

        actions = ctk.CTkFrame(content, fg_color="transparent")
        actions.grid(row=7, column=0, sticky="ew")
        for column in range(4):
            actions.grid_columnconfigure(column, weight=1)
        ctk.CTkButton(
            actions, text="Stage all", command=self._stage
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkButton(
            actions, text="Commit", command=self._commit
        ).grid(row=0, column=1, sticky="ew", padx=6)
        ctk.CTkButton(
            actions, text="Pull", command=self._pull
        ).grid(row=0, column=2, sticky="ew", padx=6)
        ctk.CTkButton(
            actions,
            text="Open in editor",
            fg_color="#343945",
            hover_color="#454b5a",
            command=self._open_editor,
        ).grid(row=0, column=3, sticky="ew", padx=(6, 0))

        self.message_label = ctk.CTkLabel(
            content, text="", anchor="w", text_color="#9ba3b4"
        )
        self.message_label.grid(row=8, column=0, sticky="ew", pady=(16, 0))

    @staticmethod
    def _stat_card(
        parent: ctk.CTkFrame, column: int, title: str, value: tk.StringVar
    ) -> None:
        card = ctk.CTkFrame(parent, fg_color="#191c23", corner_radius=10)
        card.grid(row=0, column=column, sticky="ew", padx=(0, 10) if column == 0 else (10, 0))
        ctk.CTkLabel(
            card, text=title, text_color="#9ba3b4", font=ctk.CTkFont(size=11, weight="bold")
        ).pack(anchor="w", padx=16, pady=(14, 4))
        ctk.CTkLabel(
            card, textvariable=value, font=ctk.CTkFont(size=20, weight="bold")
        ).pack(anchor="w", padx=16, pady=(0, 14))

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(title="Choose a folder to scan for Git repositories")
        if folder:
            self.folder_label.set(folder)
            self._run_task(
                lambda: git_manager.discover_repositories(folder),
                self._show_repositories,
                "Scanning for repositories…",
            )

    def _show_repositories(self, repositories: list[Path]) -> None:
        for button in self.repo_buttons:
            button.destroy()
        self.repo_buttons.clear()
        self.repositories = repositories

        if not repositories:
            self.selected_repository = None
            self._clear_details("No Git repositories found in this folder.")
            self.message_label.configure(text="No repositories found.")
            return

        for index, repository in enumerate(repositories):
            button = ctk.CTkButton(
                self.repo_list,
                text=repository.name or str(repository),
                anchor="w",
                fg_color="transparent",
                hover_color="#292d37",
                command=lambda selected=repository: self._select_repository(selected),
            )
            button.grid(row=index, column=0, sticky="ew", padx=4, pady=3)
            self.repo_buttons.append(button)
        self.repo_list.grid_columnconfigure(0, weight=1)
        self.message_label.configure(text=f"Found {len(repositories)} repositories.")
        self._select_repository(repositories[0])

    def _select_repository(self, repository: Path) -> None:
        self.selected_repository = repository
        self.folder_label.set(str(repository))
        for button, candidate in zip(self.repo_buttons, self.repositories):
            button.configure(fg_color="#292d37" if candidate == repository else "transparent")
        self._refresh_selected()

    def _refresh_selected(self) -> None:
        repository = self.selected_repository
        if repository is None:
            return

        def load_details() -> tuple[git_manager.RepositoryStatus, list[git_manager.Commit]]:
            return git_manager.get_status(repository), git_manager.get_recent_commits(repository, 1)

        self._run_task(load_details, self._show_details, "Refreshing repository…")

    def _show_details(
        self, details: tuple[git_manager.RepositoryStatus, list[git_manager.Commit]]
    ) -> None:
        status, commits = details
        self.branch_label.set(status.branch)
        self.changes_label.set(str(status.uncommitted_count))
        if commits:
            commit = commits[0]
            self.latest_commit_label.set(
                f"{commit.subject}\n\n{commit.author} · {commit.date}"
            )
        else:
            self.latest_commit_label.set("No commits yet")
        self.message_label.configure(text="Repository status updated.")

    def _clear_details(self, message: str) -> None:
        self.branch_label.set("—")
        self.changes_label.set("—")
        self.latest_commit_label.set(message)

    def _require_repository(self) -> Path | None:
        if self.selected_repository is None:
            messagebox.showinfo("No repository selected", "Choose a repository first.")
            return None
        return self.selected_repository

    def _stage(self) -> None:
        repository = self._require_repository()
        if repository:
            self._run_action(lambda: git_manager.stage_all(repository), "Changes staged.")

    def _commit(self) -> None:
        repository = self._require_repository()
        if not repository:
            return
        message = self.commit_entry.get().strip()
        if not message:
            messagebox.showwarning(
                "Commit message required", "Commit message cannot be empty"
            )
            return
        self._run_task(
            lambda: git_manager.commit_changes(repository, message),
            lambda _result: self._commit_succeeded(),
            "Creating commit…",
        )

    def _pull(self) -> None:
        repository = self._require_repository()
        if repository:
            self._run_action(lambda: git_manager.pull(repository), "Pull completed.")

    def _open_editor(self) -> None:
        repository = self._require_repository()
        if repository:
            self._run_action(lambda: git_manager.open_in_editor(repository), "Opened in editor.")

    def _run_action(self, action: Callable[[], object], success_message: str) -> None:
        def finished(_result: object) -> None:
            self._action_succeeded(success_message)

        self._run_task(action, finished, "Working…")

    def _commit_succeeded(self) -> None:
        self.commit_entry.delete(0, "end")
        self._action_succeeded("Commit created.")

    def _action_succeeded(self, message: str) -> None:
        self.message_label.configure(text=message)
        self._refresh_selected()

    def _run_task(
        self,
        task: Callable[[], T],
        on_success: Callable[[T], None],
        status_message: str,
    ) -> None:
        self.message_label.configure(text=status_message)

        def worker() -> None:
            try:
                result = task()
            except Exception as exc:
                self.after(0, lambda error=exc: self._show_error(error))
                return
            self.after(0, lambda value=result: on_success(value))

        threading.Thread(target=worker, daemon=True).start()

    def _show_error(self, error: Exception) -> None:
        self.message_label.configure(text="Operation failed.")
        messagebox.showerror("repo-deck", str(error))


def main() -> None:
    app = RepoDeckApp()
    app.mainloop()


if __name__ == "__main__":
    main()
