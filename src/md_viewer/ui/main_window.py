"""The main Tkinter window."""

from __future__ import annotations

import contextlib
import html
import logging
import queue
import re
import threading
import time
import tkinter as tk
import webbrowser
from importlib import resources
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import quote, unquote

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    _BASE_TK = TkinterDnD.Tk
    _DND_AVAILABLE = True
except Exception:  # pragma: no cover - optional at runtime
    _BASE_TK = tk.Tk
    _DND_AVAILABLE = False

from tkinterweb import HtmlFrame

from md_viewer import __version__
from md_viewer.domain.document import Document, DocumentError
from md_viewer.domain.i18n import Translator
from md_viewer.domain.links import (
    MARKDOWN_EXTENSIONS,
    LinkKind,
    classify_link,
    is_within,
)
from md_viewer.domain.recents import RecentDocuments
from md_viewer.domain.render import MarkdownRenderer, RenderedDocument, html_page
from md_viewer.domain.search import next_index
from md_viewer.domain.settings import MAX_ZOOM, MIN_ZOOM, Settings
from md_viewer.domain.theme import document_css, palette_for, resolve_theme
from md_viewer.domain.update_checker import UpdateInfo, check_for_update
from md_viewer.domain.workspace import Workspace
from md_viewer.infrastructure.image_loader import RemoteImageError, RemoteImageLoader
from md_viewer.infrastructure.settings_store import SettingsError, SettingsStore

_IMAGE_SCHEME = "mdv-image:"
_OPEN_SCHEME = "mdv-open:"
_ACTION_SCHEME = "mdv-action:"
_FOCUS_REFRESH_SECONDS = 2.0
_UPDATE_CHECK_DELAY_MS = 1500

logger = logging.getLogger(__name__)


