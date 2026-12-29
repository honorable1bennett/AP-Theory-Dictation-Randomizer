import os
import sys
import shutil
import tempfile
import webbrowser
import pygame

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTabWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QProgressBar, QSpinBox,
    QComboBox, QCheckBox, QPlainTextEdit, QLineEdit, QFileDialog,
    QMessageBox, QFrame, QSizePolicy, QStatusBar
)
from PyQt6.QtGui import QPixmap, QFont, QKeySequence

import sight_singing_generator as ssg
import melodic_dictation_generator as mdg
import harmonic_dictation_generator as hdg
import runtime_env

class SightSingingGeneratorWorker(QThread):
    """
    Background worker thread to compile sight singing exercise series (.musicxml & .png).
    Supports dynamic curriculum scaling across any custom total_days.
    """
    progress = pyqtSignal(int, str)
    log = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, start_day, end_day, gen_major, gen_minor, output_dir, total_days=366):
        super().__init__()
        self.start_day = start_day
        self.end_day = end_day
        self.gen_major = gen_major
        self.gen_minor = gen_minor
        self.output_dir = output_dir
        self.total_days = total_days
        self.is_cancelled = False

    def run(self):
        try:
            tasks = []
            for d in range(self.start_day, self.end_day + 1):
                if self.gen_major:
                    tasks.append((d, 'major'))
                if self.gen_minor:
                    tasks.append((d, 'minor'))

            total_items = len(tasks)
            if total_items == 0:
                self.finished.emit(True, "No exercises selected.")
                return

            pad_len = max(3, len(str(self.total_days)))
            self.log.emit(f"Starting Sight Singing generation: {total_items} exercises (Days {self.start_day} to {self.end_day} of {self.total_days}-day curriculum)...")
            os.makedirs(self.output_dir, exist_ok=True)

            for idx, (day_num, mode) in enumerate(tasks):
                if self.is_cancelled:
                    self.log.emit("Generation cancelled by user.")
                    self.finished.emit(False, "Generation cancelled by user.")
                    return

                pct = int((idx / total_items) * 100)
                status_str = f"Day {day_num:0{pad_len}d}/{self.total_days} ({mode.capitalize()}): Generating Sheet Music..."
                self.progress.emit(pct, status_str)

                xml_p, png_p, info = ssg.generate_and_export_exercise(day_num, mode, self.output_dir, total_days=self.total_days)
                cadence_desc = "Plagal (Fa->Do)" if info.get('plagal') else "Authentic"
                sec_desc = " + Secondary Accidental" if info.get('secondary') else ""
                clef_desc = info.get('clef', 'treble').capitalize()
                self.log.emit(f"Created: Day {day_num:0{pad_len}d}/{self.total_days} {mode.capitalize()} | Clef: {clef_desc} | Key: {info['key']} | Meter: {info['meter']} | Cadence: {cadence_desc}{sec_desc}")

            self.progress.emit(100, "Completed!")
            self.finished.emit(True, f"Successfully generated {total_items} exercises in:\n'{self.output_dir}'")
        except Exception as e:
            self.finished.emit(False, f"Sight Singing generation failed: {e}")

class MelodicDictationWorker(QThread):
    """
    Background worker thread to compile Melodic Dictation sets:
    - Student Worksheet PNGs (Key, Meter, Clef, First note, blank measures)
    - Answer Key PNGs & MusicXML
    - Peak-Normalized 0dB Audio MP3s (60-90 BPM)
    - Rehearsal Videos MP4 (3 plays, two 30s countdown pauses, 2-minute answer reveal)
    """
    progress = pyqtSignal(int, str)
    log = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, start_day, end_day, gen_major, gen_minor, output_dir, total_days=366,
                 gen_student=True, gen_answer=True, gen_audio=True, gen_video=True):
        super().__init__()
        self.start_day = start_day
        self.end_day = end_day
        self.gen_major = gen_major
        self.gen_minor = gen_minor
        self.output_dir = output_dir
        self.total_days = total_days
        self.gen_student = gen_student
        self.gen_answer = gen_answer
        self.gen_audio = gen_audio
        self.gen_video = gen_video
        self.is_cancelled = False

    def run(self):
        try:
            tasks = []
            for d in range(self.start_day, self.end_day + 1):
                if self.gen_major:
                    tasks.append((d, 'major'))
                if self.gen_minor:
                    tasks.append((d, 'minor'))

            total_items = len(tasks)
            if total_items == 0:
                self.finished.emit(True, "No exercises selected.")
                return

            pad_len = max(3, len(str(self.total_days)))
            self.log.emit(f"Starting Melodic Dictation generation: {total_items} sets (Days {self.start_day} to {self.end_day} of {self.total_days}-day curriculum)...")
            os.makedirs(self.output_dir, exist_ok=True)

            for idx, (day_num, mode) in enumerate(tasks):
                if self.is_cancelled:
                    self.log.emit("Generation cancelled by user.")
                    self.finished.emit(False, "Generation cancelled by user.")
                    return

                pct = int((idx / total_items) * 100)
                status_str = f"Day {day_num:0{pad_len}d}/{self.total_days} ({mode.capitalize()}): Preparing materials..."
                self.progress.emit(pct, status_str)

                def check_cancel():
                    return self.is_cancelled

                def on_sub_progress(sub_desc):
                    self.progress.emit(pct, f"Day {day_num:0{pad_len}d}/{self.total_days} ({mode.capitalize()}): {sub_desc}")

                info = mdg.generate_and_export_dictation(
                    day_num=day_num,
                    mode=mode,
                    output_dir=self.output_dir,
                    total_days=self.total_days,
                    gen_student=self.gen_student,
                    gen_answer=self.gen_answer,
                    gen_audio=self.gen_audio,
                    gen_video=self.gen_video,
                    is_cancelled_callback=check_cancel,
                    progress_callback=on_sub_progress
                )

                cadence_desc = "Plagal (Fa->Do)" if info.get('plagal') else "Authentic"
                sec_desc = " + Secondary Accidental" if info.get('secondary') else ""
                clef_desc = info.get('clef', 'treble').capitalize()

                created_types = []
                if info.get('student_png'): created_types.append("Worksheet")
                if info.get('ans_png'): created_types.append("Answer")
                if info.get('mp3'): created_types.append("Audio")
                if info.get('mp4'): created_types.append("Video")
                types_str = ", ".join(created_types)

                self.log.emit(f"Created: Day {day_num:0{pad_len}d}/{self.total_days} {mode.capitalize()} | Clef: {clef_desc} | Key: {info['key']} | Meter: {info['meter']} | Cadence: {cadence_desc}{sec_desc} [{types_str}]")

            self.progress.emit(100, "Completed!")
            self.finished.emit(True, f"Successfully generated {total_items} dictation packages in:\n'{self.output_dir}'")
        except Exception as e:
            self.finished.emit(False, f"Melodic Dictation generation failed: {e}")

