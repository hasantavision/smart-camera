"""Camera factory with plugin registry system.

This factory uses a registry pattern to allow easy addition of new camera types.
To add a new camera:
1. Create a camera class that inherits from CameraBase
2. Register it with CameraRegistry.register()
3. Use it via CameraFactory.create_camera()

Example:
    from camera.base import CameraBase
    from camera.factory import CameraRegistry

    class MyCamera(CameraBase):
        def connect(self): ...
        def capture(self): ...
        def release(self): ...

    # Register the camera
    CameraRegistry.register('my_camera', MyCamera)
"""

from typing import Dict, Type, Callable, Any
from camera.base import CameraBase
from core.config import CameraConfig
from utils.logger import setup_logger


class CameraRegistry:
    """Registry for camera drivers.

    Allows dynamic registration of camera implementations
    without modifying the factory code.
    """

    _registry: Dict[str, Type[CameraBase]] = {}
    _logger = setup_logger('camera.registry')

    @classmethod
    def register(
        cls,
        camera_type: str,
        camera_class: Type[CameraBase]
    ) -> None:
        """Register a camera driver.

        Args:
            camera_type: Unique identifier for camera type (e.g., 'usb', 'basler')
            camera_class: Camera class that inherits from CameraBase

        Raises:
            ValueError: If camera_type already registered
        """
        if camera_type in cls._registry:
            cls._logger.warning(
                f"Camera type '{camera_type}' already registered, overwriting"
            )

        cls._registry[camera_type] = camera_class
        cls._logger.info(f"Registered camera driver: {camera_type}")

    @classmethod
    def get(cls, camera_type: str) -> Type[CameraBase]:
        """Get camera class for given type.

        Args:
            camera_type: Camera type identifier

        Returns:
            Camera class

        Raises:
            KeyError: If camera type not registered
        """
        if camera_type not in cls._registry:
            available = ', '.join(cls._registry.keys())
            raise KeyError(
                f"Camera type '{camera_type}' not registered. "
                f"Available types: {available}"
            )
        return cls._registry[camera_type]

    @classmethod
    def list_available(cls) -> list:
        """List all registered camera types.

        Returns:
            List of registered camera type names
        """
        return list(cls._registry.keys())


class CameraFactory:
    """Factory for creating camera instances using registry pattern.

    This factory uses CameraRegistry to create camera instances.
    New camera types can be added without modifying this factory.
    """

    _logger = setup_logger('camera.factory')

    @staticmethod
    def create_camera(
        camera_type: str,
        camera_index: int = 0,
        **kwargs
    ) -> CameraBase:
        """Create camera instance.

        Args:
            camera_type: Camera type identifier (e.g., 'usb', 'webcam')
            camera_index: Camera index (0 for first camera, 1 for second)
            **kwargs: Additional arguments passed to camera constructor

        Returns:
            Camera instance

        Raises:
            KeyError: If camera type not registered
            Exception: If camera creation fails

        Example:
            # Create USB camera
            camera = CameraFactory.create_camera('usb', camera_index=0)

            # Create custom camera with extra parameters
            camera = CameraFactory.create_camera(
                'basler',
                camera_index=0,
                ip_address='192.168.0.20'
            )
        """
        try:
            camera_class = CameraRegistry.get(camera_type)
            camera = camera_class(camera_index=camera_index, **kwargs)
            CameraFactory._logger.info(
                f"Created camera: {camera_type} (index={camera_index})"
            )
            return camera

        except KeyError as e:
            CameraFactory._logger.error(str(e))
            raise

        except Exception as e:
            CameraFactory._logger.error(
                f"Failed to create camera '{camera_type}': {e}"
            )
            raise


# Auto-register built-in cameras
def _register_builtin_cameras():
    """Register built-in camera implementations."""
    try:
        from camera.webcam import WebCamera
        CameraRegistry.register('usb', WebCamera)
        CameraRegistry.register('webcam', WebCamera)  # Alias for USB
    except ImportError as e:
        CameraFactory._logger.error(f"Failed to register USB camera: {e}")


# Register cameras on module import
_register_builtin_cameras()
