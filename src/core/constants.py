"""Constants and enumerations for the smart camera application."""

from enum import IntEnum


class CameraType(IntEnum):
    """Camera type enumeration."""
    GIGE = 0
    USB = 1
    WEBCAM = 2


class IOType(IntEnum):
    """I/O communication type enumeration."""
    MODBUS = 0
    SOCKET = 1


class Resolution(IntEnum):
    """Camera resolution presets."""
    HD = 0      # 1080x1920
    SXGA = 1    # 1024x1280
    HD720 = 2   # 720x1280


# Application constants
IMG_SIZES = [0, 256, 320, 384, 480, 512, 640]
MAX_PROGRAMS = 5
MAX_CLASSES = 5
MAX_BATCH_IMAGES = 100

# Class labels
DEFAULT_CLASS_LABELS = {
    0: 'Cam',
    1: 'Journal',
    2: 'OK',
    3: 'NG'
}
