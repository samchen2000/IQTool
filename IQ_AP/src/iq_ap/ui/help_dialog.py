"""Independent HTML Help / User Manual dialog with live file-change synchronization."""

from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from iq_ap.utils.paths import app_base_dir, bundle_root


def resolve_user_manual_path() -> Path:
    """Locate USER_MANUAL.md in external app directory first, then bundled root."""
    external = app_base_dir() / "USER_MANUAL.md"
    if external.is_file():
        return external
    return bundle_root() / "USER_MANUAL.md"


def _slugify_heading(text: str) -> str:
    """Create GitHub-style anchor slug for heading text."""
    slug = text.strip().lower()
    slug = re.sub(r"[^\w\u4e00-\u9fff\s-]", "", slug)
    slug = re.sub(r"\s+", "-", slug)
    return slug


def _format_inline(text: str) -> str:
    """Convert inline Markdown (code, bold, italic, links) to HTML."""
    escaped = html.escape(text)

    # Inline code first so markers inside backticks are not parsed
    code_spans: list[str] = []

    def _save_code(match: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = re.sub(r"`([^`]+)`", _save_code, escaped)

    # Links [label](url)
    escaped = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        r'<a href="\2">\1</a>',
        escaped,
    )
    # Bold **text**
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    # Italic *text*
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)

    for idx, snippet in enumerate(code_spans):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def markdown_to_html(md_text: str) -> str:
    """Convert Markdown text to styled dark-theme HTML for QTextBrowser."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Blank line
        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = html.escape(stripped[3:].strip())
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(html.escape(lines[i]))
                i += 1
            i += 1  # skip closing ```
            lang_attr = f' data-lang="{lang}"' if lang else ""
            out.append(f"<pre{lang_attr}><code>" + "\n".join(code_lines) + "</code></pre>")
            continue

        # Horizontal rule
        if re.match(r"^[-*_]{3,}$", stripped):
            out.append("<hr/>")
            i += 1
            continue

        # Headings (# .. ####)
        h_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if h_match:
            level = len(h_match.group(1))
            raw_title = h_match.group(2).strip()
            slug = _slugify_heading(raw_title)
            out.append(f'<h{level} id="{slug}">{_format_inline(raw_title)}</h{level}>')
            i += 1
            continue

        # Table (header + separator row)
        if (
            "|" in stripped
            and i + 1 < n
            and re.match(r"^\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1].strip())
        ):
            def _split_row(row_str: str) -> list[str]:
                s = row_str.strip()
                if s.startswith("|"):
                    s = s[1:]
                if s.endswith("|"):
                    s = s[:-1]
                return [c.strip() for c in s.split("|")]

            headers = _split_row(stripped)
            i += 2  # skip header + separator
            table_html = ['<table><thead><tr>']
            for h_cell in headers:
                table_html.append(f"<th>{_format_inline(h_cell)}</th>")
            table_html.append("</tr></thead><tbody>")
            while i < n and "|" in lines[i] and lines[i].strip():
                row_cells = _split_row(lines[i])
                table_html.append("<tr>")
                for cell in row_cells:
                    table_html.append(f"<td>{_format_inline(cell)}</td>")
                table_html.append("</tr>")
                i += 1
            table_html.append("</tbody></table>")
            out.append("".join(table_html))
            continue

        # Blockquote (including GitHub [!NOTE] / [!TIP] / [!WARNING])
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q = lines[i].strip().lstrip(">").strip()
                quote_lines.append(q)
                i += 1
            alert_cls = ""
            if quote_lines:
                m_alert = re.match(r"^\[!(NOTE|TIP|WARNING|IMPORTANT)\]$", quote_lines[0])
                if m_alert:
                    kind = m_alert.group(1)
                    alert_cls = f' class="alert alert-{kind.lower()}"'
                    quote_lines[0] = f"**{kind}**"
            body = "<br/>".join(_format_inline(q) for q in quote_lines if q)
            out.append(f"<blockquote{alert_cls}>{body}</blockquote>")
            continue

        # Unordered list
        if re.match(r"^[-*+]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*+]\s+", "", lines[i])
                items.append(f"<li>{_format_inline(item_text)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                items.append(f"<li>{_format_inline(item_text)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Paragraph
        para_lines: list[str] = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith("#")
                or nxt.startswith("```")
                or nxt.startswith(">")
                or re.match(r"^[-*_]{3,}$", nxt)
                or re.match(r"^[-*+]\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        out.append("<p>" + "<br/>".join(_format_inline(p) for p in para_lines) + "</p>")

    body_html = "\n".join(out)
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8"/>
<style>
body {{
    background-color: #1e2024;
    color: #e6e9ef;
    font-family: "Microsoft JhengHei", "Segoe UI", sans-serif;
    font-size: 13.5px;
    line-height: 1.65;
    margin: 18px 24px;
}}
h1, h2, h3, h4 {{
    color: #66c2ff;
    margin-top: 20px;
    margin-bottom: 8px;
}}
h1 {{ font-size: 22px; border-bottom: 1px solid #3a3f4b; padding-bottom: 6px; }}
h2 {{ font-size: 18px; border-bottom: 1px solid #2e333d; padding-bottom: 4px; }}
h3 {{ font-size: 15px; color: #8be9fd; }}
a {{ color: #50fa7b; text-decoration: none; }}
code {{
    background-color: #2b2f38;
    color: #f1fa8c;
    padding: 1px 5px;
    border-radius: 3px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 12.5px;
}}
pre {{
    background-color: #16181c;
    border: 1px solid #343944;
    border-radius: 5px;
    padding: 10px 12px;
    overflow-x: auto;
}}
pre code {{
    background-color: transparent;
    padding: 0;
    color: #d8dee9;
}}
table {{
    border-collapse: collapse;
    margin: 10px 0;
    width: 100%;
}}
th, td {{
    border: 1px solid #3b404c;
    padding: 6px 10px;
    text-align: left;
}}
th {{
    background-color: #2a2e38;
    color: #8be9fd;
}}
blockquote {{
    border-left: 4px solid #66c2ff;
    background-color: #252932;
    margin: 10px 0;
    padding: 8px 12px;
    color: #d0d6e0;
}}
blockquote.alert-warning {{ border-left-color: #ff6b6b; }}
blockquote.alert-tip {{ border-left-color: #50fa7b; }}
hr {{ border: none; border-top: 1px solid #343944; margin: 16px 0; }}
ul, ol {{ margin: 6px 0 10px 22px; }}
li {{ margin: 3px 0; }}
</style>
</head>
<body>
{body_html}
</body>
</html>"""


