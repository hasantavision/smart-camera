"""OpenCV-based webcam/USB camera implementation."""

from typing import Tuple, Optional
import numpy as np
import cv2
from camera.base import CameraBase
from core.exceptions import CameraConnectionError, CameraNotConnectedError


class WebCamera(CameraBase):
    """Webcam or USB camera using OpenCV.

    Attributes:
        camera_index: Camera device index (0, 1, 2, etc.)
        resolution: Optional (width, height) tuple
    """

    def __init__(
        self,
        camera_index: int = 0,
        resolution: Optional[Tuple[int, int]] = None
    ):
        """Initialize webcam.

        Args:
            camera_index: Camera device index (default: 0)
            resolution: Optional (width, height) resolution
        """
        super().__init__()
        self.camera_index = camera_index
        self.resolution = resolution
        self._camera = None

    def connect(self) -> None:
        """Connect to webcam.

        Raises:
            CameraConnectionError: If connection fails
        """
        try:
            self._camera = cv2.VideoCapture(self.camera_index)

            if not self._camera.isOpened():
                raise CameraConnectionError(
                    f"Failed to open camera at index {self.camera_index}"
                )

            # Set resolution if specified
            if self.resolution:
                width, height = self.resolution
                self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

                # Verify resolution was set
                actual_width = self._camera.get(cv2.CAP_PROP_FRAME_WIDTH)
                actual_height = self._camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
                self.logger.info(
                    f"Camera resolution set to {int(actual_width)}x{int(actual_height)}"
                )

            self._connected = True
            self.logger.info(f"Connected to webcam at index {self.camera_index}")

        except Exception as e:
            self._connected = False
            self.logger.error(f"Failed to connect to webcam: {e}")
            raise CameraConnectionError(f"Webcam connection failed: {e}")

    def capture(self) -> Tuple[bool, np.ndarray]:
        """Capture a frame from the camera.

        Returns:
            Tuple of (success, image):
                - success: True if capture succeeded
                - image: Captured frame as BGR numpy array

        Raises:
            CameraNotConnectedError: If camera not connected
        """
        if not self._connected or self._camera is None:
            raise CameraNotConnectedError("Camera not connected")

        try:
            # Single read (no redundant double read)
            success, frame = self._camera.read()

            if not success:
                self.logger.warning("Frame capture failed")
                return False, np.zeros((480, 640, 3), dtype=np.uint8)

            return True, frame

        except Exception as e:
            self.logger.error(f"Capture failed: {e}")
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

    def release(self) -> None:
        """Release camera resources."""
        if self._camera is not None:
            try:
                self._camera.release()
                self._camera = None
                self._connected = False
                self.logger.info("Webcam released")
            except Exception as e:
                self.logger.error(f"Error releasing camera: {e}")

    def set_resolution(self, width: int, height: int) -> bool:
        """Set camera resolution.

        Args:
            width: Frame width
            height: Frame height

        Returns:
            True if successful
        """
        if not self._connected or self._camera is None:
            self.logger.warning("Cannot set resolution: camera not connected")
            return False

        try:
            self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

            # Verify
            actual_width = self._camera.get(cv2.CAP_PROP_FRAME_WIDTH)
            actual_height = self._camera.get(cv2.CAP_PROP_FRAME_HEIGHT)

            self.logger.info(
                f"Resolution changed to {int(actual_width)}x{int(actual_height)}"
            )
            return True

        except Exception as e:
            self.logger.error(f"Failed to set resolution: {e}")
            return False
