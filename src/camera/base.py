"""Abstract base class for camera implementations."""

from abc import ABC, abstractmethod
from typing import Tuple
import numpy as np
from utils.logger import setup_logger
from core.exceptions import CameraConnectionError


class CameraBase(ABC):
    """Abstract base class for all camera implementations.

    All camera drivers must inherit from this class and implement
    the abstract methods.
    """

    def __init__(self):
        """Initialize camera base."""
        self._connected = False
        self.logger = setup_logger(f'camera.{self.__class__.__name__}')

    @abstractmethod
    def connect(self) -> None:
        """Connect to camera.

        Raises:
            CameraConnectionError: If connection fails
        """
        pass

    @abstractmethod
    def capture(self) -> Tuple[bool, np.ndarray]:
        """Capture a single frame from camera.

        Returns:
            Tuple of (success, image):
                - success: True if capture succeeded
                - image: Captured image as numpy array (BGR format)
        """
        pass

    @abstractmethod
    def release(self) -> None:
        """Release camera resources and disconnect."""
        pass

    @property
    def is_connected(self) -> bool:
        """Check if camera is connected.

        Returns:
            True if camera is connected
        """
        return self._connected

    def __enter__(self):
        """Context manager entry - connect to camera.

        Returns:
            Self for use in with statement
        """
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - release camera.

        Args:
            exc_type: Exception type if any
            exc_val: Exception value if any
            exc_tb: Exception traceback if any
        """
        self.release()
