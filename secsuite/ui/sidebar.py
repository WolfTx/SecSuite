"""Seitenleiste: Bereiche, Dienste (ARTEX, strix, Toolbox), Ansicht, LLM-Engine.

Die Engine-Karte unten zeigt, ob die gewählte Engine läuft und wie voll der
Speicher ist, und startet oder stoppt sie mit einem Knopf.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QMenu, QProgressBar, QToolButton,
    QVBoxLayout, QWidget,
)

from .. import __app_name__
from ..backend import gufo_backend, skills_backend, strix_backend, xalgorix_backend
from ..backend.runner import CallRunner
from ..config import logo_path
from ..i18n import get_language, tr
from ..theme import tok
from .safety import guard
from .widgets import (
    Combo, Dot, ElideLabel, HelpButton, IconButton, NavButton, ThemedButton,
    icon_pixmap, label, separator, set_prop,
)

SCALES = (0.0, 1.0, 1.25, 1.5, 1.75, 2.0)


def _gb(n: int) -> str:
    text = f"{n / 1024 ** 3:.1f}"
    return text if get_language() == "en" else text.replace(".", ",")


class Sidebar(QFrame):
    pageRequested = Signal(int)
    engineChanged = Signal(str)     # "ki" | "gufo"
    startRequested = Signal()
    stopRequested = Signal()
    artexStart = Signal()
    artexStop = Signal()
    artexOpen = Signal()
    strixRequested = Signal()
    xalgorixRequested = Signal()
    toolboxRequested = Signal()
    updatesRequested = Signal()
    helpRequested = Signal()
    themeToggled = Signal()
    langToggled = Signal()
    scaleChosen = Signal(float)     # 0 = wie im System

    def __init__(self, scale: float = 0.0, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(222)
        self._running = False
        self._busy = ""              # "" | "starting" | "stopping"
        self._scale = scale
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 18, 14, 14)
        v.setSpacing(4)
        v.addLayout(self._build_brand())
        v.addSpacing(16)

        self._pages = QButtonGroup(self)
        self._pages.setExclusive(True)
        self._nav: list[tuple[NavButton, str]] = []
        self._nav_skills: NavButton | None = None
        for i, (key, ic) in enumerate((("tab.net", "net"), ("tab.web", "web"),
                                       ("tab.fw", "chip"), ("tab.skills", "spark"),
                                       ("tab.results", "log"))):
            b = NavButton(tr(key), ic, checkable=True)
            self._pages.addButton(b, i)
            self._nav.append((b, key))
            if key == "tab.skills":
                self._nav_skills = b
                b.setToolTip(tr("page.skills"))
            v.addWidget(b)
        # Skills nur anbieten, wenn strix (die Skill-Quelle) gefunden wurde.
        if self._nav_skills is not None:
            self._nav_skills.setVisible(skills_backend.available())
        self._pages.button(0).setChecked(True)
        self._pages.idClicked.connect(self.pageRequested)

        v.addSpacing(8)
        v.addWidget(separator())
        v.addSpacing(8)

        self.btn_artex = NavButton(tr("nav.artex"), "panel")
        menu = QMenu(self.btn_artex)
        self._artex_actions = []
        for key, sig in (("bar.artex.open", self.artexOpen), ("bar.artex.start", self.artexStart),
                         ("bar.artex.stop", self.artexStop)):
            act = menu.addAction(tr(key))
            act.triggered.connect(lambda _c=False, s=sig: s.emit())
            self._artex_actions.append((act, key))
        # Nicht setMenu(): damit rückt Qt Symbol und Text anders ein als bei den Nachbarn.
        self._artex_menu = menu
        self.btn_artex.clicked.connect(self._open_artex_menu)
        self.btn_strix = NavButton(tr("bar.strix"), "prompt")
        self.btn_strix.setToolTip(tr("bar.strix.tip"))
        self.btn_strix.clicked.connect(self.strixRequested)
        self.btn_strix.setVisible(strix_backend.available())
        self.btn_xalgorix = NavButton(tr("bar.xalgorix"), "shield")
        self.btn_xalgorix.setToolTip(tr("bar.xalgorix.tip"))
        self.btn_xalgorix.clicked.connect(self.xalgorixRequested)
        # available() ruft `docker images` auf — nicht synchron auf dem GUI-Thread (ein
        # langsamer dockerd fröre sonst den Start ein, und der Knopf bliebe nach einem
        # Image-Pull bis zum Neustart verborgen). Knopf zunächst aus, Probe im Hintergrund.
        self.btn_xalgorix.setVisible(False)
        self._xalgorix_probe: CallRunner | None = None
        self.btn_toolbox = NavButton(tr("bar.toolbox"), "box")
        self.btn_toolbox.clicked.connect(self.toolboxRequested)
        self.btn_updates = NavButton(tr("bar.updates"), "update")
        self.btn_updates.clicked.connect(self.updatesRequested)
        self._nav += [(self.btn_artex, "nav.artex"), (self.btn_strix, "bar.strix"),
                      (self.btn_xalgorix, "bar.xalgorix"),
                      (self.btn_toolbox, "bar.toolbox"), (self.btn_updates, "bar.updates")]
        for b in (self.btn_artex, self.btn_strix, self.btn_xalgorix,
                  self.btn_toolbox, self.btn_updates):
            v.addWidget(b)

        v.addStretch(1)
        v.addLayout(self._build_view())
        v.addSpacing(8)
        v.addWidget(self._build_engine())
        self.refresh_xalgorix()

    def refresh_xalgorix(self) -> None:
        """Xalgorix-Verfügbarkeit (docker + Image) im Hintergrund prüfen und den Knopf
        danach ein-/ausblenden. Im Hintergrund, damit ein langsamer/wedged dockerd den
        GUI-Thread nicht blockiert; erneut aufrufbar (z. B. nach einem Image-Pull im
        Toolbox-Dialog), damit der Knopf ohne Neustart erscheint."""
        if self._xalgorix_probe is not None and self._xalgorix_probe.isRunning():
            return
        r = CallRunner(xalgorix_backend.available, parent=self)
        r.done.connect(lambda res: self.btn_xalgorix.setVisible(bool(res and res[0])))
        r.finished.connect(lambda: setattr(self, "_xalgorix_probe", None))
        r.finished.connect(r.deleteLater)
        self._xalgorix_probe = r
        r.start()

    # ---------------------------------------------------------------- Aufbau ----
    def _build_brand(self) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setContentsMargins(6, 0, 0, 0)
        h.setSpacing(10)
        self._logo = QLabel()
        self._logo.setFixedSize(32, 32)
        self._logo.setAlignment(Qt.AlignCenter)
        self._own_logo = QPixmap(logo_path()) if logo_path() else QPixmap()
        self._paint_logo()
        h.addWidget(self._logo)
        name = label(__app_name__, "brand")
        name.setWordWrap(True)
        h.addWidget(name, 1)
        return h

    def _paint_logo(self) -> None:
        if not self._own_logo.isNull():
            pm = self._own_logo.scaled(QSize(128, 128), Qt.KeepAspectRatio,
                                       Qt.SmoothTransformation)
            pm.setDevicePixelRatio(4)
            self._logo.setPixmap(pm)
            return
        self._logo.setStyleSheet(f"background:{tok('acc').name()}; border-radius:9px;")
        self._logo.setPixmap(icon_pixmap("shield", "onacc", 18))

    def _build_view(self) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setSpacing(6)
        self.btn_theme = IconButton("contrast", tr("view.theme"))
        self.btn_theme.clicked.connect(lambda: self.themeToggled.emit())
        self.btn_scale = IconButton("size", tr("view.scale"))
        self.btn_scale.setPopupMode(QToolButton.InstantPopup)
        self._scale_menu = QMenu(self.btn_scale)
        self.btn_scale.setMenu(self._scale_menu)
        self._fill_scale_menu()
        self.btn_lang = QToolButton()
        self.btn_lang.setProperty("icononly", True)
        self.btn_lang.clicked.connect(lambda: self.langToggled.emit())
        self._label_lang()
        self.btn_help = IconButton("help", tr("help.docs.tip"))
        self.btn_help.clicked.connect(lambda: self.helpRequested.emit())
        for b in (self.btn_theme, self.btn_scale, self.btn_lang, self.btn_help):
            b.setFixedSize(34, 32)
            h.addWidget(b)
        h.addStretch(1)
        return h

    def _label_lang(self) -> None:
        self.btn_lang.setText(get_language().upper())
        self.btn_lang.setToolTip(tr("view.lang"))
        self.btn_lang.setAccessibleName(tr("view.lang"))

    def _fill_scale_menu(self) -> None:
        self._scale_menu.clear()
        for s in SCALES:
            act = self._scale_menu.addAction(
                tr("view.scale.system") if s == 0 else f"{int(s * 100)} %")
            act.setCheckable(True)
            act.setChecked(abs(s - self._scale) < 0.001)
            act.triggered.connect(lambda _c=False, v=s: self.scaleChosen.emit(v))

    def _build_engine(self) -> QWidget:
        box = QFrame()
        box.setProperty("inset", True)
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        self._dot = Dot()
        self._state = ElideLabel("", "strong")
        self._eng_help = HelpButton("engine")
        row.addWidget(self._dot)
        row.addWidget(self._state, 1)
        row.addWidget(self._eng_help)
        v.addLayout(row)
        self.cmb_engine = Combo(small=True)
        self.cmb_engine.setAccessibleName(tr("eng.choose"))
        self.cmb_engine.setToolTip(tr("eng.choose"))
        self.cmb_engine.addItem(tr("bar.engine.ki"), "ki")
        if gufo_backend.available():
            self.cmb_engine.addItem(tr("bar.engine.gufo"), "gufo")
        self.cmb_engine.setVisible(self.cmb_engine.count() > 1)
        self.cmb_engine.currentIndexChanged.connect(self._on_engine)
        v.addWidget(self.cmb_engine)
        self._mem = label("", "small")
        self._bar = QProgressBar()
        self._bar.setRange(0, 1000)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(6)
        self._mem.hide()
        self._bar.hide()
        v.addWidget(self._mem)
        v.addWidget(self._bar)
        self.btn_engine = ThemedButton(tr("bar.engine.start"), "play", "primary")
        self.btn_engine.clicked.connect(self._on_engine_button)
        v.addWidget(self.btn_engine)
        self._show_state()
        return box

    # ---------------------------------------------------------------- Engine ----
    def current_engine(self) -> str:
        return self.cmb_engine.currentData() or "ki"

    @guard
    def _open_artex_menu(self) -> None:
        b = self.btn_artex
        self._artex_menu.popup(b.mapToGlobal(QPoint(b.width() - 8, 0)))

    @guard
    def _on_engine(self, _i: int) -> None:
        engine = self.current_engine()
        self.btn_artex.setEnabled(engine == "ki")   # ARTEX hängt am ki-Router
        self.engineChanged.emit(engine)

    @guard
    def _on_engine_button(self) -> None:
        (self.stopRequested if self._running else self.startRequested).emit()

    def set_busy(self, what: str) -> None:
        """Übergang anzeigen: "starting", "stopping" oder "" (fertig)."""
        self._busy = what
        self._show_state()

    def set_status(self, running: bool, memory: tuple[int, int] | None) -> None:
        self._running = running
        self._show_state()
        self._mem.setVisible(memory is not None)
        self._bar.setVisible(memory is not None)
        if memory is not None:
            used, total = memory
            self._mem.setText(tr("eng.mem").format(u=_gb(used), t=round(total / 1024 ** 3)))
            self._bar.setValue(int(1000 * used / total))
            set_prop(self._bar, "full", used / total > 0.9)

    def _show_state(self) -> None:
        engine = self.current_engine()
        key = self._busy or ("running" if self._running else "stopped")
        self._state.set_full(tr(f"eng.{key}").format(e=engine))
        self._dot.set_color("aggressive" if self._busy else
                            "safe" if self._running else "faint")
        self.btn_engine.setEnabled(not self._busy)
        self.cmb_engine.setEnabled(not self._busy)
        self.btn_engine.setText(tr("bar.engine.stop" if self._running else "bar.engine.start"))
        self.btn_engine.set_look("stop" if self._running else "play",
                                 "" if self._running else "primary")

    # ------------------------------------------------------------- öffentlich ----
    def set_page(self, index: int) -> None:
        b = self._pages.button(index)
        if b is not None:
            b.setChecked(True)

    def set_scale(self, scale: float) -> None:
        self._scale = scale
        self._fill_scale_menu()

    def set_updates_badge(self, n: int) -> None:
        """Nach einer Hintergrund-Prüfung: Zahl verfügbarer Updates am Knopf anzeigen."""
        self.btn_updates.set_label(tr("bar.updates") + (f"  ({n})" if n > 0 else ""))

    def restyle(self) -> None:
        self._paint_logo()
        for b, _key in self._nav:
            b.restyle()
        for b in (self.btn_theme, self.btn_scale, self.btn_help,
                  self._eng_help, self.btn_engine):
            b.restyle()

    def retranslate(self) -> None:
        for b, key in self._nav:
            b.set_label(tr(key))
        for act, key in self._artex_actions:
            act.setText(tr(key))
        self.btn_strix.setToolTip(tr("bar.strix.tip"))
        self.btn_xalgorix.setToolTip(tr("bar.xalgorix.tip"))
        self.btn_theme.set_tip(tr("view.theme"))
        self.btn_scale.set_tip(tr("view.scale"))
        self.btn_help.set_tip(tr("help.docs.tip"))
        self._label_lang()
        self._fill_scale_menu()
        self._show_state()
