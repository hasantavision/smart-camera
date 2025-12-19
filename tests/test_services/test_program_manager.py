"""Tests for program manager service."""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'src'))

from src.services.program_manager import ProgramManager
from src.core.config import AppConfig
from src.core.state import StateManager


def test_program_manager_creation(test_config, state_manager):
    """Test program manager initialization."""
    pm = ProgramManager(test_config, state_manager)
    assert test_config.images_folder.exists()
    assert test_config.models_folder.exists()


def test_get_program_path(test_config, state_manager):
    """Test program path retrieval."""
    pm = ProgramManager(test_config, state_manager)

    path = pm.get_program_path(0)
    assert path == test_config.images_folder / '0'

    path = pm.get_program_path(4)
    assert path == test_config.images_folder / '4'


def test_get_class_path(test_config, state_manager):
    """Test class path retrieval."""
    pm = ProgramManager(test_config, state_manager)

    path = pm.get_class_path(0, 0)
    assert path == test_config.images_folder / '0' / '0'

    path = pm.get_class_path(2, 3)
    assert path == test_config.images_folder / '2' / '3'


def test_get_model_path(test_config, state_manager):
    """Test model path retrieval."""
    pm = ProgramManager(test_config, state_manager)

    # Default (Keras)
    path = pm.get_model_path(0)
    assert path == test_config.models_folder / '0.keras'

    # Explicit
    path = pm.get_model_path(1, 'keras')
    assert path == test_config.models_folder / '1.keras'


def test_create_program(test_config, state_manager):
    """Test program creation."""
    pm = ProgramManager(test_config, state_manager)

    # Create program with 3 classes
    assert pm.create_program(0, num_classes=3)

    # Verify directories created
    assert pm.get_program_path(0).exists()
    assert pm.get_class_path(0, 0).exists()
    assert pm.get_class_path(0, 1).exists()
    assert pm.get_class_path(0, 2).exists()


def test_is_program_exists(test_config, state_manager):
    """Test program existence check."""
    pm = ProgramManager(test_config, state_manager)

    # Initially doesn't exist
    assert not pm.is_program_exists(0)

    # Create program
    pm.create_program(0, num_classes=2)

    # Now exists
    assert pm.is_program_exists(0)


def test_count_classes(test_config, state_manager):
    """Test class counting."""
    pm = ProgramManager(test_config, state_manager)

    # No program yet
    assert pm.count_classes(0) == 0

    # Create program with 4 classes
    pm.create_program(0, num_classes=4)

    # Should count 4 classes
    assert pm.count_classes(0) == 4


def test_count_images(test_config, state_manager):
    """Test image counting."""
    pm = ProgramManager(test_config, state_manager)

    # No images initially
    assert pm.count_images(0, 0) == 0

    # Create program and add dummy images
    pm.create_program(0, num_classes=2)
    class_path = pm.get_class_path(0, 0)

    # Create test images
    (class_path / 'img1.jpg').touch()
    (class_path / 'img2.jpg').touch()
    (class_path / 'img3.png').touch()

    # Should count 3 images
    assert pm.count_images(0, 0) == 3


def test_get_program_info(test_config, state_manager):
    """Test program info retrieval."""
    pm = ProgramManager(test_config, state_manager)

    # Create program
    pm.create_program(1, num_classes=3)

    info = pm.get_program_info(1)

    assert info['exists'] is True
    assert info['trained'] is False  # No model yet
    assert info['num_classes'] == 3
    assert 'model_keras_path' in info
    assert 'program_path' in info


def test_is_program_trained(test_config, state_manager):
    """Test trained program check."""
    pm = ProgramManager(test_config, state_manager)

    # Not trained initially
    assert not pm.is_program_trained(0)

    # Create dummy model
    model_path = pm.get_model_path(0, 'keras')
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.touch()

    # Now trained
    assert pm.is_program_trained(0)


def test_delete_program_images(test_config, state_manager):
    """Test image deletion."""
    pm = ProgramManager(test_config, state_manager)

    # Create program with images
    pm.create_program(0, num_classes=2)
    class_path = pm.get_class_path(0, 0)
    (class_path / 'img1.jpg').touch()
    (class_path / 'img2.jpg').touch()

    # Delete class images
    assert pm.delete_program_images(0, class_id=0)
    assert pm.count_images(0, 0) == 0


def test_get_image_list(test_config, state_manager):
    """Test image list retrieval."""
    pm = ProgramManager(test_config, state_manager)

    # Create program with images
    pm.create_program(0, num_classes=1)
    class_path = pm.get_class_path(0, 0)
    (class_path / 'img1.jpg').touch()
    (class_path / 'img2.jpg').touch()
    (class_path / 'img3.png').touch()

    # Get list
    images = pm.get_image_list(0, 0)
    assert len(images) == 3
    assert all(isinstance(img, Path) for img in images)


def test_get_all_programs_status(test_config, state_manager):
    """Test all programs status."""
    pm = ProgramManager(test_config, state_manager)

    # Create some programs
    pm.create_program(0, num_classes=2)
    pm.create_program(2, num_classes=3)

    # Get all status
    status = pm.get_all_programs_status()

    assert len(status) == 5  # Always 5 programs
    assert status[0]['exists'] is True
    assert status[1]['exists'] is False
    assert status[2]['exists'] is True
