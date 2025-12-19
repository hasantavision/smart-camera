"""Main training window for PySide6 Smart Camera application."""

import shutil
from pathlib import Path
from functools import partial
from typing import Optional, List

import cv2
import numpy as np
from PySide6.QtCore import Signal, QTimer, QThreadPool, Slot, QEvent, Qt
from PySide6.QtGui import QColor, QPen, QBrush, QFont, QPixmap, QIcon
from PySide6.QtWidgets import (
    QWidget, QMessageBox, QProgressDialog, QGraphicsEllipseItem, QGraphicsRectItem, QGraphicsTextItem,
    QGraphicsView, QLabel, QFrame, QVBoxLayout, QGridLayout, QSizePolicy, QLineEdit
)
from core.config import AppConfig
from core.constants import CameraType, MAX_BATCH_IMAGES
from core.state import StateManager
from services.capture_service import CaptureService
from services.program_manager import ProgramManager
from services.settings_service import SettingsService
from ui.generated.ui_main import Ui_Window
from ui.settings_dialog import SettingsDialog
from ui.styles.stylesheet import (
    BUTTON_STYLE, BUTTON_ACTIVE_STYLE, BUTTON_PROGRAM_STYLE
)
from ui.widgets.image_viewer import ImageViewer
from ui.widgets.roi_selector import ROIGraphicsSelector
from utils.image_utils import crop_roi, save_image
from utils.logger import setup_logger
from utils.qt_utils import Worker


