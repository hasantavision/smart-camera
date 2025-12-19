# Camera Plugin System

The Smart Camera application now uses a **plugin registry system** for cameras, making it easy to add support for new camera types without modifying the core code.

## Overview

### Key Benefits
- ✅ **Extensible**: Add new cameras without touching core code
- ✅ **Clean Separation**: Camera drivers are independent plugins
- ✅ **No Core Dependencies**: pypylon and other SDKs are optional
- ✅ **Easy Integration**: Simple 3-step process to add cameras
- ✅ **Dynamic Discovery**: Cameras register themselves automatically

### Built-in Support
- **USB/Webcam**: OpenCV-based USB camera support (always available)

### Plugin Examples
- **Basler GigE**: Example plugin for Basler cameras (requires pypylon)
- Located in: `examples/camera_plugins/`

## How It Works

### Architecture

```
┌─────────────────┐
│  Application    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ CameraFactory   │ ◄──── Creates cameras by type
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ CameraRegistry  │ ◄──── Stores registered cameras
└────────┬────────┘
         │
         ▼
    ┌────┴────┬────────┬──────────┐
    │         │        │          │
┌───▼──┐  ┌──▼───┐ ┌──▼───┐  ┌──▼────┐
│ USB  │  │Basler│ │ FLIR │  │Custom │
└──────┘  └──────┘ └──────┘  └───────┘
         Camera Plugins
```

### Registry Pattern

The system uses a registry pattern where camera implementations register themselves:

```python
# Built-in cameras auto-register on import
from camera.webcam import WebCamera
CameraRegistry.register('usb', WebCamera)

# Plugin cameras register when imported
from examples.camera_plugins import basler_camera  # Auto-registers
```

### Factory Pattern

The factory creates cameras by looking them up in the registry:

```python
# Simple usage
camera = CameraFactory.create_camera('usb', camera_index=0)

# With additional parameters
camera = CameraFactory.create_camera(
    'basler',
    camera_index=0,
    ip_address='192.168.0.20'
)
```

## Adding a New Camera (3 Steps)

### Step 1: Create Camera Class

Inherit from `CameraBase` and implement required methods:

```python
from camera.base import CameraBase
import numpy as np

class MyCamera(CameraBase):
    def __init__(self, camera_index: int = 0, **kwargs):
        super().__init__()
        self.camera_index = camera_index
        # Your initialization code

    def connect(self) -> None:
        """Connect to camera."""
        # Your connection code
        self._connected = True
        self.logger.info("Camera connected")

    def capture(self) -> tuple[bool, np.ndarray]:
        """Capture frame (BGR format)."""
        if not self._connected:
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

        # Your capture code
        image = # ... get image from camera ...
        return True, image

    def release(self) -> None:
        """Release camera resources."""
        # Your cleanup code
        self._connected = False
```

### Step 2: Register Camera

Register your camera with a unique identifier:

```python
from camera.factory import CameraRegistry

CameraRegistry.register('mycamera', MyCamera)
```

### Step 3: Use Camera

Import your plugin and use it:

```python
from my_plugins import mycamera  # Registers automatically
from camera.factory import CameraFactory

camera = CameraFactory.create_camera('mycamera', camera_index=0)
camera.connect()
success, frame = camera.capture()
camera.release()
```

## Built-in Cameras

### USB/Webcam Camera

**Type**: `'usb'`, `'webcam'`
**File**: `src/camera/webcam.py`
**Requirements**: opencv-python
**Always Available**: Yes

```python
camera = CameraFactory.create_camera('usb', camera_index=0)
```

## Example Plugins

### Basler GigE Camera Plugin

**Type**: `'basler'`, `'gige'`
**File**: `examples/camera_plugins/basler_camera.py`
**Requirements**:
- Basler Pylon SDK
- pypylon (`pip install pypylon`)

**Usage**:
```python
# Import plugin (registers automatically)
from examples.camera_plugins import basler_camera

# Create camera
camera = CameraFactory.create_camera(
    'basler',
    camera_index=0,
    ip_address='192.168.0.20',
    timeout=5000
)

camera.connect()
success, frame = camera.capture()
camera.release()
```

## Creating Camera Plugins

### Plugin Template

Create a file: `my_camera_plugin.py`

```python
"""My camera plugin for Smart Camera application."""

import numpy as np
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / 'src'
sys.path.insert(0, str(src_path))

from camera.base import CameraBase
from camera.factory import CameraRegistry
from core.exceptions import CameraConnectionError


class MyCamera(CameraBase):
    """My custom camera implementation."""

    def __init__(self, camera_index: int = 0, **kwargs):
        super().__init__()
        self.camera_index = camera_index
        # Extract custom parameters
        self.param1 = kwargs.get('param1', 'default')
        self.param2 = kwargs.get('param2', 100)

    def connect(self) -> None:
        try:
            # Your connection logic
            self._connected = True
            self.logger.info(f"Connected to MyCamera {self.camera_index}")
        except Exception as e:
            raise CameraConnectionError(f"Connection failed: {e}")

    def capture(self) -> tuple[bool, np.ndarray]:
        if not self._connected:
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

        try:
            # Your capture logic
            image = np.zeros((480, 640, 3), dtype=np.uint8)  # Replace
            return True, image
        except Exception as e:
            self.logger.error(f"Capture failed: {e}")
            return False, np.zeros((480, 640, 3), dtype=np.uint8)

    def release(self) -> None:
        if self._connected:
            # Your cleanup logic
            self._connected = False
            self.logger.info("Released MyCamera")


# Auto-register on import
CameraRegistry.register('mycamera', MyCamera)
print("MyCamera plugin registered")
```

