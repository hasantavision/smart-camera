"""Basler GigE camera plugin for Smart Camera application.

This plugin provides support for Basler GigE Vision cameras using pypylon.

Installation:
    1. Install Basler Pylon SDK: https://www.baslerweb.com/downloads/software-downloads
    2. Install pypylon: pip install pypylon
    3. Import this plugin in your code

Usage:
    from examples.camera_plugins import basler_camera
    from camera.factory import CameraFactory

    # Create camera
    camera = CameraFactory.create_camera(
        'basler',
        camera_index=0,
        ip_address='192.168.0.20'
    )
"""

import numpy as np
from typing import Optional, Tuple

try:
    from pypylon import pylon
    PYPYLON_AVAILABLE = True
except ImportError:
    PYPYLON_AVAILABLE = False

import sys
from pathlib import Path

# Add src to path for imports
src_path = Path(__file__).parent.parent.parent / 'src'
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from camera.base import CameraBase
from camera.factory import CameraRegistry
from core.exceptions import CameraConnectionError


class BaslerGigECamera(CameraBase):
    """Basler GigE Vision camera implementation.

    Supports Basler cameras via pypylon SDK.

    Args:
        camera_index: Camera index (0 for first camera, 1 for second)
        ip_address: Camera IP address (e.g., '192.168.0.20')
        timeout: Connection timeout in milliseconds
    """

    def __init__(
        self,
        camera_index: int = 0,
        ip_address: Optional[str] = None,
        timeout: int = 5000,
        **kwargs
    ):
        """Initialize Basler camera.

        Args:
            camera_index: Camera index
            ip_address: IP address of camera
            timeout: Connection timeout in ms
            **kwargs: Additional arguments (ignored)
        """
        super().__init__()

        if not PYPYLON_AVAILABLE:
            raise ImportError(
                "Basler camera support requires pypylon. "
                "Install with: pip install pypylon\n"
                "Also requires Basler Pylon SDK: "
                "https://www.baslerweb.com/downloads/software-downloads"
            )

        self.camera_index = camera_index
        self.ip_address = ip_address or f"192.168.0.{20 + camera_index}"
        self.timeout = timeout
        self._camera: Optional[pylon.InstantCamera] = None
        self._converter = pylon.ImageFormatConverter()

        # Configure converter for OpenCV BGR format
        self._converter.OutputPixelFormat = pylon.PixelType_BGR8packed
        self._converter.OutputBitAlignment = pylon.OutputBitAlignment_MsbAligned

        self.logger.info(
            f"Basler camera initialized: {self.ip_address} (index={camera_index})"
        )

    def connect(self) -> None:
        """Connect to Basler camera.

        Raises:
            CameraConnectionError: If connection fails
        """
        try:
            self.logger.info(f"Connecting to Basler camera at {self.ip_address}")

            # Create camera object
            tl_factory = pylon.TlFactory.GetInstance()
            devices = tl_factory.EnumerateDevices()

            if not devices:
                raise CameraConnectionError(
                    "No Basler cameras found. Check network connection."
                )

            # Find camera by IP address
            camera_found = False
            for device in devices:
                if self.ip_address in device.GetIpAddress():
                    self._camera = pylon.InstantCamera(
                        tl_factory.CreateDevice(device)
                    )
                    camera_found = True
                    break

            if not camera_found:
                raise CameraConnectionError(
                    f"Camera at {self.ip_address} not found. "
                    f"Available cameras: {[d.GetIpAddress() for d in devices]}"
                )

            # Open camera
            self._camera.Open()

            # Configure camera
            self._camera.MaxNumBuffer = 5

            # Start grabbing
            self._camera.StartGrabbing(pylon.GrabStrategy_LatestImageOnly)

            self._connected = True
            self.logger.info(f"Connected to Basler camera: {self.ip_address}")

        except Exception as e:
            self.logger.error(f"Failed to connect to Basler camera: {e}")
            raise CameraConnectionError(f"Basler camera connection failed: {e}")

    def capture(self) -> Tuple[bool, np.ndarray]:
        """Capture a frame from camera.

        Returns:
            (success, image) - success is True if capture succeeded,
                              image is BGR numpy array
        """
        if not self._connected or not self._camera:
            self.logger.error("Camera not connected")
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

        try:
            # Grab frame with timeout
            grab_result = self._camera.RetrieveResult(
                self.timeout,
                pylon.TimeoutHandling_ThrowException
            )

            if grab_result.GrabSucceeded():
                # Convert to OpenCV format
                image = self._converter.Convert(grab_result)
                img_array = image.GetArray()

                grab_result.Release()
                return True, img_array
            else:
                self.logger.warning("Grab failed")
                grab_result.Release()
                return False, np.zeros((480, 640, 3), dtype=np.uint8)

        except Exception as e:
            self.logger.error(f"Capture failed: {e}")
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

    def release(self) -> None:
        """Release camera resources."""
        if self._camera:
            try:
                self.logger.info("Releasing Basler camera")
                if self._camera.IsGrabbing():
                    self._camera.StopGrabbing()
                self._camera.Close()
            except Exception as e:
                self.logger.error(f"Error releasing camera: {e}")
            finally:
                self._camera = None
                self._connected = False


# Register the Basler camera plugin
if PYPYLON_AVAILABLE:
    CameraRegistry.register('basler', BaslerGigECamera)
    CameraRegistry.register('gige', BaslerGigECamera)  # Alias
    print("Basler GigE camera plugin registered (basler, gige)")
else:
    print("Basler plugin not registered - pypylon not available")
