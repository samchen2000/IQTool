"""暗房風格色彩常數與 ttk 主題設定（嚴格遵循 DESIGN.md）。"""

from tkinter import ttk

COLORS = {
    "BG_CANVAS": "#121212",
    "BG_PANEL": "#1A1A1A",
    "BG_ELEVATED": "#242424",
    "BG_INPUT": "#0F0F0F",
    "BORDER_SUBTLE": "#2E2E2E",
    "BORDER_STRONG": "#4A4A4A",
    "TEXT_PRIMARY": "#F0F0F0",
    "TEXT_SECONDARY": "#B0B0B0",
    "TEXT_MUTED": "#7A7A7A",
    "ACCENT_PRIMARY": "#E5E5E5",
    "ACCENT_TEXT_DARK": "#121212",
    "STATUS_OK": "#4ADE80",
    "STATUS_WARN": "#FBBF24",
    "STATUS_ERROR": "#F87171",
    "STATUS_INFO": "#60A5FA",
}

FONTS = {
    "TITLE": ("Microsoft JhengHei UI", 13, "bold"),
    "HEADING": ("Microsoft JhengHei UI", 10, "bold"),
    "BODY": ("Microsoft JhengHei UI", 9),
    "BODY_BOLD": ("Microsoft JhengHei UI", 9, "bold"),
    "LYRICS": ("Microsoft JhengHei UI", 10),
    "MONO": ("Consolas", 9),
    "MONO_BOLD": ("Consolas", 9, "bold"),
    "SMALL": ("Microsoft JhengHei UI", 8),
}


