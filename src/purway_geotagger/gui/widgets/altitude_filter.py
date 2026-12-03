"""Shared cleaned-output altitude controls for Methane and Combined."""
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QHBoxLayout, QWidget

from purway_geotagger.gui.mode_state import ModeState


def altitude_filter_summary(state: ModeState) -> str:
    value = f"{state.methane_altitude_cutoff_m:g} m" if state.methane_exclude_low_altitude else "Off"
    return f"Exclude relative altitude at or below: {value}"


class AltitudeFilterControl(QWidget):
    def __init__(self, state: ModeState, parent=None):
        super().__init__(parent)
        self.state = state
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.enabled_check = QCheckBox("Exclude relative altitude at or below:")
        self.cutoff_spin = QDoubleSpinBox()
        self.cutoff_spin.setRange(0, 100_000)
        self.cutoff_spin.setDecimals(2)
        self.cutoff_spin.setSuffix(" m")
        self.cutoff_spin.setMinimumWidth(110)
        self.cutoff_spin.setAccessibleName("Relative altitude exclusion cutoff in meters")
        self.setToolTip(
            "Exclude rows at or below this relative altitude from cleaned CSV/XLSX and their KMZs. "
            "For example, 20 excludes 20 m and lower. Missing/invalid altitude is retained for "
            "other filters and reported. Photo matching, metadata and Encroachment are unaffected."
        )
        layout.addWidget(self.enabled_check)
        layout.addWidget(self.cutoff_spin)
        layout.addStretch()
        self.sync_from_state()
        self.enabled_check.toggled.connect(self._toggle)
        self.cutoff_spin.valueChanged.connect(self._value_changed)

    def sync_from_state(self):
        with QSignalBlocker(self.enabled_check), QSignalBlocker(self.cutoff_spin):
            self.enabled_check.setChecked(self.state.methane_exclude_low_altitude)
            self.cutoff_spin.setValue(self.state.methane_altitude_cutoff_m)
            self.cutoff_spin.setEnabled(self.state.methane_exclude_low_altitude)

    def _toggle(self, enabled):
        self.state.methane_exclude_low_altitude = enabled
        self.cutoff_spin.setEnabled(enabled)

    def _value_changed(self, value):
        self.state.methane_altitude_cutoff_m = value