### Best Practices

#### 1. Error Handling
```python
def connect(self) -> None:
    try:
        # Connection code
        self._connected = True
    except Exception as e:
        self.logger.error(f"Connection failed: {e}")
        raise CameraConnectionError(f"Failed to connect: {e}")
```

#### 2. Logging
```python
self.logger.info("Camera initialized")
self.logger.debug("Frame captured")
self.logger.error("Operation failed")
```

#### 3. Resource Management
```python
def release(self) -> None:
    if self._camera:
        try:
            self._camera.close()
        except Exception:
            pass
        finally:
            self._camera = None
            self._connected = False
```

#### 4. Image Format
Always return **BGR** format:
```python
# If camera returns RGB, convert:
image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
return True, image_bgr
```

## Command-Line Usage (uv)

### List Available Cameras
```bash
uv run python -c "from camera.factory import CameraRegistry; print('\n'.join(CameraRegistry.list_available()))"
```

### Plugin Examples
See `examples/camera_plugins/README.md` and `examples/camera_plugins/basler_camera.py` for a working example plugin.

## Advanced Usage

### Checking Available Cameras
```python
from camera.factory import CameraRegistry

cameras = CameraRegistry.list_available()
print(f"Available: {cameras}")
# Output: ['usb', 'webcam']
```

### Conditional Plugin Loading
```python
try:
    from examples.camera_plugins import basler_camera
    print("Basler plugin loaded")
except ImportError:
    print("Basler plugin not available")
```

### Dynamic Plugin Discovery
```python
import importlib
from pathlib import Path

plugin_dir = Path('examples/camera_plugins')
for plugin_file in plugin_dir.glob('*.py'):
    if plugin_file.stem != '__init__':
        module = importlib.import_module(
            f'examples.camera_plugins.{plugin_file.stem}'
        )
        print(f"Loaded plugin: {plugin_file.stem}")
```

## Integration with Application

### Update Capture Service

The capture service automatically uses the registry:

```python
# In capture_service.py
camera = CameraFactory.create_camera(
    camera_type='usb',  # or 'basler', 'flir', etc.
    camera_index=0
)
```

### Settings Integration

To add camera-specific settings:

1. Add fields to settings dialog
2. Save to settings.json
3. Pass to camera constructor:

```python
camera_type = settings.get('camera_type', 'usb')
camera_params = {
    'ip_address': settings.get('camera_ip'),
    'timeout': settings.get('camera_timeout', 5000)
}

camera = CameraFactory.create_camera(
    camera_type,
    camera_index=0,
    **camera_params
)
```

## Common Camera Types

### Potential Plugins to Implement

| Camera Type | SDK | Description |
|------------|-----|-------------|
| FLIR/Point Grey | Spinnaker | Machine vision cameras |
| Allied Vision | Vimba | Industrial cameras |
| Intel RealSense | librealsense | Depth cameras |
| IDS | IDS Peak | USB3 Vision cameras |
| RTSP | GStreamer/FFmpeg | Network IP cameras |
| V4L2 | Video4Linux2 | Linux native devices |
| GenICam | GenICam SDK | Generic interface standard |

## Troubleshooting

### Plugin Not Registering
1. Check import path is correct
2. Verify `CameraRegistry.register()` is called
3. Test import: `python -c "from my_plugin import my_camera"`

### Camera Not Found
```python
try:
    camera = CameraFactory.create_camera('nonexistent', 0)
except KeyError as e:
    print(f"Error: {e}")
    # Shows available cameras
```

### Import Errors
Enable debug mode:
```bash
export PYTHONPATH=/path/to/src:$PYTHONPATH
python -c "from camera.factory import CameraRegistry; print(CameraRegistry.list_available())"
```

## Examples

See `examples/camera_plugins/` for complete working examples:
- `basler_camera.py` - Basler GigE implementation
- `README.md` - Detailed documentation

## Migration from Old System

### Before (Hardcoded)
```python
if camera_type == CameraType.GIGE:
    from camera.gige import GigECamera
    camera = GigECamera(ip_address=ip)
elif camera_type == CameraType.USB:
    from camera.webcam import WebCamera
    camera = WebCamera(camera_index)
```

### After (Plugin System)
```python
camera = CameraFactory.create_camera(
    camera_type='usb',  # or 'basler', etc.
    camera_index=0,
    ip_address='192.168.0.20'  # optional kwargs
)
```

---

**Key Advantage**: Add new cameras by creating a plugin file, no core code changes needed!

**Documentation**: See `examples/camera_plugins/README.md` for more details
