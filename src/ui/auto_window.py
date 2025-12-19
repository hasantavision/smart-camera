"""Unified automatic inference window for PySide6 Smart Camera application.

Supports both single and double camera configurations dynamically.
"""

from typing import List, Optional
from pathlib import Path
import threading

import numpy as np
import cv2
from PySide6.QtWidgets import QWidget, QMessageBox, QLabel
from PySide6.QtCore import Signal, Slot, QThreadPool, Qt
from PySide6.QtGui import QIcon

from ui.generated.ui_auto_single import Ui_Auto_window as Ui_Auto_Single
from ui.generated.ui_auto_double import Ui_Auto_window as Ui_Auto_Double
from services.settings_service import SettingsService
from services.capture_service import CaptureService
from services.program_manager import ProgramManager
from core.config import AppConfig
from core.state import StateManager
from inference.base import InferenceEngine
from smart_io.modbus import ModbusIO
from ui.styles.stylesheet import LABEL_OK_STYLE, LABEL_NG_STYLE
from utils.logger import setup_logger
from utils.qt_utils import Worker
from utils.image_utils import crop_roi


class AutoWindow(QWidget):
    """Unified automatic inference window.

    Dynamically supports single or double camera configurations.

    Signals:
        inference_complete: Emitted when inference completes [camera_index, result, label]
    """

    inference_complete = Signal(int, int, str)  # camera_index, class_index, label
    capture_requested = Signal(bool, bool)

    def __init__(
        self,
        config: AppConfig,
        state: StateManager,
        settings_service: SettingsService,
        parent=None
    ):
        """Initialize auto window.

        Args:
            config: Application configuration
            state: Application state manager
            settings_service: Settings persistence service
            parent: Parent widget
        """
        super().__init__(parent)

        # Dependencies
        self.config = config
        self.state = state
        self.settings_service = settings_service
        self.logger = setup_logger('ui.auto_window')

        # Load settings
        self.settings = settings_service.load_settings()
        self.num_cameras = self.settings.get('num_camera_auto', 0) + 1  # 0->1 camera, 1->2 cameras

        # Setup UI based on camera count
        if self.num_cameras == 1:
            self.ui = Ui_Auto_Single()
        else:
            self.ui = Ui_Auto_Double()
        self.ui.setupUi(self)

        # Services
        self.program_manager = ProgramManager(config, state)
        self.capture_services: List[Optional[CaptureService]] = [None, None]

        # Inference engine
        self.inference_engine: Optional[InferenceEngine] = None
        self.model_ready = False

        # I/O
        self.io_module: Optional[ModbusIO] = None
        self._io_config = self._resolve_io_config()
        self.io_enabled = self._io_config is not None

        # State
        self.menu_shown = False
        self.cameras_connected = [False, False]
        self.counter_ok = self.settings.get('counter_ok', 0)
        self.counter_ng = self.settings.get('counter_ng', 0)
        self._persisted_counter_ok = self.counter_ok
        self._persisted_counter_ng = self.counter_ng

        # Threading
        self.threadpool = QThreadPool()
        self._capture_busy = [False, False]
        self._inference_lock = threading.Lock()
        self._capture_workers: List[Optional[Worker]] = [None, None]

        # Setup
        self._setup_connections()
        self._setup_ui_elements()
        self._load_inference_model()
        self._connect_cameras()
        self._setup_io()

        self.logger.info(f"Auto window initialized with {self.num_cameras} camera(s)")

    def _setup_connections(self) -> None:
        """Connect signals to slots."""
        self.ui.b_auto_setting.clicked.connect(self._toggle_menu)
        self.ui.b_test_capture.clicked.connect(self._manual_capture)
        self.ui.b_go_main_menu.clicked.connect(self.close)

        self.inference_complete.connect(self._display_result)
        self.capture_requested.connect(self._manual_capture)

    def _setup_ui_elements(self) -> None:
        """Setup UI elements."""
        # Initially hide menu buttons
        self.ui.b_auto_setting_frame.hide()

        # Disable settings button until model is ready
        self.ui.b_auto_setting.setEnabled(False)
        self._apply_setting_icon()

        # Ensure result label exists (Jetson single auto had an overlaid "judge" label).
        if self.num_cameras == 1 and not hasattr(self.ui, 'judge'):
            self.ui.judge = QLabel(self.ui.auto_frame)
            self.ui.judge.setObjectName("judge")
            self.ui.judge.setText("")
            self.ui.judge.setAlignment(Qt.AlignCenter)
            self.ui.judge.raise_()

        # Setup counters
        self._update_counter_display()
        self._apply_counter_labels()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.num_cameras == 1 and hasattr(self.ui, 'judge'):
            margin = 20
            w = 240
            h = 140
            parent = getattr(self.ui, "auto_frame", None)
            if parent is not None:
                self.ui.judge.setGeometry(parent.width() - w - margin, parent.height() - h - margin, w, h)
                self.ui.judge.raise_()

    def _apply_setting_icon(self) -> None:
        icon_path = Path(__file__).resolve().parents[2] / "resources" / "icons" / "SETING.png"
        if icon_path.exists():
            self.ui.b_auto_setting.setIcon(QIcon(str(icon_path)))

    def _default_class_label(self, class_index: int) -> str:
        return f"Class {chr(ord('A') + class_index)}"

    def _get_display_label(self, program_id: int, class_index: int, camera_index: int) -> str:
        class_names = self.settings.get('class_names', [[''] * 5 for _ in range(5)])
        try:
            name = (class_names[program_id][class_index] or "").strip()
        except Exception:
            name = ""
        if name:
            return name

        # Fallback to IO labels (backward compatible with Jetson-style OK/NG labels).
        io_labels = self.settings.get('io_labels', [[''] * 5 for _ in range(5)])
        try:
            if self.num_cameras == 1:
                return (io_labels[program_id][class_index] or "").strip() or self._default_class_label(class_index)

            offset = 0 if camera_index == 0 else 2
            return (io_labels[program_id][class_index + offset] or "").strip() or self._default_class_label(class_index)
        except Exception:
            return self._default_class_label(class_index)

    @staticmethod
    def _is_truthy_setting(value: object) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return value != 0
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "y", "on"}
        return bool(value)

    @staticmethod
    def _is_numeric_address(value: object) -> bool:
        return str(value).strip().isdigit()

    def _has_io_addresses(self) -> bool:
        input_addresses = self.settings.get('io_input_address', [])
        for addr in input_addresses:
            if self._is_numeric_address(addr):
                return True

        outputs = self.settings.get('io_outputs', [])
        for row in outputs:
            for addr in row:
                if self._is_numeric_address(addr):
                    return True

        return False

    def _resolve_io_config(self) -> Optional[tuple[str, int]]:
        if not self._is_truthy_setting(self.settings.get('use_io', 0)):
            return None

        if not self._has_io_addresses():
            return None

        io_type = self.settings.get('io_type', 0)
        if io_type != 0:
            return None

        ip_address = str(self.settings.get('io_ip_address', '')).strip()
        if not ip_address:
            return None

        port_value = self.settings.get('io_port', 502)
        try:
            port = int(port_value)
        except (TypeError, ValueError):
            return None

        return (ip_address, port)

    def _get_counter_labels(self, program_id: int, camera_index: int) -> tuple[str, str]:
        class_names = self.settings.get('class_names', [[''] * 5 for _ in range(5)])
        try:
            ok_label = (class_names[program_id][0] or "").strip()
            ng_label = (class_names[program_id][1] or "").strip()
        except Exception:
            ok_label = ""
            ng_label = ""

        if not ok_label or not ng_label:
            io_labels = self.settings.get('io_labels', [[''] * 5 for _ in range(5)])
            offset = 0
            if self.num_cameras == 2 and camera_index == 1:
                offset = 2
            try:
                ok_label = ok_label or (io_labels[program_id][0 + offset] or "").strip()
                ng_label = ng_label or (io_labels[program_id][1 + offset] or "").strip()
            except Exception:
                pass

        if not ok_label:
            ok_label = "OK"
        if not ng_label:
            ng_label = "NG"

        return ok_label, ng_label

    def _apply_counter_labels(self) -> None:
        program_id = self.settings.get('selected_auto_program', 0)
        ok_label, ng_label = self._get_counter_labels(program_id, camera_index=0)

        if hasattr(self.ui, 'label'):
            self.ui.label.setText(ok_label)
        if hasattr(self.ui, 'label_2'):
            self.ui.label_2.setText(ng_label)

    @staticmethod
    def _normalize_label(label: str) -> str:
        return (label or "").strip().lower()

    def _is_ok_result(
        self,
        program_id: int,
        camera_index: int,
        label: str,
        result_class: int
    ) -> bool:
        label_norm = self._normalize_label(label)
        ok_label, ng_label = self._get_counter_labels(program_id, camera_index)
        ok_norm = self._normalize_label(ok_label)
        ng_norm = self._normalize_label(ng_label)

        if label_norm:
            if ok_norm and label_norm == ok_norm:
                return True
            if ng_norm and label_norm == ng_norm:
                return False
            if label_norm == "ok":
                return True
            if label_norm == "ng":
                return False

        return result_class == 0

    def _load_inference_model(self) -> None:
        """Load inference model in background thread."""
        worker = Worker(self._load_model_worker)
        worker.signals.finished.connect(self._on_model_loaded)
        worker.signals.error.connect(self._on_model_load_error)
        self.threadpool.start(worker)

    def _load_model_worker(self) -> None:
        """Worker function to load Keras model (runs in thread)."""
        selected_program = self.settings.get('selected_auto_program', 0)
        model_path = self.program_manager.get_model_path(selected_program, 'keras')

        if not model_path.exists():
            raise FileNotFoundError(f"Model not found: {model_path}")

        # Get image size from settings
        auto_sizes = self.settings.get('auto_sizes', [0] * 7)
        img_size_index = auto_sizes[selected_program]
        img_sizes = [0, 256, 320, 384, 480, 512, 640]

        if img_size_index == 0:
            # Use ROI size
            deployed_rois = self.settings.get('deployed_rois', [[0, 0, 0, 0] for _ in range(5)])
            roi = deployed_rois[selected_program]
            img_size = (abs(roi[3] - roi[1]), abs(roi[2] - roi[0]))
        else:
            size = img_sizes[img_size_index]
            img_size = (size, size)

        # Create inference engine
        try:
            from inference.keras_engine import KerasInferenceEngine
        except Exception as e:
            raise RuntimeError(
                "ML inference dependencies not installed. Install with:\n\n"
                "  uv sync --extra ml\n"
            ) from e

        self.inference_engine = KerasInferenceEngine(model_path, img_size, auto_warmup=True)

        self.logger.info(f"Model loaded: {model_path}")

    @Slot()
    def _on_model_loaded(self) -> None:
        """Handle model loading completion."""
        self.model_ready = True
        self.ui.b_auto_setting.setEnabled(True)
        self.logger.info("Model ready")
        warmup_worker = Worker(self._warmup_cameras)
        self.threadpool.start(warmup_worker)

    @Slot(Exception)
    def _on_model_load_error(self, error: Exception) -> None:
        """Handle model loading errors.

        Args:
            error: Exception that occurred
        """
        self.logger.error(f"Model load error: {error}")
        QMessageBox.critical(
            self,
            "Model Load Error",
            f"Failed to load model: {error}",
            QMessageBox.StandardButton.Ok
        )
        self.close()

    def _connect_cameras(self) -> None:
        """Connect to cameras."""
        for camera_index in range(self.num_cameras):
            capture_service = CaptureService(self.config, self.state)
            capture_service.capture_error.connect(
                lambda error, idx=camera_index: self._on_capture_error(idx, error)
            )

            # Start capture
            success = capture_service.start_capture(camera_index, continuous=False)
            self.cameras_connected[camera_index] = success
            self.capture_services[camera_index] = capture_service

            if success:
                self.logger.info(f"Camera {camera_index} connected")
            else:
                self.logger.error(f"Camera {camera_index} connection failed")

        # Check if any camera failed
        if not any(self.cameras_connected[:self.num_cameras]):
            QMessageBox.critical(
                self,
                "Camera Connection Failed",
                "Failed to connect to cameras. Please check connections.",
                QMessageBox.StandardButton.Ok
            )

    def _warmup_cameras(self) -> None:
        """Capture and discard one frame per camera to warm up."""
        for camera_index in range(self.num_cameras):
            if not self.cameras_connected[camera_index]:
                continue
            capture_service = self.capture_services[camera_index]
            if capture_service is None:
                continue
            if self._capture_busy[camera_index]:
                continue
            self._set_capture_busy(camera_index, True)
            try:
                capture_service.capture_single()
            except Exception as e:
                self.logger.warning(f"Camera {camera_index} warmup failed: {e}")
            finally:
                self._set_capture_busy(camera_index, False)

    def _setup_io(self) -> None:
        """Setup I/O module if enabled."""
        if not self.io_enabled:
            return

        try:
            ip_address, port = self._io_config
            self.io_module = ModbusIO(ip_address, port)
            self.io_module.connect()

            # Start I/O trigger monitoring in background
            worker = Worker(self._monitor_io_trigger)
            self.threadpool.start(worker)

            self.logger.info("I/O module connected")

        except Exception as e:
            self.logger.error(f"I/O setup failed: {e}")

    def _monitor_io_trigger(self) -> None:
        """Monitor I/O trigger input (runs in thread)."""
        if not self.io_module:
            return

        selected_program = self.settings.get('selected_auto_program', 0)
        input_addresses = self.settings.get('io_input_address', [''] * 5)
        trigger_address_str = input_addresses[selected_program]

        if not self._is_numeric_address(trigger_address_str):
            self.logger.warning(f"Invalid trigger address: {trigger_address_str}")
            return

        trigger_address = int(str(trigger_address_str).strip())

        self.logger.info(f"Monitoring I/O trigger at address {trigger_address}")

        while any(self.cameras_connected[:self.num_cameras]):
            try:
                if self.io_module.read_input(trigger_address):
                    # Trigger received - perform capture
                    self.capture_requested.emit(True, True)
                    # Wait to debounce
                    import time
                    time.sleep(0.5)
            except Exception as e:
                self.logger.error(f"I/O trigger error: {e}")
                break

    def _toggle_menu(self) -> None:
        """Toggle settings menu visibility."""
        if not self.model_ready:
            return

        self.menu_shown = not self.menu_shown

        if self.menu_shown:
            self.ui.b_auto_setting_frame.show()
        else:
            self.ui.b_auto_setting_frame.hide()

    def _update_counter_display(self) -> None:
        if self.num_cameras == 2:
            self.ui.counter_ok.display(self.counter_ok)
            self.ui.counter_ng.display(self.counter_ng)
        else:
            if hasattr(self.ui, 'lcdNumber'):
                self.ui.lcdNumber.display(self.counter_ok)
            if hasattr(self.ui, 'lcdNumber_2'):
                self.ui.lcdNumber_2.display(self.counter_ng)

    def _manual_capture(self, counting: bool = False, persist_counts: bool = False) -> None:
        """Manually trigger image capture and inference.

        Args:
            counting: Whether to update OK/NG counters
            persist_counts: Whether to persist counters to settings
        """
        if not self.model_ready:
            return

        if not counting:
            counting = bool(self.settings.get('is_counting', True))

        # Check camera connections
        if not any(self.cameras_connected[:self.num_cameras]):
            QMessageBox.critical(
                self,
                "Camera Not Connected",
                "Please check camera connection!",
                QMessageBox.StandardButton.Ok
            )
            return

        # Trigger capture for each connected camera
        for camera_index in range(self.num_cameras):
            if not self.cameras_connected[camera_index]:
                continue
            if self._capture_busy[camera_index]:
                continue

            self._capture_busy[camera_index] = True
            worker = Worker(self._capture_and_infer, camera_index, counting, persist_counts)
            worker.signals.result.connect(self._on_inference_result)
            worker.signals.error.connect(
                lambda error, idx=camera_index: self._on_inference_error(idx, error)
            )
            worker.signals.finished.connect(
                lambda idx=camera_index: self._clear_capture_worker(idx)
            )
            self._capture_workers[camera_index] = worker
            self.threadpool.start(worker)

    def _set_capture_busy(self, camera_index: int, busy: bool) -> None:
        self._capture_busy[camera_index] = busy

    def _clear_capture_worker(self, camera_index: int) -> None:
        self._capture_busy[camera_index] = False
        self._capture_workers[camera_index] = None

    def _capture_and_infer(
        self,
        camera_index: int,
        counting: bool,
        persist_counts: bool
    ) -> tuple:
        """Capture image and run inference (runs in thread).

        Args:
            camera_index: Camera index (0 or 1)
            counting: Whether to update counters
            persist_counts: Whether to persist counters to settings
        """
        if not self.model_ready or self.inference_engine is None:
            raise RuntimeError("Model not ready")

        capture_service = self.capture_services[camera_index]
        if capture_service is None:
            raise RuntimeError(f"Camera {camera_index} not initialized")

        frame = capture_service.capture_single()
        if frame is None:
            raise RuntimeError(f"Failed to capture frame for camera {camera_index}")

        selected_program = self.settings.get('selected_auto_program', 0)
        deployed_rois = self.settings.get('deployed_rois', [[0, 0, 0, 0] for _ in range(5)])
        roi = deployed_rois[selected_program]

        # Crop to ROI
        cropped = crop_roi(frame, roi)

        # Run inference
        with self._inference_lock:
            result_class = self.inference_engine.predict(cropped)

        # Draw ROI rectangle on original image
        image_with_roi = cv2.rectangle(
            frame.copy(),
            (roi[0], roi[1]),
            (roi[2], roi[3]),
            (0, 0, 255),
            2
        )

        label = self._get_display_label(selected_program, result_class, camera_index)

        return (camera_index, result_class, label, image_with_roi, counting, persist_counts)

    @Slot(object)
    def _on_inference_result(self, result: object) -> None:
        camera_index, result_class, label, image_with_roi, counting, persist_counts = result

        self._display_image(camera_index, image_with_roi)
        self.inference_complete.emit(camera_index, result_class, label)
        self._set_capture_busy(camera_index, False)

        selected_program = self.settings.get('selected_auto_program', 0)

        # Send I/O output
        if self.io_module and counting and self.io_enabled:
            io_outputs = self.settings.get('io_outputs', [[''] * 5 for _ in range(5)])
            output_address_str = io_outputs[selected_program][result_class + (2 if camera_index == 1 else 0)]

            if self._is_numeric_address(output_address_str):
                self.io_module.write_output(int(str(output_address_str).strip()), True)

        # Update counters
        if counting:
            is_ok = self._is_ok_result(selected_program, camera_index, label, result_class)
            if is_ok:
                self.counter_ok += 1
            else:
                self.counter_ng += 1

            if persist_counts:
                if is_ok:
                    self._persisted_counter_ok += 1
                else:
                    self._persisted_counter_ng += 1
                self.settings['counter_ok'] = self._persisted_counter_ok
                self.settings['counter_ng'] = self._persisted_counter_ng

            self._update_counter_display()

        self.logger.debug(f"Camera {camera_index}: result={result_class}, label={label}")

    @Slot(Exception)
    def _on_inference_error(self, camera_index: int, error: Exception) -> None:
        self.logger.error(f"Inference error (camera {camera_index}): {error}")
        self._clear_capture_worker(camera_index)

    @Slot(int, np.ndarray)
    def _on_frame_captured(self, camera_index: int, frame: np.ndarray) -> None:
        """Handle captured frame from camera.

        Args:
            camera_index: Camera index (0 or 1)
            frame: Captured BGR image
        """
        if not self.model_ready:
            return

        selected_program = self.settings.get('selected_auto_program', 0)
        deployed_rois = self.settings.get('deployed_rois', [[0, 0, 0, 0] for _ in range(5)])
        roi = deployed_rois[selected_program]

        # Crop to ROI
        cropped = crop_roi(frame, roi)

        # Run inference
        result_class = self.inference_engine.predict(cropped)

        # Draw ROI rectangle on original image
        image_with_roi = cv2.rectangle(
            frame.copy(),
            (roi[0], roi[1]),
            (roi[2], roi[3]),
            (0, 0, 255),
            2
        )

        # Display image
        self._display_image(camera_index, image_with_roi)

        # Display label uses per-program class labels (same as training UI / user-renamed labels).
        label = self._get_display_label(selected_program, result_class, camera_index)

        counting = bool(self.settings.get('is_counting', True))

        # Send I/O output
        if self.io_module and counting and self.io_enabled:
            io_outputs = self.settings.get('io_outputs', [[''] * 5 for _ in range(5)])
            output_address_str = io_outputs[selected_program][result_class + (2 if camera_index == 1 else 0)]

            if self._is_numeric_address(output_address_str):
                self.io_module.write_output(int(str(output_address_str).strip()), True)

        # Update counters
        if counting:
            is_ok = self._is_ok_result(selected_program, camera_index, label, result_class)
            if is_ok:
                self.counter_ok += 1
                self._persisted_counter_ok += 1
            else:
                self.counter_ng += 1
                self._persisted_counter_ng += 1

            self.settings['counter_ok'] = self._persisted_counter_ok
            self.settings['counter_ng'] = self._persisted_counter_ng
            self._update_counter_display()

        # Emit result signal
        self.inference_complete.emit(camera_index, result_class, label)

        self.logger.debug(f"Camera {camera_index}: result={result_class}, label={label}")

    def _display_image(self, camera_index: int, image: np.ndarray) -> None:
        """Display image in UI.

        Args:
            camera_index: Camera index (0 or 1)
            image: BGR image to display
        """
        # Convert to QPixmap
        from utils.qt_utils import numpy_to_qpixmap
        pixmap = numpy_to_qpixmap(image)

        # Display in appropriate label
        if self.num_cameras == 1:
            self.ui.auto_cam.setPixmap(pixmap)
            self.ui.auto_cam.setScaledContents(True)
        else:
            if camera_index == 0:
                self.ui.auto_cam_1.setPixmap(pixmap)
                self.ui.auto_cam_1.setScaledContents(True)
            else:
                self.ui.auto_cam_2.setPixmap(pixmap)
                self.ui.auto_cam_2.setScaledContents(True)

    @Slot(int, int, str)
    def _display_result(self, camera_index: int, result_class: int, label: str) -> None:
        """Display inference result in UI.

        Args:
            camera_index: Camera index (0 or 1)
            result_class: Predicted class index
            label: Result label text
        """
        selected_program = self.settings.get('selected_auto_program', 0)
        is_ok = self._is_ok_result(selected_program, camera_index, label, result_class)
        style = LABEL_OK_STYLE if is_ok else LABEL_NG_STYLE

        # Display in appropriate judge label
        if self.num_cameras == 1:
            if hasattr(self.ui, 'judge'):
                self.ui.judge.setText(label)
                self.ui.judge.setStyleSheet(style)
        else:
            if camera_index == 0 and hasattr(self.ui, 'judge1'):
                self.ui.judge1.setText(label)
                self.ui.judge1.setStyleSheet(style)
            elif camera_index == 1 and hasattr(self.ui, 'judge2'):
                self.ui.judge2.setText(label)
                self.ui.judge2.setStyleSheet(style)

    @Slot(int, Exception)
    def _on_capture_error(self, camera_index: int, error: Exception) -> None:
        """Handle capture errors.

        Args:
            camera_index: Camera index that had error
            error: Exception that occurred
        """
        self.logger.error(f"Camera {camera_index} error: {error}")
        self.cameras_connected[camera_index] = False

    def closeEvent(self, event) -> None:
        """Handle window close event."""
        self.settings['counter_ok'] = self._persisted_counter_ok
        self.settings['counter_ng'] = self._persisted_counter_ng
        # Save counters
        self.settings_service.save_settings(self.settings)

        # Stop capture services
        for i, service in enumerate(self.capture_services):
            if service:
                service.stop_capture()
                self.cameras_connected[i] = False

        # Close I/O
        if self.io_module:
            self.io_module.release()

        event.accept()
        self.logger.info("Auto window closed")
