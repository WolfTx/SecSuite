"""Kopfleiste: KI-Modell wählen, ARTEX steuern, Hell/Dunkel + DE/EN."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget,
)

from ..backend.ki_backend import DEFAULT_MODEL, MODEL_LABELS
from ..i18n import tr


class ModelBar(QWidget):
    modelChanged = Signal(str)
    artexStart = Signal()
    artexStop = Signal()
    artexOpen = Signal()
    toolboxRequested = Signal()
    themeToggled = Signal()
    langToggled = Signal()

    # Reihenfolge der Modelle in der Auswahl
    ORDER = ["bartowski", "uncensored"]

    def __init__(self, current_model: str = DEFAULT_MODEL, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)

        self.lbl_model = QLabel(tr("bar.model"))
        lay.addWidget(self.lbl_model)

        self.cmb = QComboBox()
        for key in self.ORDER:
            self.cmb.addItem(MODEL_LABELS.get(key, key), key)
        idx = self.cmb.findData(current_model)
        if idx >= 0:
            self.cmb.setCurrentIndex(idx)
        self.cmb.currentIndexChanged.connect(
            lambda _i: self.modelChanged.emit(self.cmb.currentData()))
        lay.addWidget(self.cmb, 1)

        self.btn_uncensored = QPushButton(tr("bar.model.reload"))
        self.btn_uncensored.setToolTip(
            "Setzt das Modell auf OpenUncensored, falls bartowski verweigert.")
        self.btn_uncensored.clicked.connect(self._to_uncensored)
        lay.addWidget(self.btn_uncensored)

        lay.addSpacing(16)
        self.btn_artex_start = QPushButton(tr("bar.artex.start"))
        self.btn_artex_stop = QPushButton(tr("bar.artex.stop"))
        self.btn_artex_open = QPushButton(tr("bar.artex.open"))
        self.btn_artex_start.clicked.connect(self.artexStart)
        self.btn_artex_stop.clicked.connect(self.artexStop)
        self.btn_artex_open.clicked.connect(self.artexOpen)
        for b in (self.btn_artex_start, self.btn_artex_stop, self.btn_artex_open):
            lay.addWidget(b)

        lay.addSpacing(8)
        self.btn_toolbox = QPushButton(tr("bar.toolbox"))
        self.btn_toolbox.clicked.connect(self.toolboxRequested)
        lay.addWidget(self.btn_toolbox)

        lay.addStretch(1)
        self.btn_theme = QPushButton(tr("bar.theme"))
        self.btn_lang = QPushButton(tr("bar.lang"))
        self.btn_theme.clicked.connect(self.themeToggled)
        self.btn_lang.clicked.connect(self.langToggled)
        lay.addWidget(self.btn_theme)
        lay.addWidget(self.btn_lang)

    def _to_uncensored(self) -> None:
        idx = self.cmb.findData("uncensored")
        if idx >= 0:
            self.cmb.setCurrentIndex(idx)   # löst modelChanged aus

    def current_model(self) -> str:
        return self.cmb.currentData()

    def retranslate(self) -> None:
        self.lbl_model.setText(tr("bar.model"))
        self.btn_uncensored.setText(tr("bar.model.reload"))
        self.btn_artex_start.setText(tr("bar.artex.start"))
        self.btn_artex_stop.setText(tr("bar.artex.stop"))
        self.btn_artex_open.setText(tr("bar.artex.open"))
        self.btn_toolbox.setText(tr("bar.toolbox"))
        self.btn_theme.setText(tr("bar.theme"))
        self.btn_lang.setText(tr("bar.lang"))
