"""Camera capture orchestration service."""

from typing import Optional, List, Callable
from pathlib import Path
from PySide6.QtCore import QThreadPool, Signal, QObject
import numpy as np
import time
from camera.factory import CameraFactory
from camera.base import CameraBase
from core.config import AppConfig
from core.state import StateManager
from core.exceptions import CameraConnectionError
from utils.logger import setup_logger
from utils.qt_utils import Worker
from utils.image_utils import crop_roi, save_image


class CaptureService(QObject):
    """Manages camera capture workflow and orchestration.

    This service handles:
    - Camera connection and lifecycle
    - Continuous capture loops
    - ROI cropping
    - Image saving
    - Batch capture

    Signals:
        frame_captured: Emitted when frame is captured (np.ndarray)
        capture_error: Emitted on capture error (Exception)
    """

    frame_captured = Signal(np.ndarray)
    capture_error = Signal(Exception)

    def __init__(self, app_config: AppConfig, state: StateManager):
        """Initialize capture service.

        Args:
            app_config: Application configuration
            state: State manager instance
        """
        super().__init__()
        self.config = app_config
        self.state = state
        self.logger = setup_logger('service.capture')
        self._camera: Optional[CameraBase] = None
        self._threadpool = QThreadPool()
        self._capturing = False

    def start_capture(
        self,
        camera_index: int = 0,
        resolution: Optional[tuple] = None,
        continuous: bool = True
    ) -> bool:
        """Start continuous capture from camera.

        Args:
            camera_index: 0 or 1 for camera selection
            resolution: Optional (width, height) resolution override
            continuous: Whether to start continuous capture loop

        Returns:
            True if started successfully
        """
        if self._capturing:
            self.logger.warning("Capture already in progress")
            return False

        try:
            # Create camera using registry system
            # Default to USB camera
            camera_type = 'usb'

            self._camera = CameraFactory.create_camera(
                camera_type=camera_type,
                camera_index=camera_index
            )

            # Set resolution for webcam if specified
            if resolution and hasattr(self._camera, 'set_resolution'):
                self._camera.set_resolution(*resolution)

            self._camera.connect()

            # Update state
            camera_connected = self.state.get('camera_connected', [False, False])
            camera_connected[camera_index] = True
            self.state.set('camera_connected', camera_connected)
            self.state.set('selected_camera', camera_index)

            self._capturing = True

            if continuous:
                # Start capture loop in thread
                worker = Worker(self._capture_loop)
                worker.signals.error.connect(self._on_capture_error)
                self._threadpool.start(worker)

            self.logger.info(f"Capture started on camera {camera_index}")
            return True

        except CameraConnectionError as e:
            self.logger.error(f"Camera connection failed: {e}")
            camera_connected = self.state.get('camera_connected', [False, False])
            camera_connected[camera_index] = False
            self.state.set('camera_connected', camera_connected)
            self.capture_error.emit(e)
            return False

    def stop_capture(self) -> None:
        """Stop capture and release camera."""
        self._capturing = False
        time.sleep(0.1)  # Allow capture loop to exit

        if self._camera:
            try:
                self._camera.release()
            except Exception as e:
                self.logger.error(f"Error releasing camera: {e}")
            finally:
                self._camera = None

        # Update state
        camera_index = self.state.get('selected_camera', 0)
        camera_connected = self.state.get('camera_connected', [False, False])
        camera_connected[camera_index] = False
        self.state.set('camera_connected', camera_connected)

        self.logger.info("Capture stopped")

    def _capture_loop(self) -> None:
        """Continuous capture loop (runs in background thread)."""
        while self._capturing and self._camera:
            try:
                success, frame = self._camera.capture()
                if success:
                    self.frame_captured.emit(frame)
                time.sleep(0.01)  # Small delay to prevent CPU overuse
            except Exception as e:
                self.logger.error(f"Capture loop error: {e}")
                self.capture_error.emit(e)
                break

    def _on_capture_error(self, error: Exception) -> None:
        """Handle capture errors.

        Args:
            error: Exception that occurred
        """
        self.logger.error(f"Capture error: {error}")
        self.capture_error.emit(error)
        self.stop_capture()

    def capture_single(self) -> Optional[np.ndarray]:
        """Capture a single frame.

        Returns:
            Captured frame or None if failed
        """
        if not self._camera or not self._capturing:
            self.logger.warning("Camera not active")
            return None

        try:
            success, frame = self._camera.capture()
            if success:
                return frame
            return None
        except Exception as e:
            self.logger.error(f"Single capture failed: {e}")
            return None

    def capture_and_save(
        self,
        save_path: Path,
        roi: Optional[List[int]] = None
    ) -> bool:
        """Capture and save image.

        Args:
            save_path: Where to save image
            roi: Optional ROI [x1, y1, x2, y2] to crop

        Returns:
            True if successful
        """
        frame = self.capture_single()
        if frame is None:
            return False

        try:
            # Crop to ROI if specified
            if roi and all(r >= 0 for r in roi):
                frame = crop_roi(frame, roi)

            # Save image
            success = save_image(frame, save_path)

            if success:
                self.logger.info(f"Image saved to {save_path}")
            else:
                self.logger.error(f"Failed to save image to {save_path}")

            return success

        except Exception as e:
            self.logger.error(f"Capture and save failed: {e}")
            return False

    def batch_capture(
        self,
        output_dir: Path,
        count: int,
        roi: Optional[List[int]] = None,
        prefix: str = "img"
    ) -> int:
        """Capture batch of images.

        Args:
            output_dir: Directory to save images
            count: Number of images to capture
            roi: Optional ROI to crop
            prefix: Filename prefix (default: "img")

        Returns:
            Number of images successfully captured
        """
        if not self._camera or not self._capturing:
            self.logger.warning("Camera not active")
            return 0

        output_dir.mkdir(parents=True, exist_ok=True)
        captured = 0

        for i in range(count):
            save_path = output_dir / f"{prefix}_{i:04d}.jpg"

            if self.capture_and_save(save_path, roi):
                captured += 1
            else:
                self.logger.warning(f"Failed to capture image {i}")

            time.sleep(0.05)  # Small delay between captures

        self.logger.info(f"Batch capture: {captured}/{count} images saved")
        return captured

    @property
    def is_capturing(self) -> bool:
        """Check if currently capturing.

        Returns:
            True if capture is active
        """
        return self._capturing

    @property
    def is_connected(self) -> bool:
        """Check if camera is connected.

        Returns:
            True if camera is connected
        """
        return self._camera is not None and self._camera.is_connected
