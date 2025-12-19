"""Tests for settings service."""

import pytest
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'src'))

from src.services.settings_service import SettingsService
from src.core.config import AppConfig


def test_settings_service_creation(test_config):
    """Test settings service initialization."""
    service = SettingsService(test_config)
    assert service.settings_dir.exists()


def test_create_default_settings(test_config):
    """Test default settings creation."""
    service = SettingsService(test_config)
    settings = service.load_settings()

    # Check all required keys exist
    assert 'class_register' in settings
    assert 'selected_train_program' in settings
    assert 'gige_cam1_ip' in settings
    assert len(settings['class_register']) == 5
    assert len(settings['rois']) == 5


def test_save_and_load_settings(test_config):
    """Test settings persistence."""
    service = SettingsService(test_config)

    # Create test settings
    test_settings = service._create_default_settings()
    test_settings['selected_train_program'] = 3
    test_settings['train_learning_rate'] = 0.002

    # Save
    assert service.save_settings(test_settings)

    # Load
    loaded = service.load_settings()
    assert loaded['selected_train_program'] == 3
    assert loaded['train_learning_rate'] == 0.002


def test_backward_compatibility(test_config, tmp_path):
    """Test that old settings format is read correctly."""
    # Create old format settings file
    settings_dir = test_config.settings_folder
    settings_dir.mkdir(parents=True, exist_ok=True)
    settings_file = settings_dir / 'settings.json'

    old_settings = {
        'selected_train_program': 2,
        'gige_cam1_ip': '192.168.1.100',
        'train_epoch': 50
    }

    with open(settings_file, 'w') as f:
        json.dump(old_settings, f)

    # Load with service
    service = SettingsService(test_config)
    loaded = service.load_settings()

    # Old values preserved
    assert loaded['selected_train_program'] == 2
    assert loaded['gige_cam1_ip'] == '192.168.1.100'
    assert loaded['train_epoch'] == 50

    # Missing keys filled with defaults
    assert 'class_register' in loaded
    assert len(loaded['rois']) == 5


def test_update_setting(test_config):
    """Test single setting update."""
    service = SettingsService(test_config)

    # Update single setting
    assert service.update_setting('selected_train_program', 4)

    # Verify
    settings = service.load_settings()
    assert settings['selected_train_program'] == 4


def test_update_settings_multiple(test_config):
    """Test multiple settings update."""
    service = SettingsService(test_config)

    updates = {
        'selected_train_program': 1,
        'train_learning_rate': 0.005,
        'use_io': True
    }

    assert service.update_settings(updates)

    # Verify
    settings = service.load_settings()
    assert settings['selected_train_program'] == 1
    assert settings['train_learning_rate'] == 0.005
    assert settings['use_io'] is True


def test_get_setting(test_config):
    """Test getting single setting."""
    service = SettingsService(test_config)

    # Set a value
    service.update_setting('selected_train_program', 2)

    # Get value
    value = service.get_setting('selected_train_program')
    assert value == 2

    # Get non-existent key with default
    value = service.get_setting('non_existent_key', 'default')
    assert value == 'default'


def test_reset_to_defaults(test_config):
    """Test settings reset."""
    service = SettingsService(test_config)

    # Modify settings
    service.update_setting('selected_train_program', 4)
    service.update_setting('train_learning_rate', 0.1)

    # Reset
    assert service.reset_to_defaults()

    # Verify defaults restored
    settings = service.load_settings()
    assert settings['selected_train_program'] == 0
    assert settings['train_learning_rate'] == 0.001


def test_settings_validation(test_config):
    """Test settings validation."""
    service = SettingsService(test_config)

    # Create invalid settings
    invalid_settings = service._create_default_settings()
    invalid_settings['selected_train_program'] = 10  # Invalid (should be 0-4)
    invalid_settings['cam_resolution'] = 99  # Invalid (should be 0-2)

    # Validate
    validated = service._validate_settings(invalid_settings)

    # Should be corrected
    assert validated['selected_train_program'] == 0
    assert validated['cam_resolution'] == 1