def apply_darkroom_theme(root) -> ttk.Style:
    """套用 Darkroom Studio 無彩色深灰主題至 tkinter/ttk 元件。"""
    root.configure(bg=COLORS["BG_CANVAS"])

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    # 一般容器與標籤
    style.configure(
        ".",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_PRIMARY"],
        fieldbackground=COLORS["BG_INPUT"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        lightcolor=COLORS["BG_ELEVATED"],
        darkcolor=COLORS["BG_CANVAS"],
        troughcolor=COLORS["BG_INPUT"],
        font=FONTS["BODY"],
    )
    style.configure("Canvas.TFrame", background=COLORS["BG_CANVAS"])
    style.configure("Panel.TFrame", background=COLORS["BG_PANEL"])
    style.configure("Elevated.TFrame", background=COLORS["BG_ELEVATED"])

    style.configure(
        "Title.TLabel",
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_PRIMARY"],
        font=FONTS["TITLE"],
    )
    style.configure(
        "Sub.TLabel",
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_SECONDARY"],
        font=FONTS["SMALL"],
    )
    style.configure(
        "Panel.TLabel",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_SECONDARY"],
        font=FONTS["BODY"],
    )
    style.configure(
        "PanelTitle.TLabel",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_PRIMARY"],
        font=FONTS["HEADING"],
    )
    style.configure(
        "Mono.TLabel",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_PRIMARY"],
        font=FONTS["MONO_BOLD"],
    )
    style.configure(
        "Muted.TLabel",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_MUTED"],
        font=FONTS["SMALL"],
    )
    style.configure(
        "Status.TLabel",
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_SECONDARY"],
        font=FONTS["SMALL"],
    )

    # Labelframe
    style.configure(
        "Card.TLabelframe",
        background=COLORS["BG_PANEL"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        relief="solid",
        borderwidth=1,
        padding=10,
    )
    style.configure(
        "Card.TLabelframe.Label",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_PRIMARY"],
        font=FONTS["HEADING"],
    )

    # 按鈕
    style.configure(
        "TButton",
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_PRIMARY"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        focusthickness=1,
        focuscolor=COLORS["BORDER_STRONG"],
        padding=(10, 5),
        font=FONTS["BODY"],
    )
    style.map(
        "TButton",
        background=[("active", COLORS["BORDER_SUBTLE"]), ("disabled", COLORS["BG_PANEL"])],
        foreground=[("disabled", COLORS["TEXT_MUTED"])],
        bordercolor=[("active", COLORS["BORDER_STRONG"])],
    )

    style.configure(
        "Primary.TButton",
        background=COLORS["ACCENT_PRIMARY"],
        foreground=COLORS["ACCENT_TEXT_DARK"],
        bordercolor=COLORS["ACCENT_PRIMARY"],
        padding=(12, 6),
        font=FONTS["BODY_BOLD"],
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["TEXT_PRIMARY"]), ("disabled", COLORS["BORDER_SUBTLE"])],
        foreground=[("disabled", COLORS["TEXT_MUTED"])],
    )

    style.configure(
        "Small.TButton",
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_PRIMARY"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        padding=(7, 3),
        font=FONTS["SMALL"],
    )
    style.map(
        "Small.TButton",
        background=[("active", COLORS["BORDER_SUBTLE"])],
    )

    # 輸入元件
    style.configure(
        "TEntry",
        fieldbackground=COLORS["BG_INPUT"],
        foreground=COLORS["TEXT_PRIMARY"],
        insertcolor=COLORS["TEXT_PRIMARY"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        padding=4,
    )
    style.map("TEntry", bordercolor=[("focus", COLORS["BORDER_STRONG"])])

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["BG_INPUT"],
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_PRIMARY"],
        arrowcolor=COLORS["TEXT_PRIMARY"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        padding=3,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["BG_INPUT"])],
        foreground=[("readonly", COLORS["TEXT_PRIMARY"])],
        bordercolor=[("focus", COLORS["BORDER_STRONG"])],
    )

    style.configure(
        "TSpinbox",
        fieldbackground=COLORS["BG_INPUT"],
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_PRIMARY"],
        arrowcolor=COLORS["TEXT_PRIMARY"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        padding=3,
    )

    # 核取與單選
    style.configure(
        "TCheckbutton",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_PRIMARY"],
        font=FONTS["BODY"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", COLORS["BG_PANEL"])],
        foreground=[("active", COLORS["TEXT_PRIMARY"]), ("disabled", COLORS["TEXT_MUTED"])],
    )

    style.configure(
        "TRadiobutton",
        background=COLORS["BG_PANEL"],
        foreground=COLORS["TEXT_PRIMARY"],
        font=FONTS["BODY"],
    )
    style.map(
        "TRadiobutton",
        background=[("active", COLORS["BG_PANEL"])],
        foreground=[("active", COLORS["TEXT_PRIMARY"]), ("disabled", COLORS["TEXT_MUTED"])],
    )

    # Notebook 分頁
    style.configure(
        "TNotebook",
        background=COLORS["BG_CANVAS"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        tabmargins=(0, 0, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["BG_ELEVATED"],
        foreground=COLORS["TEXT_SECONDARY"],
        bordercolor=COLORS["BORDER_SUBTLE"],
        padding=(14, 7),
        font=FONTS["BODY_BOLD"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["BG_PANEL"]), ("active", COLORS["BORDER_SUBTLE"])],
        foreground=[("selected", COLORS["TEXT_PRIMARY"]), ("active", COLORS["TEXT_PRIMARY"])],
    )

    # Scale 滑桿與 Scrollbar
    style.configure(
        "Horizontal.TScale",
        background=COLORS["BG_PANEL"],
        troughcolor=COLORS["BG_INPUT"],
        bordercolor=COLORS["BORDER_SUBTLE"],
    )
    style.configure(
        "Vertical.TScrollbar",
        background=COLORS["BG_ELEVATED"],
        troughcolor=COLORS["BG_CANVAS"],
        bordercolor=COLORS["BG_CANVAS"],
        arrowcolor=COLORS["TEXT_SECONDARY"],
    )

    # 下拉清單配色
    root.option_add("*TCombobox*Listbox.background", COLORS["BG_INPUT"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["TEXT_PRIMARY"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["BORDER_STRONG"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["TEXT_PRIMARY"])

    return style