class HelpDialog(QDialog):
    """Independent non-modal HTML Help window displaying USER_MANUAL.md with live reload."""

    def __init__(self, manual_path: Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("IQ_AP 使用說明書 (User Manual)")
        self.resize(920, 740)

        self._manual_path = manual_path or resolve_user_manual_path()
        self._watcher = QFileSystemWatcher(self)
        self._watcher.fileChanged.connect(self._on_file_changed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(False)
        self.browser.anchorClicked.connect(self._on_anchor_clicked)
        layout.addWidget(self.browser, stretch=1)

        bottom = QHBoxLayout()
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color: #9aa3b2; font-size: 12px;")
        bottom.addWidget(self.lbl_status, stretch=1)

        self.btn_refresh = QPushButton("重新整理", self)
        self.btn_refresh.clicked.connect(self.reload_manual)
        bottom.addWidget(self.btn_refresh)

        self.btn_close = QPushButton("關閉", self)
        self.btn_close.setMinimumWidth(96)
        self.btn_close.clicked.connect(self.close)
        bottom.addWidget(self.btn_close)

        layout.addLayout(bottom)

        self.reload_manual()
        self._ensure_watch()

    def _ensure_watch(self) -> None:
        path_str = str(self._manual_path)
        if self._manual_path.is_file() and path_str not in self._watcher.files():
            self._watcher.addPath(path_str)

    def _on_file_changed(self, _path: str) -> None:
        # Delay slightly for editors that perform atomic write/replace
        QTimer.singleShot(120, self._reload_after_change)

    def _reload_after_change(self) -> None:
        self.reload_manual()
        self._ensure_watch()

    def reload_manual(self) -> None:
        """Read USER_MANUAL.md from disk and render updated HTML while preserving scroll."""
        vbar = self.browser.verticalScrollBar()
        prev_scroll = vbar.value() if vbar is not None else 0

        if self._manual_path.is_file():
            md_text = self._manual_path.read_text(encoding="utf-8")
            self.browser.setHtml(markdown_to_html(md_text))
            ts = datetime.now().strftime("%H:%M:%S")
            self.lbl_status.setText(f"來源：{self._manual_path.name}（已同步更新於 {ts}）")
        else:
            self.browser.setHtml(
                "<html><body style='background:#1e2024;color:#ff8080;font-family:sans-serif;'>"
                f"<h2>找不到說明文件</h2><p>路徑：{html.escape(str(self._manual_path))}</p>"
                "</body></html>"
            )
            self.lbl_status.setText("找不到 USER_MANUAL.md")

        if vbar is not None and prev_scroll > 0:
            vbar.setValue(min(prev_scroll, vbar.maximum()))

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if url.hasFragment() and not url.scheme():
            self.browser.scrollToAnchor(url.fragment())
        elif url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)
