# Camera Plugins

This directory contains example camera plugin implementations for the Smart Camera application.

## Plugin System

The application uses a plugin registry system that allows easy addition of new camera types without modifying the core code.

### How It Works

1. **Create a Camera Class**: Inherit from `CameraBase`
2. **Implement Required Methods**: `connect()`, `capture()`, `release()`
3. **Register the Plugin**: Use `CameraRegistry.register()`
4. **Use the Camera**: Call `CameraFactory.create_camera()`

## Available Plugins

### Basler GigE Camera (`basler_camera.py`)

Support for Basler GigE Vision cameras using pypylon.

**Requirements:**
- Basler Pylon SDK
- pypylon: `pip install pypylon`

**Usage:**
```python
from examples.camera_plugins import basler_camera
from camera.factory import CameraFactory

# Create camera
camera = CameraFactory.create_camera(
    'basler',
    camera_index=0,
    ip_address='192.168.0.20'
)

# Use camera
camera.connect()
success, frame = camera.capture()
camera.release()
```

**Registration:**
The plugin automatically registers itself as:
- `'basler'` - Main identifier
- `'gige'` - Alias for backward compatibility

## Creating Your Own Plugin

### Step 1: Create Camera Class

```python
"""my_camera.py - Custom camera plugin"""

import numpy as np
from camera.base import CameraBase
from camera.factory import CameraRegistry


class MyCamera(CameraBase):
    """My custom camera implementation."""

    def __init__(self, camera_index: int = 0, **kwargs):
        super().__init__()
        self.camera_index = camera_index
        # Add your initialization code

    def connect(self) -> None:
        """Connect to camera."""
        # Add your connection code
        self._connected = True
        self.logger.info(f"Connected to MyCamera {self.camera_index}")

    def capture(self) -> tuple[bool, np.ndarray]:
        """Capture a frame.

        Returns:
            (success, image) - BGR image as numpy array
        """
        if not self._connected:
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

        # Add your capture code
        image = np.zeros((480, 640, 3), dtype=np.uint8)  # Replace with actual capture
        return True, image

    def release(self) -> None:
        """Release camera resources."""
        self._connected = False
        self.logger.info("Released MyCamera")


# Register the plugin
CameraRegistry.register('mycamera', MyCamera)
```

### Step 2: Use Your Plugin

```python
# In your application code
from examples.camera_plugins import my_camera
from camera.factory import CameraFactory

# Create camera
camera = CameraFactory.create_camera('mycamera', camera_index=0)

# Use it like any other camera
camera.connect()
success, frame = camera.capture()
camera.release()
```

## Plugin Best Practices

### 1. Error Handling
Always handle errors gracefully and log them:
```python
def connect(self) -> None:
    try:
        # Connection code
        self._connected = True
    except Exception as e:
        self.logger.error(f"Connection failed: {e}")
        raise CameraConnectionError(f"Failed to connect: {e}")
```

### 2. Resource Cleanup
Implement proper cleanup in `release()`:
```python
def release(self) -> None:
    if self._camera:
        try:
            self._camera.close()
        except Exception as e:
            self.logger.error(f"Cleanup error: {e}")
        finally:
            self._camera = None
            self._connected = False
```

### 3. Logging
Use the built-in logger for debugging:
```python
self.logger.info("Camera initialized")
self.logger.debug(f"Captured frame {frame_count}")
self.logger.error(f"Capture failed: {error}")
```

### 4. Configuration
Accept configuration via **kwargs:
```python
def __init__(self, camera_index: int = 0, **kwargs):
    super().__init__()
    self.camera_index = camera_index
    self.ip_address = kwargs.get('ip_address', '192.168.0.20')
    self.timeout = kwargs.get('timeout', 5000)
```

### 5. Image Format
Always return BGR format numpy arrays:
```python
def capture(self) -> tuple[bool, np.ndarray]:
    # ... capture code ...
    # If your camera returns RGB, convert to BGR:
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    return True, image_bgr
```

## Testing Your Plugin

### Manual Test
```python
from camera.factory import CameraFactory

# Create and test camera
camera = CameraFactory.create_camera('your_camera', camera_index=0)

try:
    camera.connect()
    print("Camera connected!")

    success, frame = camera.capture()
    if success:
        print(f"Captured frame: {frame.shape}")
    else:
        print("Capture failed")

finally:
    camera.release()
```

### List Available Cameras
```python
from camera.factory import CameraRegistry

cameras = CameraRegistry.list_available()
print(f"Available cameras: {cameras}")
```

## Common Camera Types

Here are some camera types you might want to implement:

### USB/Webcam (Built-in)
- Already implemented in `src/camera/webcam.py`
- Registered as: `'usb'`, `'webcam'`

### Basler GigE (Plugin)
- Implementation: `basler_camera.py`
- Registered as: `'basler'`, `'gige'`

### Potential Additions
- **FLIR/Point Grey**: Spinnaker SDK cameras
- **Allied Vision**: Vimba SDK cameras
- **Intel RealSense**: Depth cameras
- **IDS**: IDS Peak cameras
- **RTSP**: Network IP cameras
- **V4L2**: Linux Video4Linux2 devices

## Integration with Application

### Update Settings
If your camera needs special settings, update the settings dialog:

1. Add configuration fields in `src/ui/settings_dialog.py`
2. Save settings to JSON
3. Pass settings to camera constructor

Example:
```python
# In settings
'camera_type': 'basler',
'basler_ip': '192.168.0.20',
'basler_timeout': 5000

# In capture service
camera = CameraFactory.create_camera(
    settings['camera_type'],
    camera_index=0,
    ip_address=settings.get('basler_ip'),
    timeout=settings.get('basler_timeout', 5000)
)
```

## Troubleshooting

### Plugin Not Loading
- Check import path is correct
- Verify `CameraRegistry.register()` is called
- Check for import errors: `python -c "from examples.camera_plugins import your_plugin"`

### Camera Not Found
- Verify camera hardware is connected
- Check camera-specific requirements (SDK, drivers, permissions)
- Enable debug logging: `export LOG_LEVEL=DEBUG`

### Capture Failures
- Check camera connection is established
- Verify timeout is sufficient
- Check image format conversion is correct

## Support

For questions or issues:
1. Check the example plugins in this directory
2. Review `src/camera/base.py` for the base class
3. See `src/camera/factory.py` for registry documentation

---

**Note**: Plugins in this directory are examples. For production use, create a proper package structure and install as a separate module.
