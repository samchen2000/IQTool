"""Dynamic ParamSpec-driven parameter editor (sliders, spinboxes, combos, checkboxes, 3x3 CCM matrix)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from iq_ap.core.operator_base import ImageOperator, ParamSpec


class ParamPanel(QWidget):
    """Generates interactive Qt controls purely from an operator's `ParamSpec` list."""

    # (step_index, updated_params, is_interactive_drag, record_undo)
    params_changed = Signal(int, dict, bool, bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._step_index: int = -1
        self._params: dict[str, Any] = {}
        self._suppress = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        self.header_label = QLabel("算子參數")
        self.header_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        outer.addWidget(self.header_label)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._form = QFormLayout(self._container)
        self._form.setContentsMargins(4, 4, 4, 4)
        self._scroll.setWidget(self._container)
        outer.addWidget(self._scroll)

    def set_operator(self, step_index: int, op: ImageOperator, params: dict[str, Any]) -> None:
        self._suppress = True
        self._step_index = step_index
        self._params = deepcopy(op.sanitize_params(params))
        self.header_label.setText(f"參數調整 — {op.display_name}")

        # Rebuild container cleanly
        self._container = QWidget()
        self._form = QFormLayout(self._container)
        self._form.setContentsMargins(4, 4, 4, 4)

        for spec in op.param_specs():
            val = self._params.get(spec.name, spec.default)
            widget = self._build_control(spec, val)
            self._form.addRow(spec.label, widget)

        self._scroll.setWidget(self._container)
        self._suppress = False

    def _emit_change(self, *, interactive: bool, record_undo: bool) -> None:
        if self._suppress or self._step_index < 0:
            return
        self.params_changed.emit(self._step_index, deepcopy(self._params), interactive, record_undo)

    def _build_control(self, spec: ParamSpec, value: Any) -> QWidget:
        if spec.param_type == "float":
            return self._build_float_control(spec, float(value))
        if spec.param_type == "int":
            return self._build_int_control(spec, int(value))
        if spec.param_type == "bool":
            return self._build_bool_control(spec, bool(value))
        if spec.param_type == "choice":
            return self._build_choice_control(spec, str(value))
        if spec.param_type == "matrix3x3":
            return self._build_matrix_control(spec, value)
        return QLabel(str(value))

    def _build_float_control(self, spec: ParamSpec, value: float) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)

        min_v = spec.min_val if spec.min_val is not None else -10.0
        max_v = spec.max_val if spec.max_val is not None else 10.0
        step = spec.step if spec.step is not None else 0.01
        steps_count = max(1, int(round((max_v - min_v) / step)))

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, steps_count)
        slider.setValue(int(round((value - min_v) / step)))

        spin = QDoubleSpinBox()
        spin.setRange(min_v, max_v)
        spin.setSingleStep(step)
        spin.setDecimals(3 if step < 0.01 else 2)
        spin.setValue(value)
        spin.setFixedWidth(74)

        def _on_slider_moved(pos: int) -> None:
            v = min_v + pos * step
            spin.blockSignals(True)
            spin.setValue(v)
            spin.blockSignals(False)
            self._params[spec.name] = v
            self._emit_change(interactive=True, record_undo=False)

        def _on_slider_released() -> None:
            v = min_v + slider.value() * step
            self._params[spec.name] = v
            self._emit_change(interactive=False, record_undo=True)

        def _on_spin_changed(v: float) -> None:
            slider.blockSignals(True)
            slider.setValue(int(round((v - min_v) / step)))
            slider.blockSignals(False)
            self._params[spec.name] = float(v)
            self._emit_change(interactive=False, record_undo=True)

        slider.sliderMoved.connect(_on_slider_moved)
        slider.sliderReleased.connect(_on_slider_released)
        spin.valueChanged.connect(_on_spin_changed)

        row.addWidget(slider, stretch=1)
        row.addWidget(spin)
        return holder

    def _build_int_control(self, spec: ParamSpec, value: int) -> QWidget:
        spin = QSpinBox()
        spin.setRange(
            int(spec.min_val) if spec.min_val is not None else -100,
            int(spec.max_val) if spec.max_val is not None else 100,
        )
        spin.setValue(value)

        def _changed(v: int) -> None:
            self._params[spec.name] = int(v)
            self._emit_change(interactive=False, record_undo=True)

        spin.valueChanged.connect(_changed)
        return spin

    def _build_bool_control(self, spec: ParamSpec, value: bool) -> QWidget:
        cb = QCheckBox()
        cb.setChecked(value)

        def _toggled(checked: bool) -> None:
            self._params[spec.name] = bool(checked)
            self._emit_change(interactive=False, record_undo=True)

        cb.toggled.connect(_toggled)
        return cb

    def _build_choice_control(self, spec: ParamSpec, value: str) -> QWidget:
        combo = QComboBox()
        for ch in spec.choices or ():
            combo.addItem(ch)
        idx = combo.findText(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

        def _changed(text: str) -> None:
            self._params[spec.name] = text
            self._emit_change(interactive=False, record_undo=True)

        combo.currentTextChanged.connect(_changed)
        return combo

    def _build_matrix_control(self, spec: ParamSpec, value: Any) -> QWidget:
        box = QGroupBox()
        grid = QGridLayout(box)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setSpacing(4)

        mat = [[float(c) for c in row] for row in value]
        self._params[spec.name] = mat

        for r in range(3):
            for c in range(3):
                spin = QDoubleSpinBox()
                spin.setRange(-4.0, 4.0)
                spin.setSingleStep(0.05)
                spin.setDecimals(3)
                spin.setValue(mat[r][c])

                def _make_handler(rr: int, cc: int) -> Any:
                    def _on_val(v: float) -> None:
                        self._params[spec.name][rr][cc] = float(v)
                        self._emit_change(interactive=False, record_undo=True)

                    return _on_val

                spin.valueChanged.connect(_make_handler(r, c))
                grid.addWidget(spin, r, c)

        return box
