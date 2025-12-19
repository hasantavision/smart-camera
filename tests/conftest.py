"""PyTest configuration and fixtures."""

import pytest
from pathlib import Path
from PySide6.QtWidgets import QApplication
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from src.core.config import AppConfig, CameraConfig, TrainingConfig, IOConfig
from src.core.state import StateManager


@pytest.fixture(scope='session')
def qapp():
    """Create Qt application instance for tests."""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    yield app


@pytest.fixture
def test_config(tmp_path):
    """Create test configuration with temporary directory.

    Args:
        tmp_path: PyTest temporary directory fixture

    Returns:
        AppConfig instance with temp root folder
    """
    return AppConfig(root_folder=tmp_path)


@pytest.fixture
def state_manager(qapp):
    """Create state manager instance.

    Args:
        qapp: Qt application fixture

    Returns:
        StateManager instance
    """
    return StateManager()


@pytest.fixture
def camera_config():
    """Create camera configuration.

    Returns:
        CameraConfig instance
    """
    return CameraConfig()


@pytest.fixture
def training_config():
    """Create training configuration.

    Returns:
        TrainingConfig instance
    """
    return TrainingConfig()


@pytest.fixture
def io_config():
    """Create I/O configuration.

    Returns:
        IOConfig instance
    """
    return IOConfig()