class HarmonicDictationWorker(QThread):
    """
    Background worker thread to compile Harmonic Dictation sets:
    - Student Worksheet PNGs (Grand staff, first Soprano & Bass notes given, Roman numeral underline)
    - Expected Student Answer PNGs (Soprano and Bass only with Roman Numeral Analysis)
    - Full Clarification Answer Key PNGs & MusicXML (Complete SATB 4-voice texture + Roman numerals)
    - Peak-Normalized 0dB Audio MP3s (Balanced inner voice velocity, 60-90 BPM)
    - Class Rehearsal Videos MP4 (3 plays, two 30s countdown pauses, 2-minute dual answer reveal)
    """
    progress = pyqtSignal(int, str)
    log = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, start_day, end_day, gen_major, gen_minor, output_dir, total_days=366,
                 gen_student=True, gen_expected=True, gen_full=True, gen_audio=True, gen_video=True):
        super().__init__()
        self.start_day = start_day
        self.end_day = end_day
        self.gen_major = gen_major
        self.gen_minor = gen_minor
        self.output_dir = output_dir
        self.total_days = total_days
        self.gen_student = gen_student
        self.gen_expected = gen_expected
        self.gen_full = gen_full
        self.gen_audio = gen_audio
        self.gen_video = gen_video
        self.is_cancelled = False

    def run(self):
        try:
            tasks = []
            for d in range(self.start_day, self.end_day + 1):
                if self.gen_major:
                    tasks.append((d, 'major'))
                if self.gen_minor:
                    tasks.append((d, 'minor'))

            total_items = len(tasks)
            if total_items == 0:
                self.finished.emit(True, "No exercises selected.")
                return

            pad_len = max(3, len(str(self.total_days)))
            self.log.emit(f"Starting Harmonic Dictation generation: {total_items} sets (Days {self.start_day} to {self.end_day} of {self.total_days}-day curriculum)...")
            os.makedirs(self.output_dir, exist_ok=True)

            for idx, (day_num, mode) in enumerate(tasks):
                if self.is_cancelled:
                    self.log.emit("Generation cancelled by user.")
                    self.finished.emit(False, "Generation cancelled by user.")
                    return

                pct = int((idx / total_items) * 100)
                status_str = f"Day {day_num:0{pad_len}d}/{self.total_days} ({mode.capitalize()}): Preparing harmonic package..."
                self.progress.emit(pct, status_str)

                def check_cancel():
                    return self.is_cancelled

                def on_sub_progress(sub_desc):
                    self.progress.emit(pct, f"Harmonic Day {day_num:0{pad_len}d}/{self.total_days} ({mode.capitalize()}): {sub_desc}")

                info = hdg.generate_and_export_harmonic_dictation(
                    day_num=day_num,
                    mode=mode,
                    output_dir=self.output_dir,
                    total_days=self.total_days,
                    gen_student=self.gen_student,
                    gen_expected=self.gen_expected,
                    gen_full=self.gen_full,
                    gen_audio=self.gen_audio,
                    gen_video=self.gen_video,
                    is_cancelled_callback=check_cancel,
                    progress_callback=on_sub_progress
                )

                created_types = []
                if info.get('student_png'): created_types.append("Worksheet")
                if info.get('expected_png'): created_types.append("Expected")
                if info.get('full_png'): created_types.append("FullSATB")
                if info.get('mp3'): created_types.append("Audio")
                if info.get('mp4'): created_types.append("Video")
                types_str = ", ".join(created_types)

                self.log.emit(f"Created: Harmonic Day {day_num:0{pad_len}d}/{self.total_days} {mode.capitalize()} | Key: {info['key']} | Tempo: {info['tempo']} BPM | [{info['progression']}] [{types_str}]")

            self.progress.emit(100, "Completed!")
            self.finished.emit(True, f"Successfully generated {total_items} harmonic dictation packages in:\n'{self.output_dir}'")
        except Exception as e:
            self.finished.emit(False, f"Harmonic Dictation generation failed: {e}")

class APMusicTheoryApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AP Music Theory — Sight Singing & Dictation Suite")
        self.resize(1240, 860)
        self.setMinimumSize(980, 680)

        # Pygame mixer initialization for audio previews
        try:
            pygame.mixer.init()
        except Exception:
            pass

        # Worker threads
        self.ss_worker = None
        self.md_worker = None
        self.hd_worker = None

        # Preview state
        self.md_preview_info = None
        self.md_is_playing = False
        self.hd_preview_info = None
        self.hd_is_playing = False

        # Audio playback polling timer to auto-reset Play button when playback completes
        self.audio_poll_timer = QTimer(self)
        self.audio_poll_timer.setInterval(150)
        self.audio_poll_timer.timeout.connect(self.check_audio_playback_status)
        self.audio_poll_timer.start()

        self.init_ui()
        self.apply_dark_theme()
        QTimer.singleShot(300, self._check_musescore_available)

    def _check_musescore_available(self):
        if runtime_env.get_musescore_bin():
            return

        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle("MuseScore 4 Required")
        msg.setText("MuseScore 4 was not detected on this computer.")
        msg.setInformativeText(
            "This app uses MuseScore 4 (free) to engrave sheet music PNGs and render piano audio.\n\n"
            "Click 'Download MuseScore 4' to install it, or click 'Locate MuseScore...' if it is "
            "already installed in a custom folder."
        )
        download_btn = msg.addButton("Download MuseScore 4", QMessageBox.ButtonRole.AcceptRole)
        locate_btn = msg.addButton("Locate MuseScore...", QMessageBox.ButtonRole.ActionRole)
        msg.addButton("Continue Anyway", QMessageBox.ButtonRole.RejectRole)
        msg.exec()

        clicked = msg.clickedButton()
        if clicked == download_btn:
            webbrowser.open("https://musescore.org/en/download")
        elif clicked == locate_btn:
            file_filter = "Executables (*.exe);;All Files (*)" if sys.platform == "win32" else "All Files (*)"
            chosen, _ = QFileDialog.getOpenFileName(
                self, "Locate MuseScore 4 Executable", os.path.expanduser("~"), file_filter
            )
            if chosen:
                runtime_env.set_musescore_bin(chosen)

    def check_audio_playback_status(self):
        try:
            is_busy = pygame.mixer.music.get_busy()
        except Exception:
            is_busy = False

        if not is_busy:
            if self.md_is_playing:
                self.md_is_playing = False
                self.md_play_audio_btn.setText("▶ Play Audio")
                self.md_play_audio_btn.setStyleSheet("QPushButton { background-color: #f59e0b; color: black; padding: 4px 12px; border-radius: 4px; font-weight: bold; } QPushButton:hover { background-color: #d97706; }")
            if self.hd_is_playing:
                self.hd_is_playing = False
                self.hd_play_audio_btn.setText("▶ Play Audio")
                self.hd_play_audio_btn.setStyleSheet("QPushButton { background-color: #f59e0b; color: black; padding: 4px 12px; border-radius: 4px; font-weight: bold; } QPushButton:hover { background-color: #d97706; }")

    def init_ui(self):
        self.tab_widget = QTabWidget()
        self.setCentralWidget(self.tab_widget)

        # TAB 1: Sight Singing Generator
        self.tab_ss = QWidget()
        self.init_tab_sight_singing()
        self.tab_widget.addTab(self.tab_ss, "🎶 Sight Singing Series Generator")

        # TAB 2: Melodic Dictation & Video Producer
        self.tab_md = QWidget()
        self.init_tab_melodic_dictation()
        self.tab_widget.addTab(self.tab_md, "✍️ Melodic Dictation & Video Producer")

        # TAB 3: Harmonic Dictation & Video Producer
        self.tab_hd = QWidget()
        self.init_tab_harmonic_dictation()
        self.tab_widget.addTab(self.tab_hd, "🎹 Harmonic Dictation & Video Producer")

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready. Select a dictation or sight singing module to begin.")

    # =========================================================================
    # TAB 1: SIGHT SINGING GENERATOR
    # =========================================================================
    def init_tab_sight_singing(self):
        layout = QVBoxLayout(self.tab_ss)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        config_panel = QFrame()
        config_panel.setObjectName("TopPanel")
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(15, 12, 15, 12)
        config_layout.setSpacing(10)

        # Row 1: Destination folder
        folder_row = QHBoxLayout()
        folder_lbl = QLabel("Output Folder:")
        folder_lbl.setStyleSheet("font-weight: bold; color: #94a3b8;")
        self.ss_out_dir_edit = QLineEdit()
        self.ss_out_dir_edit.setObjectName("FolderEdit")
        default_dir = os.path.join(os.path.expanduser("~"), "Downloads", "Sight Singing Series")
        self.ss_out_dir_edit.setText(default_dir)
        self.ss_browse_btn = QPushButton("Browse Folder...")
        self.ss_browse_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ss_browse_btn.clicked.connect(self.ss_browse_folder)
        folder_row.addWidget(folder_lbl)
        folder_row.addWidget(self.ss_out_dir_edit)
        folder_row.addWidget(self.ss_browse_btn)
        config_layout.addLayout(folder_row)

        # Row 2: Preset curriculum & Range
        range_row = QHBoxLayout()
        preset_lbl = QLabel("Curriculum Preset:")
        preset_lbl.setStyleSheet("font-weight: bold; color: #94a3b8;")
        self.ss_preset_combo = QComboBox()
        self.ss_preset_combo.addItems([
            "Full Year (366 Days)",
            "School Year (180 Days)",
            "One Semester (90 Days)",
            "Two Months (60 Days)",
            "One Month Crash Course (30 Days)",
            "Two Weeks (14 Days)",
            "Custom Total Days"
        ])
        self.ss_preset_combo.currentIndexChanged.connect(self.ss_on_preset_changed)

        total_days_lbl = QLabel("Total Days:")
        total_days_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px; font-weight: bold;")
        self.ss_total_days = QSpinBox()
        self.ss_total_days.setRange(1, 1000)
        self.ss_total_days.setValue(366)
        self.ss_total_days.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")
        self.ss_total_days.valueChanged.connect(self.ss_on_total_days_changed)

        start_lbl = QLabel("Start Day:")
        start_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px;")
        self.ss_start_day = QSpinBox()
        self.ss_start_day.setRange(1, 1000)
        self.ss_start_day.setValue(1)
        self.ss_start_day.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")

        end_lbl = QLabel("End Day:")
        end_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px;")
        self.ss_end_day = QSpinBox()
        self.ss_end_day.setRange(1, 1000)
        self.ss_end_day.setValue(366)
        self.ss_end_day.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")

        range_row.addWidget(preset_lbl)
        range_row.addWidget(self.ss_preset_combo)
        range_row.addWidget(total_days_lbl)
        range_row.addWidget(self.ss_total_days)
        range_row.addWidget(start_lbl)
        range_row.addWidget(self.ss_start_day)
        range_row.addWidget(end_lbl)
        range_row.addWidget(self.ss_end_day)
        range_row.addStretch()
        config_layout.addLayout(range_row)

        # Row 3: Exercise types & action buttons
        action_row = QHBoxLayout()
        self.ss_major_cb = QCheckBox("Generate Major (Do-based)")
        self.ss_major_cb.setChecked(True)
        self.ss_minor_cb = QCheckBox("Generate Minor (Melodic Minor Rules)")
        self.ss_minor_cb.setChecked(True)

        self.ss_preview_btn = QPushButton("👁 Preview Day")
        self.ss_preview_btn.setStyleSheet("QPushButton { background-color: #0284c7; color: white; padding: 8px 14px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background-color: #0369a1; }")
        self.ss_preview_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ss_preview_btn.clicked.connect(self.ss_preview_single_day)

        self.ss_generate_btn = QPushButton("🚀 Generate Sight Singing Series")
        self.ss_generate_btn.setStyleSheet("QPushButton { background-color: #10b981; color: white; padding: 10px 18px; border-radius: 8px; font-weight: bold; font-size: 14px; } QPushButton:hover { background-color: #059669; }")
        self.ss_generate_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ss_generate_btn.clicked.connect(self.ss_start_generation)

        self.ss_cancel_btn = QPushButton("✕ Cancel")
        self.ss_cancel_btn.setStyleSheet("QPushButton { background-color: #ef4444; color: white; padding: 8px 14px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background-color: #dc2626; }")
        self.ss_cancel_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ss_cancel_btn.setEnabled(False)
        self.ss_cancel_btn.clicked.connect(self.ss_cancel_generation)

        action_row.addWidget(self.ss_major_cb)
        action_row.addWidget(self.ss_minor_cb)
        action_row.addStretch()
        action_row.addWidget(self.ss_preview_btn)
        action_row.addWidget(self.ss_generate_btn)
        action_row.addWidget(self.ss_cancel_btn)
        config_layout.addLayout(action_row)

        layout.addWidget(config_panel)

        # Progress
        progress_panel = QFrame()
        progress_panel.setObjectName("TopPanel")
        progress_layout = QVBoxLayout(progress_panel)
        progress_layout.setContentsMargins(15, 8, 15, 8)
        progress_layout.setSpacing(4)

        self.ss_progress_bar = QProgressBar()
        self.ss_progress_bar.setRange(0, 100)
        self.ss_progress_bar.setValue(0)
        self.ss_progress_bar.setTextVisible(True)
        self.ss_progress_bar.setStyleSheet("QProgressBar { background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; height: 16px; text-align: center; color: white; font-weight: bold; } QProgressBar::chunk { background-color: #10b981; border-radius: 5px; }")

        self.ss_status_lbl = QLabel("Ready to generate Sight Singing series.")
        self.ss_status_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")

        progress_layout.addWidget(self.ss_progress_bar)
        progress_layout.addWidget(self.ss_status_lbl)
        layout.addWidget(progress_panel)

        # Split lower area
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        preview_panel = QFrame()
        preview_panel.setObjectName("PreviewPanel")
        preview_panel_layout = QVBoxLayout(preview_panel)
        preview_panel_layout.setContentsMargins(15, 12, 15, 12)
        preview_panel_layout.setSpacing(8)

        preview_header = QLabel("Sight Singing Notation Preview")
        preview_header.setStyleSheet("font-size: 14px; font-weight: bold; color: #38bdf8;")
        self.ss_preview_info_lbl = QLabel("Day 1 (Major) • Key: C • Meter: 4/4")
        self.ss_preview_info_lbl.setStyleSheet("color: #cbd5e1; font-weight: 500;")

        self.ss_preview_img_lbl = QLabel("Click 'Preview Day' to generate a live notation excerpt here.")
        self.ss_preview_img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ss_preview_img_lbl.setStyleSheet("background-color: #0f172a; border: 1px dashed #334155; border-radius: 8px; color: #64748b; padding: 10px;")
        self.ss_preview_img_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        preview_panel_layout.addWidget(preview_header)
        preview_panel_layout.addWidget(self.ss_preview_info_lbl)
        preview_panel_layout.addWidget(self.ss_preview_img_lbl, stretch=1)
        bottom_layout.addWidget(preview_panel, stretch=3)

        log_panel = QFrame()
        log_panel.setObjectName("PreviewPanel")
        log_panel_layout = QVBoxLayout(log_panel)
        log_panel_layout.setContentsMargins(15, 12, 15, 12)
        log_panel_layout.setSpacing(8)

        log_header = QLabel("Generation Log")
        log_header.setStyleSheet("font-size: 14px; font-weight: bold; color: #10b981;")

        self.ss_log_console = QPlainTextEdit()
        self.ss_log_console.setReadOnly(True)
        self.ss_log_console.setStyleSheet("QPlainTextEdit { background-color: #0b0f19; color: #e2e8f0; font-family: monospace; font-size: 11px; border: 1px solid #1e293b; border-radius: 6px; padding: 6px; }")

        log_panel_layout.addWidget(log_header)
        log_panel_layout.addWidget(self.ss_log_console, stretch=1)
        bottom_layout.addWidget(log_panel, stretch=2)

        layout.addLayout(bottom_layout, stretch=1)

    def ss_on_preset_changed(self, idx):
        preset_map = {0: 366, 1: 180, 2: 90, 3: 60, 4: 30, 5: 14}
        if idx in preset_map:
            days = preset_map[idx]
            self.ss_total_days.blockSignals(True)
            self.ss_total_days.setValue(days)
            self.ss_total_days.blockSignals(False)
            self.ss_start_day.setMaximum(days)
            self.ss_end_day.setMaximum(days)
            self.ss_start_day.setValue(1)
            self.ss_end_day.setValue(days)
            self.ss_status_lbl.setText(f"Sight Singing curriculum configured: {days}-day progressive series.")

    def ss_on_total_days_changed(self, val):
        preset_reverse_map = {366: 0, 180: 1, 90: 2, 60: 3, 30: 4, 14: 5}
        target_idx = preset_reverse_map.get(val, 6)
        self.ss_preset_combo.blockSignals(True)
        self.ss_preset_combo.setCurrentIndex(target_idx)
        self.ss_preset_combo.blockSignals(False)
        self.ss_start_day.setMaximum(val)
        self.ss_end_day.setMaximum(val)
        if self.ss_end_day.value() > val: self.ss_end_day.setValue(val)
        if self.ss_start_day.value() > val: self.ss_start_day.setValue(1)
        self.ss_status_lbl.setText(f"Sight Singing curriculum scaled: {val}-day progressive series.")

    def ss_browse_folder(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Select Sight Singing Output Directory")
        if dir_path: self.ss_out_dir_edit.setText(dir_path)

    def ss_preview_single_day(self):
        day = self.ss_start_day.value()
        total_days = self.ss_total_days.value()
        mode = 'major' if self.ss_major_cb.isChecked() else 'minor'
        self.ss_status_lbl.setText(f"Rendering preview for Day {day}/{total_days} ({mode.capitalize()})...")
        temp_dir = tempfile.mkdtemp(prefix="ss_preview_")
        try:
            xml_p, png_p, info = ssg.generate_and_export_exercise(day, mode, temp_dir, total_days=total_days)
            cadence_str = "Plagal (Fa->Do)" if info.get('plagal') else "Authentic"
            sec_str = " • Chromatic Secondary (Fi->Sol)" if info.get('secondary') else ""
            clef_str = info.get('clef', 'treble').capitalize()
            self.ss_preview_info_lbl.setText(f"Day {day}/{total_days} ({mode.capitalize()}) • Clef: {clef_str} • Key: {info['key']} • Meter: {info['meter']} • Cadence: {cadence_str}{sec_str}")
            if os.path.exists(png_p):
                pixmap = QPixmap(png_p)
                if not pixmap.isNull():
                    scaled = pixmap.scaled(self.ss_preview_img_lbl.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    self.ss_preview_img_lbl.setPixmap(scaled)
                    self.ss_status_lbl.setText(f"Preview loaded for Day {day}/{total_days} {mode.capitalize()} (Key: {info['key']}, Meter: {info['meter']}).")
        except Exception as e:
            self.ss_status_lbl.setText(f"Preview error: {e}")

    def ss_start_generation(self):
        out_dir = self.ss_out_dir_edit.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "Invalid Directory", "Please specify an output folder.")
            return
        gen_maj = self.ss_major_cb.isChecked()
        gen_min = self.ss_minor_cb.isChecked()
        if not gen_maj and not gen_min:
            QMessageBox.warning(self, "No Mode Selected", "Please select at least one mode.")
            return

        total_days = self.ss_total_days.value()
        start_day = self.ss_start_day.value()
        end_day = self.ss_end_day.value()
        if start_day > end_day:
            QMessageBox.warning(self, "Invalid Range", "Start Day must be less than or equal to End Day.")
            return

        self.ss_generate_btn.setEnabled(False)
        self.ss_preview_btn.setEnabled(False)
        self.ss_cancel_btn.setEnabled(True)
        self.ss_progress_bar.setValue(0)
        self.ss_log_console.clear()

        self.ss_worker = SightSingingGeneratorWorker(start_day, end_day, gen_maj, gen_min, out_dir, total_days=total_days)
        self.ss_worker.progress.connect(self.ss_on_worker_progress)
        self.ss_worker.log.connect(self.ss_on_worker_log)
        self.ss_worker.finished.connect(self.ss_on_worker_finished)
        self.ss_worker.start()

    def ss_cancel_generation(self):
        if self.ss_worker and self.ss_worker.isRunning():
            self.ss_worker.is_cancelled = True
            self.ss_status_lbl.setText("Cancelling Sight Singing generation...")

    def ss_on_worker_progress(self, pct, status):
        self.ss_progress_bar.setValue(pct)
        self.ss_status_lbl.setText(status)

    def ss_on_worker_log(self, msg):
        self.ss_log_console.appendPlainText(msg)
        sb = self.ss_log_console.verticalScrollBar()
        sb.setValue(sb.maximum())

    def ss_on_worker_finished(self, success, msg):
        self.ss_generate_btn.setEnabled(True)
        self.ss_preview_btn.setEnabled(True)
        self.ss_cancel_btn.setEnabled(False)
        if success:
            self.ss_status_lbl.setText("Sight Singing generation complete!")
            QMessageBox.information(self, "Complete", msg)
        else:
            self.ss_status_lbl.setText("Generation stopped.")
            if "cancelled" not in msg.lower(): QMessageBox.critical(self, "Error", msg)

    # =========================================================================
    # TAB 2: MELODIC DICTATION GENERATOR & VIDEO PRODUCER
    # =========================================================================
    def init_tab_melodic_dictation(self):
        layout = QVBoxLayout(self.tab_md)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        config_panel = QFrame()
        config_panel.setObjectName("TopPanel")
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(15, 12, 15, 12)
        config_layout.setSpacing(10)

        # Row 1: Output folder
        folder_row = QHBoxLayout()
        folder_lbl = QLabel("Output Folder:")
        folder_lbl.setStyleSheet("font-weight: bold; color: #94a3b8;")
        self.md_out_dir_edit = QLineEdit()
        self.md_out_dir_edit.setObjectName("FolderEdit")
        default_dir = os.path.join(os.path.expanduser("~"), "Downloads", "Melodic Dictation Series")
        self.md_out_dir_edit.setText(default_dir)
        self.md_browse_btn = QPushButton("Browse Folder...")
        self.md_browse_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.md_browse_btn.clicked.connect(self.md_browse_folder)
        folder_row.addWidget(folder_lbl)
        folder_row.addWidget(self.md_out_dir_edit)
        folder_row.addWidget(self.md_browse_btn)
        config_layout.addLayout(folder_row)

        # Row 2: Preset curriculum & Range
        range_row = QHBoxLayout()
        preset_lbl = QLabel("Curriculum Preset:")
        preset_lbl.setStyleSheet("font-weight: bold; color: #94a3b8;")
        self.md_preset_combo = QComboBox()
        self.md_preset_combo.addItems([
            "Full Year (366 Days)",
            "School Year (180 Days)",
            "One Semester (90 Days)",
            "Two Months (60 Days)",
            "One Month Crash Course (30 Days)",
            "Two Weeks (14 Days)",
            "Custom Total Days"
        ])
        self.md_preset_combo.currentIndexChanged.connect(self.md_on_preset_changed)

        total_days_lbl = QLabel("Total Days:")
        total_days_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px; font-weight: bold;")
        self.md_total_days = QSpinBox()
        self.md_total_days.setRange(1, 1000)
        self.md_total_days.setValue(366)
        self.md_total_days.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")
        self.md_total_days.valueChanged.connect(self.md_on_total_days_changed)

        start_lbl = QLabel("Start Day:")
        start_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px;")
        self.md_start_day = QSpinBox()
        self.md_start_day.setRange(1, 1000)
        self.md_start_day.setValue(1)
        self.md_start_day.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")

        end_lbl = QLabel("End Day:")
        end_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px;")
        self.md_end_day = QSpinBox()
        self.md_end_day.setRange(1, 1000)
        self.md_end_day.setValue(366)
        self.md_end_day.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")

        range_row.addWidget(preset_lbl)
        range_row.addWidget(self.md_preset_combo)
        range_row.addWidget(total_days_lbl)
        range_row.addWidget(self.md_total_days)
        range_row.addWidget(start_lbl)
        range_row.addWidget(self.md_start_day)
        range_row.addWidget(end_lbl)
        range_row.addWidget(self.md_end_day)
        range_row.addStretch()
        config_layout.addLayout(range_row)

        # Row 3: Output Selection checkboxes
        options_row = QHBoxLayout()
        self.md_major_cb = QCheckBox("Major")
        self.md_major_cb.setChecked(True)
        self.md_minor_cb = QCheckBox("Minor")
        self.md_minor_cb.setChecked(True)

        sep = QLabel("|")
        sep.setStyleSheet("color: #475569; margin: 0 8px;")

        self.md_gen_student_cb = QCheckBox("Student Worksheets (.png)")
        self.md_gen_student_cb.setChecked(True)
        self.md_gen_answer_cb = QCheckBox("Answer Keys (.png)")
        self.md_gen_answer_cb.setChecked(True)
        self.md_gen_audio_cb = QCheckBox("Synthesized Audio (60-90 BPM)")
        self.md_gen_audio_cb.setChecked(True)
        self.md_gen_video_cb = QCheckBox("Rehearsal Videos (3 Plays + Countdown + 2m Answer)")
        self.md_gen_video_cb.setChecked(True)

        options_row.addWidget(self.md_major_cb)
        options_row.addWidget(self.md_minor_cb)
        options_row.addWidget(sep)
        options_row.addWidget(self.md_gen_student_cb)
        options_row.addWidget(self.md_gen_answer_cb)
        options_row.addWidget(self.md_gen_audio_cb)
        options_row.addWidget(self.md_gen_video_cb)
        options_row.addStretch()
        config_layout.addLayout(options_row)

        # Row 4: Action buttons
        action_row = QHBoxLayout()
        self.md_preview_btn = QPushButton("👁 Preview Day")
        self.md_preview_btn.setStyleSheet("QPushButton { background-color: #0284c7; color: white; padding: 8px 14px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background-color: #0369a1; }")
        self.md_preview_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.md_preview_btn.clicked.connect(self.md_preview_single_day)

        self.md_generate_btn = QPushButton("🚀 Generate Melodic Dictation Series")
        self.md_generate_btn.setStyleSheet("QPushButton { background-color: #10b981; color: white; padding: 10px 18px; border-radius: 8px; font-weight: bold; font-size: 14px; } QPushButton:hover { background-color: #059669; }")
        self.md_generate_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.md_generate_btn.clicked.connect(self.md_start_generation)

        self.md_cancel_btn = QPushButton("✕ Cancel")
        self.md_cancel_btn.setStyleSheet("QPushButton { background-color: #ef4444; color: white; padding: 8px 14px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background-color: #dc2626; }")
        self.md_cancel_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.md_cancel_btn.setEnabled(False)
        self.md_cancel_btn.clicked.connect(self.md_cancel_generation)

        action_row.addStretch()
        action_row.addWidget(self.md_preview_btn)
        action_row.addWidget(self.md_generate_btn)
        action_row.addWidget(self.md_cancel_btn)
        config_layout.addLayout(action_row)

        layout.addWidget(config_panel)

        # Progress
        progress_panel = QFrame()
        progress_panel.setObjectName("TopPanel")
        progress_layout = QVBoxLayout(progress_panel)
        progress_layout.setContentsMargins(15, 8, 15, 8)
        progress_layout.setSpacing(4)

        self.md_progress_bar = QProgressBar()
        self.md_progress_bar.setRange(0, 100)
        self.md_progress_bar.setValue(0)
        self.md_progress_bar.setTextVisible(True)
        self.md_progress_bar.setStyleSheet("QProgressBar { background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; height: 16px; text-align: center; color: white; font-weight: bold; } QProgressBar::chunk { background-color: #10b981; border-radius: 5px; }")

        self.md_status_lbl = QLabel("Ready. Configure options and click 'Generate Melodic Dictation Series'.")
        self.md_status_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")

        progress_layout.addWidget(self.md_progress_bar)
        progress_layout.addWidget(self.md_status_lbl)
        layout.addWidget(progress_panel)

        # Split lower area
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        preview_panel = QFrame()
        preview_panel.setObjectName("PreviewPanel")
        preview_panel_layout = QVBoxLayout(preview_panel)
        preview_panel_layout.setContentsMargins(15, 12, 15, 12)
        preview_panel_layout.setSpacing(8)

        prev_top_row = QHBoxLayout()
        preview_header = QLabel("Melodic Dictation Preview")
        preview_header.setStyleSheet("font-size: 14px; font-weight: bold; color: #38bdf8;")

        self.md_view_student_btn = QPushButton("📝 Student Sheet")
        self.md_view_student_btn.setCheckable(True)
        self.md_view_student_btn.setChecked(True)
        self.md_view_student_btn.setStyleSheet("QPushButton { background-color: #334155; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; } QPushButton:checked { background-color: #0284c7; }")
        self.md_view_student_btn.clicked.connect(self.md_toggle_view_student)

        self.md_view_answer_btn = QPushButton("🎯 Answer Key")
        self.md_view_answer_btn.setCheckable(True)
        self.md_view_answer_btn.setChecked(False)
        self.md_view_answer_btn.setStyleSheet("QPushButton { background-color: #334155; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; } QPushButton:checked { background-color: #10b981; }")
        self.md_view_answer_btn.clicked.connect(self.md_toggle_view_answer)

        self.md_play_audio_btn = QPushButton("▶ Play Audio")
        self.md_play_audio_btn.setStyleSheet("QPushButton { background-color: #f59e0b; color: black; padding: 4px 12px; border-radius: 4px; font-weight: bold; } QPushButton:hover { background-color: #d97706; }")
        self.md_play_audio_btn.clicked.connect(self.md_toggle_play_audio)

        prev_top_row.addWidget(preview_header)
        prev_top_row.addStretch()
        prev_top_row.addWidget(self.md_view_student_btn)
        prev_top_row.addWidget(self.md_view_answer_btn)
        prev_top_row.addWidget(self.md_play_audio_btn)
        preview_panel_layout.addLayout(prev_top_row)

        self.md_preview_info_lbl = QLabel("Day 1 (Major) • Key: C • Meter: 4/4")
        self.md_preview_info_lbl.setStyleSheet("color: #cbd5e1; font-weight: 500;")

        self.md_preview_img_lbl = QLabel("Click 'Preview Day' to generate and view the student worksheet and answer key.")
        self.md_preview_img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.md_preview_img_lbl.setStyleSheet("background-color: #0f172a; border: 1px dashed #334155; border-radius: 8px; color: #64748b; padding: 10px;")
        self.md_preview_img_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        preview_panel_layout.addWidget(self.md_preview_info_lbl)
        preview_panel_layout.addWidget(self.md_preview_img_lbl, stretch=1)
        bottom_layout.addWidget(preview_panel, stretch=3)

        log_panel = QFrame()
        log_panel.setObjectName("PreviewPanel")
        log_panel_layout = QVBoxLayout(log_panel)
        log_panel_layout.setContentsMargins(15, 12, 15, 12)
        log_panel_layout.setSpacing(8)

        log_header = QLabel("Dictation Generation Log")
        log_header.setStyleSheet("font-size: 14px; font-weight: bold; color: #10b981;")

        self.md_log_console = QPlainTextEdit()
        self.md_log_console.setReadOnly(True)
        self.md_log_console.setStyleSheet("QPlainTextEdit { background-color: #0b0f19; color: #e2e8f0; font-family: monospace; font-size: 11px; border: 1px solid #1e293b; border-radius: 6px; padding: 6px; }")

        log_panel_layout.addWidget(log_header)
        log_panel_layout.addWidget(self.md_log_console, stretch=1)
        bottom_layout.addWidget(log_panel, stretch=2)

        layout.addLayout(bottom_layout, stretch=1)

    def md_on_preset_changed(self, idx):
        preset_map = {0: 366, 1: 180, 2: 90, 3: 60, 4: 30, 5: 14}
        if idx in preset_map:
            days = preset_map[idx]
            self.md_total_days.blockSignals(True)
            self.md_total_days.setValue(days)
            self.md_total_days.blockSignals(False)
            self.md_start_day.setMaximum(days)
            self.md_end_day.setMaximum(days)
            self.md_start_day.setValue(1)
            self.md_end_day.setValue(days)
            self.md_status_lbl.setText(f"Melodic Dictation curriculum configured: {days}-day progressive series.")

    def md_on_total_days_changed(self, val):
        preset_reverse_map = {366: 0, 180: 1, 90: 2, 60: 3, 30: 4, 14: 5}
        target_idx = preset_reverse_map.get(val, 6)
        self.md_preset_combo.blockSignals(True)
        self.md_preset_combo.setCurrentIndex(target_idx)
        self.md_preset_combo.blockSignals(False)
        self.md_start_day.setMaximum(val)
        self.md_end_day.setMaximum(val)
        if self.md_end_day.value() > val: self.md_end_day.setValue(val)
        if self.md_start_day.value() > val: self.md_start_day.setValue(1)
        self.md_status_lbl.setText(f"Melodic Dictation curriculum scaled: {val}-day progressive series.")

    def md_browse_folder(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Select Melodic Dictation Output Directory")
        if dir_path: self.md_out_dir_edit.setText(dir_path)

    def md_preview_single_day(self):
        day = self.md_start_day.value()
        total_days = self.md_total_days.value()
        mode = 'major' if self.md_major_cb.isChecked() else 'minor'
        self.md_status_lbl.setText(f"Rendering Dictation preview for Day {day}/{total_days} ({mode.capitalize()})...")
        temp_dir = tempfile.mkdtemp(prefix="md_preview_")
        try:
            info = mdg.generate_and_export_dictation(
                day_num=day,
                mode=mode,
                output_dir=temp_dir,
                total_days=total_days,
                gen_student=True,
                gen_answer=True,
                gen_audio=True,
                gen_video=False
            )
            self.md_preview_info = info

            cadence_str = "Plagal (Fa->Do)" if info.get('plagal') else "Authentic"
            sec_str = " • Chromatic Secondary (Fi->Sol)" if info.get('secondary') else ""
            clef_str = info.get('clef', 'treble').capitalize()
            self.md_preview_info_lbl.setText(f"Day {day}/{total_days} ({mode.capitalize()}) • Clef: {clef_str} • Key: {info['key']} • Meter: {info['meter']} • Cadence: {cadence_str}{sec_str}")
            self.md_update_preview_image()
            self.md_status_lbl.setText(f"Preview loaded for Day {day}/{total_days} {mode.capitalize()} (Key: {info['key']}, Meter: {info['meter']}).")
        except Exception as e:
            self.md_status_lbl.setText(f"Preview error: {e}")

    def md_toggle_view_student(self):
        self.md_view_student_btn.setChecked(True)
        self.md_view_answer_btn.setChecked(False)
        self.md_update_preview_image()

    def md_toggle_view_answer(self):
        self.md_view_student_btn.setChecked(False)
        self.md_view_answer_btn.setChecked(True)
        self.md_update_preview_image()

    def md_update_preview_image(self):
        if not self.md_preview_info: return
        target_png = self.md_preview_info['student_png'] if self.md_view_student_btn.isChecked() else self.md_preview_info['ans_png']
        if target_png and os.path.exists(target_png):
            pixmap = QPixmap(target_png)
            if not pixmap.isNull():
                scaled = pixmap.scaled(self.md_preview_img_lbl.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.md_preview_img_lbl.setPixmap(scaled)

    def md_toggle_play_audio(self):
        if self.md_is_playing:
            pygame.mixer.music.stop()
            self.md_is_playing = False
            self.md_play_audio_btn.setText("▶ Play Audio")
            self.md_play_audio_btn.setStyleSheet("QPushButton { background-color: #f59e0b; color: black; padding: 4px 12px; border-radius: 4px; font-weight: bold; }")
        else:
            if self.md_preview_info and self.md_preview_info.get('mp3') and os.path.exists(self.md_preview_info['mp3']):
                try:
                    pygame.mixer.music.load(self.md_preview_info['mp3'])
                    pygame.mixer.music.play()
                    self.md_is_playing = True
                    self.md_play_audio_btn.setText("⏹ Stop Audio")
                    self.md_play_audio_btn.setStyleSheet("QPushButton { background-color: #ef4444; color: white; padding: 4px 12px; border-radius: 4px; font-weight: bold; }")
                except Exception as e:
                    self.md_status_lbl.setText(f"Audio playback error: {e}")
            else:
                self.md_status_lbl.setText("No audio available. Click 'Preview Day' first.")

    def md_start_generation(self):
        out_dir = self.md_out_dir_edit.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "Invalid Directory", "Please specify an output folder.")
            return

        gen_maj = self.md_major_cb.isChecked()
        gen_min = self.md_minor_cb.isChecked()
        if not gen_maj and not gen_min:
            QMessageBox.warning(self, "No Mode Selected", "Please select at least one mode.")
            return

        gen_student = self.md_gen_student_cb.isChecked()
        gen_ans = self.md_gen_answer_cb.isChecked()
        gen_audio = self.md_gen_audio_cb.isChecked()
        gen_vid = self.md_gen_video_cb.isChecked()

        if not any([gen_student, gen_ans, gen_audio, gen_vid]):
            QMessageBox.warning(self, "No Outputs Selected", "Please select at least one output type.")
            return

        total_days = self.md_total_days.value()
        start_day = self.md_start_day.value()
        end_day = self.md_end_day.value()
        if start_day > end_day:
            QMessageBox.warning(self, "Invalid Range", "Start Day must be less than or equal to End Day.")
            return

        self.md_generate_btn.setEnabled(False)
        self.md_preview_btn.setEnabled(False)
        self.md_cancel_btn.setEnabled(True)
        self.md_progress_bar.setValue(0)
        self.md_log_console.clear()

        self.md_worker = MelodicDictationWorker(
            start_day=start_day, end_day=end_day,
            gen_major=gen_maj, gen_minor=gen_min,
            output_dir=out_dir, total_days=total_days,
            gen_student=gen_student, gen_answer=gen_ans,
            gen_audio=gen_audio, gen_video=gen_vid
        )
        self.md_worker.progress.connect(self.md_on_worker_progress)
        self.md_worker.log.connect(self.md_on_worker_log)
        self.md_worker.finished.connect(self.md_on_worker_finished)
        self.md_worker.start()

    def md_cancel_generation(self):
        if self.md_worker and self.md_worker.isRunning():
            self.md_worker.is_cancelled = True
            self.md_status_lbl.setText("Cancelling Melodic Dictation generation...")

    def md_on_worker_progress(self, pct, status):
        self.md_progress_bar.setValue(pct)
        self.md_status_lbl.setText(status)

    def md_on_worker_log(self, msg):
        self.md_log_console.appendPlainText(msg)
        sb = self.md_log_console.verticalScrollBar()
        sb.setValue(sb.maximum())

    def md_on_worker_finished(self, success, msg):
        self.md_generate_btn.setEnabled(True)
        self.md_preview_btn.setEnabled(True)
        self.md_cancel_btn.setEnabled(False)
        if success:
            self.md_status_lbl.setText("Melodic Dictation generation complete!")
            QMessageBox.information(self, "Complete", msg)
        else:
            self.md_status_lbl.setText("Generation stopped.")
            if "cancelled" not in msg.lower(): QMessageBox.critical(self, "Error", msg)

    # =========================================================================
    # TAB 3: HARMONIC DICTATION GENERATOR & VIDEO PRODUCER
    # =========================================================================
    def init_tab_harmonic_dictation(self):
        layout = QVBoxLayout(self.tab_hd)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        config_panel = QFrame()
        config_panel.setObjectName("TopPanel")
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(15, 12, 15, 12)
        config_layout.setSpacing(10)

        # Row 1: Output folder
        folder_row = QHBoxLayout()
        folder_lbl = QLabel("Output Folder:")
        folder_lbl.setStyleSheet("font-weight: bold; color: #94a3b8;")
        self.hd_out_dir_edit = QLineEdit()
        self.hd_out_dir_edit.setObjectName("FolderEdit")
        default_dir = os.path.join(os.path.expanduser("~"), "Downloads", "Harmonic Dictation Series")
        self.hd_out_dir_edit.setText(default_dir)
        self.hd_browse_btn = QPushButton("Browse Folder...")
        self.hd_browse_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hd_browse_btn.clicked.connect(self.hd_browse_folder)
        folder_row.addWidget(folder_lbl)
        folder_row.addWidget(self.hd_out_dir_edit)
        folder_row.addWidget(self.hd_browse_btn)
        config_layout.addLayout(folder_row)

        # Row 2: Preset curriculum & Range
        range_row = QHBoxLayout()
        preset_lbl = QLabel("Curriculum Preset:")
        preset_lbl.setStyleSheet("font-weight: bold; color: #94a3b8;")
        self.hd_preset_combo = QComboBox()
        self.hd_preset_combo.addItems([
            "Full Year (366 Days)",
            "School Year (180 Days)",
            "One Semester (90 Days)",
            "Two Months (60 Days)",
            "One Month Crash Course (30 Days)",
            "Two Weeks (14 Days)",
            "Custom Total Days"
        ])
        self.hd_preset_combo.currentIndexChanged.connect(self.hd_on_preset_changed)

        total_days_lbl = QLabel("Total Days:")
        total_days_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px; font-weight: bold;")
        self.hd_total_days = QSpinBox()
        self.hd_total_days.setRange(1, 1000)
        self.hd_total_days.setValue(366)
        self.hd_total_days.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")
        self.hd_total_days.valueChanged.connect(self.hd_on_total_days_changed)

        start_lbl = QLabel("Start Day:")
        start_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px;")
        self.hd_start_day = QSpinBox()
        self.hd_start_day.setRange(1, 1000)
        self.hd_start_day.setValue(1)
        self.hd_start_day.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")

        end_lbl = QLabel("End Day:")
        end_lbl.setStyleSheet("color: #cbd5e1; margin-left: 10px;")
        self.hd_end_day = QSpinBox()
        self.hd_end_day.setRange(1, 1000)
        self.hd_end_day.setValue(366)
        self.hd_end_day.setStyleSheet("background-color: #1e293b; color: white; padding: 4px; border-radius: 4px;")

        range_row.addWidget(preset_lbl)
        range_row.addWidget(self.hd_preset_combo)
        range_row.addWidget(total_days_lbl)
        range_row.addWidget(self.hd_total_days)
        range_row.addWidget(start_lbl)
        range_row.addWidget(self.hd_start_day)
        range_row.addWidget(end_lbl)
        range_row.addWidget(self.hd_end_day)
        range_row.addStretch()
        config_layout.addLayout(range_row)

        # Row 3: Output Selection checkboxes
        options_row = QHBoxLayout()
        self.hd_major_cb = QCheckBox("Major")
        self.hd_major_cb.setChecked(True)
        self.hd_minor_cb = QCheckBox("Minor")
        self.hd_minor_cb.setChecked(True)

        sep = QLabel("|")
        sep.setStyleSheet("color: #475569; margin: 0 8px;")

        self.hd_gen_student_cb = QCheckBox("Student Worksheets (.png)")
        self.hd_gen_student_cb.setChecked(True)
        self.hd_gen_expected_cb = QCheckBox("Expected S/B (.png)")
        self.hd_gen_expected_cb.setChecked(True)
        self.hd_gen_full_cb = QCheckBox("Full SATB Clarification (.png)")
        self.hd_gen_full_cb.setChecked(True)
        self.hd_gen_audio_cb = QCheckBox("Synthesized Audio (60-90 BPM)")
        self.hd_gen_audio_cb.setChecked(True)
        self.hd_gen_video_cb = QCheckBox("Rehearsal Videos (3 Plays + Dual Answer)")
        self.hd_gen_video_cb.setChecked(True)

        options_row.addWidget(self.hd_major_cb)
        options_row.addWidget(self.hd_minor_cb)
        options_row.addWidget(sep)
        options_row.addWidget(self.hd_gen_student_cb)
        options_row.addWidget(self.hd_gen_expected_cb)
        options_row.addWidget(self.hd_gen_full_cb)
        options_row.addWidget(self.hd_gen_audio_cb)
        options_row.addWidget(self.hd_gen_video_cb)
        options_row.addStretch()
        config_layout.addLayout(options_row)

        # Row 4: Action buttons
        action_row = QHBoxLayout()
        self.hd_preview_btn = QPushButton("👁 Preview Day")
        self.hd_preview_btn.setStyleSheet("QPushButton { background-color: #0284c7; color: white; padding: 8px 14px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background-color: #0369a1; }")
        self.hd_preview_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hd_preview_btn.clicked.connect(self.hd_preview_single_day)

        self.hd_generate_btn = QPushButton("🚀 Generate Harmonic Dictation Series")
        self.hd_generate_btn.setStyleSheet("QPushButton { background-color: #10b981; color: white; padding: 10px 18px; border-radius: 8px; font-weight: bold; font-size: 14px; } QPushButton:hover { background-color: #059669; }")
        self.hd_generate_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hd_generate_btn.clicked.connect(self.hd_start_generation)

        self.hd_cancel_btn = QPushButton("✕ Cancel")
        self.hd_cancel_btn.setStyleSheet("QPushButton { background-color: #ef4444; color: white; padding: 8px 14px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background-color: #dc2626; }")
        self.hd_cancel_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hd_cancel_btn.setEnabled(False)
        self.hd_cancel_btn.clicked.connect(self.hd_cancel_generation)

        action_row.addStretch()
        action_row.addWidget(self.hd_preview_btn)
        action_row.addWidget(self.hd_generate_btn)
        action_row.addWidget(self.hd_cancel_btn)
        config_layout.addLayout(action_row)

        layout.addWidget(config_panel)

        # Progress
        progress_panel = QFrame()
        progress_panel.setObjectName("TopPanel")
        progress_layout = QVBoxLayout(progress_panel)
        progress_layout.setContentsMargins(15, 8, 15, 8)
        progress_layout.setSpacing(4)

        self.hd_progress_bar = QProgressBar()
        self.hd_progress_bar.setRange(0, 100)
        self.hd_progress_bar.setValue(0)
        self.hd_progress_bar.setTextVisible(True)
        self.hd_progress_bar.setStyleSheet("QProgressBar { background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; height: 16px; text-align: center; color: white; font-weight: bold; } QProgressBar::chunk { background-color: #10b981; border-radius: 5px; }")

        self.hd_status_lbl = QLabel("Ready. Configure options and click 'Generate Harmonic Dictation Series'.")
        self.hd_status_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")

        progress_layout.addWidget(self.hd_progress_bar)
        progress_layout.addWidget(self.hd_status_lbl)
        layout.addWidget(progress_panel)

        # Split lower area
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        preview_panel = QFrame()
        preview_panel.setObjectName("PreviewPanel")
        preview_panel_layout = QVBoxLayout(preview_panel)
        preview_panel_layout.setContentsMargins(15, 12, 15, 12)
        preview_panel_layout.setSpacing(8)

        prev_top_row = QHBoxLayout()
        preview_header = QLabel("Harmonic Dictation Preview")
        preview_header.setStyleSheet("font-size: 14px; font-weight: bold; color: #38bdf8;")

        self.hd_view_student_btn = QPushButton("📝 Student Sheet")
        self.hd_view_student_btn.setCheckable(True)
        self.hd_view_student_btn.setChecked(True)
        self.hd_view_student_btn.setStyleSheet("QPushButton { background-color: #334155; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; } QPushButton:checked { background-color: #0284c7; }")
        self.hd_view_student_btn.clicked.connect(self.hd_toggle_view_student)

        self.hd_view_expected_btn = QPushButton("🎯 Expected S/B")
        self.hd_view_expected_btn.setCheckable(True)
        self.hd_view_expected_btn.setChecked(False)
        self.hd_view_expected_btn.setStyleSheet("QPushButton { background-color: #334155; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; } QPushButton:checked { background-color: #10b981; }")
        self.hd_view_expected_btn.clicked.connect(self.hd_toggle_view_expected)

        self.hd_view_full_btn = QPushButton("🎼 Full SATB")
        self.hd_view_full_btn.setCheckable(True)
        self.hd_view_full_btn.setChecked(False)
        self.hd_view_full_btn.setStyleSheet("QPushButton { background-color: #334155; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; } QPushButton:checked { background-color: #8b5cf6; }")
        self.hd_view_full_btn.clicked.connect(self.hd_toggle_view_full)

        self.hd_play_audio_btn = QPushButton("▶ Play Audio")
        self.hd_play_audio_btn.setStyleSheet("QPushButton { background-color: #f59e0b; color: black; padding: 4px 12px; border-radius: 4px; font-weight: bold; } QPushButton:hover { background-color: #d97706; }")
        self.hd_play_audio_btn.clicked.connect(self.hd_toggle_play_audio)

        prev_top_row.addWidget(preview_header)
        prev_top_row.addStretch()
        prev_top_row.addWidget(self.hd_view_student_btn)
        prev_top_row.addWidget(self.hd_view_expected_btn)
        prev_top_row.addWidget(self.hd_view_full_btn)
        prev_top_row.addWidget(self.hd_play_audio_btn)
        preview_panel_layout.addLayout(prev_top_row)

        self.hd_preview_info_lbl = QLabel("Day 1 (Major) • Key: C • Progression: I - V - I")
        self.hd_preview_info_lbl.setStyleSheet("color: #cbd5e1; font-weight: 500;")

        self.hd_preview_img_lbl = QLabel("Click 'Preview Day' to generate and view the student worksheet, expected answer, and full SATB key.")
        self.hd_preview_img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hd_preview_img_lbl.setStyleSheet("background-color: #0f172a; border: 1px dashed #334155; border-radius: 8px; color: #64748b; padding: 10px;")
        self.hd_preview_img_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        preview_panel_layout.addWidget(self.hd_preview_info_lbl)
        preview_panel_layout.addWidget(self.hd_preview_img_lbl, stretch=1)
        bottom_layout.addWidget(preview_panel, stretch=3)

        log_panel = QFrame()
        log_panel.setObjectName("PreviewPanel")
        log_panel_layout = QVBoxLayout(log_panel)
        log_panel_layout.setContentsMargins(15, 12, 15, 12)
        log_panel_layout.setSpacing(8)

        log_header = QLabel("Harmonic Generation Log")
        log_header.setStyleSheet("font-size: 14px; font-weight: bold; color: #10b981;")

        self.hd_log_console = QPlainTextEdit()
        self.hd_log_console.setReadOnly(True)
        self.hd_log_console.setStyleSheet("QPlainTextEdit { background-color: #0b0f19; color: #e2e8f0; font-family: monospace; font-size: 11px; border: 1px solid #1e293b; border-radius: 6px; padding: 6px; }")

        log_panel_layout.addWidget(log_header)
        log_panel_layout.addWidget(self.hd_log_console, stretch=1)
        bottom_layout.addWidget(log_panel, stretch=2)

        layout.addLayout(bottom_layout, stretch=1)

    def hd_on_preset_changed(self, idx):
        preset_map = {0: 366, 1: 180, 2: 90, 3: 60, 4: 30, 5: 14}
        if idx in preset_map:
            days = preset_map[idx]
            self.hd_total_days.blockSignals(True)
            self.hd_total_days.setValue(days)
            self.hd_total_days.blockSignals(False)
            self.hd_start_day.setMaximum(days)
            self.hd_end_day.setMaximum(days)
            self.hd_start_day.setValue(1)
            self.hd_end_day.setValue(days)
            self.hd_status_lbl.setText(f"Harmonic Dictation curriculum configured: {days}-day progressive series.")

    def hd_on_total_days_changed(self, val):
        preset_reverse_map = {366: 0, 180: 1, 90: 2, 60: 3, 30: 4, 14: 5}
        target_idx = preset_reverse_map.get(val, 6)
        self.hd_preset_combo.blockSignals(True)
        self.hd_preset_combo.setCurrentIndex(target_idx)
        self.hd_preset_combo.blockSignals(False)
        self.hd_start_day.setMaximum(val)
        self.hd_end_day.setMaximum(val)
        if self.hd_end_day.value() > val: self.hd_end_day.setValue(val)
        if self.hd_start_day.value() > val: self.hd_start_day.setValue(1)
        self.hd_status_lbl.setText(f"Harmonic Dictation curriculum scaled: {val}-day progressive series.")

    def hd_browse_folder(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Select Harmonic Dictation Output Directory")
        if dir_path: self.hd_out_dir_edit.setText(dir_path)

    def hd_preview_single_day(self):
        day = self.hd_start_day.value()
        total_days = self.hd_total_days.value()
        mode = 'major' if self.hd_major_cb.isChecked() else 'minor'
        self.hd_status_lbl.setText(f"Rendering Harmonic preview for Day {day}/{total_days} ({mode.capitalize()})...")
        temp_dir = tempfile.mkdtemp(prefix="hd_preview_")
        try:
            info = hdg.generate_and_export_harmonic_dictation(
                day_num=day,
                mode=mode,
                output_dir=temp_dir,
                total_days=total_days,
                gen_student=True,
                gen_expected=True,
                gen_full=True,
                gen_audio=True,
                gen_video=False
            )
            self.hd_preview_info = info
            self.hd_preview_info_lbl.setText(f"Day {day}/{total_days} ({mode.capitalize()}) • Key: {info['key']} • Tempo: {info['tempo']} BPM • Progression: {info['progression']}")
            self.hd_update_preview_image()
            self.hd_status_lbl.setText(f"Harmonic preview loaded for Day {day}/{total_days} {mode.capitalize()} (Key: {info['key']}).")
        except Exception as e:
            self.hd_status_lbl.setText(f"Preview error: {e}")

    def hd_toggle_view_student(self):
        self.hd_view_student_btn.setChecked(True)
        self.hd_view_expected_btn.setChecked(False)
        self.hd_view_full_btn.setChecked(False)
        self.hd_update_preview_image()

    def hd_toggle_view_expected(self):
        self.hd_view_student_btn.setChecked(False)
        self.hd_view_expected_btn.setChecked(True)
        self.hd_view_full_btn.setChecked(False)
        self.hd_update_preview_image()

    def hd_toggle_view_full(self):
        self.hd_view_student_btn.setChecked(False)
        self.hd_view_expected_btn.setChecked(False)
        self.hd_view_full_btn.setChecked(True)
        self.hd_update_preview_image()

    def hd_update_preview_image(self):
        if not self.hd_preview_info: return
        if self.hd_view_student_btn.isChecked():
            target_png = self.hd_preview_info.get('student_png')
        elif self.hd_view_expected_btn.isChecked():
            target_png = self.hd_preview_info.get('expected_png')
        else:
            target_png = self.hd_preview_info.get('full_png')

        if target_png and os.path.exists(target_png):
            pixmap = QPixmap(target_png)
            if not pixmap.isNull():
                scaled = pixmap.scaled(self.hd_preview_img_lbl.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.hd_preview_img_lbl.setPixmap(scaled)

    def hd_toggle_play_audio(self):
        if self.hd_is_playing:
            pygame.mixer.music.stop()
            self.hd_is_playing = False
            self.hd_play_audio_btn.setText("▶ Play Audio")
            self.hd_play_audio_btn.setStyleSheet("QPushButton { background-color: #f59e0b; color: black; padding: 4px 12px; border-radius: 4px; font-weight: bold; }")
        else:
            if self.hd_preview_info and self.hd_preview_info.get('mp3') and os.path.exists(self.hd_preview_info['mp3']):
                try:
                    pygame.mixer.music.load(self.hd_preview_info['mp3'])
                    pygame.mixer.music.play()
                    self.hd_is_playing = True
                    self.hd_play_audio_btn.setText("⏹ Stop Audio")
                    self.hd_play_audio_btn.setStyleSheet("QPushButton { background-color: #ef4444; color: white; padding: 4px 12px; border-radius: 4px; font-weight: bold; }")
                except Exception as e:
                    self.hd_status_lbl.setText(f"Audio playback error: {e}")
            else:
                self.hd_status_lbl.setText("No audio available. Click 'Preview Day' first.")

    def hd_start_generation(self):
        out_dir = self.hd_out_dir_edit.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "Invalid Directory", "Please specify an output folder.")
            return

        gen_maj = self.hd_major_cb.isChecked()
        gen_min = self.hd_minor_cb.isChecked()
        if not gen_maj and not gen_min:
            QMessageBox.warning(self, "No Mode Selected", "Please select at least one mode.")
            return

        gen_student = self.hd_gen_student_cb.isChecked()
        gen_expected = self.hd_gen_expected_cb.isChecked()
        gen_full = self.hd_gen_full_cb.isChecked()
        gen_audio = self.hd_gen_audio_cb.isChecked()
        gen_vid = self.hd_gen_video_cb.isChecked()

        if not any([gen_student, gen_expected, gen_full, gen_audio, gen_vid]):
            QMessageBox.warning(self, "No Outputs Selected", "Please select at least one output type.")
            return

        total_days = self.hd_total_days.value()
        start_day = self.hd_start_day.value()
        end_day = self.hd_end_day.value()
        if start_day > end_day:
            QMessageBox.warning(self, "Invalid Range", "Start Day must be less than or equal to End Day.")
            return

        self.hd_generate_btn.setEnabled(False)
        self.hd_preview_btn.setEnabled(False)
        self.hd_cancel_btn.setEnabled(True)
        self.hd_progress_bar.setValue(0)
        self.hd_log_console.clear()

        self.hd_worker = HarmonicDictationWorker(
            start_day=start_day, end_day=end_day,
            gen_major=gen_maj, gen_minor=gen_min,
            output_dir=out_dir, total_days=total_days,
            gen_student=gen_student, gen_expected=gen_expected,
            gen_full=gen_full, gen_audio=gen_audio, gen_video=gen_vid
        )
        self.hd_worker.progress.connect(self.hd_on_worker_progress)
        self.hd_worker.log.connect(self.hd_on_worker_log)
        self.hd_worker.finished.connect(self.hd_on_worker_finished)
        self.hd_worker.start()

    def hd_cancel_generation(self):
        if self.hd_worker and self.hd_worker.isRunning():
            self.hd_worker.is_cancelled = True
            self.hd_status_lbl.setText("Cancelling Harmonic Dictation generation...")

    def hd_on_worker_progress(self, pct, status):
        self.hd_progress_bar.setValue(pct)
        self.hd_status_lbl.setText(status)

    def hd_on_worker_log(self, msg):
        self.hd_log_console.appendPlainText(msg)
        sb = self.hd_log_console.verticalScrollBar()
        sb.setValue(sb.maximum())

    def hd_on_worker_finished(self, success, msg):
        self.hd_generate_btn.setEnabled(True)
        self.hd_preview_btn.setEnabled(True)
        self.hd_cancel_btn.setEnabled(False)
        if success:
            self.hd_status_lbl.setText("Harmonic Dictation generation complete!")
            QMessageBox.information(self, "Complete", msg)
        else:
            self.hd_status_lbl.setText("Generation stopped.")
            if "cancelled" not in msg.lower(): QMessageBox.critical(self, "Error", msg)

    # =========================================================================
    # THEME & SHUTDOWN
    # =========================================================================
    def apply_dark_theme(self):
        stylesheet = """
            QMainWindow {
                background-color: #0f172a;
            }
            QWidget {
                color: #f8fafc;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            }
            QTabWidget::pane {
                border: 1px solid #1e293b;
                background-color: #0f172a;
            }
            QTabBar::tab {
                background-color: #1e293b;
                color: #94a3b8;
                padding: 10px 18px;
                font-weight: bold;
                font-size: 13px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: #38bdf8;
                color: #0f172a;
            }
            QTabBar::tab:hover:!selected {
                background-color: #334155;
                color: #f1f5f9;
            }
            QFrame#TopPanel, QFrame#PreviewPanel {
                background-color: #1e293b;
                border-radius: 8px;
                border: 1px solid #334155;
            }
            QLineEdit#FolderEdit {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 10px;
                color: #f8fafc;
            }
            QPushButton#BrowseBtn {
                background-color: #334155;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 6px 12px;
                color: #f8fafc;
                font-weight: 500;
            }
            QPushButton#BrowseBtn:hover {
                background-color: #475569;
            }
            QComboBox {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 5px 10px;
                color: #f8fafc;
                min-width: 140px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #1e293b;
                color: #f8fafc;
                selection-background-color: #0284c7;
            }
            QCheckBox {
                color: #cbd5e1;
                font-weight: 500;
                spacing: 6px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid #475569;
                background-color: #0f172a;
            }
            QCheckBox::indicator:checked {
                background-color: #10b981;
                border: 1px solid #10b981;
            }
            QStatusBar {
                background-color: #0b0f19;
                color: #94a3b8;
                font-size: 11px;
            }
        """
        self.setStyleSheet(stylesheet)

    def closeEvent(self, event):
        if hasattr(self, 'audio_poll_timer') and self.audio_poll_timer.isActive():
            self.audio_poll_timer.stop()
        if self.ss_worker and self.ss_worker.isRunning():
            self.ss_worker.is_cancelled = True
            self.ss_worker.wait()
        if self.md_worker and self.md_worker.isRunning():
            self.md_worker.is_cancelled = True
            self.md_worker.wait()
        if self.hd_worker and self.hd_worker.isRunning():
            self.hd_worker.is_cancelled = True
            self.hd_worker.wait()
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = APMusicTheoryApp()
    window.show()
    window.raise_()
    window.activateWindow()
    sys.exit(app.exec())
