import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font as tkfont
import os, sys, json, re, datetime, subprocess, winreg, ctypes
from pathlib import Path

# ── DPI awareness (fixes 32-bit crunchiness on HiDPI displays) ───────────────
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ── nltk / WordNet ────────────────────────────────────────────────────────────
try:
    import nltk
    from nltk.corpus import wordnet
    try:
        wordnet.synsets("test")
        WORDNET_OK = True
    except LookupError:
        nltk.download("wordnet", quiet=True)
        nltk.download("omw-1.4", quiet=True)
        WORDNET_OK = True
except Exception:
    WORDNET_OK = False

# ── pyspellchecker (required dependency, auto-installed if missing) ──────────
try:
    from spellchecker import SpellChecker as _SC
    SPELL_OK = True
except ImportError:
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "pyspellchecker"])
        from spellchecker import SpellChecker as _SC
        SPELL_OK = True
    except Exception:
        SPELL_OK = False

# ── tkinterdnd2 (optional, enables drag-and-drop file opening) ──────────────
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_OK = True
except ImportError:
    DND_OK = False

# ── Config ────────────────────────────────────────────────────────────────────
APP_NAME  = "Notepad"
CFG_PATH  = Path.home() / ".phosphor_notepad" / "config.json"
SESS_PATH = Path.home() / ".phosphor_notepad" / "session.json"
CFG_PATH.parent.mkdir(exist_ok=True)

DEFAULT_CFG = {
    "theme": "system",
    "font_family": "Consolas",
    "font_style": "Regular",
    "font_size": 11,
    "word_wrap": True,
    "formatting": True,
    "status_bar": True,
    "open_mode": "new_tab",
    "session_restore": True,
    "recent_files": [],
    "zoom": 100,
    "advanced": False,
    "spell_check": True,
    "custom_dict": [],
    "autocorrect": False,
    "md_default_view": "edit",
    "page_size": "Letter",
    "page_orient": "Portrait",
    "margin_l": "0.75", "margin_r": "0.75",
    "margin_t": "1", "margin_b": "1",
    "page_header": "", "page_footer": "",
    "line_numbers": False,
    "autosave": False,
    "autosave_interval": 30,
    "win_geometry": "960x640",
    "win_x": None, "win_y": None,
}

def load_cfg():
    try:
        return {**DEFAULT_CFG, **json.loads(CFG_PATH.read_text())}
    except Exception:
        return DEFAULT_CFG.copy()

def save_cfg(cfg):
    CFG_PATH.write_text(json.dumps(cfg, indent=2))

# ── Theme colours ─────────────────────────────────────────────────────────────
DARK = {
    "bg":           "#1a1a1a",
    "bg2":          "#242424",
    "bg3":          "#2e2e2e",
    "bg4":          "#383838",
    "fg":           "#e8e8e8",
    "fg2":          "#888888",
    "fg3":          "#555555",
    "accent":       "#7c8cf8",
    "accent2":      "#a78bfa",
    "sel":          "#3a3a5c",
    "border":       "#333333",
    "tab_active":   "#1a1a1a",
    "tab_inactive": "#242424",
    "unsaved":      "#f59e0b",
    "ok":           "#34d399",
    "err":          "#f87171",
    "overlay":      "#1e1e2e",
}
LIGHT = {
    "bg":           "#fafafa",
    "bg2":          "#f0f0f0",
    "bg3":          "#e4e4e4",
    "bg4":          "#d8d8d8",
    "fg":           "#1a1a1a",
    "fg2":          "#666666",
    "fg3":          "#aaaaaa",
    "accent":       "#6366f1",
    "accent2":      "#818cf8",
    "sel":          "#c7d2fe",
    "border":       "#dcdcdc",
    "tab_active":   "#fafafa",
    "tab_inactive": "#f0f0f0",
    "unsaved":      "#d97706",
    "ok":           "#059669",
    "err":          "#dc2626",
    "overlay":      "#f0f0fa",
}

def detect_system_dark():
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        v, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
        return v == 0
    except Exception:
        return True

# ── Code syntax highlight patterns (per extension) ────────────────────────────
CODE_EXTS = {".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".json",
             ".c", ".cpp", ".h", ".java", ".rs", ".go", ".sh", ".rb", ".php"}

PY_KEYWORDS = r"\b(False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\b"
JS_KEYWORDS = r"\b(break|case|catch|class|const|continue|debugger|default|delete|do|else|export|extends|finally|for|function|if|import|in|instanceof|let|new|of|return|static|super|switch|this|throw|try|typeof|var|void|while|with|yield|async|await)\b"
GENERIC_KEYWORDS = r"\b(if|else|for|while|return|import|export|class|function|const|let|var|def|end|do|then|in|not|and|or|true|false|null|nil|void|new|delete|try|catch|finally|throw|break|continue|pass|from|as|with|is|isinstance|type)\b"

