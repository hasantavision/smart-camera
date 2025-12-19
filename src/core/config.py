"""Application configuration using immutable dataclasses."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Tuple
from core.constants import CameraType, Resolution, IOType


@dataclass(frozen=True)
class CameraConfig:
    """Immutable camera configuration."""

    camera_type: CameraType = CameraType.GIGE
    resolution: Resolution = Resolution.SXGA
    gige_camera1_ip: str = '192.168.0.20'
    gige_camera2_ip: str = '192.168.0.21'
    num_cameras: int = 1

    @property
    def resolution_tuple(self) -> Tuple[int, int]:
        """Get resolution as (height, width) tuple."""
        resolutions = [
            (1080, 1920),  # HD
            (1024, 1280),  # SXGA
            (720, 1280)    # HD720
        ]
        return resolutions[self.resolution]


@dataclass(frozen=True)
class TrainingConfig:
    """Immutable training configuration."""

    epochs: int = 20
    learning_rate: float = 0.001
    batch_size: int = 16
    img_sizes: Tuple[int, ...] = (0, 256, 320, 384, 480, 512, 640)


@dataclass(frozen=True)
class IOConfig:
    """Immutable I/O configuration."""

    use_io: bool = False
    io_type: IOType = IOType.MODBUS
    ip_address: str = '192.168.0.10'
    port: int = 502


@dataclass(frozen=True)
class AppConfig:
    """Application configuration."""

    root_folder: Path = field(
        default_factory=lambda: Path.home() / 'Documents' / 'MapinAI' / 'SmartCam'
    )
    camera: CameraConfig = field(default_factory=CameraConfig)
    training: TrainingConfig = field(default_factory=TrainingConfig)
    io: IOConfig = field(default_factory=IOConfig)

    @property
    def images_folder(self) -> Path:
        """Get images folder path."""
        return self.root_folder / 'images'

    @property
    def models_folder(self) -> Path:
        """Get models folder path."""
        return self.root_folder / 'models'

    @property
    def settings_folder(self) -> Path:
        """Get settings folder path."""
        return self.root_folder / 'setting'
