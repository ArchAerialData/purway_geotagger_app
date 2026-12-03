from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QGroupBox,
    QListWidget,
    QFileDialog,
    QSpinBox,
    QCheckBox,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QFrame,
    QSizePolicy,
    QScrollArea,
)

from purway_geotagger.core.modes import common_parent, default_methane_log_base
from purway_geotagger.exif.exiftool_writer import is_exiftool_available
from purway_geotagger.gui.controllers import JobController
from purway_geotagger.gui.widgets.altitude_filter import AltitudeFilterControl, altitude_filter_summary
from purway_geotagger.gui.mode_state import ModeState
from purway_geotagger.gui.widgets.run_report_view import RunReportDialog
from purway_geotagger.gui.widgets.settings_dialog import SettingsDialog
from purway_geotagger.gui.widgets.drop_zone import DropZone
from purway_geotagger.gui.widgets.sticky_nav_row import StickyNavRow


class MethanePage(QWidget):
    back_requested = Signal()
    home_requested = Signal()
    run_another_requested = Signal()

    def __init__(self, state: ModeState, controller: JobController, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.controller = controller
        self._last_job_id: str | None = None
        self._last_job_stage: str | None = None
        self._last_run_folder: Path | None = None
        self.controller.jobs_changed.connect(self._on_jobs_changed)

        # Main Layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        nav_container = QWidget()
        nav_layout = QHBoxLayout(nav_container)
        self._nav_layout = nav_layout
        nav_layout.setContentsMargins(40, 16, 40, 0)
        nav_layout.setSpacing(8)
        self.nav_row = StickyNavRow()
        self.nav_row.back_requested.connect(self.back_requested.emit)
        self.nav_row.home_requested.connect(self.home_requested.emit)
        self.nav_context = QLabel("Run / Methane")
        self.nav_context.setProperty("cssClass", "breadcrumb")
        nav_layout.addWidget(self.nav_row, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        nav_layout.addWidget(self.nav_context, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        nav_layout.addStretch(1)
        main_layout.addWidget(nav_container)

        # Scroll Area for content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content_widget = QWidget()
        self.content_layout = QVBoxLayout(content_widget)
        self.content_layout.setContentsMargins(40, 40, 40, 40)
        self.content_layout.setSpacing(24)
        scroll.setWidget(content_widget)
        main_layout.addWidget(scroll)
        self._apply_responsive_spacing(self.width())

        title = QLabel("Methane Reports Only")
        title.setProperty("cssClass", "h1")
        self.content_layout.addWidget(title)

        # --- Section 1: Inputs ---
        input_card = QFrame()
        input_card.setProperty("cssClass", "card")
        input_layout = QVBoxLayout(input_card)
        input_layout.setContentsMargins(20, 20, 20, 20)
        input_layout.setSpacing(16)
        
        lbl_h2_in = QLabel("1) Add Inputs")
        lbl_h2_in.setProperty("cssClass", "h2")
        input_layout.addWidget(lbl_h2_in)

        input_layout.addWidget(QLabel("Drop Raw Data folders/files below:"))
        self.drop_zone = DropZone()
        self.drop_zone.paths_dropped.connect(self._on_paths_dropped)
        self.drop_zone.setMinimumHeight(120) 
        input_layout.addWidget(self.drop_zone)

        input_btn_row = QHBoxLayout()
        add_folder_btn = QPushButton("Add Folder…")
        add_folder_btn.clicked.connect(self._add_folder)
        add_files_btn = QPushButton("Add Files…")
        add_files_btn.clicked.connect(self._add_files)
        clear_btn = QPushButton("Clear Inputs")
        clear_btn.clicked.connect(self._clear_inputs)
        input_btn_row.addWidget(add_folder_btn)
        input_btn_row.addWidget(add_files_btn)
        input_btn_row.addStretch(1)
        input_btn_row.addWidget(clear_btn)
        input_layout.addLayout(input_btn_row)

        self.inputs_list = QListWidget()
        self.inputs_list.setMinimumHeight(80)
        input_layout.addWidget(self.inputs_list)
        
        self.content_layout.addWidget(input_card)

        # --- Section 2: Options ---
        options_card = QFrame()
        options_card.setProperty("cssClass", "card")
        options_layout = QVBoxLayout(options_card)
        options_layout.setContentsMargins(20, 20, 20, 20)
        options_layout.setSpacing(16)

        lbl_h2_opt = QLabel("2) Methane Options")
        lbl_h2_opt.setProperty("cssClass", "h2")
        options_layout.addWidget(lbl_h2_opt)

        threshold_row = QHBoxLayout()
        threshold_lbl = QLabel("PPM threshold:")
        threshold_lbl.setProperty("cssClass", "subtitle") # Use subtitle style for label
        threshold_row.addWidget(threshold_lbl)
        
        self.threshold_spin = QSpinBox()
        self.threshold_spin.setRange(1, 1_000_000)
        self.threshold_spin.setValue(max(1, int(self.state.methane_threshold)))
        self.threshold_spin.valueChanged.connect(self._on_threshold_changed)
        self.threshold_spin.setToolTip("Rows with PPM below this value are filtered out.")
        self.threshold_spin.setFixedWidth(100)
        threshold_row.addWidget(self.threshold_spin)
        
        unit_lbl = QLabel("PPM")
        unit_lbl.setProperty("cssClass", "subtitle")
        threshold_row.addWidget(unit_lbl)
        threshold_row.addStretch(1)
        options_layout.addLayout(threshold_row)

        self.kmz_chk = QCheckBox("Generate KMZ from cleaned CSV/XLSX (optional)")
        self.kmz_chk.setChecked(bool(self.state.methane_generate_kmz))
        self.kmz_chk.setToolTip("XLSX KMZs group retained rows by worksheet. Existing PAC values are preserved in cleaned tables; photo PAC is calculated independently.")
        self.kmz_chk.toggled.connect(self._on_kmz_toggled)
        options_layout.addWidget(self.kmz_chk)

        self.calibration_chk = QCheckBox("Exclude calibration readings below 1 m")
        self.calibration_chk.setChecked(self.state.methane_exclude_calibration)
        self.calibration_chk.setToolTip(
            "Remove rows with methane > 0 and relative altitude < 1 meter from cleaned CSV/XLSX and KMZ outputs. "
            "Missing/invalid altitude is retained for the remaining filters and reported. Photo metadata is unaffected."
        )
        self.calibration_chk.toggled.connect(self._on_calibration_toggled)
        options_layout.addWidget(self.calibration_chk)
        self.altitude_filter = AltitudeFilterControl(self.state)
        options_layout.addWidget(self.altitude_filter)

        self.cleaned_preview = QLabel()
        self.cleaned_preview.setProperty("cssClass", "subtitle")
        self.cleaned_preview.setWordWrap(True)
        
        self.kmz_preview = QLabel()
        self.kmz_preview.setProperty("cssClass", "subtitle")
        self.kmz_preview.setWordWrap(True)

        self.exif_note = QLabel(
            "EXIF note: Methane runs write metadata directly into source JPGs. "
            "If 'Create .bak before overwrite' is enabled in Settings, backups are saved under "
            "the run folder in BACKUPS/ as *.jpg.bak."
        )
        self.exif_note.setProperty("cssClass", "subtitle")
        self.exif_note.setWordWrap(True)
        
        options_layout.addWidget(self.cleaned_preview)
        options_layout.addWidget(self.kmz_preview)
        options_layout.addWidget(self.exif_note)
        
        self.content_layout.addWidget(options_card)

        # --- Section 3: Logs ---
        logs_card = QFrame()
        logs_card.setProperty("cssClass", "card")
        logs_layout = QVBoxLayout(logs_card)
        logs_layout.setContentsMargins(20, 20, 20, 20)
        logs_layout.setSpacing(16)

        lbl_h2_log = QLabel("3) Run Logs")
        lbl_h2_log.setProperty("cssClass", "h2")
        logs_layout.addWidget(lbl_h2_log)

        output_row = QHBoxLayout()
        log_lbl = QLabel("Logs saved to:")
        log_lbl.setProperty("cssClass", "subtitle")
        output_row.addWidget(log_lbl)
        
        self.log_location_edit = QLineEdit()
        self.log_location_edit.setReadOnly(True)
        output_row.addWidget(self.log_location_edit, 1)
        
        self.change_log_btn = QPushButton("Select Log Folder…")
        # standard button style
        self.change_log_btn.clicked.connect(self._change_log_location)
        output_row.addWidget(self.change_log_btn)
        
        self.view_log_btn = QPushButton("View log…")
        self.view_log_btn.setEnabled(False)
        self.view_log_btn.clicked.connect(self._view_log)
        output_row.addWidget(self.view_log_btn)
        logs_layout.addLayout(output_row)
        
        self.log_note = QLabel("")
        self.log_note.setProperty("cssClass", "subtitle")
        self.log_note.setWordWrap(True)
        logs_layout.addWidget(self.log_note)
        
        self.content_layout.addWidget(logs_card)

        # --- Actions ---
        actions_row = QHBoxLayout()
        self.view_log_btn2 = QPushButton("View log…")
        self.view_log_btn2.setEnabled(False)
        self.view_log_btn2.clicked.connect(self._view_log)
        actions_row.addWidget(self.view_log_btn2)
        self.view_outputs_btn = QPushButton("View output files…")
        self.view_outputs_btn.setVisible(False)
        self.view_outputs_btn.setEnabled(False)
        self.view_outputs_btn.clicked.connect(self._view_outputs)
        actions_row.addWidget(self.view_outputs_btn)

        actions_row.addStretch(1)

        self.run_another_btn = QPushButton("Run another folder")
        self.run_another_btn.setVisible(False)
        self.run_another_btn.clicked.connect(self._run_another)
        actions_row.addWidget(self.run_another_btn)

        self.run_btn = QPushButton("Run Methane")
        self.run_btn.setProperty("cssClass", "run")
        self.run_btn.setCursor(Qt.PointingHandCursor)
        self.run_btn.clicked.connect(self._run_methane)
        self.run_btn.setMinimumHeight(44)
        actions_row.addWidget(self.run_btn)

        self.content_layout.addLayout(actions_row)

        self.run_help = QLabel(
            "What happens when I click Run? Cleaned methane outputs are generated, EXIF metadata "
            "is written in-place on source JPGs, and run artifacts (log, manifest, summary) are saved."
        )
        self.run_help.setProperty("cssClass", "subtitle")
        self.run_help.setWordWrap(True)
        self.content_layout.addWidget(self.run_help)

        
        self.status_label = QLabel("")
        self.status_label.setProperty("cssClass", "subtitle")
        self.status_label.setWordWrap(True)
        self.content_layout.addWidget(self.status_label)

        self.content_layout.addStretch(1)

        self.refresh_summary()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_responsive_spacing(event.size().width())

    def _apply_responsive_spacing(self, width: int) -> None:
        # CHG-007: tune horizontal breathing room for common laptop widths.
        if width >= 1500:
            side, nav_top, content_top, content_bottom, gap = 48, 16, 34, 32, 24
        elif width >= 1200:
            side, nav_top, content_top, content_bottom, gap = 36, 14, 28, 28, 22
        elif width >= 1000:
            side, nav_top, content_top, content_bottom, gap = 28, 12, 22, 24, 20
        else:
            side, nav_top, content_top, content_bottom, gap = 20, 10, 18, 20, 18
        self._nav_layout.setContentsMargins(side, nav_top, side, 0)
        self.content_layout.setContentsMargins(side, content_top, side, content_bottom)
        self.content_layout.setSpacing(gap)
        self.nav_context.setVisible(width >= 980)

    def refresh_summary(self) -> None:
        self.inputs_list.clear()
        for p in self.state.inputs:
            self.inputs_list.addItem(str(p))
        self.threshold_spin.setValue(max(1, int(self.state.methane_threshold)))
        self.kmz_chk.setChecked(bool(self.state.methane_generate_kmz))
        self.calibration_chk.setChecked(self.state.methane_exclude_calibration)
        self.altitude_filter.sync_from_state()
        self._update_log_location()
        self._update_naming_preview()

    def reset_for_new_run(self) -> None:
        self._last_job_id = None
        self._last_job_stage = None
        self._last_run_folder = None
        self.status_label.setText("")
        self.run_another_btn.setVisible(False)
        self.view_outputs_btn.setVisible(False)
        self.state.inputs = []
        self.state.methane_threshold = 1000
        self.state.methane_generate_kmz = True
        self.state.methane_exclude_calibration = True
        self.state.methane_exclude_low_altitude = False
        self.state.methane_altitude_cutoff_m = 20.0
        self.state.methane_log_base = None
        self.refresh_summary()
        self._update_view_log_buttons()
        self._update_view_outputs_button()

    def _on_paths_dropped(self, paths: list[str]) -> None:
        self._add_inputs([Path(p) for p in paths])

    def _add_folder(self) -> None:
        start_dir = str(Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Select input folder", start_dir)
        if selected:
            self._add_inputs([Path(selected)])

    def _add_files(self) -> None:
        start_dir = str(Path.home())
        files, _ = QFileDialog.getOpenFileNames(self, "Select input files", start_dir, "Photos and metadata (*.jpg *.jpeg *.csv *.xlsx)")
        if files:
            self._add_inputs([Path(p) for p in files])

    def _add_inputs(self, paths: list[Path]) -> None:
        updated = list(self.state.inputs)
        for p in paths:
            if p not in updated:
                updated.append(p)
        self.state.inputs = updated
        self.refresh_summary()

    def _clear_inputs(self) -> None:
        self.state.inputs = []
        self.refresh_summary()

    def _on_threshold_changed(self, value: int) -> None:
        self.state.methane_threshold = max(1, int(value))
        self._update_naming_preview()

    def _on_calibration_toggled(self, enabled: bool) -> None:
        self.state.methane_exclude_calibration = enabled
        self._update_naming_preview()

    def _on_kmz_toggled(self, enabled: bool) -> None:
        self.state.methane_generate_kmz = enabled
        self._update_naming_preview()

    def _update_naming_preview(self) -> None:
        threshold = max(1, int(self.state.methane_threshold))
        self.cleaned_preview.setText(
            f"Cleaned CSV/XLSX name: *_Cleaned_{threshold}-PPM.csv / .xlsx "
            "(saved next to each source methane CSV/XLSX)"
        )
        self.kmz_preview.setVisible(self.kmz_chk.isChecked())
        if self.kmz_chk.isChecked():
            self.kmz_preview.setText(f"KMZ name: *_Cleaned_{threshold}-PPM.kmz (CSV) / *_Cleaned_{threshold}-PPM_XLSX.kmz (XLSX)")

    def _update_log_location(self) -> None:
        resolved = default_methane_log_base(self.state.inputs) if self.state.methane_log_base is None else self.state.methane_log_base
        text = str(resolved) if resolved else "Select inputs to determine log location."
        self.log_location_edit.setText(text)
        self.log_location_edit.setToolTip(text)
        self.log_note.setText(
            "Choose a different location if you want logs saved elsewhere."
            if self.state.inputs
            else ""
        )

    def _change_log_location(self) -> None:
        start_dir = str(default_methane_log_base(self.state.inputs) or Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Select log location", start_dir)
        if selected:
            self.state.methane_log_base = Path(selected)
            self._update_log_location()

    def _run_methane(self) -> None:
        if not self.state.inputs:
            QMessageBox.information(self, "No inputs", "Add input folders or files before running.")
            return
        if not is_exiftool_available():
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("ExifTool required")
            msg.setText(
                "ExifTool is required to write EXIF metadata.\n\n"
                "Install ExifTool or set its path in Settings."
            )
            open_btn = msg.addButton("Open Settings", QMessageBox.AcceptRole)
            msg.addButton(QMessageBox.Cancel)
            msg.exec()
            if msg.clickedButton() == open_btn:
                dlg = SettingsDialog(self.controller.settings, parent=self)
                dlg.exec()
            return

        confirm_message = (
            "Methane mode writes EXIF metadata in-place on source JPGs.\n"
            f"{self._backup_behavior_text()}\n"
            f"Exclude calibration below 1 m: {'Yes' if self.state.methane_exclude_calibration else 'No'}\n"
            f"{altitude_filter_summary(self.state)}\n\n"
            "Continue?"
        )
        if not self._confirm_run(
            confirm_message,
            "confirm_methane",
            "Confirm in-place EXIF write",
        ):
            return

        progress_bar = self.window().progress if hasattr(self.window(), "progress") else None
        if progress_bar:
            progress_bar.setVisible(True)
        self.run_btn.setEnabled(False)
        self.run_another_btn.setVisible(False)
        self.view_outputs_btn.setVisible(False)
        self.status_label.setText("Running methane job...")
        job = self.controller.start_job_from_mode_state(self.state, progress_bar)
        self._last_job_id = job.id if job else None
        self._last_job_stage = None
        self._last_run_folder = job.run_folder if job else None
        self._update_view_log_buttons()
        self._update_view_outputs_button()

    def _on_jobs_changed(self) -> None:
        if not self._last_job_id:
            return
        job = next((j for j in self.controller.jobs if j.id == self._last_job_id), None)
        if not job:
            return
        if self._last_run_folder is None:
            self._last_run_folder = job.run_folder
            self._update_view_log_buttons()
        if job.state.stage != self._last_job_stage:
            self._last_job_stage = job.state.stage
        if job.state.stage in ("DONE", "FAILED", "CANCELLED"):
            self.run_btn.setEnabled(True)
            self.run_another_btn.setVisible(True)
            self.view_outputs_btn.setVisible(True)
            if job.state.stage == "DONE":
                self.status_label.setText("Completed successfully.")
            elif job.state.stage == "CANCELLED":
                self.status_label.setText("Cancelled.")
            else:
                msg = job.state.message or "Job failed."
                self.status_label.setText(f"Failed: {msg}")
                self._show_failure_popup(msg)
            self._update_view_log_buttons()
            self._update_view_outputs_button()

    def _log_path(self) -> Path | None:
        if not self._last_run_folder:
            return None
        return self._last_run_folder / "run_log.txt"

    def _summary_path(self) -> Path | None:
        if not self._last_run_folder:
            return None
        return self._last_run_folder / "run_summary.json"

    def _update_view_log_buttons(self) -> None:
        log_path = self._log_path()
        enabled = bool(log_path and log_path.exists())
        self.view_log_btn.setEnabled(enabled)
        self.view_log_btn2.setEnabled(enabled)

    def _update_view_outputs_button(self) -> None:
        summary_path = self._summary_path()
        enabled = bool(summary_path and summary_path.exists())
        self.view_outputs_btn.setEnabled(enabled)

    def _view_log(self) -> None:
        if not self._last_run_folder:
            QMessageBox.information(self, "Log not available", "Run log not available yet.")
            return
        dlg = RunReportDialog(self._last_run_folder, parent=self)
        dlg.exec()

    def _view_outputs(self) -> None:
        if not self._last_run_folder:
            QMessageBox.information(self, "Outputs not available", "Run outputs not available yet.")
            return
        dlg = RunReportDialog(self._last_run_folder, parent=self)
        dlg.exec()

    def _show_failure_popup(self, message: str) -> None:
        if not message:
            message = "Job failed."
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Warning)
        msg.setWindowTitle("Methane run failed")
        msg.setText(message)
        view_btn = msg.addButton("View Log", QMessageBox.AcceptRole)
        msg.addButton(QMessageBox.Ok)
        msg.exec()
        if msg.clickedButton() == view_btn:
            self._view_log()

    def _backup_behavior_text(self) -> str:
        if self.controller.settings.create_backup_on_overwrite:
            return (
                "Backup behavior: enabled; original JPGs are copied to BACKUPS/ as *.jpg.bak "
                "before overwrite."
            )
        return "Backup behavior: disabled in Settings; no .bak copy is created before overwrite."

    def _confirm_run(self, message: str, setting_attr: str, title: str) -> bool:
        settings = self.controller.settings
        if not getattr(settings, setting_attr, True):
            return True
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle(title)
        msg.setText(message)
        checkbox = QCheckBox("Don't show again")
        msg.setCheckBox(checkbox)
        yes_btn = msg.addButton("Yes", QMessageBox.AcceptRole)
        msg.addButton("No", QMessageBox.RejectRole)
        msg.exec()
        if msg.clickedButton() == yes_btn:
            if checkbox.isChecked():
                setattr(settings, setting_attr, False)
                settings.save()
            return True
        return False

    def _run_another(self) -> None:
        self.run_another_requested.emit()
        main = self.window()
        progress = getattr(main, "progress", None)
        if progress is not None:
            progress.setValue(0)
            progress.setVisible(False)
        self.home_requested.emit()
