"""Kopfzeile: Titel des Bereichs, KI-Modell, Fallback und LLM-Parameter.

Engine-Wahl, Start/Stop und die Dienste sitzen in der Seitenleiste (sidebar.py).
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from ..backend import gufo_backend
from ..backend.ki_backend import DEFAULT_MODEL, MODEL_LABELS, MODEL_ORDER
from ..i18n import tr
from .safety import guard
from .widgets import Combo, ElideLabel, HelpButton, ThemedButton


class ModelBar(QWidget):
    modelChanged = Signal(str)    # Modell-Key
    paramsRequested = Signal()    # Parameter-Dialog

    def __init__(self, current_model: str = DEFAULT_MODEL, parent=None) -> None:
        super().__init__(parent)
        self._engine = "ki"
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        self._title = ElideLabel("", "title")
        self._sub = ElideLabel("", "dim")
        titles.addWidget(self._title)
        titles.addWidget(self._sub)
        h.addLayout(titles, 2)

        self.cmb = Combo()
        self.cmb.setMinimumWidth(220)
        self.cmb.setMaximumWidth(430)
        self.cmb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.cmb.setAccessibleName(tr("bar.model"))
        self.cmb.setToolTip(tr("bar.model"))
        self.cmb.currentIndexChanged.connect(self._on_model)
        h.addWidget(self.cmb, 3)

        self.btn_help = HelpButton("model")
        h.addWidget(self.btn_help)

        self.btn_uncensored = ThemedButton(tr("bar.model.reload"), "refresh")
        self.btn_uncensored.setToolTip(tr("bar.model.reload.tip"))
        self.btn_uncensored.clicked.connect(self._to_fallback)
        h.addWidget(self.btn_uncensored)

        self.btn_params = ThemedButton(tr("bar.params"), "sliders")
        self.btn_params.clicked.connect(self.paramsRequested)
        h.addWidget(self.btn_params)

        self._populate_models("ki", current_model)

    # ------------------------------------------------------------ intern ----
    def _populate_models(self, engine: str, current: str | None = None) -> None:
        self.cmb.blockSignals(True)
        self.cmb.clear()
        if engine == "gufo":
            order, labels = gufo_backend.MODEL_ORDER, gufo_backend.MODEL_LABELS
            default = gufo_backend.DEFAULT_MODEL
        else:
            order, labels = MODEL_ORDER, MODEL_LABELS
            default = DEFAULT_MODEL
        for key in order:
            self.cmb.addItem(labels.get(key, key), key)
        want = current if current in order else default
        idx = self.cmb.findData(want)
        if idx >= 0:
            self.cmb.setCurrentIndex(idx)
        self.cmb.blockSignals(False)
        self.btn_uncensored.setEnabled(engine == "ki" and len(MODEL_ORDER) > 1)

    @guard
    def _on_model(self, _i: int) -> None:
        self.modelChanged.emit(self.current_model())

    @guard
    def _to_fallback(self) -> None:
        # zweiter Eintrag der ki-Liste gilt als Fallback (z. B. uncensored)
        if self._engine != "ki" or len(MODEL_ORDER) < 2:
            return
        idx = self.cmb.findData(MODEL_ORDER[1])
        if idx >= 0:
            self.cmb.setCurrentIndex(idx)   # löst modelChanged aus

    # ------------------------------------------------------------ öffentlich ----
    def set_title(self, title: str, subtitle: str) -> None:
        self._title.set_full(title)
        self._sub.set_full(subtitle)

    def set_engine(self, engine: str, model: str | None = None) -> None:
        """Modelle der Engine anzeigen. `model` = zuletzt gewähltes Modell."""
        self._engine = engine
        self._populate_models(engine, model)
        self.modelChanged.emit(self.current_model())

    def current_model(self) -> str:
        return self.cmb.currentData() or ""

    def restyle(self) -> None:
        self.btn_help.restyle()
        self.btn_uncensored.restyle()
        self.btn_params.restyle()

    def retranslate(self) -> None:
        self.cmb.setToolTip(tr("bar.model"))
        self.btn_uncensored.setText(tr("bar.model.reload"))
        self.btn_uncensored.setToolTip(tr("bar.model.reload.tip"))
        self.btn_params.setText(tr("bar.params"))