CODE_PATTERNS = {
    "string":  (r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', "#ce9178"),
    "comment": (r'#.*$|//.*$|/\*[\s\S]*?\*/', "#6a9955"),
    "keyword": (None, "#569cd6"),   # pattern set per extension
    "number":  (r'\b\d+\.?\d*\b', "#b5cea8"),
    "func":    (r'\b([a-zA-Z_]\w*)\s*(?=\()', "#dcdcaa"),
}

# ── Markdown highlight patterns ───────────────────────────────────────────────
MD_PATTERNS = [
    ("md_h1",     r"^# .+$"),
    ("md_h2",     r"^## .+$"),
    ("md_h3",     r"^#{3,6} .+$"),
    ("md_bold",   r"\*\*[^*]+\*\*|__[^_]+__"),
    ("md_italic", r"\*[^*]+\*|_[^_]+_"),
    ("md_strike", r"~~[^~]+~~"),
    ("md_code",   r"`[^`]+`"),
    ("md_link",   r"\[.*?\]\(.*?\)"),
    ("md_ul",     r"^\s*[-*+] .+$"),
    ("md_ol",     r"^\s*\d+\. .+$"),
    ("md_quote",  r"^> .+$"),
    ("md_hr",     r"^[-*_]{3,}$"),
    ("md_fence",  r"^```.*$"),
]

# ── Markdown → HTML (used by Print and HTML export; supports GFM tables) ────
def markdown_to_html(src, theme=None, title="Document"):
    T = theme or DARK
    lines = src.split("\n")
    out = []
    i = 0
    in_ul = in_ol = in_quote = False

    def close_lists():
        nonlocal in_ul, in_ol, in_quote
        if in_ul: out.append("</ul>"); in_ul = False
        if in_ol: out.append("</ol>"); in_ol = False
        if in_quote: out.append("</blockquote>"); in_quote = False

    def inline(text):
        text = re.sub(r"&", "&amp;", text)
        text = re.sub(r"<", "&lt;", text)
        text = re.sub(r">", "&gt;", text)
        text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
        text = re.sub(r"\*\*([^*]+)\*\*|__([^_]+)__",
                      lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", text)
        text = re.sub(r"\*([^*]+)\*|_([^_]+)_",
                      lambda m: f"<em>{m.group(1) or m.group(2)}</em>", text)
        text = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", text)
        text = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r'<a href="\2">\1</a>', text)
        return text

    def is_table_row(line):
        return line.strip().startswith("|") and line.strip().endswith("|")

    def is_table_sep(line):
        return bool(re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", line))

    while i < len(lines):
        line = lines[i]

        # Table: header row + separator row + body rows
        if is_table_row(line) and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            close_lists()
            header_cells = [c.strip() for c in line.strip().strip("|").split("|")]
            out.append("<table><thead><tr>")
            for c in header_cells:
                out.append(f"<th>{inline(c)}</th>")
            out.append("</tr></thead><tbody>")
            i += 2
            while i < len(lines) and is_table_row(lines[i]):
                row_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row_cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue

        m = re.match(r"^(#{1,6}) (.+)$", line)
        if m:
            close_lists()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            i += 1; continue

        if re.match(r"^[-*_]{3,}$", line.strip()):
            close_lists(); out.append("<hr>"); i += 1; continue

        m = re.match(r"^\s*[-*+] (.+)$", line)
        if m:
            if not in_ul: close_lists(); out.append("<ul>"); in_ul = True
            out.append(f"<li>{inline(m.group(1))}</li>")
            i += 1; continue

        m = re.match(r"^\s*\d+\. (.+)$", line)
        if m:
            if not in_ol: close_lists(); out.append("<ol>"); in_ol = True
            out.append(f"<li>{inline(m.group(1))}</li>")
            i += 1; continue

        m = re.match(r"^> (.+)$", line)
        if m:
            if not in_quote: close_lists(); out.append("<blockquote>"); in_quote = True
            out.append(f"<p>{inline(m.group(1))}</p>")
            i += 1; continue

        if line.strip().startswith("```"):
            close_lists()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i]); i += 1
            i += 1
            escaped = "\n".join(code_lines).replace("&", "&amp;").replace("<", "&lt;")
            out.append(f"<pre><code>{escaped}</code></pre>")
            continue

        if line.strip() == "":
            close_lists(); i += 1; continue

        close_lists()
        out.append(f"<p>{inline(line)}</p>")
        i += 1

    close_lists()
    body = "\n".join(out)

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
  body {{ font-family: Segoe UI, Arial, sans-serif; max-width: 840px;
          margin: 2em auto; padding: 0 1em; color: #1a1a1a; line-height: 1.6; }}
  h1,h2,h3,h4,h5,h6 {{ color: #2a2a2a; }}
  code {{ background:#f0f0f0; padding:2px 5px; border-radius:4px; font-family:Consolas,monospace; }}
  pre {{ background:#f0f0f0; padding:12px; border-radius:6px; overflow-x:auto; }}
  pre code {{ background:none; padding:0; }}
  blockquote {{ border-left:3px solid #ccc; margin-left:0; padding-left:1em; color:#555; }}
  table {{ border-collapse:collapse; width:100%; margin:1em 0; }}
  th, td {{ border:1px solid #ccc; padding:6px 10px; text-align:left; }}
  th {{ background:#f0f0f0; }}
  a {{ color:#6366f1; }}
  hr {{ border:none; border-top:1px solid #ccc; }}
  @media print {{ body {{ margin: 0; max-width: 100%; }} }}
</style>
<script>window.onload = function() {{ window.print(); }}</script>
</head><body>
{body}
</body></html>"""


# ── Tooltip ─────────────────────────────────────────────────────────────────
class Tooltip:
    """Lightweight hover tooltip for any widget."""
    _DELAY = 450  # ms

    def __init__(self, widget, text, get_theme=None):
        self.widget = widget
        self.text = text
        self.get_theme = get_theme  # callable returning current theme dict
        self._after_id = None
        self._win = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self._after_id = self.widget.after(self._DELAY, self._show)

    def _cancel(self):
        if self._after_id:
            self.widget.after_cancel(self._after_id)
            self._after_id = None

    def _show(self):
        if self._win or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except tk.TclError:
            return
        T = self.get_theme() if self.get_theme else {
            "bg2": "#2a2a2e", "fg": "#e8e8ea", "border": "#3a3a3e"}
        self._win = tk.Toplevel(self.widget)
        self._win.wm_overrideredirect(True)
        self._win.wm_attributes("-topmost", True)
        frame = tk.Frame(self._win, bg=T["border"], bd=0)
        frame.pack()
        lbl = tk.Label(frame, text=self.text, bg=T["bg2"], fg=T["fg"],
                        font=("Segoe UI", 8), padx=7, pady=3, justify="left")
        lbl.pack(padx=1, pady=1)
        self._win.update_idletasks()
        w = self._win.winfo_width()
        sw = self.widget.winfo_screenwidth()
        if x + w > sw:
            x = sw - w - 4
        self._win.wm_geometry(f"+{x - w // 2}+{y}")

    def _hide(self, _event=None):
        self._cancel()
        if self._win:
            self._win.destroy()
            self._win = None

    def set_text(self, text):
        self.text = text


def _add_tooltip(widget, text, get_theme=None):
    return Tooltip(widget, text, get_theme)


def _btn_style(T, variant="normal"):
    base = dict(relief="flat", bd=0, cursor="hand2", font=("Segoe UI", 9))
    if variant == "accent":
        return {**base, "bg": T["accent"], "fg": "#ffffff",
                "activebackground": T["accent2"], "activeforeground": "#ffffff"}
    if variant == "ghost":
        return {**base, "bg": T["bg2"], "fg": T["fg"],
                "activebackground": T["bg3"], "activeforeground": T["fg"]}
    return {**base, "bg": T["bg3"], "fg": T["fg"],
            "activebackground": T["bg4"], "activeforeground": T["fg"]}

# ── Custom Toggle widget ──────────────────────────────────────────────────────
class Toggle(tk.Canvas):
    W, H = 38, 22
    def __init__(self, master, T, variable, command=None, **kw):
        super().__init__(master, width=self.W, height=self.H,
                         bg=T["bg"], highlightthickness=0, **kw)
        self.T = T; self.var = variable; self._cmd = command
        self.bind("<Button-1>", self._click)
        self.var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _draw(self):
        T = self.T; on = bool(self.var.get()); self.delete("all")
        track = T["accent"] if on else T["bg3"]
        r = self.H // 2
        self.create_oval(0, 0, self.H, self.H, fill=track, outline="")
        self.create_oval(self.W-self.H, 0, self.W, self.H, fill=track, outline="")
        self.create_rectangle(r, 0, self.W-r, self.H, fill=track, outline="")
        pad = 3
        x = self.W - self.H + pad if on else pad
        self.create_oval(x, pad, x+self.H-pad*2, self.H-pad, fill="#ffffff", outline="")

    def _click(self, _=None):
        self.var.set(not self.var.get())
        if self._cmd: self._cmd()

# ── Custom RadioDot widget ────────────────────────────────────────────────────
class RadioDot(tk.Canvas):
    SIZE = 18
    def __init__(self, master, T, variable, value, command=None, **kw):
        super().__init__(master, width=self.SIZE, height=self.SIZE,
                         bg=T["bg"], highlightthickness=0, **kw)
        self.T = T; self.var = variable; self.val = value; self._cmd = command
        self.bind("<Button-1>", self._click)
        self.var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _draw(self):
        T = self.T; s = self.SIZE
        sel = (str(self.var.get()) == str(self.val))
        self.delete("all")
        self.create_oval(1, 1, s-1, s-1,
                         outline=T["accent"] if sel else T["fg3"], width=2, fill=T["bg"])
        if sel:
            p = 5
            self.create_oval(p, p, s-p, s-p, fill=T["accent"], outline="")

    def _click(self, _=None):
        self.var.set(self.val)
        if self._cmd: self._cmd()

# ── In-app overlay panel base ─────────────────────────────────────────────────
class OverlayPanel(tk.Frame):
    """Slides in from the right edge of the editor_frame — no Toplevel."""

    def __init__(self, app, **kw):
        panel_width = kw.pop("width", 320)
        T = app.T
        super().__init__(app.editor_frame, bg=T["overlay"],
                         bd=0, highlightthickness=1,
                         highlightbackground=T["border"])
        self.app = app
        self._panel_w = int(panel_width)   # NOT self._w — that's tkinter's internal widget path
        self.after(0, self._place)

    def _place(self):
        self.place(relx=1.0, rely=0.0, anchor="ne",
                   relheight=1.0, width=self._panel_w)
        self.lift()

    def close(self):
        self.place_forget()
        self.destroy()
        if self.app.tabs and 0 <= self.app.cur < len(self.app.tabs):
            self.app.tabs[self.app.cur].text.focus_set()

    def _hdr(self, title):
        T = self.app.T
        bar = tk.Frame(self, bg=T["bg2"])
        bar.pack(fill="x")
        tk.Label(bar, text=title, bg=T["bg2"], fg=T["fg"],
                 font=("Segoe UI", 10, "bold"), padx=14, pady=8).pack(side="left")
        tk.Button(bar, text="✕", command=self.close,
                  bg=T["bg2"], fg=T["fg2"], relief="flat", bd=0,
                  font=("Segoe UI", 10), cursor="hand2",
                  activebackground=T["bg3"], activeforeground=T["fg"],
                  padx=8, pady=4).pack(side="right")
        tk.Frame(self, height=1, bg=T["border"]).pack(fill="x")
        return bar

    def _entry(self, parent, placeholder=""):
        T = self.app.T
        e = tk.Entry(parent, bg=T["bg3"], fg=T["fg"],
                     insertbackground=T["fg"], relief="flat",
                     font=("Segoe UI", 10), bd=0,
                     highlightthickness=1,
                     highlightcolor=T["accent"],
                     highlightbackground=T["border"])
        return e

    def _btn(self, parent, text, cmd, variant="normal", **kw):
        T = self.app.T
        return tk.Button(parent, text=text, command=cmd,
                         padx=12, pady=5, **_btn_style(T, variant), **kw)

    def _label(self, parent, text, size=9, color=None):
        T = self.app.T
        return tk.Label(parent, text=text, bg=self["bg"],
                        fg=color or T["fg2"],
                        font=("Segoe UI", size))


# ─────────────────────────────────────────────────────────────────────────────
class Tab:
    def __init__(self, path=None):
        self.path         = path
        self.modified     = False
        self.encoding     = "utf-8"
        self.lineend      = "lf"
        self.frame        = None
        self.text         = None
        self.scroll       = None
        self.mode_bar     = None
        self.md_pending   = False
        self.is_md        = False
        self.preview_mode = False
        self.table_widgets = []   # embedded table-preview frames, cleared each render
        self.linenos       = None  # line-number gutter widget, if enabled
        self.gutter        = None  # alias used by _apply_line_numbers

# ─────────────────────────────────────────────────────────────────────────────
_AppBase = TkinterDnD.Tk if DND_OK else tk.Tk

class App(_AppBase):
    def __init__(self):
        super().__init__()
        self.cfg         = load_cfg()
        self.tabs        = []
        self.cur         = -1
        self._dict_win   = None
        self._spell      = None
        self._overlay    = None

        self.title(APP_NAME)
        self.minsize(480, 340)
        self._restore_geometry()

        self._resolve_theme()
        self._init_spell()
        self._build_ui()
        self._bind_keys()
        self._setup_dnd()
        self._restore_session()

        if not self.tabs:
            self.new_tab()

        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self._schedule_autosave()

    # ── Overlay management ────────────────────────────────────────────────────
    def _open_overlay(self, panel_cls, *, width=320, **kwargs):
        """Close any existing overlay then open the new one."""
        if self._overlay and self._overlay.winfo_exists():
            self._overlay.close()
        self._overlay = panel_cls(self, width=width, **kwargs)

    def _close_overlay(self):
        if self._overlay and self._overlay.winfo_exists():
            self._overlay.close()
        self._overlay = None

    # ── Geometry ──────────────────────────────────────────────────────────────
    def _restore_geometry(self):
        geo = self.cfg.get("win_geometry") or "960x640"
        x, y = self.cfg.get("win_x"), self.cfg.get("win_y")
        try:
            if x is not None and y is not None:
                self.geometry(f"{geo}+{x}+{y}")
            else:
                self.geometry(geo)
        except tk.TclError:
            self.geometry("960x640")


    def _resolve_theme(self):
        t = self.cfg["theme"]
        self.T = DARK if t == "dark" else LIGHT if t == "light" \
            else (DARK if detect_system_dark() else LIGHT)

    def _apply_theme(self):
        T = self.T
        self.configure(bg=T["bg"])
        self.toolbar.configure(bg=T["bg2"])
        self.tab_bar.configure(bg=T["bg3"])
        self.status.configure(bg=T["bg2"], fg=T["fg2"])
        self._rebuild_toolbar_buttons()
        for tab in self.tabs:
            self._style_text(tab)
            self._setup_md_tags(tab)
            if tab.is_md:
                self._build_mode_bar(tab)
                if tab.preview_mode:
                    self._render_md_preview(tab)
        self._refresh_tabs()
        self.option_add("*Menu.background",       T["bg2"])
        self.option_add("*Menu.foreground",       T["fg"])
        self.option_add("*Menu.activeBackground", T["accent"])

    # ── Spell ─────────────────────────────────────────────────────────────────
    def _init_spell(self):
        self._spell = _SC() if (SPELL_OK and self.cfg.get("spell_check")) else None
        if self._spell:
            custom = self.cfg.get("custom_dict") or []
            if custom:
                self._spell.word_frequency.load_words(custom)

    def _add_to_dictionary(self, word, tab):
        if not word:
            return
        lw = word.lower()
        custom = self.cfg.setdefault("custom_dict", [])
        if lw not in custom:
            custom.append(lw)
            save_cfg(self.cfg)
        if self._spell:
            self._spell.word_frequency.load_words([lw])
        self._spell_check(tab)

    # ── UI ────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        T = self.T
        self.configure(bg=T["bg"])
        self._build_menubar()

        self.toolbar = tk.Frame(self, bg=T["bg2"], height=36)
        self.toolbar.pack(fill="x")
        self._build_toolbar()

        self.tab_bar = tk.Frame(self, bg=T["bg3"], height=32)
        self.tab_bar.pack(fill="x")

        self.status_text = tk.StringVar(value="Ln 1, Col 1  |  0 chars  |  UTF-8  |  LF")
        self.status = tk.Label(self, textvariable=self.status_text,
                               anchor="w", padx=10, font=("Segoe UI", 9),
                               bg=T["bg2"], fg=T["fg2"], height=1)
        if self.cfg["status_bar"]:
            self.status.pack(fill="x", side="bottom")

        self.editor_frame = tk.Frame(self, bg=T["bg"])
        self.editor_frame.pack(fill="both", expand=True)

    def _build_menubar(self):
        T = self.T
        self.option_add("*Menu.background",       T["bg2"])
        self.option_add("*Menu.foreground",       T["fg"])
        self.option_add("*Menu.activeBackground", T["accent"])
        self.option_add("*Menu.activeForeground", "#ffffff")
        self.option_add("*Menu.relief",           "flat")

        mb = tk.Menu(self, tearoff=0, bg=T["bg2"], fg=T["fg"])
        self.config(menu=mb)

        fm = tk.Menu(mb, tearoff=0)
        mb.add_cascade(label="File", menu=fm)
        fm.add_command(label="New tab",          accelerator="Ctrl+N",       command=self.new_tab)
        fm.add_command(label="New window",       accelerator="Ctrl+Shift+N", command=self.new_window)
        fm.add_command(label="New Markdown tab",                              command=lambda: self.new_tab(md=True))
        fm.add_separator()
        fm.add_command(label="Open",             accelerator="Ctrl+O",       command=self.open_file)
        self.recent_menu = tk.Menu(fm, tearoff=0)
        fm.add_cascade(label="Recent",           menu=self.recent_menu)
        self._refresh_recent_menu()
        fm.add_separator()
        fm.add_command(label="Save",             accelerator="Ctrl+S",       command=self.save)
        fm.add_command(label="Save as",          accelerator="Ctrl+Shift+S", command=self.save_as)
        fm.add_command(label="Save all",         accelerator="Ctrl+Alt+S",   command=self.save_all)
        fm.add_separator()
        fm.add_command(label="Page setup",                                    command=self.page_setup)
        fm.add_command(label="Print",            accelerator="Ctrl+P",       command=self._print)
        fm.add_separator()
        fm.add_command(label="Close tab",        accelerator="Ctrl+W",       command=self.close_tab)
        fm.add_command(label="Exit",                                          command=self.quit_app)

        em = tk.Menu(mb, tearoff=0)
        mb.add_cascade(label="Edit", menu=em)
        em.add_command(label="Undo",             accelerator="Ctrl+Z",       command=self._undo)
        em.add_separator()
        em.add_command(label="Cut",              accelerator="Ctrl+X",       command=self._cut)
        em.add_command(label="Copy",             accelerator="Ctrl+C",       command=self._copy)
        em.add_command(label="Paste",            accelerator="Ctrl+V",       command=self._paste)
        em.add_command(label="Delete",           accelerator="Del",          command=self._delete)
        em.add_separator()
        em.add_command(label="Clear formatting", accelerator="Ctrl+Shift+X", command=self._clear_fmt)
        em.add_command(label="Define word",      accelerator="Ctrl+E",       command=self.define_word)
        em.add_separator()
        em.add_command(label="Find",             accelerator="Ctrl+F",       command=self.find_dialog)
        em.add_command(label="Find next",        accelerator="F3",           command=self.find_next)
        em.add_command(label="Find previous",    accelerator="Shift+F3",     command=self.find_prev)
        em.add_command(label="Replace",          accelerator="Ctrl+H",       command=self.replace_dialog)
        em.add_command(label="Go to",            accelerator="Ctrl+G",       command=self.goto_dialog)
        em.add_separator()
        em.add_command(label="Select all",       accelerator="Ctrl+A",       command=self._select_all)
        em.add_command(label="Time/Date",        accelerator="F5",           command=self._insert_datetime)
        em.add_separator()
        em.add_command(label="Font",                                          command=self.font_dialog)

        vm = tk.Menu(mb, tearoff=0)
        mb.add_cascade(label="View", menu=vm)
        zoom_m = tk.Menu(vm, tearoff=0)
        vm.add_cascade(label="Zoom", menu=zoom_m)
        zoom_m.add_command(label="Zoom in",              accelerator="Ctrl++", command=self.zoom_in)
        zoom_m.add_command(label="Zoom out",             accelerator="Ctrl+-", command=self.zoom_out)
        zoom_m.add_command(label="Restore default zoom", accelerator="Ctrl+0", command=self.zoom_reset)
        self._sb_var = tk.BooleanVar(value=self.cfg["status_bar"])
        vm.add_checkbutton(label="Status bar", variable=self._sb_var, command=self._toggle_status)
        self._ww_var = tk.BooleanVar(value=self.cfg["word_wrap"])
        vm.add_checkbutton(label="Word wrap",  variable=self._ww_var, command=self._toggle_wrap)
        self._ln_var = tk.BooleanVar(value=self.cfg.get("line_numbers", False))
        vm.add_checkbutton(label="Line numbers", variable=self._ln_var, command=self._toggle_line_numbers)
        vm.add_separator()
        vm.add_command(label="Distraction-free mode", accelerator="F11", command=self._distraction_free)

        tm = tk.Menu(mb, tearoff=0)
        mb.add_cascade(label="Tools", menu=tm)
        tm.add_command(label="Word & character count",   command=self._word_char_count)
        tm.add_command(label="Export as HTML",           command=self.export_html)
        tm.add_separator()
        tm.add_command(label="Settings",                 command=self.settings_dialog)
        tm.add_separator()
        tm.add_command(label="Install notepad hijack",   command=self._install_hijack)
        tm.add_command(label="Remove notepad hijack",    command=self._remove_hijack)

    def _build_toolbar(self):
        self._rebuild_toolbar_buttons()

    def _rebuild_toolbar_buttons(self):
        T = self.T
        for w in self.toolbar.winfo_children():
            w.destroy()

        def tbtn(text, cmd, bold=False, tip=None):
            # FIX: build style dict first, then override font for bold variant
            # so we never pass font= twice to tk.Button()
            style = dict(**_btn_style(T, "ghost"))
            if bold:
                style["font"] = ("Segoe UI", 9, "bold")
            b = tk.Button(self.toolbar, text=text, command=cmd,
                          padx=8, pady=4, **style)
            b.pack(side="left", padx=1, pady=4)
            if tip:
                _add_tooltip(b, tip, lambda: self.T)
            return b

        def sep():
            tk.Frame(self.toolbar, width=1, bg=T["border"]).pack(
                side="left", fill="y", pady=6, padx=3)

        self._h_var = tk.StringVar(value="Body")
        hm = tk.OptionMenu(self.toolbar, self._h_var,
                           "Body","H1","H2","H3","H4","H5","H6",
                           command=self._insert_heading)
        hm.configure(bg=T["bg2"], fg=T["fg"], relief="flat",
                     highlightthickness=0, font=("Segoe UI", 9),
                     activebackground=T["bg3"], bd=0)
        hm["menu"].configure(bg=T["bg2"], fg=T["fg"])
        hm.pack(side="left", padx=2, pady=4)
        _add_tooltip(hm, "Heading style", lambda: self.T)

        self._lst_var = tk.StringVar(value="≡ List")
        lm = tk.OptionMenu(self.toolbar, self._lst_var,
                           "Bulleted list", "Numbered list",
                           command=self._insert_list)
        lm.configure(bg=T["bg2"], fg=T["fg"], relief="flat",
                     highlightthickness=0, font=("Segoe UI", 9),
                     activebackground=T["bg3"], bd=0)
        lm["menu"].configure(bg=T["bg2"], fg=T["fg"])
        lm.pack(side="left", padx=2, pady=4)
        _add_tooltip(lm, "Insert list", lambda: self.T)

        sep()
        tbtn("B",  self._fmt_bold,   bold=True, tip="Bold (Ctrl+B)")
        tbtn("I",  self._fmt_italic,             tip="Italic (Ctrl+I)")
        tbtn("S̶",  self._fmt_strike,             tip="Strikethrough")
        tbtn("🔗", self._fmt_link,                tip="Insert link")
        sep()
        tbtn("⊞",  self._table_picker,           tip="Insert table")
        sep()
        tbtn("Aᴬ", self.font_dialog,              tip="Font settings")
        sep()
        tbtn("🔍", self.find_dialog,               tip="Find & replace (Ctrl+F)")
        tbtn("⚙", self.settings_dialog,           tip="Settings")
        sep()
        self._ww_btn = tbtn("⇔", self._toggle_wrap, tip="Toggle word wrap")
        tbtn("⛶", self._distraction_free,         tip="Distraction-free mode (F11)")

    # ── Tab management ────────────────────────────────────────────────────────
    def new_tab(self, path=None, content="", md=False):
        T = self.T
        tab = Tab(path)
        tab.is_md = md or bool(path and str(path).endswith(".md"))

        frame = tk.Frame(self.editor_frame, bg=T["bg"])
        mode_bar = tk.Frame(frame, bg=T["bg2"], height=32)
        tab.mode_bar = mode_bar

        editor_area = tk.Frame(frame, bg=T["bg"])
        editor_area.pack(fill="both", expand=True)

        scroll = tk.Scrollbar(editor_area, bg=T["bg3"], troughcolor=T["bg2"],
                              activebackground=T["bg4"], relief="flat", width=10)
        text = tk.Text(editor_area, yscrollcommand=scroll.set,
                       wrap="word" if self.cfg["word_wrap"] else "none",
                       undo=True, autoseparators=True, maxundo=-1,
                       font=(self.cfg["font_family"], self._zoom_size()),
                       relief="flat", bd=0, insertwidth=2,
                       selectbackground=T["sel"], selectforeground=T["fg"],
                       bg=T["bg"], fg=T["fg"], insertbackground=T["fg"],
                       padx=14, pady=10, spacing1=2, spacing3=2)
        scroll.config(command=text.yview)
        scroll.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)

        tab.frame  = frame
        tab.text   = text
        tab.scroll = scroll

        self._setup_md_tags(tab)

        if content:
            text.insert("1.0", content)
            text.edit_reset()

        if tab.is_md:
            self._build_mode_bar(tab)
            mode_bar.pack(fill="x", before=editor_area)
            default_preview = (self.cfg.get("md_default_view") == "rendered")
            tab.preview_mode = default_preview
            if default_preview:
                self._render_md_preview(tab)

        text.bind("<<Modified>>",    lambda e, t=tab: self._on_modified(t))
        text.bind("<KeyRelease>",    lambda e, t=tab: self._on_key(t))
        text.bind("<ButtonRelease>", lambda e, t=tab: self._update_status(t))
        text.bind("<MouseWheel>",    lambda e, t=tab: self.after(10, lambda: self._update_gutter(t)))
        text.bind("<Control-e>",     lambda e: self.define_word())
        text.bind("<Escape>",        lambda e: self._close_overlay())
        text.bind("<Button-3>",      lambda e, t=tab: self._show_context_menu(e, t))

        self.tabs.append(tab)
        self._switch_tab(len(self.tabs)-1)
        self._refresh_tabs()
        self._apply_line_numbers(tab)
        if tab.path and tab.path.suffix.lower() in CODE_EXTS:
            self.after(50, lambda: self._highlight_code(tab))
        return tab

    def _build_mode_bar(self, tab):
        T = self.T
        for w in tab.mode_bar.winfo_children():
            w.destroy()
        tab.mode_bar.configure(bg=T["bg2"])

        wrap = tk.Frame(tab.mode_bar, bg=T["bg2"])
        wrap.pack(side="left", padx=10, pady=4)

        def seg(text, active, cmd):
            b = tk.Button(wrap, text=text, command=cmd,
                          font=("Segoe UI", 9, "bold" if active else "normal"),
                          bg=T["accent"] if active else T["bg3"],
                          fg="#ffffff" if active else T["fg2"],
                          relief="flat", bd=0, padx=14, pady=3, cursor="hand2",
                          activebackground=T["accent2"] if active else T["bg4"],
                          activeforeground="#ffffff")
            b.pack(side="left")
            return b

        seg("Edit",    not tab.preview_mode, lambda: self._set_md_mode(tab, False))
        tk.Frame(wrap, width=1, bg=T["border"]).pack(side="left", fill="y", pady=1)
        seg("Preview", tab.preview_mode,     lambda: self._set_md_mode(tab, True))

    def _set_md_mode(self, tab, preview):
        if tab.preview_mode == preview:
            return
        tab.preview_mode = preview
        if preview:
            self._render_md_preview(tab)
        else:
            self._render_md_source(tab)
        self._build_mode_bar(tab)

    def _render_md_preview(self, tab):
        # Clear any previously embedded table widgets before re-rendering
        for w in tab.table_widgets:
            try: w.destroy()
            except Exception: pass
        tab.table_widgets = []

        tab.text.tag_remove("md_hide", "1.0", "end")
        self._highlight_md(tab)
        content = tab.text.get("1.0", "end-1c")

        for pat in [r"^#{1,6} ", r"\*\*(?=[^*])", r"(?<=[^*])\*\*",
                    r"(?<!\*)\*(?!\*)", r"~~", r"`"]:
            for m in re.finditer(pat, content, re.MULTILINE):
                sl = content[:m.start()].count("\n") + 1
                sc = m.start() - (content[:m.start()].rfind("\n") + 1)
                el = content[:m.end()].count("\n") + 1
                ec = m.end() - (content[:m.end()].rfind("\n") + 1)
                tab.text.tag_add("md_hide", f"{sl}.{sc}", f"{el}.{ec}")
        tab.text.tag_configure("md_hide", elide=True)

        self._render_md_tables(tab, content)

    def _render_md_tables(self, tab, content):
        """Find GFM-style pipe tables and embed an actual rendered grid widget
        right after the (elided) raw markdown, instead of leaving raw pipes/dashes
        as plain hidden text. This is read-only -- edit the raw markdown to change
        the table; switch to Edit mode for that."""
        T = self.T
        lines = content.split("\n")

        # First pass: find all table blocks (start_line, end_line, header, rows)
        blocks = []
        line_no = 0
        while line_no < len(lines):
            line = lines[line_no]
            is_row = line.strip().startswith("|") and line.strip().endswith("|")
            is_sep = (line_no + 1 < len(lines) and
                      re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$",
                               lines[line_no + 1]))
            if is_row and is_sep:
                start_line = line_no
                header_cells = [c.strip() for c in line.strip().strip("|").split("|")]
                row_data = []
                j = line_no + 2
                while j < len(lines) and lines[j].strip().startswith("|") and lines[j].strip().endswith("|"):
                    row_data.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                    j += 1
                blocks.append((start_line, j, header_cells, row_data))
                line_no = j
            else:
                line_no += 1

        # Second pass: insert embedded widgets in REVERSE order so earlier
        # insertions don't shift the line numbers of blocks still to be handled
        for start_line, end_line, header_cells, row_data in reversed(blocks):
            tab.text.tag_add("md_hide", f"{start_line+1}.0", f"{end_line+1}.0")

            grid = tk.Frame(tab.text, bg=T["border"], padx=1, pady=1)
            ncols = len(header_cells)
            for c, htext in enumerate(header_cells):
                tk.Label(grid, text=htext, bg=T["bg3"], fg=T["fg"],
                         font=("Segoe UI", 9, "bold"), padx=10, pady=5,
                         anchor="w", justify="left").grid(row=0, column=c, sticky="nsew")
            for r, row in enumerate(row_data, start=1):
                cells = row + [""] * (ncols - len(row))
                for c in range(ncols):
                    tk.Label(grid, text=cells[c], bg=T["bg"], fg=T["fg2"],
                             font=("Segoe UI", 9), padx=10, pady=5,
                             anchor="w", justify="left").grid(row=r, column=c, sticky="nsew")
            for c in range(ncols):
                grid.grid_columnconfigure(c, weight=1)

            tab.text.window_create(f"{end_line+1}.0", window=grid, padx=4, pady=6)
            tab.table_widgets.append(grid)

    def _render_md_source(self, tab):
        for w in tab.table_widgets:
            try: w.destroy()
            except Exception: pass
        tab.table_widgets = []
        tab.text.tag_remove("md_hide", "1.0", "end")
        self._highlight_md(tab)

    def _style_text(self, tab):
        T = self.T
        tab.text.configure(bg=T["bg"], fg=T["fg"], insertbackground=T["fg"],
                           selectbackground=T["sel"], selectforeground=T["fg"],
                           font=(self.cfg["font_family"], self._zoom_size()))
        tab.scroll.configure(bg=T["bg3"], troughcolor=T["bg2"],
                             activebackground=T["bg4"])

    def _setup_md_tags(self, tab):
        T = self.T; sz = self._zoom_size(); ff = self.cfg["font_family"]
        tab.text.tag_configure("md_h1",     font=(ff, sz+8, "bold"),  foreground="#4ec9b0")
        tab.text.tag_configure("md_h2",     font=(ff, sz+5, "bold"),  foreground="#4ec9b0")
        tab.text.tag_configure("md_h3",     font=(ff, sz+2, "bold"),  foreground="#4ec9b0")
        tab.text.tag_configure("md_bold",   font=(ff, sz, "bold"))
        tab.text.tag_configure("md_italic", font=(ff, sz, "italic"))
        tab.text.tag_configure("md_strike", overstrike=True)
        tab.text.tag_configure("md_code",   font=("Consolas", sz),
                               foreground="#ce9178", background=T["bg3"])
        tab.text.tag_configure("md_link",   foreground=T["accent"], underline=True)
        tab.text.tag_configure("md_ul",     foreground="#c586c0")
        tab.text.tag_configure("md_ol",     foreground="#c586c0")
        tab.text.tag_configure("md_quote",  foreground=T["fg2"], lmargin1=16, lmargin2=16)
        tab.text.tag_configure("md_hr",     foreground=T["fg2"])
        tab.text.tag_configure("md_fence",  foreground="#ce9178")
        tab.text.tag_configure("find_hl",   background="#7c3aed", foreground="#ffffff")
        tab.text.tag_configure("spell_err", underline=True, foreground=T["err"])

    def _switch_tab(self, idx):
        if 0 <= self.cur < len(self.tabs):
            self.tabs[self.cur].frame.pack_forget()
        self.cur = idx
        if 0 <= idx < len(self.tabs):
            self.tabs[idx].frame.pack(fill="both", expand=True)
            self.tabs[idx].text.focus_set()
            self._update_status(self.tabs[idx])
            self._highlight_md(self.tabs[idx])
            self._update_title()
        self._refresh_tabs()

    def _show_tab_context_menu(self, event, idx):
        T = self.T
        m = tk.Menu(self, tearoff=0, bg=T["bg2"], fg=T["fg"],
                    activebackground=T["accent"], activeforeground="#ffffff",
                    relief="flat", bd=1)
        tab = self.tabs[idx]
        name = tab.path.name if tab.path else "Untitled"
        m.add_command(label=f"Close tab",
                      command=lambda: self.close_tab(idx))
        m.add_command(label="Close others",
                      command=lambda: self._close_others(idx))
        m.add_command(label="Close all",    command=self._close_all)
        m.add_separator()
        m.add_command(label="Copy path",
                      state="normal" if tab.path else "disabled",
                      command=lambda: (self.clipboard_clear(),
                                       self.clipboard_append(str(tab.path))))
        m.add_command(label="Open in File Explorer",
                      state="normal" if tab.path else "disabled",
                      command=lambda: subprocess.Popen(
                          ["explorer", "/select,", str(tab.path)]))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _close_others(self, keep_idx):
        for i in range(len(self.tabs)-1, -1, -1):
            if i != keep_idx:
                self.close_tab(i)
                if keep_idx > i:
                    keep_idx -= 1

    def _close_all(self):
        for i in range(len(self.tabs)-1, -1, -1):
            self.close_tab(i)

    def _refresh_tabs(self):
        T = self.T
        for w in self.tab_bar.winfo_children():
            w.destroy()
        for i, tab in enumerate(self.tabs):
            name   = (tab.path.name if tab.path else "Untitled")
            dot    = " ●" if tab.modified else ""
            active = (i == self.cur)
            bg     = T["tab_active"] if active else T["tab_inactive"]
            frm    = tk.Frame(self.tab_bar, bg=bg)
            frm.pack(side="left")
            fg = T["unsaved"] if tab.modified else (T["fg"] if active else T["fg2"])
            lbl = tk.Label(frm, text=name+dot, bg=bg, fg=fg,
                           padx=12, pady=5, font=("Segoe UI", 9), cursor="hand2")
            lbl.pack(side="left")
            lbl.bind("<Button-1>",       lambda e, idx=i: self._switch_tab(idx))
            lbl.bind("<ButtonPress-1>",  lambda e, idx=i: self._start_tab_drag(e, idx))
            lbl.bind("<B1-Motion>",      lambda e, idx=i: self._do_tab_drag(e, idx))
            lbl.bind("<ButtonRelease-1>",lambda e: self._end_tab_drag(e))
            lbl.bind("<Button-3>",       lambda e, idx=i: self._show_tab_context_menu(e, idx))
            frm.bind("<Button-3>",       lambda e, idx=i: self._show_tab_context_menu(e, idx))
            tk.Button(frm, text="×", bg=bg, fg=T["fg3"], relief="flat",
                      font=("Segoe UI", 10), bd=0, padx=4, cursor="hand2",
                      activebackground=T["bg4"], activeforeground=T["fg"],
                      command=lambda idx=i: self.close_tab(idx)).pack(side="left")
            if active:
                tk.Frame(frm, height=2, bg=T["accent"]).pack(fill="x", side="bottom")

        tk.Button(self.tab_bar, text="  +  ", bg=T["bg3"], fg=T["fg2"],
                  relief="flat", bd=0, font=("Segoe UI", 10), cursor="hand2",
                  activebackground=T["bg4"], activeforeground=T["fg"],
                  command=self.new_tab).pack(side="left", pady=5, padx=2)

    def close_tab(self, idx=None):
        if idx is None: idx = self.cur
        if idx < 0 or idx >= len(self.tabs): return
        tab = self.tabs[idx]
        if tab.modified:
            name = tab.path.name if tab.path else "Untitled"
            r = messagebox.askyesnocancel("Unsaved changes", f"Save changes to {name}?")
            if r is None: return
            if r: self.save(idx)
        tab.frame.destroy()
        self.tabs.pop(idx)
        if not self.tabs:
            self.new_tab(); return
        self.cur = min(idx, len(self.tabs)-1)
        self._switch_tab(self.cur)

    # ── File ops ──────────────────────────────────────────────────────────────
    def open_file(self, path=None):
        if not path:
            path = filedialog.askopenfilename(
                filetypes=[("Text files","*.txt"),("Markdown","*.md"),("All files","*.*")])
        if not path: return
        path = Path(path)
        for i, tab in enumerate(self.tabs):
            if tab.path == path:
                self._switch_tab(i); return
        try:
            raw = path.read_bytes()
            encoding = self._detect_encoding(raw)
            content = raw.decode(encoding, errors="replace")
        except Exception:
            content = ""
            encoding = "utf-8"
        self._add_recent(str(path))
        cur_tab = self.tabs[self.cur] if 0 <= self.cur < len(self.tabs) else None
        if self.cfg["open_mode"] == "new_tab" or (cur_tab and (cur_tab.path or cur_tab.modified)):
            self.new_tab(path=path, content=content)
        else:
            tab = self.tabs[self.cur]
            tab.text.delete("1.0","end")
            tab.text.insert("1.0", content)
            tab.path = path; tab.modified = False
            tab.is_md = str(path).endswith(".md"); tab.md_pending = False
            tab.text.edit_reset()
            if tab.is_md:
                self._build_mode_bar(tab)
                tab.mode_bar.pack(fill="x", before=tab.text.master)
                tab.preview_mode = (self.cfg.get("md_default_view") == "rendered")
                if tab.preview_mode: self._render_md_preview(tab)
                else: self._highlight_md(tab)
            else:
                tab.mode_bar.pack_forget()
            self._switch_tab(self.cur)

    def save(self, idx=None):
        if idx is None: idx = self.cur
        if idx < 0 or idx >= len(self.tabs): return
        tab = self.tabs[idx]
        self._maybe_convert_on_save(tab)
        if not tab.path: return self.save_as(idx)
        self._write(tab)

    def save_as(self, idx=None):
        if idx is None: idx = self.cur
        tab = self.tabs[idx]
        self._maybe_convert_on_save(tab)
        default_ext = ".md" if tab.is_md else ".txt"
        ftypes = ([("Markdown","*.md"),("Text files","*.txt"),("All files","*.*")]
                  if tab.is_md else
                  [("Text files","*.txt"),("Markdown","*.md"),("All files","*.*")])
        path = filedialog.asksaveasfilename(defaultextension=default_ext, filetypes=ftypes)
        if not path: return
        tab.path = Path(path)
        if str(path).endswith(".md") and not tab.is_md:
            tab.is_md = True
            self._build_mode_bar(tab)
            tab.mode_bar.pack(fill="x", before=tab.text.master)
            self._highlight_md(tab)
        self._write(tab)

    def save_all(self):
        for i in range(len(self.tabs)):
            self.save(i)

    def _write(self, tab, _from_autosave=False):
        content = tab.text.get("1.0","end-1c")
        if tab.lineend == "crlf": content = content.replace("\n","\r\n")
        tab.path.write_text(content, encoding=tab.encoding)
        tab.modified = False; tab.text.edit_modified(False)
        if not _from_autosave:
            self._add_recent(str(tab.path))
        self._refresh_tabs(); self._update_title()

    def _add_recent(self, path):
        r = self.cfg["recent_files"]
        if path in r: r.remove(path)
        r.insert(0, path)
        self.cfg["recent_files"] = r[:20]
        save_cfg(self.cfg); self._refresh_recent_menu()

    def _refresh_recent_menu(self):
        self.recent_menu.delete(0,"end")
        for p in self.cfg["recent_files"][:10]:
            self.recent_menu.add_command(label=p, command=lambda p=p: self.open_file(p))
        if not self.cfg["recent_files"]:
            self.recent_menu.add_command(label="(empty)", state="disabled")

    # ── Modified / status ─────────────────────────────────────────────────────
    def _on_modified(self, tab):
        if tab.text.edit_modified():
            tab.modified = True
            self._refresh_tabs(); self._update_title()

    def _on_key(self, tab):
        self._update_status(tab); self._highlight_md(tab)
        if tab.path and tab.path.suffix.lower() in CODE_EXTS:
            self.after(300, lambda: self._highlight_code(tab))
        if self._spell and self.cfg.get("spell_check"):
            self.after(400, lambda: self._spell_check(tab))
        if self.cfg.get("autocorrect"):
            self._autocorrect_word(tab)

    def _update_status(self, tab):
        try:
            ln, col = tab.text.index("insert").split(".")
            chars = len(tab.text.get("1.0","end-1c"))
            self.status_text.set(
                f"Ln {ln}, Col {int(col)+1}  |  {chars} chars  |  "
                f"{tab.encoding.upper()}  |  {'CRLF' if tab.lineend=='crlf' else 'LF'}")
        except Exception:
            pass

    def _update_title(self):
        if 0 <= self.cur < len(self.tabs):
            tab  = self.tabs[self.cur]
            name = tab.path.name if tab.path else "Untitled"
            mod  = " ●" if tab.modified else ""
            self.title(f"{name}{mod} - {APP_NAME}")

    def _spell_check(self, tab):
        if not self._spell: return
        tab.text.tag_remove("spell_err","1.0","end")
        content = tab.text.get("1.0","end-1c")
        for m in re.finditer(r"\b[a-zA-Z']+\b", content):
            word = m.group()
            if self._spell.unknown([word]):
                sl = content[:m.start()].count("\n") + 1
                sc = m.start() - (content[:m.start()].rfind("\n") + 1)
                tab.text.tag_add("spell_err", f"{sl}.{sc}", f"{sl}.{sc+len(word)}")

    def _spell_suggestions(self, word, limit=3):
        """Return up to `limit` ranked spelling suggestions for word."""
        if not self._spell or not word:
            return []
        lw = word.lower()
        cands = self._spell.candidates(lw)
        if not cands:
            return []
        cands = [c for c in cands if c != lw]
        cands.sort(key=lambda c: self._spell.word_usage_frequency(c), reverse=True)
        suggestions = cands[:limit]
        # Preserve original capitalization style (e.g. "Teh" -> "The")
        if word[:1].isupper():
            suggestions = [s[:1].upper() + s[1:] for s in suggestions]
        return suggestions

    def _replace_word_at(self, text, start, end, replacement):
        text.delete(start, end)
        text.insert(start, replacement)

    # ── Markdown ──────────────────────────────────────────────────────────────
    def _is_md(self, tab):
        return tab.is_md or bool(tab.path and str(tab.path).endswith(".md"))

    def _highlight_md(self, tab):
        if not self._is_md(tab): return
        t = tab.text
        for tag, _ in MD_PATTERNS: t.tag_remove(tag,"1.0","end")
        content = t.get("1.0","end"); lines = content.split("\n")
        for pat_name, pat in MD_PATTERNS:
            if pat.startswith("^"):
                for i, line in enumerate(lines):
                    m = re.match(pat, line)
                    if m: t.tag_add(pat_name, f"{i+1}.{m.start()}", f"{i+1}.{m.end()}")
            else:
                for m in re.finditer(pat, content, re.MULTILINE):
                    sl = content[:m.start()].count("\n")
                    sc = m.start() - content[:m.start()].rfind("\n") - 1
                    el = content[:m.end()].count("\n")
                    ec = m.end()   - content[:m.end()].rfind("\n") - 1
                    t.tag_add(pat_name, f"{sl+1}.{sc}", f"{el+1}.{ec}")

    def _mark_md_used(self, tab):
        if not self._is_md(tab): tab.md_pending = True

    def _maybe_convert_on_save(self, tab):
        if not tab.md_pending or self._is_md(tab): return
        r = messagebox.askyesno("Convert to Markdown",
            "This file uses Markdown formatting.\n"
            "Save as .md to enable full Markdown support?")
        if r:
            if tab.path: tab.path = tab.path.with_suffix(".md")
            tab.is_md = True; tab.md_pending = False
            self._build_mode_bar(tab)
            tab.mode_bar.pack(fill="x", before=tab.text.master)
            self._highlight_md(tab)
        else:
            tab.md_pending = False

    # ── Toolbar format actions ────────────────────────────────────────────────
    def _get_sel(self):
        tab = self.tabs[self.cur]
        try: return tab.text.get("sel.first","sel.last"), tab
        except tk.TclError: return "", tab

    def _wrap_sel(self, prefix, suffix=None):
        sel, tab = self._get_sel()
        if suffix is None: suffix = prefix
        if sel:
            tab.text.delete("sel.first","sel.last")
            tab.text.insert("insert", prefix+sel+suffix)
        else:
            tab.text.insert("insert", prefix+suffix)
            tab.text.mark_set("insert", f"insert-{len(suffix)}c")
        self._mark_md_used(tab)

    def _fmt_bold(self):   self._wrap_sel("**")
    def _fmt_italic(self): self._wrap_sel("*")
    def _fmt_strike(self): self._wrap_sel("~~")
    def _fmt_link(self):
        sel, tab = self._get_sel()
        tab.text.insert("insert", f"[{sel}](url)")
        self._mark_md_used(tab)

    def _insert_heading(self, val):
        _, tab = self._get_sel()
        if val == "Body": return
        tab.text.insert("insert", "#"*int(val[1]) + " ")
        self._h_var.set("Body")
        self._mark_md_used(tab); self._highlight_md(tab)

    def _insert_list(self, val):
        _, tab = self._get_sel()
        tab.text.insert("insert", "- " if val == "Bulleted list" else "1. ")
        self._lst_var.set("≡ List")
        self._mark_md_used(tab)

    def _table_picker(self):
        self._open_overlay(TablePickerPanel, width=230)

    def _clear_fmt(self):
        sel, tab = self._get_sel()
        if sel:
            clean = re.sub(r"(\*\*|__|\*|_|~~|`|\[|\]\(.*?\))", "", sel)
            tab.text.delete("sel.first","sel.last")
            tab.text.insert("insert", clean)
        for tag, _ in MD_PATTERNS:
            tab.text.tag_remove(tag, "1.0", "end")

    # ── Edit actions ──────────────────────────────────────────────────────────
    def _undo(self):
        try: self.tabs[self.cur].text.edit_undo()
        except: pass
    def _cut(self):
        try: self.tabs[self.cur].text.event_generate("<<Cut>>")
        except: pass
    def _copy(self):
        try: self.tabs[self.cur].text.event_generate("<<Copy>>")
        except: pass
    def _paste(self):
        try: self.tabs[self.cur].text.event_generate("<<Paste>>")
        except: pass
    def _delete(self):
        try: self.tabs[self.cur].text.delete("sel.first","sel.last")
        except: pass
    def _select_all(self):
        self.tabs[self.cur].text.tag_add("sel","1.0","end")
    def _insert_datetime(self):
        self.tabs[self.cur].text.insert("insert",
            datetime.datetime.now().strftime("%I:%M %p %m/%d/%Y"))

    def _show_context_menu(self, event, tab):
        T = self.T
        text = tab.text
        try:
            text.tag_ranges("sel")
            has_sel = bool(text.tag_ranges("sel"))
        except tk.TclError:
            has_sel = False

        # Move the insertion cursor to the click point (so Cut/Copy/Paste/Define
        # act on the right place even if the click didn't land on the selection)
        click_index = text.index(f"@{event.x},{event.y}")
        if not has_sel:
            text.mark_set("insert", click_index)

        word = ""
        try:
            start = text.index(f"{click_index} wordstart")
            end   = text.index(f"{click_index} wordend")
            word  = text.get(start, end).strip()
        except tk.TclError:
            pass

        is_misspelled = False
        if word and self._spell:
            tags_here = text.tag_names(f"{click_index} wordstart")
            is_misspelled = "spell_err" in tags_here

        m = tk.Menu(self, tearoff=0, bg=T["bg2"], fg=T["fg"],
                    activebackground=T["accent"], activeforeground="#ffffff",
                    relief="flat", bd=1)

        if is_misspelled:
            suggestions = self._spell_suggestions(word)
            if suggestions:
                for s in suggestions:
                    m.add_command(
                        label=s,
                        font=("Segoe UI", 9, "bold"),
                        command=lambda s=s, st=start, en=end, t=text:
                            self._replace_word_at(t, st, en, s))
            else:
                m.add_command(label="No suggestions", state="disabled")
            m.add_command(label=f'Add "{word}" to dictionary',
                           command=lambda w=word, t=tab: self._add_to_dictionary(w, t))
            m.add_separator()

        m.add_command(label="Undo", accelerator="Ctrl+Z", command=self._undo)
        m.add_separator()
        m.add_command(label="Cut", accelerator="Ctrl+X", command=self._cut,
                       state="normal" if has_sel else "disabled")
        m.add_command(label="Copy", accelerator="Ctrl+C", command=self._copy,
                       state="normal" if has_sel else "disabled")
        m.add_command(label="Paste", accelerator="Ctrl+V", command=self._paste)
        m.add_command(label="Delete", accelerator="Del", command=self._delete,
                       state="normal" if has_sel else "disabled")
        m.add_separator()
        m.add_command(label="Select all", accelerator="Ctrl+A", command=self._select_all)
        m.add_separator()
        define_label = f'Define "{word}"' if word else "Define word"
        m.add_command(label=define_label, accelerator="Ctrl+E",
                       command=self.define_word,
                       state="normal" if word else "disabled")

        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _print(self):
        tab = self.tabs[self.cur]
        content = tab.text.get("1.0", "end-1c")
        title = tab.path.stem if tab.path else "Untitled"
        try:
            if self._is_md(tab):
                html = markdown_to_html(content, self.T, title=title)
            else:
                escaped = (content.replace("&", "&amp;")
                                   .replace("<", "&lt;").replace(">", "&gt;"))
                html = (
                    "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                    f"<title>{title}</title>"
                    "<style>body{font-family:Consolas,monospace;white-space:pre-wrap;"
                    "max-width:840px;margin:2em auto;padding:0 1em;font-size:14px;}"
                    "@media print{body{margin:0;max-width:100%;}}</style>"
                    "<script>window.onload=function(){window.print();}</script>"
                    f"</head><body>{escaped}</body></html>"
                )
            tmp_dir = Path.home() / ".phosphor_notepad"
            tmp_dir.mkdir(exist_ok=True)
            tmp = tmp_dir / "_print_preview.html"
            tmp.write_text(html, encoding="utf-8")
            os.startfile(str(tmp))
        except OSError as e:
            messagebox.showerror(
                "Print",
                "Couldn't open the print preview.\n\n"
                f"Details: {e}"
            )

    # ── Zoom ──────────────────────────────────────────────────────────────────
    def _zoom_size(self):
        return max(6, int(self.cfg["font_size"] * self.cfg.get("zoom",100) / 100))

    def zoom_in(self):
        self.cfg["zoom"] = min(self.cfg.get("zoom",100)+10, 400); self._apply_zoom()
    def zoom_out(self):
        self.cfg["zoom"] = max(self.cfg.get("zoom",100)-10, 20);  self._apply_zoom()
    def zoom_reset(self):
        self.cfg["zoom"] = 100; self._apply_zoom()

    def _apply_zoom(self):
        sz = self._zoom_size()
        for tab in self.tabs:
            tab.text.configure(font=(self.cfg["font_family"], sz))
            self._setup_md_tags(tab)
        save_cfg(self.cfg)

    # ── View toggles ──────────────────────────────────────────────────────────
    def _toggle_status(self):
        self.cfg["status_bar"] = self._sb_var.get()
        if self.cfg["status_bar"]:
            self.status.pack(fill="x", side="bottom", before=self.editor_frame)
        else:
            self.status.pack_forget()
        save_cfg(self.cfg)

    def _toggle_wrap(self):
        self.cfg["word_wrap"] = self._ww_var.get()
        mode = "word" if self.cfg["word_wrap"] else "none"
        for tab in self.tabs: tab.text.configure(wrap=mode)
        save_cfg(self.cfg)

    # ── Find / Replace / Goto ─────────────────────────────────────────────────
    def find_dialog(self):
        self._open_overlay(FindPanel, replace=False, width=340)
    def replace_dialog(self):
        self._open_overlay(FindPanel, replace=True, width=340)
    def goto_dialog(self):
        self._open_overlay(GotoPanel, width=280)

    def _find_term(self, term, direction=1, wrap=True):
        if not term or self.cur < 0: return
        tab = self.tabs[self.cur]; text = tab.text
        text.tag_remove("find_hl","1.0","end")
        start = text.index("insert")
        if direction == 1:
            pos = text.search(term, f"{start}+1c", "end", nocase=True)
            if not pos and wrap:
                pos = text.search(term, "1.0", "end", nocase=True)
        else:
            pos = text.search(term, "1.0", start, nocase=True, backwards=True)
            if not pos and wrap:
                pos = text.search(term, "1.0", "end", nocase=True, backwards=True)
        if pos:
            end = f"{pos}+{len(term)}c"
            text.tag_add("find_hl", pos, end)
            text.mark_set("insert", end); text.see(pos)
        return pos

    def find_next(self, term=None):
        self._find_term(term or getattr(self,"_last_find",""), 1)
    def find_prev(self, term=None):
        self._find_term(term or getattr(self,"_last_find",""), -1)

    # ── Dictionary ────────────────────────────────────────────────────────────
    def define_word(self):
        sel, tab = self._get_sel()
        word = sel.strip() or self._word_at_cursor(tab)
        if not word: return
        self._open_overlay(DictPanel, word=word, width=360)

    def _word_at_cursor(self, tab):
        try: return tab.text.get("insert wordstart","insert wordend")
        except: return ""

    # ── Page setup ────────────────────────────────────────────────────────────
    def page_setup(self):
        self._open_overlay(PageSetupPanel, width=340)

    # ── Settings / Font ───────────────────────────────────────────────────────
    def settings_dialog(self):
        self._open_overlay(SettingsPanel, width=380)

    def font_dialog(self):
        self._open_overlay(FontPanel, width=360)

    def _exit_df_or_overlay(self):
        if getattr(self, "_df_mode", False):
            self._distraction_free()
        else:
            self._close_overlay()

    # ── Keybindings ───────────────────────────────────────────────────────────
    def _bind_keys(self):
        self.bind("<Control-n>",       lambda e: self.new_tab())
        self.bind("<Control-N>",       lambda e: self.new_window())
        self.bind("<Control-o>",       lambda e: self.open_file())
        self.bind("<Control-s>",       lambda e: self.save())
        self.bind("<Control-S>",       lambda e: self.save_as())
        self.bind("<Control-Alt-s>",   lambda e: self.save_all())
        self.bind("<Control-w>",       lambda e: self.close_tab())
        self.bind("<Control-f>",       lambda e: self.find_dialog())
        self.bind("<Control-h>",       lambda e: self.replace_dialog())
        self.bind("<Control-g>",       lambda e: self.goto_dialog())
        self.bind("<Control-a>",       lambda e: self._select_all())
        self.bind("<F5>",              lambda e: self._insert_datetime())
        self.bind("<F3>",              lambda e: self.find_next())
        self.bind("<Shift-F3>",        lambda e: self.find_prev())
        self.bind("<Control-equal>",   lambda e: self.zoom_in())
        self.bind("<Control-minus>",   lambda e: self.zoom_out())
        self.bind("<Control-0>",       lambda e: self.zoom_reset())
        self.bind("<Control-Tab>",     lambda e: self._next_tab())
        self.bind("<Control-e>",       lambda e: self.define_word())
        self.bind("<Control-Shift-X>", lambda e: self._clear_fmt())
        self.bind("<Control-p>",       lambda e: self._print())
        self.bind("<Control-P>",       lambda e: self._print())
        self.bind("<Escape>",          lambda e: self._close_overlay())
        self.bind("<F11>",             lambda e: self._distraction_free())
        self.bind("<Escape>",          lambda e: self._exit_df_or_overlay())

    def _next_tab(self):
        if self.tabs: self._switch_tab((self.cur+1) % len(self.tabs))

    # ── Session ───────────────────────────────────────────────────────────────
    def _restore_session(self):
        if not self.cfg.get("session_restore"): return
        try:
            sess = json.loads(SESS_PATH.read_text())
            for item in sess.get("tabs",[]):
                p = Path(item["path"]) if item.get("path") else None
                if p and p.exists(): self.open_file(str(p))
        except Exception:
            pass

    def _save_session(self):
        SESS_PATH.write_text(json.dumps({"tabs":[
            {"path": str(t.path) if t.path else None} for t in self.tabs]}))

    def new_window(self):
        subprocess.Popen([sys.executable, __file__],
                         creationflags=0x00000008)

    def quit_app(self):
        for i in range(len(self.tabs)-1, -1, -1):
            tab = self.tabs[i]
            if tab.modified:
                self._switch_tab(i)
                name = tab.path.name if tab.path else "Untitled"
                r = messagebox.askyesnocancel("Unsaved changes", f"Save changes to {name}?")
                if r is None: return
                if r: self.save(i)
        self._save_geometry()
        self._save_session(); save_cfg(self.cfg); self.destroy()

    def _schedule_autosave(self):
        interval_ms = max(5, int(self.cfg.get("autosave_interval", 30))) * 1000
        self.after(interval_ms, self._run_autosave)

    def _run_autosave(self):
        if self.cfg.get("autosave"):
            for tab in self.tabs:
                if tab.modified and tab.path:
                    try:
                        self._write(tab, _from_autosave=True)
                    except Exception:
                        pass
        self._schedule_autosave()

    def _save_geometry(self):
        try:
            self.update_idletasks()
            w = self.winfo_width(); h = self.winfo_height()
            x = self.winfo_x(); y = self.winfo_y()
            self.cfg["win_geometry"] = f"{w}x{h}"
            self.cfg["win_x"] = x
            self.cfg["win_y"] = y
        except Exception:
            pass

    # ── Drag & drop ───────────────────────────────────────────────────────────
    def _setup_dnd(self):
        if not DND_OK: return
        try:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass

    def _on_drop(self, event):
        raw = event.data
        paths = []
        while raw:
            raw = raw.strip()
            if not raw: break
            if raw.startswith("{"):
                end = raw.index("}")
                paths.append(raw[1:end])
                raw = raw[end+1:]
            else:
                parts = raw.split(" ", 1)
                paths.append(parts[0])
                raw = parts[1] if len(parts) > 1 else ""
        for p in paths:
            if os.path.isfile(p):
                self.open_file(p)

    # ── Distraction-free mode ─────────────────────────────────────────────────
    def _distraction_free(self):
        if getattr(self, "_df_mode", False):
            self._df_mode = False
            self.attributes("-fullscreen", False)
            # Pack order matters — editor_frame is the anchor (always last/expanding)
            # Re-pack everything before it in the correct sequence
            self.toolbar.pack(fill="x", before=self.editor_frame)
            self.tab_bar.pack(fill="x", before=self.editor_frame)
            if self.cfg["status_bar"]:
                self.status.pack(fill="x", side="bottom")
            # Re-apply per-tab widgets
            for tab in self.tabs:
                self._apply_line_numbers(tab)
                if tab.is_md:
                    self._build_mode_bar(tab)
                    tab.mode_bar.pack(fill="x", before=tab.text.master)
        else:
            self._df_mode = True
            self.toolbar.pack_forget()
            self.tab_bar.pack_forget()
            self.status.pack_forget()
            self.attributes("-fullscreen", True)

    # ── HTML export ───────────────────────────────────────────────────────────
    def export_html(self):
        if self.cur < 0: return
        tab = self.tabs[self.cur]
        content = tab.text.get("1.0", "end-1c")
        title = tab.path.stem if tab.path else "Untitled"
        html = markdown_to_html(content, self.T, title=title)
        default = (tab.path.with_suffix(".html").name if tab.path else "export.html")
        path = filedialog.asksaveasfilename(
            defaultextension=".html", initialfile=default,
            filetypes=[("HTML files", "*.html"), ("All files", "*.*")])
        if path:
            Path(path).write_text(html, encoding="utf-8")
            messagebox.showinfo("Exported", f"Saved to {path}")

    # ── Word/char count ───────────────────────────────────────────────────────
    def _word_char_count(self):
        if self.cur < 0: return
        tab = self.tabs[self.cur]
        try:
            content = tab.text.get("sel.first", "sel.last")
            scope = "selection"
        except tk.TclError:
            content = tab.text.get("1.0", "end-1c")
            scope = "document"
        words = len(re.findall(r"\S+", content))
        chars = len(content)
        chars_no_sp = len(re.sub(r"\s", "", content))
        lines = content.count("\n") + 1
        self._open_overlay(WordCountPanel, width=300,
                           scope=scope, words=words, chars=chars,
                           chars_no_sp=chars_no_sp, lines=lines)

    # ── Encoding detection ────────────────────────────────────────────────────
    def _detect_encoding(self, raw_bytes):
        if raw_bytes[:3] == b"\xef\xbb\xbf": return "utf-8-sig"
        if raw_bytes[:2] == b"\xff\xfe":     return "utf-16-le"
        if raw_bytes[:2] == b"\xfe\xff":     return "utf-16-be"
        try:    raw_bytes.decode("utf-8"); return "utf-8"
        except: return "latin-1"

    # ── Line numbers ──────────────────────────────────────────────────────────
    def _toggle_line_numbers(self):
        self.cfg["line_numbers"] = not self.cfg.get("line_numbers", False)
        save_cfg(self.cfg)
        for tab in self.tabs:
            self._apply_line_numbers(tab)

    def _apply_line_numbers(self, tab):
        T = self.T
        show = self.cfg.get("line_numbers", False)
        if show:
            if not hasattr(tab, "gutter") or tab.gutter is None:
                gutter = tk.Text(tab.text.master, width=4, state="disabled",
                                 bg=T["bg2"], fg=T["fg3"], relief="flat", bd=0,
                                 font=tab.text.cget("font"),
                                 padx=6, pady=10, spacing1=2, spacing3=2,
                                 highlightthickness=0, takefocus=0)
                gutter.pack(side="left", fill="y", before=tab.text)
                tab.gutter = gutter
                tab.text.bind("<KeyRelease>",    lambda e, t=tab: (self._on_key(t), self._update_gutter(t)), add="+")
                tab.text.bind("<ButtonRelease>", lambda e, t=tab: self._update_gutter(t), add="+")
                tab.scroll.config(command=lambda *args, t=tab: (t.text.yview(*args), self._update_gutter(t)))
            self._update_gutter(tab)
            tab.gutter.pack(side="left", fill="y", before=tab.text)
        else:
            if hasattr(tab, "gutter") and tab.gutter:
                tab.gutter.pack_forget()

    def _update_gutter(self, tab):
        if not (hasattr(tab, "gutter") and tab.gutter): return
        try:
            total = int(tab.text.index("end-1c").split(".")[0])
            tab.gutter.configure(state="normal")
            tab.gutter.delete("1.0", "end")
            tab.gutter.insert("1.0", "\n".join(str(i) for i in range(1, total + 1)))
            tab.gutter.configure(state="disabled")
            tab.gutter.yview_moveto(tab.text.yview()[0])
        except Exception:
            pass

    # ── Syntax highlighting for code files ───────────────────────────────────
    def _highlight_code(self, tab):
        if not tab.path: return
        ext = tab.path.suffix.lower()
        if ext not in CODE_EXTS: return
        t = tab.text
        # Clear old code tags
        for tag in ("code_kw", "code_str", "code_comment", "code_num", "code_func"):
            t.tag_remove(tag, "1.0", "end")
        T = self.T
        t.tag_configure("code_kw",      foreground="#569cd6")
        t.tag_configure("code_str",     foreground="#ce9178")
        t.tag_configure("code_comment", foreground="#6a9955")
        t.tag_configure("code_num",     foreground="#b5cea8")
        t.tag_configure("code_func",    foreground="#dcdcaa")

        content = t.get("1.0", "end")
        kw_pat = PY_KEYWORDS if ext == ".py" else (JS_KEYWORDS if ext in (".js",".ts",".jsx",".tsx") else GENERIC_KEYWORDS)

        def apply(pat, tag, flags=0):
            for m in re.finditer(pat, content, re.MULTILINE | flags):
                sl = content[:m.start()].count("\n") + 1
                sc = m.start() - (content[:m.start()].rfind("\n") + 1)
                el = content[:m.end()].count("\n") + 1
                ec = m.end() - (content[:m.end()].rfind("\n") + 1)
                t.tag_add(tag, f"{sl}.{sc}", f"{el}.{ec}")

        apply(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', "code_str")
        apply(r'#.*$|//.*$', "code_comment")
        apply(r'/\*[\s\S]*?\*/', "code_comment", re.DOTALL)
        apply(r'\b\d+\.?\d*\b', "code_num")
        apply(r'\b([a-zA-Z_]\w*)\s*(?=\()', "code_func")
        apply(kw_pat, "code_kw")

    # ── Autocorrect ───────────────────────────────────────────────────────────
    AUTOCORRECT = {
        "teh": "the", "dont": "don't", "cant": "can't", "wont": "won't",
        "ive": "I've", "im": "I'm", "id": "I'd", "youre": "you're",
        "theyre": "they're", "theres": "there's", "its": "it's",
        "hes": "he's", "shes": "she's", "wasnt": "wasn't", "werent": "weren't",
        "isnt": "isn't", "hadnt": "hadn't", "hasnt": "hasn't",
        "wouldnt": "wouldn't", "shouldnt": "shouldn't", "couldnt": "couldn't",
    }

    def _autocorrect_word(self, tab):
        if not self.cfg.get("autocorrect"): return
        try:
            pos = tab.text.index("insert")
            line, col = pos.split(".")
            col = int(col)
            if col == 0: return
            line_text = tab.text.get(f"{line}.0", f"{line}.{col}")
            m = re.search(r"(\w+)\s$", line_text)
            if not m: return
            word = m.group(1).lower()
            if word in self.AUTOCORRECT:
                correction = self.AUTOCORRECT[word]
                start = f"{line}.{m.start(1)}"
                end   = f"{line}.{m.start(1) + len(m.group(1))}"
                tab.text.delete(start, end)
                tab.text.insert(start, correction)
        except Exception:
            pass

    # ── Tab reordering (drag) ─────────────────────────────────────────────────
    def _start_tab_drag(self, event, idx):
        self._drag_idx = idx
        self._drag_x = event.x_root

    def _do_tab_drag(self, event, idx):
        if not hasattr(self, "_drag_idx") or self._drag_idx is None: return
        dx = event.x_root - self._drag_x
        if abs(dx) > 40:
            direction = 1 if dx > 0 else -1
            new_idx = self._drag_idx + direction
            if 0 <= new_idx < len(self.tabs):
                self.tabs[self._drag_idx], self.tabs[new_idx] = \
                    self.tabs[new_idx], self.tabs[self._drag_idx]
                if self.cur == self._drag_idx:
                    self.cur = new_idx
                elif self.cur == new_idx:
                    self.cur = self._drag_idx
                self._drag_idx = new_idx
                self._drag_x = event.x_root
                self._refresh_tabs()

    def _end_tab_drag(self, event):
        self._drag_idx = None

    # ── Notepad hijack ────────────────────────────────────────────────────────
    def _install_hijack(self):
        key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\notepad.exe"
        try:
            k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, key)
            winreg.SetValueEx(k, "Debugger", 0, winreg.REG_SZ,
                              f'"{sys.executable}" "{__file__}"')
            winreg.CloseKey(k)
            messagebox.showinfo("Hijack installed",
                "This Notepad will open whenever notepad.exe is called.")
        except PermissionError:
            messagebox.showerror("Permission denied",
                "Run as Administrator to install the notepad hijack.")

    def _remove_hijack(self):
        key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\notepad.exe"
        try:
            winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, key)
            messagebox.showinfo("Hijack removed", "notepad.exe is restored.")
        except FileNotFoundError:
            messagebox.showinfo("Not installed", "No hijack was installed.")
        except PermissionError:
            messagebox.showerror("Permission denied", "Run as Administrator.")


# ═════════════════════════════════════════════════════════════════════════════
# OVERLAY PANELS
# ═════════════════════════════════════════════════════════════════════════════

class FindPanel(OverlayPanel):
    def __init__(self, app, *, replace=False, **kw):
        super().__init__(app, **kw)
        self.replace = replace
        T = self.app.T

        self._hdr("Find & Replace" if replace else "Find")

        body = tk.Frame(self, bg=T["overlay"], padx=16, pady=12)
        body.pack(fill="both", expand=True)

        def lbl(text):
            tk.Label(body, text=text, bg=T["overlay"], fg=T["fg2"],
                     font=("Segoe UI", 8)).pack(anchor="w", pady=(8,1))

        def ent():
            e = tk.Entry(body, bg=T["bg3"], fg=T["fg"],
                         insertbackground=T["fg"], relief="flat",
                         font=("Segoe UI", 10), bd=0,
                         highlightthickness=1,
                         highlightcolor=T["accent"],
                         highlightbackground=T["border"])
            e.pack(fill="x", ipady=5)
            return e

        lbl("Find")
        self.find_e = ent()

        if replace:
            lbl("Replace with")
            self.repl_e = ent()

        bf = tk.Frame(body, bg=T["overlay"])
        bf.pack(fill="x", pady=(14,0))

        def btn(text, cmd, variant="normal"):
            tk.Button(bf, text=text, command=cmd,
                      padx=10, pady=5, **_btn_style(T, variant)
                      ).pack(side="left", padx=(0,6), pady=2)

        btn("Next ↓",    self._next, "accent")
        btn("Prev ↑",    self._prev)
        if replace:
            tk.Frame(body, height=1, bg=T["border"]).pack(fill="x", pady=8)
            bf2 = tk.Frame(body, bg=T["overlay"])
            bf2.pack(fill="x")
            def btn2(text, cmd, variant="normal"):
                tk.Button(bf2, text=text, command=cmd,
                          padx=10, pady=5, **_btn_style(T, variant)
                          ).pack(side="left", padx=(0,6), pady=2)
            btn2("Replace",     self._replace_one)
            btn2("Replace all", self._replace_all)

        self.result_var = tk.StringVar()
        tk.Label(body, textvariable=self.result_var, bg=T["overlay"],
                 fg=T["fg2"], font=("Segoe UI", 8)).pack(anchor="w", pady=(10,0))

        self.find_e.focus_set()
        self.find_e.bind("<Return>",  lambda e: self._next())
        self.find_e.bind("<Escape>",  lambda e: self.close())

    def _term(self):
        t = self.find_e.get(); self.app._last_find = t; return t

    def _next(self):
        pos = self.app._find_term(self._term(), 1)
        self.result_var.set("" if pos else "No matches found")

    def _prev(self):
        pos = self.app._find_term(self._term(), -1)
        self.result_var.set("" if pos else "No matches found")

    def _replace_one(self):
        if not self.replace: return
        term = self._term(); repl = self.repl_e.get()
        tab  = self.app.tabs[self.app.cur]
        try:
            s = tab.text.index("sel.first"); e = tab.text.index("sel.last")
            if tab.text.get(s, e).lower() == term.lower():
                tab.text.delete(s, e); tab.text.insert(s, repl)
        except tk.TclError:
            pass
        self._next()

    def _replace_all(self):
        if not self.replace: return
        term = self._term(); repl = self.repl_e.get()
        tab  = self.app.tabs[self.app.cur]
        content = tab.text.get("1.0","end-1c")
        new = re.sub(re.escape(term), repl, content, flags=re.IGNORECASE)
        count = len(re.findall(re.escape(term), content, re.IGNORECASE))
        tab.text.delete("1.0","end"); tab.text.insert("1.0", new)
        self.result_var.set(f"Replaced {count} occurrence{'s' if count!=1 else ''}")


class WordCountPanel(OverlayPanel):
    def __init__(self, app, *, scope, words, chars, chars_no_sp, lines, **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Word & Character Count")
        body = tk.Frame(self, bg=T["overlay"], padx=18, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(body, text=f"Counting: {scope}", bg=T["overlay"], fg=T["accent"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 10))

        def row(label, value):
            f = tk.Frame(body, bg=T["overlay"])
            f.pack(fill="x", pady=3)
            tk.Label(f, text=label, bg=T["overlay"], fg=T["fg2"],
                     font=("Segoe UI", 9), width=18, anchor="w").pack(side="left")
            tk.Label(f, text=f"{value:,}", bg=T["overlay"], fg=T["fg"],
                     font=("Segoe UI", 9, "bold")).pack(side="left")

        row("Words", words)
        row("Characters", chars)
        row("Chars (no spaces)", chars_no_sp)
        row("Lines", lines)

        tk.Frame(body, height=1, bg=T["border"]).pack(fill="x", pady=12)
        tk.Button(body, text="Close", command=self.close,
                  pady=6, **_btn_style(T, "accent")).pack(fill="x")


class GotoPanel(OverlayPanel):
    def __init__(self, app, **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Go to line")

        body = tk.Frame(self, bg=T["overlay"], padx=16, pady=12)
        body.pack(fill="x")

        tk.Label(body, text="Line number", bg=T["overlay"], fg=T["fg2"],
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(0,4))
        self.e = tk.Entry(body, bg=T["bg3"], fg=T["fg"],
                          insertbackground=T["fg"], relief="flat",
                          font=("Segoe UI", 11), bd=0,
                          highlightthickness=1, highlightcolor=T["accent"],
                          highlightbackground=T["border"])
        self.e.pack(fill="x", ipady=6)

        tk.Button(body, text="Go", command=self._go,
                  pady=6, **_btn_style(T, "accent")).pack(fill="x", pady=(10,0))

        self.e.focus_set()
        self.e.bind("<Return>", lambda e: self._go())

    def _go(self):
        try:
            ln  = int(self.e.get())
            tab = self.app.tabs[self.app.cur]
            tab.text.mark_set("insert", f"{ln}.0")
            tab.text.see(f"{ln}.0")
            tab.text.focus_set()
        except ValueError:
            pass
        self.close()


class DictPanel(OverlayPanel):
    def __init__(self, app, *, word="", **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Define")

        hdr2 = tk.Frame(self, bg=T["overlay"], padx=14, pady=6)
        hdr2.pack(fill="x")
        tk.Label(hdr2, text=word, bg=T["overlay"], fg=T["accent"],
                 font=("Segoe UI", 14, "bold")).pack(anchor="w")

        txt = tk.Text(self, bg=T["overlay"], fg=T["fg"], relief="flat",
                      font=("Segoe UI", 9), wrap="word",
                      padx=14, pady=4, bd=0, state="normal",
                      highlightthickness=0)
        sb = tk.Scrollbar(self, command=txt.yview, bg=T["bg3"],
                          troughcolor=T["bg2"], relief="flat", width=6)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)

        if not WORDNET_OK:
            txt.insert("end", "WordNet unavailable.\npip install nltk")
            txt.configure(state="disabled"); return

        synsets = wordnet.synsets(word)
        if not synsets:
            txt.insert("end", f'No definitions found for "{word}".')
        else:
            pos_map = {"n":"noun","v":"verb","a":"adj","s":"adj","r":"adverb"}
            for i, syn in enumerate(synsets[:8], 1):
                pos = pos_map.get(syn.pos(), syn.pos())
                txt.insert("end", f"{i}.  ", "num")
                txt.insert("end", f"{pos}\n", "pos")
                txt.insert("end", f"    {syn.definition()}\n", "def_")
                if syn.examples():
                    txt.insert("end", f'    "{syn.examples()[0]}"\n', "ex")
                lemmas = [l.name().replace("_"," ") for l in syn.lemmas()
                          if l.name().lower() != word.lower()]
                if lemmas:
                    txt.insert("end", f"    ≈ {', '.join(lemmas[:5])}\n", "syn")
                txt.insert("end", "\n")

        txt.tag_configure("num",  foreground=T["fg2"],   font=("Segoe UI", 9, "bold"))
        txt.tag_configure("pos",  foreground=T["accent"],font=("Segoe UI", 9, "bold"))
        txt.tag_configure("def_", foreground=T["fg"])
        txt.tag_configure("ex",   foreground=T["fg2"],   font=("Segoe UI", 9, "italic"))
        txt.tag_configure("syn",  foreground="#a78bfa")
        txt.configure(state="disabled")


class PageSetupPanel(OverlayPanel):
    SIZES   = ["Letter","A4","Legal","A3","Executive","Statement"]
    SOURCES = ["Automatically Select","Tray 1","Manual Feed"]

    def __init__(self, app, **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Page Setup")

        canvas = tk.Canvas(self, bg=T["overlay"], bd=0, highlightthickness=0)
        sb = tk.Scrollbar(self, orient="vertical", command=canvas.yview,
                          bg=T["bg3"], troughcolor=T["bg2"], relief="flat", width=6)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)

        body = tk.Frame(canvas, bg=T["overlay"], padx=16, pady=10)
        canvas.create_window((0,0), window=body, anchor="nw")
        body.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(
            int(-1*(e.delta/120)), "units"))

        def sec(text):
            tk.Label(body, text=text, bg=T["overlay"], fg=T["accent"],
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12,2))
            tk.Frame(body, height=1, bg=T["border"]).pack(fill="x")

        def lbl(text):
            tk.Label(body, text=text, bg=T["overlay"], fg=T["fg2"],
                     font=("Segoe UI", 8)).pack(anchor="w", pady=(6,1))

        def combo(var, vals):
            cb = ttk.Combobox(body, textvariable=var, values=vals,
                              font=("Segoe UI", 9), state="readonly")
            cb.pack(fill="x", pady=2)
            return cb

        def entry_row(lbl_left, var_l, lbl_right, var_r):
            f = tk.Frame(body, bg=T["overlay"])
            f.pack(fill="x", pady=4)
            for ltext, var in [(lbl_left, var_l),(lbl_right, var_r)]:
                sub = tk.Frame(f, bg=T["overlay"])
                sub.pack(side="left", fill="x", expand=True, padx=(0,8))
                tk.Label(sub, text=ltext, bg=T["overlay"], fg=T["fg2"],
                         font=("Segoe UI", 8)).pack(anchor="w")
                e = tk.Entry(sub, textvariable=var, bg=T["bg3"], fg=T["fg"],
                             insertbackground=T["fg"], relief="flat",
                             font=("Segoe UI", 9), bd=0,
                             highlightthickness=1,
                             highlightcolor=T["accent"],
                             highlightbackground=T["border"])
                e.pack(fill="x", ipady=4)

        cfg = self.app.cfg

        sec("Paper")
        lbl("Size")
        self._sz  = tk.StringVar(value=cfg.get("page_size","Letter"))
        combo(self._sz, self.SIZES)
        lbl("Source")
        self._src = tk.StringVar(value="Automatically Select")
        combo(self._src, self.SOURCES)

        sec("Orientation")
        self._ori = tk.StringVar(value=cfg.get("page_orient","Portrait"))
        of = tk.Frame(body, bg=T["overlay"])
        of.pack(fill="x", pady=4)
        for val in ("Portrait","Landscape"):
            f = tk.Frame(of, bg=T["overlay"])
            f.pack(side="left", padx=(0,16))
            RadioDot(f, T, self._ori, val).pack(side="left")
            tk.Label(f, text=val, bg=T["overlay"], fg=T["fg"],
                     font=("Segoe UI", 9)).pack(side="left", padx=6)

        sec("Margins  (inches)")
        self._ml = tk.StringVar(value=cfg.get("margin_l","0.75"))
        self._mr = tk.StringVar(value=cfg.get("margin_r","0.75"))
        self._mt = tk.StringVar(value=cfg.get("margin_t","1"))
        self._mb = tk.StringVar(value=cfg.get("margin_b","1"))
        entry_row("Left",  self._ml, "Right", self._mr)
        entry_row("Top",   self._mt, "Bottom",self._mb)

        sec("Header & Footer")
        lbl("Header")
        self._hdr_var = tk.StringVar(value=cfg.get("page_header",""))
        tk.Entry(body, textvariable=self._hdr_var, bg=T["bg3"], fg=T["fg"],
                 insertbackground=T["fg"], relief="flat", font=("Segoe UI", 9),
                 bd=0, highlightthickness=1, highlightcolor=T["accent"],
                 highlightbackground=T["border"]).pack(fill="x", ipady=4, pady=2)
        lbl("Footer")
        self._ftr_var = tk.StringVar(value=cfg.get("page_footer",""))
        tk.Entry(body, textvariable=self._ftr_var, bg=T["bg3"], fg=T["fg"],
                 insertbackground=T["fg"], relief="flat", font=("Segoe UI", 9),
                 bd=0, highlightthickness=1, highlightcolor=T["accent"],
                 highlightbackground=T["border"]).pack(fill="x", ipady=4, pady=2)

        tk.Frame(body, height=1, bg=T["border"]).pack(fill="x", pady=12)
        tk.Button(body, text="Save", command=self._save,
                  pady=7, **_btn_style(T, "accent")).pack(fill="x")

    def _save(self):
        cfg = self.app.cfg
        cfg["page_size"]   = self._sz.get()
        cfg["page_orient"] = self._ori.get()
        cfg["margin_l"]    = self._ml.get()
        cfg["margin_r"]    = self._mr.get()
        cfg["margin_t"]    = self._mt.get()
        cfg["margin_b"]    = self._mb.get()
        cfg["page_header"] = self._hdr_var.get()
        cfg["page_footer"] = self._ftr_var.get()
        save_cfg(cfg)
        self.close()


class TablePickerPanel(OverlayPanel):
    ROWS = 6; COLS = 6

    def __init__(self, app, **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Insert table")

        body = tk.Frame(self, bg=T["overlay"], padx=14, pady=10)
        body.pack()

        self._cells = []
        for r in range(self.ROWS):
            row = []
            for c in range(self.COLS):
                cell = tk.Label(body, width=3, height=1,
                                bg=T["bg3"], relief="flat", bd=1, cursor="hand2")
                cell.grid(row=r, column=c, padx=2, pady=2)
                cell.bind("<Enter>",    lambda e, rr=r, cc=c: self._hover(rr, cc))
                cell.bind("<Button-1>", lambda e, rr=r, cc=c: self._pick(rr, cc))
                row.append(cell)
            self._cells.append(row)

        self.lbl = tk.Label(self, text="hover to select", bg=T["overlay"],
                            fg=T["fg2"], font=("Segoe UI", 8))
        self.lbl.pack(pady=(0,10))

    def _hover(self, r, c):
        T = self.app.T
        self.lbl.configure(text=f"{c+1} columns × {r+1} rows")
        for rr in range(self.ROWS):
            for cc in range(self.COLS):
                self._cells[rr][cc].configure(
                    bg=T["sel"] if rr<=r and cc<=c else T["bg3"])

    def _pick(self, r, c):
        cols = c+1; rows = r+1
        header = "| " + " | ".join(f"Col {i+1}" for i in range(cols)) + " |"
        sep    = "| " + " | ".join("---" for _ in range(cols)) + " |"
        body   = "\n".join("| "+" | ".join("   " for _ in range(cols))+" |"
                           for _ in range(rows))
        tab = self.app.tabs[self.app.cur]
        tab.text.insert("insert", "\n"+header+"\n"+sep+"\n"+body+"\n")
        self.close()


class FontPanel(OverlayPanel):
    def __init__(self, app, **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Font")

        body = tk.Frame(self, bg=T["overlay"], padx=14, pady=10)
        body.pack(fill="both", expand=True)

        def lbl(text):
            tk.Label(body, text=text, bg=T["overlay"], fg=T["fg2"],
                     font=("Segoe UI", 8)).pack(anchor="w", pady=(8,1))

        families = sorted(set(tkfont.families()))
        styles   = ["Regular","Bold","Italic","Bold Italic"]
        sizes    = [6,7,8,9,10,11,12,14,16,18,20,22,24,28,32,36,48,72]

        self.fam_var = tk.StringVar(value=app.cfg["font_family"])
        self.sty_var = tk.StringVar(value=app.cfg["font_style"])
        self.siz_var = tk.StringVar(value=str(app.cfg["font_size"]))

        for text, var, vals in [
            ("Family", self.fam_var, families),
            ("Style",  self.sty_var, styles),
            ("Size",   self.siz_var, [str(s) for s in sizes]),
        ]:
            lbl(text)
            cb = ttk.Combobox(body, textvariable=var, values=vals,
                              font=("Segoe UI", 9))
            cb.pack(fill="x", ipady=3)
            cb.bind("<<ComboboxSelected>>", self._preview)

        lbl("Preview")
        self.prev = tk.Label(body, text="The quick brown fox jumps over the lazy dog.",
                             bg=T["bg3"], fg=T["fg"], wraplength=320,
                             pady=10, padx=8, justify="left")
        self.prev.pack(fill="x")

        tk.Frame(body, height=1, bg=T["border"]).pack(fill="x", pady=10)
        tk.Button(body, text="Apply", command=self._ok,
                  pady=6, **_btn_style(T, "accent")).pack(fill="x")
        self._preview()

    def _preview(self, *_):
        fam = self.fam_var.get(); sty = self.sty_var.get().lower()
        try: siz = int(self.siz_var.get())
        except: siz = 11
        w = "bold"   if "bold"   in sty else "normal"
        s = "italic" if "italic" in sty else "roman"
        self.prev.configure(font=(fam, siz, w, s))

    def _ok(self):
        self.app.cfg["font_family"] = self.fam_var.get()
        self.app.cfg["font_style"]  = self.sty_var.get()
        try: self.app.cfg["font_size"] = int(self.siz_var.get())
        except: pass
        save_cfg(self.app.cfg); self.app._apply_zoom(); self.close()


class SettingsPanel(OverlayPanel):
    def __init__(self, app, **kw):
        super().__init__(app, **kw)
        T = self.app.T
        self._hdr("Settings")

        canvas = tk.Canvas(self, bg=T["overlay"], bd=0, highlightthickness=0)
        sb = tk.Scrollbar(self, orient="vertical", command=canvas.yview,
                          bg=T["bg3"], troughcolor=T["bg2"], relief="flat", width=6)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)

        self.inner = tk.Frame(canvas, bg=T["overlay"])
        self._wid = canvas.create_window((0,0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: (
            canvas.configure(scrollregion=canvas.bbox("all")),
            canvas.itemconfig(self._wid, width=canvas.winfo_width())))
        canvas.bind("<Configure>", lambda e:
            canvas.itemconfig(self._wid, width=e.width))

        def scroll(e): canvas.yview_scroll(int(-1*(e.delta/120)), "units")
        def _bind_scroll(widget):
            widget.bind("<MouseWheel>", scroll)
            for child in widget.winfo_children():
                _bind_scroll(child)
        for w in (canvas, self.inner, self):
            w.bind("<MouseWheel>", scroll)
        # Re-bind after content is built so all child rows are covered
        self.after(50, lambda: _bind_scroll(self.inner))

        self._build_content()

        tk.Frame(self.inner, height=1, bg=T["border"]).pack(fill="x", padx=14, pady=(14,4))
        tk.Button(self.inner, text="Save and close", command=self._save,
                  pady=8, padx=16, **_btn_style(T, "accent")).pack(pady=10, padx=14, fill="x")

    def _sec(self, text):
        T = self.app.T
        f = tk.Frame(self.inner, bg=T["overlay"])
        f.pack(fill="x", padx=14, pady=(14,4))
        tk.Label(f, text=text, bg=T["overlay"], fg=T["accent"],
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Frame(self.inner, height=1, bg=T["border"]).pack(fill="x", padx=14)

    def _toggle_row(self, label, sub, key):
        T = self.app.T
        f = tk.Frame(self.inner, bg=T["overlay"])
        f.pack(fill="x", padx=14, pady=5)
        left = tk.Frame(f, bg=T["overlay"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=label, bg=T["overlay"], fg=T["fg"],
                 font=("Segoe UI", 9)).pack(anchor="w")
        if sub:
            tk.Label(left, text=sub, bg=T["overlay"], fg=T["fg2"],
                     font=("Segoe UI", 8)).pack(anchor="w")
        var = tk.BooleanVar(value=self.app.cfg.get(key, False))
        Toggle(f, T, var, command=lambda k=key, v=var: self._set(k, v.get())).pack(side="right")
        return var

    def _radio_group(self, label, key, options):
        T = self.app.T
        if label:
            tk.Label(self.inner, text=label, bg=T["overlay"], fg=T["fg"],
                     font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(6,2))
        var = tk.StringVar(value=str(self.app.cfg.get(key, "")))
        for val, disp in options:
            f = tk.Frame(self.inner, bg=T["overlay"])
            f.pack(fill="x", padx=28, pady=2)
            RadioDot(f, T, var, val,
                     command=lambda k=key, v=var: self._set(k, v.get())).pack(side="left")
            tk.Label(f, text=disp, bg=T["overlay"], fg=T["fg"],
                     font=("Segoe UI", 9), cursor="hand2").pack(side="left", padx=8)
        return var

    def _build_content(self):
        self._sec("Editor")
        self._toggle_row("Line numbers",    "Show line numbers in a gutter",          "line_numbers")
        self._toggle_row("Autosave",        "Auto-save open files on a timer",        "autosave")

        self._sec("Appearance")
        self._radio_group("Theme", "theme", [
            ("system","Follow system"), ("dark","Dark"), ("light","Light")])

        self._sec("Text")
        self._toggle_row("Word wrap",          "Fit text within window",     "word_wrap")
        self._toggle_row("Formatting toolbar", "Show the Markdown toolbar",  "formatting")

        self._sec("Spelling")
        sub = ("Underline misspelled words as you type" if SPELL_OK
               else "Spell check unavailable — pyspellchecker failed to install")
        self._toggle_row("Spell check",  sub,                            "spell_check")
        self._toggle_row("Autocorrect",  "Auto-correct common typos",    "autocorrect")

        self._sec("Markdown")
        self._radio_group("Default view for .md files", "md_default_view", [
            ("edit",     "Edit  —  show raw # ** syntax"),
            ("rendered", "Rendered  —  edit inside formatted view")])

        self._sec("Opening files")
        self._radio_group("When opening a file", "open_mode", [
            ("new_tab", "Open in a new tab"),
            ("same",    "Replace current tab")])

        self._sec("Startup")
        self._radio_group("When Notepad starts", "session_restore", [
            ("True",  "Restore previous session"),
            ("False", "Start fresh")])

        self._sec("Advanced")
        self._toggle_row("Advanced mode",
                         "Enables encoding picker and extra options", "advanced")

    def _set(self, key, val):
        self.app.cfg[key] = val

    def _save(self):
        save_cfg(self.app.cfg)
        self.app._resolve_theme(); self.app._apply_theme()
        self.app._init_spell()
        self.app._ww_var.set(self.app.cfg.get("word_wrap", True))
        mode = "word" if self.app.cfg.get("word_wrap", True) else "none"
        for tab in self.app.tabs: tab.text.configure(wrap=mode)
        self.close()


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    for arg in sys.argv[1:]:
        if os.path.isfile(arg): app.open_file(arg)
    app.mainloop()