class MainWindow(QWidget, Ui_Window):
    """Main training window for the Smart Camera application.

    Manages:
    - Camera capture for training
    - ROI (Region of Interest) selection
    - Batch image capture
    - Model training orchestration
    - Program and class selection

    Signals:
        frame_received: Emitted when new camera frame arrives
    """

    frame_received = Signal(np.ndarray)

    def __init__(
        self,
        config: AppConfig,
        state: StateManager,
        settings_service: SettingsService,
        parent=None
    ):
        """Initialize main window.

        Args:
            config: Application configuration
            state: Application state manager
            settings_service: Settings persistence service
            parent: Parent widget
        """
        super().__init__(parent)
        self.setupUi(self)

        # Dependencies
        self.config = config
        self.state = state
        self.settings_service = settings_service
        self.logger = setup_logger('ui.main_window')

        # Services
        self.program_manager = ProgramManager(config, state)
        self.capture_service = CaptureService(config, state)

        # Load settings
        self.settings = settings_service.load_settings()

        # UI components
        self.image_viewer: Optional[ImageViewer] = None
        self.roi_selector: Optional[ROIGraphicsSelector] = None
        self.settings_dialog: Optional[SettingsDialog] = None
        self.auto_window = None
        self.progress_dialog: Optional[QProgressDialog] = None
        self._batch_button_text = ""

        # State
        self.batch_counter = 0
        self._batch_skip_frames = 0
        self.class_buttons: List = []
        self.class_labels: List = []
        self._roi_selecting = False
        self._roi_start_drawing = False
        self._roi_points = []
        self._roi_items = []
        self._roi_init_point = None
        self._img_container: Optional[QFrame] = None
        self._gallery_layout: Optional[QGridLayout] = None
        self._class_detail_label: Optional[QLabel] = None
        self._gallery_program_id: Optional[int] = None
        self._gallery_class_id: Optional[int] = None
        self._gallery_reflow_timer = QTimer()
        self._gallery_reflow_timer.setSingleShot(True)
        self._gallery_reflow_timer.timeout.connect(self._reflow_gallery_if_needed)
        self._class_name_edits: List[QLineEdit] = []

        # Threading
        self.threadpool = QThreadPool()
        self.training_timer = QTimer()
        self.training_timer.timeout.connect(self._update_training_progress)

        # Setup UI
        self._setup_image_viewer()
        self._setup_buttons()
        self._setup_connections()
        self._apply_styles()
        self._load_initial_state()

        self.logger.info("Main window initialized")

    def _setup_image_viewer(self) -> None:
        """Setup image viewer widget."""
        # Match the Jetson flow:
        # - `pic` contains a layout with `class_images` / `class_detail`
        # - A camera view is overlaid and we toggle visibility between them
        self.image_viewer = ImageViewer(self.pic)
        self.image_viewer.setGeometry(self.pic.rect())
        self.image_viewer.hide()
        self.pic.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.pic and event.type() == QEvent.Type.Resize:
            self._sync_camera_view_geometry()
        if hasattr(self, "scrollArea") and watched is self.scrollArea.viewport() and event.type() == QEvent.Type.Resize:
            if self._gallery_program_id is not None and self._gallery_class_id is not None:
                self._gallery_reflow_timer.start(50)
        if watched in getattr(self, "class_buttons", []) and event.type() == QEvent.Type.MouseButtonDblClick:
            try:
                idx = self.class_buttons.index(watched)
            except ValueError:
                idx = -1
            if idx >= 0:
                self._start_edit_class_name(idx)
                return True
        return super().eventFilter(watched, event)

    def _sync_camera_view_geometry(self) -> None:
        if self.image_viewer is None:
            return
        self.image_viewer.setGeometry(self.pic.rect())

    def _show_capture_display(self, show_capture: bool) -> None:
        if self.image_viewer is None:
            return

        if show_capture:
            self.class_detail.hide()
            self.class_images.hide()
            self.image_viewer.show()
            self.image_viewer.raise_()
            self._sync_camera_view_geometry()
            # Jetson behavior: ROI belongs to the program, so keep showing it
            # even when switching classes.
            if not self._roi_selecting:
                self._draw_existing_roi()
        else:
            self.class_detail.show()
            self.class_images.show()
            self.image_viewer.hide()

    def _ensure_program_roi_loaded(self, program_id: int) -> list:
        rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])
        if not isinstance(rois, list) or len(rois) < 5:
            return [0, 0, 0, 0]
        if not (0 <= program_id < len(rois)):
            return [0, 0, 0, 0]
        return rois[program_id]

    def _class_display(self, class_index: int) -> None:
        selected_program = self.settings.get('selected_train_program', 0)
        program_path = self.program_manager.get_program_path(selected_program)
        class_path = program_path / str(class_index)

        if self.state.get('is_capturing', False) or self.state.get('batch_capturing', False):
            self._show_capture_display(True)
            return

        has_data = class_path.exists() and len(list(class_path.glob('*.jpg'))) > 0
        self._show_capture_display(not has_data)
        if has_data:
            self._schedule_gallery_refresh(selected_program, class_index)
        else:
            # Ensure ROI is available for the program when switching to a new class.
            self._ensure_program_roi_loaded(selected_program)

    def _schedule_gallery_refresh(self, program_id: int, class_id: int) -> None:
        self._gallery_program_id = program_id
        self._gallery_class_id = class_id
        QTimer.singleShot(0, self._reflow_gallery_if_needed)

    def _reflow_gallery_if_needed(self) -> None:
        if self._gallery_program_id is None or self._gallery_class_id is None:
            return
        if self.image_viewer is not None and self.image_viewer.isVisible():
            return
        if not self.class_images.isVisible():
            return
        self._populate_class_gallery(self._gallery_program_id, self._gallery_class_id)

    def _ensure_class_gallery_widgets(self) -> None:
        # `resources/ui/main.ui` doesn't ship Jetson's `img_container`, so build it here.
        # If the user already added a layout in Designer, reuse it (don't install a second layout).
        outer = self.scrollAreaWidgetContents.layout()
        if outer is None:
            outer = QVBoxLayout(self.scrollAreaWidgetContents)
            outer.setContentsMargins(8, 8, 8, 8)
        if isinstance(outer, QVBoxLayout):
            outer.setAlignment(Qt.AlignmentFlag.AlignTop)

        if self._img_container is None:
            existing_container = self.scrollAreaWidgetContents.findChild(QFrame, "img_container")
            if existing_container is not None:
                self._img_container = existing_container
            else:
                self._img_container = QFrame(self.scrollAreaWidgetContents)
                self._img_container.setObjectName("img_container")
                self._img_container.setFrameShape(QFrame.Shape.StyledPanel)
                self._img_container.setFrameShadow(QFrame.Shadow.Raised)
                self._img_container.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Expanding
                )
                if isinstance(outer, QVBoxLayout):
                    outer.addWidget(self._img_container)

        if self._gallery_layout is None:
            existing_layout = self._img_container.layout()
            if isinstance(existing_layout, QGridLayout):
                self._gallery_layout = existing_layout
            else:
                self._gallery_layout = QGridLayout(self._img_container)
                self._gallery_layout.setContentsMargins(0, 0, 0, 0)
                self._gallery_layout.setHorizontalSpacing(8)
                self._gallery_layout.setVerticalSpacing(8)
                self.scrollAreaWidgetContents.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Expanding
                )

        if self._class_detail_label is None:
            detail_layout = self.class_detail.layout()
            if detail_layout is None:
                detail_layout = QVBoxLayout(self.class_detail)
                detail_layout.setContentsMargins(8, 0, 8, 0)

            self._class_detail_label = QLabel(self.class_detail)
            detail_layout.addWidget(self._class_detail_label)

        # Allow responsive reflow on resize.
        self.scrollArea.viewport().installEventFilter(self)

    def _clear_class_gallery(self) -> None:
        if self._gallery_layout is None:
            return
        while self._gallery_layout.count():
            item = self._gallery_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _populate_class_gallery(self, program_id: int, class_id: int) -> None:
        self._ensure_class_gallery_widgets()
        self._clear_class_gallery()

        images = self.program_manager.get_image_list(program_id, class_id)
        if self._class_detail_label is not None:
            self._class_detail_label.setText(
                f"Program {program_id + 1} • Class {class_id} • {len(images)} images"
            )

        if not images or self._gallery_layout is None or self._img_container is None:
            return

        # Jetson-style thumbnail grid (multi-column, no single-column collapse).
        spacing = self._gallery_layout.horizontalSpacing() or 8
        viewport_w = self.scrollArea.viewport().width()
        if viewport_w <= 1:
            viewport_w = self.scrollAreaWidgetContents.geometry().width() or 664

        max_columns = 4
        min_columns = 2
        target_thumb_w = 150

        columns = max(
            min_columns,
            min(max_columns, max(1, viewport_w // (target_thumb_w + spacing)))
        )

        raw_thumb_w = int((viewport_w - (columns - 1) * spacing) / columns)
        thumb_w = max(48, raw_thumb_w)
        if thumb_w * columns + (columns - 1) * spacing > viewport_w:
            thumb_w = raw_thumb_w

        thumb_h = int(max(48, round(thumb_w * 0.75)))

        for i, path in enumerate(images):
            pixmap = QPixmap(str(path))
            if pixmap.isNull():
                continue

            label = QLabel(self._img_container)
            label.setFixedSize(thumb_w, thumb_h)
            label.setStyleSheet("background: #111; border: 1px solid #444;")
            label.setScaledContents(False)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setPixmap(
                pixmap.scaled(
                    thumb_w,
                    thumb_h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
            )

            row = i // columns
            col = i % columns
            self._gallery_layout.addWidget(label, row, col)

    def _setup_buttons(self) -> None:
        """Setup button lists and initial states."""
        self.class_buttons = [
            self.b_class_a,
            self.b_class_b,
            self.b_class_c,
            self.b_class_d,
            self.b_class_e
        ]

        self.class_labels = [
            self.l_a,
            self.l_b,
            self.l_c,
            self.l_d,
            self.l_e
        ]

        # Hide all class labels initially
        for label in self.class_labels:
            label.hide()

        # Setup class button connections
        for i, button in enumerate(self.class_buttons):
            button.clicked.connect(partial(self._select_class, i))
            button.installEventFilter(self)

        self._setup_class_name_editors()
        self._apply_class_names()
        self._batch_button_text = self.b_batch_capture.text()

    def _set_batch_indicator(self, active: bool) -> None:
        if not self._batch_button_text:
            self._batch_button_text = self.b_batch_capture.text()
        if active:
            self.b_batch_capture.setText(f"Capturing {self.batch_counter}/{MAX_BATCH_IMAGES}")
        else:
            self.b_batch_capture.setText(self._batch_button_text)

    def _setup_class_name_editors(self) -> None:
        if self._class_name_edits:
            return

        parent = self.class_buttons[0].parentWidget()
        for i, button in enumerate(self.class_buttons):
            edit = QLineEdit(parent)
            edit.setObjectName(f"class_name_edit_{i}")
            edit.setGeometry(button.geometry())
            edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
            edit.setMaxLength(24)
            edit.hide()
            edit.editingFinished.connect(partial(self._commit_class_name, i))
            self._class_name_edits.append(edit)

    def _default_class_button_text(self, class_index: int) -> str:
        return f"Class {chr(ord('A') + class_index)}"

    def _apply_class_names(self) -> None:
        selected_program = self.settings.get('selected_train_program', 0)
        class_names = self.settings.get('class_names', [[''] * 5 for _ in range(5)])
        program_names = class_names[selected_program] if 0 <= selected_program < len(class_names) else [''] * 5

        for i, button in enumerate(self.class_buttons):
            name = program_names[i] if i < len(program_names) else ''
            name = (name or '').strip()
            button.setText(name if name else self._default_class_button_text(i))

    def _start_edit_class_name(self, class_index: int) -> None:
        if not (0 <= class_index < len(self._class_name_edits)):
            return
        edit = self._class_name_edits[class_index]
        edit.setText(self.class_buttons[class_index].text())
        edit.show()
        edit.raise_()
        edit.setFocus()
        edit.selectAll()

    def _commit_class_name(self, class_index: int) -> None:
        if not (0 <= class_index < len(self._class_name_edits)):
            return
        edit = self._class_name_edits[class_index]
        new_name = (edit.text() or "").strip()
        edit.hide()

        selected_program = self.settings.get('selected_train_program', 0)
        class_names = self.settings.get('class_names', [[''] * 5 for _ in range(5)])
        if not (0 <= selected_program < 5):
            selected_program = 0
        while len(class_names) < 5:
            class_names.append([''] * 5)
        while len(class_names[selected_program]) < 5:
            class_names[selected_program].append('')

        class_names[selected_program][class_index] = new_name
        self.settings['class_names'] = class_names
        self.settings_service.save_settings(self.settings)
        self._apply_class_names()

    def _setup_connections(self) -> None:
        """Connect signals to slots."""
        # Button connections
        self.b_selected_prog.clicked.connect(self._open_settings)
        self.b_main_setting.clicked.connect(self._open_settings)
        self.b_img_capture.clicked.connect(self._toggle_capture)
        self.b_batch_capture.clicked.connect(self._batch_capture)
        self.b_train.clicked.connect(self._start_training)
        self.b_clear_class_img.clicked.connect(self._clear_class_data)
        self.b_auto.clicked.connect(self._open_auto_window)
        self.pushButton_2.clicked.connect(self._select_roi)  # Select ROI button
        self.b_clear_roi.clicked.connect(self._clear_roi)
        self.jum_in.clicked.connect(self.image_viewer.zoom_in)
        self.jum_out.clicked.connect(self.image_viewer.zoom_out)
        self.image_viewer.image_clicked.connect(self._on_image_clicked)

        # Service connections
        self.capture_service.frame_captured.connect(self._on_frame_captured)
        self.capture_service.capture_error.connect(self._on_capture_error)
        self.frame_received.connect(self._display_frame)

        # State connections
        self.state.state_changed.connect(self._on_state_changed)

    def _apply_styles(self) -> None:
        """Apply stylesheet styles to widgets."""
        self.b_selected_prog.setStyleSheet(BUTTON_PROGRAM_STYLE)
        self.frame_2.setStyleSheet(BUTTON_STYLE)
        self.frame_3.setStyleSheet(BUTTON_STYLE)
        self._apply_setting_icon()

    def _apply_setting_icon(self) -> None:
        icon_path = Path(__file__).resolve().parents[2] / "resources" / "icons" / "SETING.png"
        if icon_path.exists():
            self.b_main_setting.setIcon(QIcon(str(icon_path)))

    def _load_initial_state(self) -> None:
        """Load initial application state."""
        # Set program number display
        selected_program = self.settings.get('selected_train_program', 0)
        self.b_selected_prog.setText(str(selected_program + 1))

        # Check and display registered classes
        self._update_class_indicators()

        # Select first class by default
        self._select_class(0)

        # Check if models exist
        self._check_active_programs()

        # Auto-open auto window if programmed
        if self.settings.get('is_programmed', False):
            QTimer.singleShot(1000, self._open_auto_window)

    def _check_active_programs(self) -> None:
        """Check which programs have trained models."""
        active_programs = []
        for i in range(5):
            is_trained = self.program_manager.is_program_trained(i)
            active_programs.append(is_trained)

        self.settings['active_programs'] = active_programs
        self.settings['is_programmed'] = any(active_programs)
        self.settings_service.save_settings(self.settings)

    def _update_class_indicators(self) -> None:
        """Update class label visibility based on registered classes."""
        selected_program = self.settings.get('selected_train_program', 0)
        program_path = self.program_manager.get_program_path(selected_program)

        if not program_path.exists():
            # Hide all labels if program doesn't exist
            for label in self.class_labels:
                label.hide()
            return

        # Match Jetson: show a small "Registered" indicator only when a class has data.
        for i in range(5):
            class_path = program_path / str(i)
            if class_path.exists():
                self.class_labels[i].show()
                self.class_labels[i].setText("Registered")
            else:
                self.class_labels[i].hide()

    def _select_class(self, class_index: int) -> None:
        """Select a class for training.

        Args:
            class_index: Index of class to select (0-4)
        """
        self.state.set('selected_class', class_index)

        # Update button styles
        for button in self.class_buttons:
            button.setStyleSheet(BUTTON_STYLE)
        self.class_buttons[class_index].setStyleSheet(BUTTON_ACTIVE_STYLE)

        self.logger.info(f"Selected class: {class_index}")
        self._class_display(class_index)

    def _toggle_capture(self) -> None:
        """Toggle camera capture on/off."""
        is_capturing = self.state.get('is_capturing', False)

        if not is_capturing:
            # Start capture
            selected_camera = self.settings.get('selected_cam', 0)
            success = self.capture_service.start_capture(selected_camera)

            if success:
                self.state.set('is_capturing', True)
                self.b_img_capture.setStyleSheet(BUTTON_ACTIVE_STYLE)
                self.logger.info("Capture started")
                self._show_capture_display(True)

                # Draw ROI if it exists
                self._draw_existing_roi()
            else:
                self._show_error("No Camera", "Please connect camera")

        else:
            # Stop capture
            self.capture_service.stop_capture()
            self.state.set('is_capturing', False)
            self.b_img_capture.setStyleSheet(BUTTON_STYLE)
            self.logger.info("Capture stopped")
            self._class_display(self.state.get('selected_class', 0))
            self._roi_selecting = False
            self._roi_start_drawing = False
            self.pushButton_2.setStyleSheet(BUTTON_STYLE)

    def _batch_capture(self) -> None:
        """Start batch image capture."""
        selected_program = self.settings.get('selected_train_program', 0)
        selected_class = self.state.get('selected_class', 0)
        roi = self._ensure_program_roi_loaded(selected_program)

        # Validate ROI exists
        if roi == [0, 0, 0, 0]:
            self._show_error(
                "No ROI",
                "You need to select ROI before performing batch capture"
            )
            return

        # Check if images already exist
        class_path = self.program_manager.get_program_path(selected_program) / str(selected_class)
        if class_path.exists() and len(list(class_path.glob('*.jpg'))) > 0:
            reply = QMessageBox.question(
                self,
                "Images Exist",
                "Images already exist. Add new images to this class?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Start batch capture mode
        self.state.set('batch_capturing', True)
        self.batch_counter = 0
        self._batch_skip_frames = 1
        self._show_capture_display(True)

        # Start camera if not already running
        if not self.state.get('is_capturing', False):
            self._toggle_capture()

        self.b_batch_capture.setStyleSheet(BUTTON_ACTIVE_STYLE)
        self._set_batch_indicator(True)
        self.logger.info(f"Batch capture started for program {selected_program}, class {selected_class}")

        # Update class registration
        class_registers = self.settings.get('class_register', [[False] * 5 for _ in range(5)])
        class_registers[selected_program][selected_class] = True
        self.settings['class_register'] = class_registers
        self.settings_service.save_settings(self.settings)

    @Slot(np.ndarray)
    def _on_frame_captured(self, frame: np.ndarray) -> None:
        """Handle captured frame from camera.

        Args:
            frame: Captured BGR image
        """
        # Emit frame for display
        self.frame_received.emit(frame)

        # Handle batch capture
        if self.state.get('batch_capturing', False):
            if self._batch_skip_frames > 0:
                self._batch_skip_frames -= 1
                return

            selected_program = self.settings.get('selected_train_program', 0)
            selected_class = self.state.get('selected_class', 0)
            rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])
            roi = rois[selected_program]

            if roi != [0, 0, 0, 0]:
                # Crop image to ROI
                cropped = crop_roi(frame, roi)

                # Save image
                program_path = self.program_manager.get_program_path(selected_program)
                class_path = program_path / str(selected_class)
                class_path.mkdir(parents=True, exist_ok=True)

                counter = len(list(class_path.glob('*.jpg')))
                file_path = class_path / f"{counter + 1}.jpg"

                if save_image(cropped, file_path):
                    self.batch_counter += 1
                    self._set_batch_indicator(True)
                    self.logger.debug(f"Saved image {self.batch_counter}")

                # Stop after max images
                if self.batch_counter >= MAX_BATCH_IMAGES:
                    self.state.set('batch_capturing', False)
                    self.b_batch_capture.setStyleSheet(BUTTON_STYLE)
                    self._set_batch_indicator(False)
                    self.logger.info(f"Batch capture complete: {self.batch_counter} images")
                    self._update_class_indicators()
                    # Match Jetson: stop capture after completing the batch.
                    if self.state.get('is_capturing', False):
                        self.capture_service.stop_capture()
                        self.state.set('is_capturing', False)
                        self.b_img_capture.setStyleSheet(BUTTON_STYLE)
                    self._class_display(selected_class)

    @Slot(np.ndarray)
    def _display_frame(self, frame: np.ndarray) -> None:
        """Display frame in image viewer.

        Args:
            frame: BGR image to display
        """
        self.image_viewer.set_image(frame)

    @Slot(Exception)
    def _on_capture_error(self, error: Exception) -> None:
        """Handle capture errors.

        Args:
            error: Exception that occurred
        """
        self.logger.error(f"Capture error: {error}")
        self._show_error("Capture Error", str(error))

    def _select_roi(self) -> None:
        """Enable ROI selection mode."""
        if self.image_viewer is None or not self.image_viewer.has_image():
            self._show_error(
                "Image Not Captured",
                "Please capture image before drawing a ROI"
            )
            return

        selected_program = self.settings.get('selected_train_program', 0)
        rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])

        if rois[selected_program] != [0, 0, 0, 0]:
            self._show_error(
                "ROI Exists",
                "ROI already exists! Clear ROI before making another one."
            )
            return

        # Match Jetson flow: freeze the last frame while selecting ROI.
        if self.state.get('is_capturing', False):
            self.capture_service.stop_capture()
            self.state.set('is_capturing', False)
            self.b_img_capture.setStyleSheet(BUTTON_STYLE)

        self.pushButton_2.setStyleSheet(BUTTON_ACTIVE_STYLE)
        self._show_capture_display(True)
        self._roi_selecting = True
        self._roi_start_drawing = False
        self._roi_points = []
        self._clear_roi_items()
        self.image_viewer.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.logger.info("ROI selection mode enabled")

    def _on_image_clicked(self, x: int, y: int) -> None:
        if not self._roi_selecting:
            return

        if self.image_viewer is None or not self.image_viewer.has_image():
            return

        image_item = getattr(self.image_viewer, "_image_item", None)
        if image_item is None:
            return

        rect = image_item.boundingRect()
        x = max(0, min(int(x), int(rect.width()) - 1))
        y = max(0, min(int(y), int(rect.height()) - 1))

        if not self._roi_start_drawing:
            self._roi_start_drawing = True
            self._roi_points = [(x, y)]
            self._draw_roi_init_point((x, y))
            return

        self._roi_start_drawing = False
        self._roi_points.append((x, y))
        if len(self._roi_points) != 2:
            self._roi_points = []
            return

        (x1, y1), (x2, y2) = self._roi_points
        roi = [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
        if roi[0] == roi[2] or roi[1] == roi[3]:
            self._show_error("Invalid ROI", "ROI must have non-zero width and height")
            self._roi_points = []
            self._clear_roi_items()
            return

        self._draw_roi_rectangle((x1, y1), (x2, y2))

        selected_program = self.settings.get('selected_train_program', 0)
        rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])

        # Match Jetson: if a model already exists, optionally update deployed ROI.
        if self.program_manager.is_program_trained(selected_program) and rois[selected_program] == [0, 0, 0, 0]:
            reply = QMessageBox.question(
                self,
                "Change Program ROI",
                "This program already trained with other ROI.\nDo you want to use new ROI?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                deployed_rois = self.settings.get('deployed_rois', [[0, 0, 0, 0] for _ in range(5)])
                deployed_rois[selected_program] = roi
                self.settings['deployed_rois'] = deployed_rois
                self.settings_service.save_settings(self.settings)

        rois[selected_program] = roi
        self.settings['rois'] = rois
        self.settings_service.save_settings(self.settings)

        self._roi_selecting = False
        self.pushButton_2.setStyleSheet(BUTTON_STYLE)
        self.image_viewer.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.logger.info(f"ROI selected for program {selected_program}: {roi}")

    def _clear_roi_items(self) -> None:
        if self.image_viewer is None:
            return
        scene = self.image_viewer.scene()
        if scene is None:
            return
        for item in self._roi_items:
            try:
                scene.removeItem(item)
            except Exception:
                pass
        self._roi_items = []
        if self._roi_init_point is not None:
            try:
                scene.removeItem(self._roi_init_point)
            except Exception:
                pass
            self._roi_init_point = None

    def _draw_roi_init_point(self, point) -> None:
        if self.image_viewer is None:
            return
        scene = self.image_viewer.scene()
        if scene is None:
            return
        if self._roi_init_point is not None:
            scene.removeItem(self._roi_init_point)

        brush = QBrush(QColor("green"))
        pen = QPen(QColor("green"))
        pen.setWidth(2)
        x, y = point
        item = QGraphicsEllipseItem(x - 3, y - 3, 6, 6)
        item.setPen(pen)
        item.setBrush(brush)
        item.setZValue(10)
        scene.addItem(item)
        self._roi_init_point = item

    def _draw_roi_rectangle(self, p1, p2) -> None:
        if self.image_viewer is None:
            return
        scene = self.image_viewer.scene()
        if scene is None:
            return

        self._clear_roi_items()

        brush = QBrush(QColor("#19FF6141"))
        pen = QPen(QColor("red"))
        pen.setWidth(2)

        x1, y1 = p1
        x2, y2 = p2
        min_x, min_y = min(x1, x2), min(y1, y2)
        width, height = abs(x2 - x1), abs(y2 - y1)

        item1 = QGraphicsEllipseItem(x1 - 3, y1 - 3, 6, 6)
        item2 = QGraphicsEllipseItem(x2 - 3, y2 - 3, 6, 6)
        rect_item = QGraphicsRectItem(min_x, min_y, width, height)
        text_item = QGraphicsTextItem(f"ROI size: {width} x {height}")

        for item in (item1, item2, rect_item):
            item.setPen(pen)
            item.setBrush(brush)
            item.setZValue(10)

        text_item.setFont(QFont("", 16))
        text_item.setDefaultTextColor(QColor("red"))
        text_item.setPos(min_x - 5, min_y - 30)
        text_item.setZValue(11)

        for item in (item1, item2, rect_item, text_item):
            scene.addItem(item)

        self._roi_items = [item1, item2, rect_item, text_item]

    def _draw_existing_roi(self) -> None:
        """Draw existing ROI if it exists."""
        selected_program = self.settings.get('selected_train_program', 0)
        roi = self._ensure_program_roi_loaded(selected_program)
        if roi != [0, 0, 0, 0]:
            self._draw_roi_rectangle((roi[0], roi[1]), (roi[2], roi[3]))
            self.logger.info(f"Drawing existing ROI: {roi}")

    def _clear_roi(self) -> None:
        """Clear current ROI selection."""
        selected_program = self.settings.get('selected_train_program', 0)
        reply = QMessageBox.warning(
            self,
            "Clear ROI",
            "Clearing ROI will delete all captured images for this program. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])
        rois[selected_program] = [0, 0, 0, 0]

        # Delete all images for this program
        program_path = self.program_manager.get_program_path(selected_program)
        if program_path.exists():
            shutil.rmtree(program_path)

        class_registers = self.settings.get('class_register', [[False] * 5 for _ in range(5)])
        class_registers[selected_program] = [False] * 5
        self.settings['class_register'] = class_registers

        self.settings['rois'] = rois
        self.settings_service.save_settings(self.settings)

        self._roi_selecting = False
        self._roi_start_drawing = False
        self._roi_points = []
        self.pushButton_2.setStyleSheet(BUTTON_STYLE)
        self._clear_roi_items()
        if self.image_viewer is not None:
            self.image_viewer.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.logger.info("ROI cleared")
        self._update_class_indicators()
        self._clear_class_gallery()
        self._class_display(self.state.get('selected_class', 0))

    def _start_training(self) -> None:
        """Start model training."""
        if not self._is_training_available():
            self._show_error(
                "Training Not Installed",
                "Training requires optional dependencies.\n\n"
                "Install with:\n"
                "  uv sync --extra ml\n\n"
                "Then restart the app."
            )
            return

        selected_program = self.settings.get('selected_train_program', 0)
        program_path = self.program_manager.get_program_path(selected_program)
        rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])
        roi = rois[selected_program]

        # Validation
        if self.state.get('is_training', False):
            return

        if not program_path.exists() or len(list(program_path.iterdir())) == 0:
            self._show_error(
                "No Data",
                "You need to capture images before training"
            )
            return

        if roi == [0, 0, 0, 0]:
            self._show_error(
                "No ROI",
                "ROI was cleared. Please do batch capture again!"
            )
            return

        # Count classes
        num_classes = self.program_manager.count_classes(selected_program)
        if num_classes == 0:
            self._show_error("No Classes", "No class data found")
            return

        # Confirm training
        is_trained = self.program_manager.is_program_trained(selected_program)
        if is_trained:
            reply = QMessageBox.critical(
                self,
                "Program Exists",
                f"Program is already trained. Continue?\nYour new model will have {num_classes} classes",
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes
            )
        else:
            reply = QMessageBox.question(
                self,
                "Train Confirmation",
                f"Please confirm. Your new model will have {num_classes} classes",
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes
            )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Start training in thread
        self.state.set('is_training', True)
        self.b_train.setStyleSheet(BUTTON_ACTIVE_STYLE)

        # Create progress dialog
        epochs = self.settings.get('train_epoch', 20)
        self.progress_dialog = QProgressDialog(
            "Training in Progress", "Close", 0, epochs, self
        )
        self.progress_dialog.setWindowTitle("Training")
        self.progress_dialog.setMinimumDuration(0)
        self.progress_dialog.setValue(0)
        self.progress_dialog.show()
        self.training_timer.start(1000)

        # Run training in thread
        worker = Worker(self._train_model)
        worker.signals.finished.connect(self._on_training_complete)
        worker.signals.error.connect(self._on_training_error)
        self.threadpool.start(worker)

        self.logger.info("Training started")

    @staticmethod
    def _is_training_available() -> bool:
        try:
            import os

            os.environ.setdefault("KERAS_BACKEND", "jax")
            import keras  # noqa: F401
            import jax  # noqa: F401
        except Exception:
            return False
        return True

    def _train_model(self) -> None:
        """Training worker function (runs in thread)."""
        from training.efficientnet import EfficientNetTrainer
        from training.trainer import ModelTrainer

        selected_program = self.settings.get('selected_train_program', 0)
        selected_size = self.settings.get('selected_size', 0)
        epochs = self.settings.get('train_epoch', 20)
        learning_rate = self.settings.get('train_learning_rate', 0.001)
        rois = self.settings.get('rois', [[0, 0, 0, 0] for _ in range(5)])
        roi = rois[selected_program]

        # Calculate image size
        img_sizes = [0, 256, 320, 384, 480, 512, 640]
        if selected_size == 0:
            # Use ROI size
            img_size = (abs(roi[3] - roi[1]), abs(roi[2] - roi[0]))
        else:
            size = img_sizes[selected_size]
            img_size = (size, size)

        # Get training data path and model save path
        data_path = self.program_manager.get_program_path(selected_program)
        model_path = self.program_manager.get_model_path(selected_program, 'keras')

        # Count classes
        num_classes = self.program_manager.count_classes(selected_program)

        # Create trainer
        trainer = ModelTrainer(
            data_path=data_path,
            num_classes=num_classes,
            img_size=img_size,
            epochs=epochs,
            learning_rate=learning_rate
        )

        # Train and save
        trainer.train(
            model_save_path=model_path.parent / f"{selected_program}.keras",
            on_epoch_end=self._on_epoch_complete
        )

        # Update deployed ROI
        deployed_rois = self.settings.get('deployed_rois', [[0, 0, 0, 0] for _ in range(5)])
        deployed_rois[selected_program] = roi
        auto_sizes = self.settings.get('auto_sizes', [0] * 7)
        auto_sizes[selected_program] = selected_size

        self.settings['deployed_rois'] = deployed_rois
        self.settings['auto_sizes'] = auto_sizes
        self.settings_service.save_settings(self.settings)

    def _on_epoch_complete(self, epoch: int, total: int) -> None:
        """Called when training epoch completes.

        Args:
            epoch: Current epoch number
            total: Total epochs
        """
        self.state.set('current_epoch', epoch)

    def _update_training_progress(self) -> None:
        """Update training progress dialog."""
        if self.progress_dialog:
            current_epoch = self.state.get('current_epoch', 0)
            self.progress_dialog.setValue(current_epoch)

            if current_epoch == self.progress_dialog.maximum():
                self.training_timer.stop()
                QMessageBox.information(
                    self,
                    "Converting",
                    "Please wait while the model is converted"
                )

    @Slot()
    def _on_training_complete(self) -> None:
        """Handle training completion."""
        self.state.set('is_training', False)
        self.b_train.setStyleSheet(BUTTON_STYLE)

        if self.progress_dialog:
            self.progress_dialog.close()

        self._check_active_programs()
        self.logger.info("Training complete")

    @Slot(Exception)
    def _on_training_error(self, error: Exception) -> None:
        """Handle training errors.

        Args:
            error: Exception that occurred
        """
        self.logger.error(f"Training error: {error}")
        self.state.set('is_training', False)
        self.b_train.setStyleSheet(BUTTON_STYLE)

        if self.progress_dialog:
            self.progress_dialog.close()

        self._show_error("Training Error", str(error))

    def _clear_class_data(self) -> None:
        """Delete all images for selected class."""
        selected_program = self.settings.get('selected_train_program', 0)
        selected_class = self.state.get('selected_class', 0)
        class_path = self.program_manager.get_program_path(selected_program) / str(selected_class)

        if not class_path.exists():
            return

        reply = QMessageBox.critical(
            self,
            "Class Data Deletion",
            "This class images will be deleted. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            shutil.rmtree(class_path)
            self.logger.info(f"Deleted class data: program {selected_program}, class {selected_class}")

            # Update class registration
            class_registers = self.settings.get('class_register', [[False] * 5 for _ in range(5)])
            class_registers[selected_program][selected_class] = False
            self.settings['class_register'] = class_registers
            self.settings_service.save_settings(self.settings)

            # Delete program folder if empty
            program_path = self.program_manager.get_program_path(selected_program)
            if program_path.exists() and len(list(program_path.iterdir())) == 0:
                shutil.rmtree(program_path)

            self._update_class_indicators()
            self._clear_class_gallery()
            self._class_display(selected_class)

    def _open_settings(self) -> None:
        """Open settings dialog."""
        self.settings_dialog = SettingsDialog(
            self.config,
            self.state,
            self.settings_service,
            self
        )
        self.settings_dialog.settings_updated.connect(self._on_settings_updated)
        self.settings_dialog.exec()

    @Slot()
    def _on_settings_updated(self) -> None:
        """Handle settings update."""
        # Reload settings
        self.settings = self.settings_service.load_settings()

        # Update UI
        selected_program = self.settings.get('selected_train_program', 0)
        self.b_selected_prog.setText(str(selected_program + 1))
        self._apply_class_names()
        self._update_class_indicators()
        self._class_display(self.state.get('selected_class', 0))

        self.logger.info("Settings updated")

    def _open_auto_window(self) -> None:
        """Open automatic inference window."""
        selected_program = self.settings.get('selected_auto_program', 0)
        deployed_rois = self.settings.get('deployed_rois', [[0, 0, 0, 0] for _ in range(5)])
        roi = deployed_rois[selected_program]

        # Validate program exists
        if not self.program_manager.is_program_trained(selected_program):
            self._show_error(
                "Program Not Exist",
                "Please select another Auto program or train a new one"
            )
            return

        # Validate ROI exists
        if roi == [0, 0, 0, 0]:
            self._show_error(
                "Program's ROI Not Exist",
                "This program is not usable.\nPlease select another Auto program or train a new one"
            )
            return

        # Stop training if active
        if self.state.get('is_training', False):
            self.state.set('is_training', False)
            self.state.set('batch_capturing', False)

        # Create and show auto window
        from ui.auto_window import AutoWindow

        self.auto_window = AutoWindow(
            self.config,
            self.state,
            self.settings_service
        )
        self.auto_window.setWindowTitle("Smart Camera - Auto Inference")
        self.auto_window.show()

        self.logger.info("Auto window opened")

    def _show_error(self, title: str, message: str) -> None:
        """Show error message dialog.

        Args:
            title: Dialog title
            message: Error message
        """
        QMessageBox.critical(
            self,
            title,
            message,
            QMessageBox.StandardButton.Ok
        )

    @Slot(str, object)
    def _on_state_changed(self, key: str, value: object) -> None:
        """Handle state changes.

        Args:
            key: State key that changed
            value: New value
        """
        self.logger.debug(f"State changed: {key} = {value}")

    def closeEvent(self, event) -> None:
        """Handle window close event."""
        # Stop any active processes
        self.state.set('is_training', False)
        self.state.set('is_capturing', False)
        self.capture_service.stop_capture()

        event.accept()
        self.logger.info("Main window closed")