class MainWindow(_BASE_TK):
    def __init__(
        self,
        initial_path: str | None = None,
        settings_store: SettingsStore | None = None,
        translator: Translator | None = None,
        image_loader: RemoteImageLoader | None = None,
        renderer: MarkdownRenderer | None = None,
        update_checker=None,
    ):
        super().__init__()
        self.withdraw()

        self.settings_store = settings_store or SettingsStore()
        self.settings: Settings = self.settings_store.load()
        self.translator = translator or Translator(self.settings.language)
        self.image_loader = image_loader or RemoteImageLoader()
        self.renderer = renderer or MarkdownRenderer()
        self._update_checker = update_checker or check_for_update
        self._update_check_running = False
        self._update_dialog: tk.Toplevel | None = None
        self._update_download_button: ttk.Button | None = None

        self.recents = RecentDocuments(self.settings.recent_documents)
        self.workspace: Workspace | None = None
        self.document: Document | None = None
        self.rendered: RenderedDocument | None = None
        self.html = ""
        self._base_url = ""
        self._image_cache: dict[str, Path] = {}
        self._tree_paths: dict[str, Path] = {}
        self._outline_slugs: dict[str, str] = {}
        self._expanded: set[Path] = {Path(item) for item in self.settings.expanded_folders}
        self._suppress_tree_select = False
        self._sidebar_visible = True
        self._widgets_ready = False
        self._last_focus_refresh = 0.0
        self._search_query = ""
        self._search_matches = 0
        self._search_index = -1
        self._theme_is_dark = False
        self._events: queue.Queue = queue.Queue()
        self._closing = False

        self._build_window()
        self._build_menu()
        self._build_layout()
        self._apply_theme()
        self._restore_geometry()
        self._bind_shortcuts()
        self._bind_dnd()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._widgets_ready = True
        self.deiconify()
        self._startup(initial_path)
        self.after(50, self._drain_events)
        self.after(_UPDATE_CHECK_DELAY_MS, self._maybe_check_updates)

    # --- construction -----------------------------------------------------

    def _build_window(self) -> None:
        self.title(self.t("app.name"))
        self.minsize(760, 480)
        self._set_icon()

    def _set_icon(self) -> None:
        try:
            icon_path = resources.files("md_viewer").joinpath("icon.png")
            self._icon = tk.PhotoImage(file=str(icon_path))
            self.iconphoto(True, self._icon)
        except Exception:  # pragma: no cover - icon is cosmetic
            self._icon = None

    def _build_menu(self) -> None:
        self._menu_entries: list[tuple[tk.Menu, int, str]] = []
        menubar = tk.Menu(self, tearoff=False)
        self.menubar = menubar

        file_menu = tk.Menu(menubar, tearoff=False)
        self.file_menu = file_menu
        self._menu_add(
            file_menu,
            "add_command",
            "menu.open_file",
            accelerator="Ctrl+O",
            command=self._choose_file,
        )
        self._menu_add(
            file_menu,
            "add_command",
            "menu.open_folder",
            accelerator="Ctrl+Shift+O",
            command=self._choose_folder,
        )
        self.recent_menu = tk.Menu(file_menu, tearoff=False)
        self._fill_recent_menu()
        self._menu_add(file_menu, "add_cascade", "menu.recent", menu=self.recent_menu)
        file_menu.add_separator()
        self._menu_add(
            file_menu,
            "add_command",
            "menu.quit",
            accelerator="Ctrl+Q",
            command=self._on_close,
        )
        self._menu_add(menubar, "add_cascade", "menu.file", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=False)
        self.view_menu = view_menu
        theme_menu = tk.Menu(view_menu, tearoff=False)
        self.theme_menu = theme_menu
        self._theme_var = tk.StringVar(value=self.settings.theme)
        for value, key in (
            ("system", "menu.theme_system"),
            ("light", "menu.theme_light"),
            ("dark", "menu.theme_dark"),
        ):
            self._menu_add(
                theme_menu,
                "add_radiobutton",
                key,
                value=value,
                variable=self._theme_var,
                command=lambda value=value: self._set_theme(value),
            )
        self._menu_add(view_menu, "add_cascade", "menu.theme", menu=theme_menu)
        view_menu.add_separator()
        self._menu_add(
            view_menu,
            "add_command",
            "menu.zoom_in",
            accelerator="Ctrl++",
            command=lambda: self._zoom(10),
        )
        self._menu_add(
            view_menu,
            "add_command",
            "menu.zoom_out",
            accelerator="Ctrl+-",
            command=lambda: self._zoom(-10),
        )
        self._menu_add(
            view_menu,
            "add_command",
            "menu.zoom_reset",
            accelerator="Ctrl+0",
            command=self._zoom_reset,
        )
        view_menu.add_separator()
        language_menu = tk.Menu(view_menu, tearoff=False)
        self.language_menu = language_menu
        self._language_var = tk.StringVar(value=self.translator.language)
        for value, key in (("en", "language.en"), ("ru", "language.ru")):
            self._menu_add(
                language_menu,
                "add_radiobutton",
                key,
                value=value,
                variable=self._language_var,
                command=lambda value=value: self._set_language(value),
            )
        self._menu_add(view_menu, "add_cascade", "menu.language", menu=language_menu)
        view_menu.add_separator()
        self._sidebar_var = tk.BooleanVar(value=self._sidebar_visible)
        self._menu_add(
            view_menu,
            "add_checkbutton",
            "menu.sidebar",
            variable=self._sidebar_var,
            command=self._toggle_sidebar,
        )
        self._menu_add(
            view_menu,
            "add_command",
            "menu.refresh",
            accelerator="F5",
            command=self._refresh_tree,
        )
        self._menu_add(menubar, "add_cascade", "menu.view", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        self.help_menu = help_menu
        self._menu_add(
            help_menu,
            "add_command",
            "menu.help.check_updates",
            command=self.check_updates_now,
        )
        self.check_updates_var = tk.BooleanVar(value=self.settings.check_updates)
        self._menu_add(
            help_menu,
            "add_checkbutton",
            "menu.help.check_updates_auto",
            variable=self.check_updates_var,
            command=self._toggle_auto_update_check,
        )
        help_menu.add_separator()
        self._menu_add(help_menu, "add_command", "menu.about", command=self._show_about)
        self._menu_add(menubar, "add_cascade", "menu.help", menu=help_menu)

        self.config(menu=self.menubar)

    def _menu_add(self, target: tk.Menu, kind: str, key: str, **kwargs) -> None:
        getattr(target, kind)(label=self.t(key), **kwargs)
        self._menu_entries.append((target, target.index("end"), key))

    def _retranslate_menu(self) -> None:
        for menu, index, key in self._menu_entries:
            with contextlib.suppress(tk.TclError):
                menu.entryconfigure(index, label=self.t(key))
        self._fill_recent_menu()

    def _build_layout(self) -> None:
        self.paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        self.paned.pack(fill="both", expand=True)

        self.sidebar = ttk.Frame(self.paned, width=self.settings.sidebar_width)
        self.paned.add(self.sidebar, weight=0)
        self.content = ttk.Frame(self.paned)
        self.paned.add(self.content, weight=1)

        self._build_sidebar()
        self._build_content()

        self.status = tk.StringVar(value=self.t("status.ready"))
        self.status_bar = ttk.Label(self, textvariable=self.status, anchor="w", padding=(8, 4))
        self.status_bar.pack(fill="x", side=tk.BOTTOM)

    def _build_sidebar(self) -> None:
        self.notebook = ttk.Notebook(self.sidebar)
        self.notebook.pack(fill="both", expand=True)

        self.files_tab = ttk.Frame(self.notebook)
        self.outline_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.files_tab, text=self.t("tab.files"))
        self.notebook.add(self.outline_tab, text=self.t("tab.outline"))
        self.notebook.select(1 if self.settings.sidebar_tab == "outline" else 0)

        toolbar = ttk.Frame(self.files_tab)
        toolbar.pack(fill="x", padx=4, pady=4)
        self.refresh_button = ttk.Button(
            toolbar, text=self.t("button.refresh"), command=self._refresh_tree
        )
        self.refresh_button.pack(side=tk.LEFT)

        self.file_tree = ttk.Treeview(self.files_tab, show="tree", selectmode="browse")
        file_scroll = ttk.Scrollbar(
            self.files_tab, orient=tk.VERTICAL, command=self.file_tree.yview
        )
        self.file_tree.configure(yscrollcommand=file_scroll.set)
        file_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.file_tree.pack(fill="both", expand=True)
        self.file_tree.bind("<<TreeviewOpen>>", self._on_tree_open)
        self.file_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        self.outline_tree = ttk.Treeview(self.outline_tab, show="tree", selectmode="browse")
        outline_scroll = ttk.Scrollbar(
            self.outline_tab, orient=tk.VERTICAL, command=self.outline_tree.yview
        )
        self.outline_tree.configure(yscrollcommand=outline_scroll.set)
        outline_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.outline_tree.pack(fill="both", expand=True)
        self.outline_tree.bind("<<TreeviewSelect>>", self._on_outline_select)

    def _build_content(self) -> None:
        self.search_frame = ttk.Frame(self.content)
        self.search_label = ttk.Label(self.search_frame, text=self.t("search.placeholder"))
        self.search_label.pack(side=tk.LEFT, padx=(0, 6))
        self.search_entry = ttk.Entry(self.search_frame, width=28)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.search_count = ttk.Label(self.search_frame, text="")
        self.search_count.pack(side=tk.LEFT, padx=8)
        self.search_prev = ttk.Button(
            self.search_frame,
            text=self.t("search.prev"),
            command=lambda: self._run_search(backwards=True),
        )
        self.search_prev.pack(side=tk.LEFT, padx=2)
        self.search_next = ttk.Button(
            self.search_frame,
            text=self.t("search.next"),
            command=lambda: self._run_search(),
        )
        self.search_next.pack(side=tk.LEFT, padx=2)
        self.search_close = ttk.Button(
            self.search_frame, text=self.t("search.close"), command=self._close_search
        )
        self.search_close.pack(side=tk.LEFT, padx=(6, 0))

        self.search_entry.bind("<Return>", lambda event: self._run_search())
        self.search_entry.bind("<Shift-Return>", lambda event: self._run_search(backwards=True))
        self.search_entry.bind("<Escape>", lambda event: self._close_search())

        self.doc = HtmlFrame(
            self.content,
            messages_enabled=False,
            on_link_click=self._on_link_click,
            find_match_highlight_color="#fde68a",
            find_match_text_color="#111827",
        )
        self.doc.pack(fill="both", expand=True)

    def _apply_theme(self) -> None:
        palette = palette_for(self.settings.theme)
        self._theme_is_dark = resolve_theme(self.settings.theme) == "dark"
        style = ttk.Style(self)
        with contextlib.suppress(tk.TclError):  # pragma: no cover - platform fallback
            style.theme_use("clam")
        style.configure(".", background=palette.background, foreground=palette.foreground)
        style.configure("TFrame", background=palette.background)
        style.configure("TLabel", background=palette.background, foreground=palette.foreground)
        style.configure("TButton", background=palette.surface, foreground=palette.foreground)
        style.map("TButton", background=[("active", palette.selection)])
        style.configure("TNotebook", background=palette.background, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=palette.surface,
            foreground=palette.foreground,
            padding=(10, 5),
        )
        style.map("TNotebook.Tab", background=[("selected", palette.background)])
        style.configure(
            "Treeview",
            background=palette.surface,
            fieldbackground=palette.surface,
            foreground=palette.foreground,
            rowheight=24,
        )
        style.map(
            "Treeview",
            background=[("selected", palette.selection)],
            foreground=[("selected", palette.foreground)],
        )
        style.configure("TEntry", fieldbackground=palette.surface, foreground=palette.foreground)
        self.configure(bg=palette.background)
        with contextlib.suppress(tk.TclError):  # pragma: no cover - option differs
            self.doc.configure(background=palette.background)

    def _restore_geometry(self) -> None:
        if self.settings.window_geometry:
            self.geometry(self.settings.window_geometry)
        else:
            self.geometry("1200x820")
        if self.settings.window_maximized:
            with contextlib.suppress(tk.TclError):  # pragma: no cover - some WMs
                self.state("zoomed")
        self.after_idle(self._set_sash)

    def _set_sash(self) -> None:
        with contextlib.suppress(tk.TclError):  # pragma: no cover - not mapped
            self.paned.sashpos(0, self.settings.sidebar_width)

    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-o>", lambda event: self._choose_file())
        self.bind_all("<Control-O>", lambda event: self._choose_folder())
        self.bind_all("<Control-f>", lambda event: self._open_search())
        self.bind_all("<Control-plus>", lambda event: self._zoom(10))
        self.bind_all("<Control-equal>", lambda event: self._zoom(10))
        self.bind_all("<Control-minus>", lambda event: self._zoom(-10))
        self.bind_all("<Control-0>", lambda event: self._zoom_reset())
        self.bind_all("<F5>", lambda event: self._refresh_tree())
        self.bind_all("<Control-q>", lambda event: self._on_close())
        self.bind("<FocusIn>", self._on_focus, add="+")
        self.file_tree.bind("<FocusIn>", self._on_focus, add="+")

    def _bind_dnd(self) -> None:
        if not _DND_AVAILABLE:
            return
        try:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
        except tk.TclError:  # pragma: no cover - DnD can be unavailable
            pass

    # --- startup and session ---------------------------------------------

    def _startup(self, initial_path: str | None) -> None:
        if self.settings.language is None:
            self.settings.language = self.translator.language
        if initial_path:
            self.open_path(Path(initial_path))
        elif self.settings.last_document and Path(self.settings.last_document).is_file():
            self.open_document(
                Path(self.settings.last_document), reset_root=True, restore_scroll=True
            )
        elif self.settings.last_folder_root and Path(self.settings.last_folder_root).is_dir():
            self.open_folder(Path(self.settings.last_folder_root))
        else:
            self.show_welcome()
        self._save_settings()

    def run(self) -> None:
        self.mainloop()

    # --- opening documents ------------------------------------------------

    def open_path(self, path: str | Path) -> None:
        candidate = Path(path).expanduser()
        if not candidate.exists():
            messagebox.showerror(self.t("error.open_document"), self.t("error.path_missing"))
            return
        if candidate.is_dir():
            self.open_folder(candidate)
        elif candidate.suffix.lower() in MARKDOWN_EXTENSIONS:
            self.open_document(candidate, reset_root=True)
        else:
            messagebox.showerror(self.t("error.open_document"), self.t("error.unsupported_path"))

    def open_folder(self, path: str | Path) -> None:
        root = Path(path).expanduser().resolve()
        if not root.is_dir():
            messagebox.showerror(self.t("error.open_folder"), self.t("error.path_missing"))
            return
        self.workspace = Workspace(root)
        self.settings.last_folder_root = str(root)
        self._rebuild_tree()
        if self.document is not None and not is_within(self.document.path, root):
            self.show_welcome()
        elif self.document is not None:
            self._reveal_in_tree(self.document.path)
        else:
            self.show_welcome()
        self._set_status("status.folder_opened", name=root.name or str(root))
        self._save_settings()

    def open_document(
        self,
        path: str | Path,
        reset_root: bool = True,
        restore_scroll: bool = False,
        anchor: str | None = None,
    ) -> bool:
        target = Path(path).expanduser().resolve()
        try:
            document = Document.load(target)
        except DocumentError as exc:
            messagebox.showerror(self.t("error.open_document"), str(exc))
            return False

        if reset_root or self.workspace is None or not is_within(target, self.workspace.root):
            self.workspace = Workspace.for_document(target)
            self._rebuild_tree(reveal=target)
        else:
            self._reveal_in_tree(target)

        self.document = document
        self.settings.last_document = str(target)
        self.settings.last_folder_root = str(self.workspace.root)
        self.recents.add(target)
        self._fill_recent_menu()
        self.title(f"{document.title} — {self.t('app.name')}")
        self._close_search()
        self._render(anchor=anchor)
        if restore_scroll:
            self.after_idle(lambda: self.doc.yview_moveto(self.settings.scroll_position))
        self._set_status("status.opened", name=document.title)
        if document.had_decoding_errors:
            self.status.set(self.t("notice.decoding_error"))
        self._save_settings()
        return True

    def _choose_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title=self.t("dialog.open_file_title"),
            filetypes=[
                (self.t("dialog.markdown_files"), "*.md *.markdown *.mdown"),
                (self.t("dialog.all_files"), "*.*"),
            ],
        )
        if path:
            self.open_path(Path(path))

    def _choose_folder(self) -> None:
        path = filedialog.askdirectory(parent=self, title=self.t("dialog.open_folder_title"))
        if path:
            self.open_folder(Path(path))

    def _open_recent(self, path: Path) -> None:
        if not path.is_file():
            self.recents.remove(path)
            self._fill_recent_menu()
            messagebox.showwarning(self.t("error.open_document"), self.t("error.path_missing"))
            return
        self.open_document(path, reset_root=True)

    def _on_drop(self, event) -> None:
        try:
            items = self.tk.splitlist(event.data)
        except tk.TclError:
            items = [event.data]
        if items:
            self.open_path(Path(items[0]))

    # --- file tree --------------------------------------------------------

    def _clear_tree(self, tree: ttk.Treeview) -> None:
        children = tree.get_children()
        if children:
            tree.delete(*children)

    def _rebuild_tree(self, reveal: Path | None = None) -> None:
        self._clear_tree(self.file_tree)
        self._tree_paths.clear()
        if self.workspace is None:
            return
        root = self.workspace.root
        root_iid = str(root)
        self._tree_paths[root_iid] = root
        self.file_tree.insert("", "end", iid=root_iid, text=root.name or str(root), open=True)
        self._populate(root_iid, root)
        if reveal is not None:
            self._reveal_in_tree(reveal)

    def _populate(self, node: str, folder: Path) -> None:
        children = self.file_tree.get_children(node)
        if children:
            self.file_tree.delete(*children)
        if self.workspace is None:
            return
        for entry in self.workspace.children(folder):
            iid = str(entry.path)
            self._tree_paths[iid] = entry.path
            open_state = entry.path in self._expanded
            self.file_tree.insert(node, "end", iid=iid, text=entry.name, open=open_state)
            if entry.is_dir:
                if open_state:
                    self._populate(iid, entry.path)
                else:
                    self.file_tree.insert(iid, "end", iid=f"{iid}::placeholder", text="")

    def _on_tree_open(self, event=None) -> None:
        node = self.file_tree.focus()
        path = self._tree_paths.get(node)
        if path is not None and path.is_dir():
            self._expanded.add(path)
            self._populate(node, path)

    def _on_tree_select(self, event=None) -> None:
        if self._suppress_tree_select:
            return
        selection = self.file_tree.selection()
        if not selection:
            return
        node = selection[0]
        path = self._tree_paths.get(node)
        if (
            path is not None
            and path.is_file()
            and self.workspace is not None
            and is_within(path, self.workspace.root)
        ) and (self.document is None or path != self.document.path):
            self._suppress_tree_select = True
            try:
                self.open_document(path, reset_root=False)
            finally:
                self._suppress_tree_select = False

    def _reveal_in_tree(self, path: Path) -> None:
        if self.workspace is None:
            return
        root = self.workspace.root
        root_iid = str(root)
        if not self.file_tree.exists(root_iid):
            return
        try:
            relative = path.relative_to(root)
        except ValueError:
            return
        current = root
        for part in relative.parts[:-1]:
            current = current / part
            iid = str(current)
            if not self.file_tree.exists(iid):
                break
            self._expanded.add(current)
            self._populate(iid, current)
            self.file_tree.item(iid, open=True)
        file_iid = str(path)
        if self.file_tree.exists(file_iid):
            self._suppress_tree_select = True
            try:
                self.file_tree.selection_set(file_iid)
                self.file_tree.focus(file_iid)
                self.file_tree.see(file_iid)
            finally:
                self._suppress_tree_select = False

    def _refresh_tree(self) -> None:
        if self.workspace is None:
            return
        self._expanded = set(self._collect_expanded())
        reveal = self.document.path if self.document else None
        self._rebuild_tree(reveal=reveal)

    def _collect_expanded(self) -> list[Path]:
        result: list[Path] = []

        def walk(node: str) -> None:
            for child in self.file_tree.get_children(node):
                path = self._tree_paths.get(child)
                if path is None or not path.is_dir():
                    continue
                is_open = bool(self.file_tree.item(child, "open")) or path in self._expanded
                if is_open:
                    result.append(path)
                    walk(child)

        walk("")
        return result

    def _on_focus(self, event=None) -> None:
        now = time.monotonic()
        if now - self._last_focus_refresh < _FOCUS_REFRESH_SECONDS:
            return
        self._last_focus_refresh = now
        if self.workspace is not None:
            self._refresh_tree()

    # --- outline ----------------------------------------------------------

    def _update_outline(self) -> None:
        self._clear_tree(self.outline_tree)
        self._outline_slugs.clear()
        if self.rendered is None or not self.rendered.headings:
            self.outline_tree.insert("", "end", iid="empty", text=self.t("outline.empty"))
            return
        stack: list[tuple[int, str]] = []
        for index, heading in enumerate(self.rendered.headings):
            while stack and stack[-1][0] >= heading.level:
                stack.pop()
            parent = stack[-1][1] if stack else ""
            iid = f"h{index}"
            self.outline_tree.insert(
                parent,
                "end",
                iid=iid,
                text=heading.text or heading.slug,
                open=True,
            )
            self._outline_slugs[iid] = heading.slug
            stack.append((heading.level, iid))

    def _on_outline_select(self, event=None) -> None:
        node = self.outline_tree.focus()
        slug = self._outline_slugs.get(node)
        if slug:
            self._scroll_to_anchor(slug)

    # --- rendering --------------------------------------------------------

    def _render(self, anchor: str | None = None) -> None:
        if self.document is None or self.workspace is None:
            self.show_welcome()
            return
        labels = {
            "missing": self.t("image.missing"),
            "blocked": self.t("image.blocked"),
            "remote_load": self.t("remote_image.button"),
        }
        theme = resolve_theme(self.settings.theme)
        self._base_url = self.document.path.as_uri()
        self.rendered = self.renderer.render(
            self.document,
            self.workspace.root,
            theme=theme,
            zoom=self.settings.zoom,
            image_cache=self._image_cache,
            labels=labels,
            language=self.translator.language,
            system_dark=self._theme_is_dark,
        )
        self.html = self.rendered.html
        self.doc.load_html(self.html, base_url=self._base_url, fragment=anchor)
        self._update_outline()

    def show_welcome(self) -> None:
        self.document = None
        self.rendered = None
        self.title(self.t("app.name"))
        self._clear_tree(self.outline_tree)
        self.outline_tree.insert("", "end", iid="empty", text=self.t("outline.empty"))
        selection = self.file_tree.selection()
        if selection:
            self._suppress_tree_select = True
            try:
                self.file_tree.selection_remove(*selection)
            finally:
                self._suppress_tree_select = False
        self._close_search()
        self.recents.prune()
        self._fill_recent_menu()

        items = "".join(
            f'<li><a href="{_OPEN_SCHEME}{quote(str(path), safe="")}">'
            f"{html.escape(path.name)}</a></li>"
            for path in self.recents.paths
        )
        if not items:
            items = f"<li>{html.escape(self.t('welcome.empty'))}</li>"
        body = (
            '<div class="welcome">'
            f"<h1>{html.escape(self.t('welcome.title'))}</h1>"
            f"<p>{html.escape(self.t('welcome.text'))}</p>"
            f'<p><a class="mdv-action" href="{_ACTION_SCHEME}open-file">'
            f"{html.escape(self.t('welcome.open_file'))}</a>"
            f' <span class="muted">·</span> '
            f'<a class="mdv-action" href="{_ACTION_SCHEME}open-folder">'
            f"{html.escape(self.t('welcome.open_folder'))}</a></p>"
            f"<h2>{html.escape(self.t('welcome.recent'))}</h2>"
            f'<ul class="recent-list">{items}</ul>'
            f'<p class="muted">{html.escape(self.t("notice.read_only"))}</p>'
            "</div>"
        )
        css = document_css(resolve_theme(self.settings.theme), 100, self._theme_is_dark)
        self.html = html_page(body, css, self.translator.language)
        self._base_url = Path.cwd().as_uri() + "/"
        self.doc.load_html(self.html, base_url=self._base_url)
        self._set_status("status.ready")

    def _render_or_welcome(self) -> None:
        if self.document is not None:
            self._render()
        else:
            self.show_welcome()

    def _rerender_preserving_scroll(self) -> None:
        view = self.doc.yview()
        fraction = view[0] if view and self.document is not None else 0.0
        self._render_or_welcome()
        self.after_idle(lambda: self.doc.yview_moveto(fraction))

    def _scroll_to_anchor(self, anchor: str) -> None:
        if not self.html:
            return
        self.doc.load_html(self.html, base_url=self._base_url, fragment=anchor)

    # --- links and images -------------------------------------------------

    def _on_link_click(self, url: str):
        if url.startswith(_IMAGE_SCHEME):
            self._load_remote_image(unquote(url[len(_IMAGE_SCHEME) :]))
            return "break"
        if url.startswith(_OPEN_SCHEME):
            self.open_document(Path(unquote(url[len(_OPEN_SCHEME) :])), reset_root=True)
            return "break"
        if url.startswith(_ACTION_SCHEME):
            action = url[len(_ACTION_SCHEME) :]
            if action == "open-file":
                self._choose_file()
            elif action == "open-folder":
                self._choose_folder()
            return "break"

        if self.document is None or self.workspace is None:
            return "break"

        target = classify_link(url, self.document.path, self.workspace.root)
        if target.kind is LinkKind.EXTERNAL:
            webbrowser.open(url)
        elif target.kind is LinkKind.INTERNAL_DOCUMENT and target.path is not None:
            if target.path == self.document.path:
                self._scroll_to_anchor(target.anchor or "")
            else:
                self.open_document(target.path, reset_root=False, anchor=target.anchor)
        elif target.kind is LinkKind.ANCHOR:
            self._scroll_to_anchor(target.anchor or "")
        else:
            self._set_status("status.link_blocked")
        return "break"

    def _load_remote_image(self, url: str) -> None:
        self._set_status("status.loading_image")

        def worker() -> None:
            try:
                path = self.image_loader.fetch(url)
            except RemoteImageError:
                self._post(self._remote_image_failed)
            else:
                self._post(lambda: self._remote_image_loaded(url, path))

        threading.Thread(target=worker, daemon=True).start()

    def _post(self, callback) -> None:
        self._events.put(callback)

    def _drain_events(self) -> None:
        while True:
            try:
                callback = self._events.get_nowait()
            except queue.Empty:
                break
            with contextlib.suppress(tk.TclError):  # pragma: no cover - closed
                callback()
        if not self._closing:
            with contextlib.suppress(tk.TclError):  # pragma: no cover
                self.after(50, self._drain_events)

    def _remote_image_loaded(self, url: str, path: Path) -> None:
        self._image_cache[url] = path
        self._set_status("status.image_loaded")
        self._rerender_preserving_scroll()

    def _remote_image_failed(self) -> None:
        self._set_status("status.image_error")

    # --- search -----------------------------------------------------------

    def _open_search(self) -> None:
        if not self.search_frame.winfo_ismapped():
            self.search_frame.pack(fill=tk.X, padx=6, pady=(6, 0), before=self.doc)
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    def _close_search(self, clear: bool = True) -> None:
        self.search_frame.pack_forget()
        if clear:
            self.search_entry.delete(0, tk.END)
            self._search_query = ""
            self._search_matches = 0
            self._search_index = -1
            self.search_count.configure(text="")
            if hasattr(self, "doc"):
                with contextlib.suppress(tk.TclError):  # pragma: no cover - not ready
                    self.doc.find_text("")

    def _run_search(self, backwards: bool = False):
        if self.document is None:
            return "break"
        query = self.search_entry.get().strip()
        if not query:
            self.doc.find_text("")
            self.search_count.configure(text="")
            self._search_query = ""
            self._search_matches = 0
            self._search_index = -1
            return "break"
        pattern = re.escape(query)
        if query != self._search_query:
            self._search_query = query
            self._search_matches = self.doc.find_text(
                pattern, select=1, ignore_case=True, highlight_all=True
            )
            self._search_index = 0 if self._search_matches else -1
        elif self._search_matches:
            self._search_index = next_index(self._search_index, self._search_matches, backwards)
            self.doc.find_text(
                pattern,
                select=self._search_index + 1,
                ignore_case=True,
                highlight_all=True,
            )
        if self._search_matches:
            self.search_count.configure(
                text=self.t(
                    "search.count",
                    current=self._search_index + 1,
                    total=self._search_matches,
                )
            )
        else:
            self.search_count.configure(text=self.t("search.no_matches"))
        return "break"

    # --- preferences ------------------------------------------------------

    def _set_theme(self, theme: str) -> None:
        self.settings.theme = theme
        self._apply_theme()
        self._render_or_welcome()
        self._save_settings()

    def _zoom(self, delta: int) -> None:
        value = max(MIN_ZOOM, min(MAX_ZOOM, self.settings.zoom + delta))
        if value == self.settings.zoom:
            return
        self.settings.zoom = value
        self._rerender_preserving_scroll()
        self.status.set(self.t("zoom.value", value=value))
        self._save_settings()

    def _zoom_reset(self) -> None:
        self.settings.zoom = 100
        self._rerender_preserving_scroll()
        self.status.set(self.t("zoom.value", value=100))
        self._save_settings()

    def _set_language(self, language: str) -> None:
        self.translator.set_language(language)
        self.settings.language = language
        self._retranslate()
        self._render_or_welcome()
        self._save_settings()

    def _retranslate(self) -> None:
        self._retranslate_menu()
        self.notebook.tab(0, text=self.t("tab.files"))
        self.notebook.tab(1, text=self.t("tab.outline"))
        self.refresh_button.configure(text=self.t("button.refresh"))
        self.search_label.configure(text=self.t("search.placeholder"))
        self.search_prev.configure(text=self.t("search.prev"))
        self.search_next.configure(text=self.t("search.next"))
        self.search_close.configure(text=self.t("search.close"))
        if self.document is not None:
            self.title(f"{self.document.title} — {self.t('app.name')}")
        else:
            self.title(self.t("app.name"))
        self._set_status("status.ready")

    def _toggle_sidebar(self) -> None:
        if self._sidebar_visible:
            self.paned.forget(self.sidebar)
            self._sidebar_visible = False
        else:
            self.paned.insert(0, self.sidebar, weight=0)
            self._sidebar_visible = True
        self._sidebar_var.set(self._sidebar_visible)
        self._save_settings()

    def _show_about(self) -> None:
        messagebox.showinfo(
            self.t("about.title"),
            "\n\n".join(
                [
                    self.t("about.description"),
                    self.t("about.version", version=__version__),
                    self.t("about.license"),
                    self.t("about.copyright"),
                ]
            ),
        )

    # --- update check -----------------------------------------------------

    def _toggle_auto_update_check(self) -> None:
        self.settings.check_updates = bool(self.check_updates_var.get())
        self._save_settings()

    def check_updates_now(self) -> None:
        self._start_update_check(manual=True)

    def _maybe_check_updates(self) -> None:
        if not self.settings.check_updates:
            return
        self._start_update_check(manual=False)

    def _start_update_check(self, manual: bool) -> None:
        if self._update_check_running:
            return
        if not manual and not self.settings.check_updates:
            return
        self._update_check_running = True
        self._set_status("status.checking_updates")

        def worker() -> None:
            try:
                info = self._update_checker()
            except Exception as exc:
                error = str(exc)
                self._post(lambda: self._on_update_result(manual, None, error))
            else:
                self._post(lambda: self._on_update_result(manual, info, None))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_result(self, manual: bool, info: UpdateInfo | None, error: str | None) -> None:
        self._update_check_running = False
        if error is not None:
            logger.info("Update check failed: %s", error)
            if manual:
                messagebox.showerror(
                    self.t("dialog.update_failed.title"),
                    self.t("dialog.update_failed.message", error=error),
                )
            self._set_status("status.ready")
            return
        if info is None:
            if manual:
                messagebox.showinfo(
                    self.t("dialog.update_latest.title"),
                    self.t("dialog.update_latest.message", version=__version__),
                )
            self._set_status("status.ready")
            return
        self._set_status("status.ready")
        self._show_update_dialog(info)

    def _show_update_dialog(self, info: UpdateInfo) -> None:
        window = tk.Toplevel(self)
        self._update_dialog = window
        window.title(self.t("dialog.update.title"))
        window.transient(self)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=20)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text=self.t(
                "dialog.update.message",
                version=info.version,
                current=__version__,
            ),
            wraplength=460,
            justify=tk.LEFT,
        ).pack(anchor=tk.W)
        ttk.Label(
            frame,
            text=info.download_url,
            foreground="#1b6ec2",
            wraplength=460,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(10, 16))
        buttons = ttk.Frame(frame)
        buttons.pack(fill=tk.X)

        def download() -> None:
            url = (
                info.download_url if info.download_url.startswith("https://") else info.release_url
            )
            if not webbrowser.open(url):
                logger.warning("Could not open the download page: %s", url)
            window.destroy()

        self._update_download_button = ttk.Button(
            buttons, text=self.t("dialog.update.download"), command=download
        )
        self._update_download_button.pack(side=tk.LEFT)
        ttk.Button(buttons, text=self.t("dialog.update.later"), command=window.destroy).pack(
            side=tk.RIGHT
        )
        window.bind("<Escape>", lambda event: window.destroy())
        window.grab_set()
        self._update_download_button.focus_set()

    # --- settings ---------------------------------------------------------

    def _save_settings(self, include_geometry: bool = False) -> None:
        if not self._widgets_ready:
            return
        self.settings.recent_documents = self.recents.as_strings()
        if hasattr(self, "check_updates_var"):
            self.settings.check_updates = bool(self.check_updates_var.get())
        self.settings.sidebar_tab = (
            "outline" if self.notebook.index(self.notebook.select()) == 1 else "files"
        )
        if self.sidebar.winfo_width() > 1:
            self.settings.sidebar_width = max(200, min(800, self.sidebar.winfo_width()))
        self.settings.expanded_folders = [str(path) for path in self._collect_expanded()]
        if self.document is not None and hasattr(self, "doc"):
            view = self.doc.yview()
            if view:
                self.settings.scroll_position = view[0]
        if include_geometry:
            self.settings.window_geometry = self.geometry()
            self.settings.window_maximized = self.state() == "zoomed"
        try:
            self.settings_store.save(self.settings)
        except SettingsError:
            self.status.set(self.t("status.settings_error"))

    def _on_close(self) -> None:
        self._closing = True
        self._save_settings(include_geometry=True)
        self.destroy()

    # --- helpers ----------------------------------------------------------

    def t(self, key: str, **values) -> str:
        return self.translator.t(key, **values)

    def _set_status(self, key: str, **values) -> None:
        self.status.set(self.t(key, **values))

    def _fill_recent_menu(self) -> None:
        if not hasattr(self, "recent_menu"):
            return
        self.recent_menu.delete(0, tk.END)
        self.recents.prune()
        paths = self.recents.paths
        if not paths:
            self.recent_menu.add_command(label=self.t("welcome.empty"), state=tk.DISABLED)
        else:
            for path in paths:
                self.recent_menu.add_command(
                    label=path.name,
                    command=lambda path=path: self._open_recent(path),
                )
        self.recent_menu.add_separator()
        self.recent_menu.add_command(label=self.t("menu.open_file"), command=self._choose_file)
