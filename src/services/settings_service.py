"""Settings persistence service with backward compatibility."""

import json
from pathlib import Path
from typing import Dict, Any
from core.config import AppConfig
from utils.logger import setup_logger


class SettingsService:
    """Manages settings persistence with backward compatibility.

    This service ensures that existing settings.json files from the old
    application can be read and used by the refactored application.
    """

    def __init__(self, app_config: AppConfig):
        """Initialize settings service.

        Args:
            app_config: Application configuration
        """
        self.config = app_config
        self.settings_dir = app_config.settings_folder
        self.settings_file = self.settings_dir / 'settings.json'
        self.logger = setup_logger('service.settings')
        self._ensure_settings_dir()

    def _ensure_settings_dir(self) -> None:
        """Create settings directory if it doesn't exist."""
        self.settings_dir.mkdir(parents=True, exist_ok=True)

    def load_settings(self) -> Dict[str, Any]:
        """Load settings from JSON file.

        If file doesn't exist, creates default settings.
        Automatically migrates old settings format if needed.

        Returns:
            Settings dictionary with all required keys
        """
        if not self.settings_file.exists():
            self.logger.info("No settings file found, creating defaults")
            settings = self._create_default_settings()
            self.save_settings(settings)
            return settings

        try:
            with open(self.settings_file, 'r') as f:
                settings = json.load(f)
            self.logger.info(f"Settings loaded from {self.settings_file}")

            # Migrate old format if needed
            settings = self._migrate_settings(settings)
            return settings

        except (json.JSONDecodeError, IOError) as e:
            self.logger.error(f"Failed to load settings: {e}")
            self.logger.info("Using default settings")
            return self._create_default_settings()

    def save_settings(self, settings: Dict[str, Any]) -> bool:
        """Save settings to JSON file.

        Args:
            settings: Settings dictionary

        Returns:
            True if save successful
        """
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=4)
            self.logger.info(f"Settings saved to {self.settings_file}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to save settings: {e}")
            return False

    def update_setting(self, key: str, value: Any) -> bool:
        """Update a single setting.

        Args:
            key: Setting key
            value: New value

        Returns:
            True if update successful
        """
        settings = self.load_settings()
        settings[key] = value
        return self.save_settings(settings)

    def update_settings(self, updates: Dict[str, Any]) -> bool:
        """Update multiple settings.

        Args:
            updates: Dictionary of setting updates

        Returns:
            True if update successful
        """
        settings = self.load_settings()
        settings.update(updates)
        return self.save_settings(settings)

    def _create_default_settings(self) -> Dict[str, Any]:
        """Create default settings matching old config.py structure.

        This maintains backward compatibility with the original application.

        Returns:
            Default settings dictionary
        """
        return {
            # Program and class configuration
            'class_register': [[False] * 5 for _ in range(5)],
            # Optional per-program class names (0-4 programs, 0-4 classes)
            'class_names': [[''] * 5 for _ in range(5)],
            'is_programmed': False,
            'active_programs': [False] * 5,

            # Training settings
            'selected_train_program': 0,
            'selected_train_model': 0,
            'train_learning_rate': 0.001,
            'train_epoch': 20,
            'selected_size': 0,

            # Auto/inference settings
            'selected_auto_program': 0,
            'auto_threshold': 0.5,
            'auto_save_image': False,

            # ROI settings
            'rois': [[0, 0, 0, 0] for _ in range(5)],
            'deployed_rois': [[0, 0, 0, 0] for _ in range(5)],
            'auto_sizes': [0] * 7,

            # Camera settings
            'gige_cam1_ip': '192.168.0.20',
            'gige_cam2_ip': '192.168.0.21',
            'cam_resolution': 1,
            'selected_cam': 0,
            'num_camera': 0,
            'num_camera_auto': 0,
            'camera_type': 0,  # 0=GigE, 2=Webcam

            # I/O settings
            'use_io': False,
            'io_type': 0,
            'io_connected': False,
            'io_ip_address': '192.168.0.10',
            'io_port': 502,
            'io_input_address': [''] * 5,
            'io_outputs': [[''] * 5 for _ in range(5)],
            'io_labels': [[''] * 5 for _ in range(5)],
            'io_values': [[''] * 5 for _ in range(5)],

            # Counter settings
            'counter_ok': 0,
            'counter_ng': 0,
            'is_counting': True,
        }

    def _migrate_settings(self, settings: Dict[str, Any]) -> Dict[str, Any]:
        """Migrate old settings format to ensure all keys exist.

        This function ensures backward compatibility by:
        1. Adding any missing keys with default values
        2. Validating data types
        3. Correcting any invalid values

        Args:
            settings: Loaded settings dictionary

        Returns:
            Migrated settings dictionary with all required keys
        """
        defaults = self._create_default_settings()

        # Merge: defaults provide missing keys, settings override defaults
        migrated = {**defaults, **settings}

        # Validate and fix specific settings
        migrated = self._validate_settings(migrated)

        # Log migration if any keys were added
        added_keys = set(defaults.keys()) - set(settings.keys())
        if added_keys:
            self.logger.info(f"Migrated settings: added {len(added_keys)} missing keys")

        return migrated

    def _validate_settings(self, settings: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and fix settings values.

        Args:
            settings: Settings to validate

        Returns:
            Validated settings
        """
        # Ensure program index is valid (0-4)
        if not (0 <= settings.get('selected_train_program', 0) < 5):
            settings['selected_train_program'] = 0

        if not (0 <= settings.get('selected_auto_program', 0) < 5):
            settings['selected_auto_program'] = 0

        # Ensure camera index is valid (0-1)
        if not (0 <= settings.get('selected_cam', 0) < 2):
            settings['selected_cam'] = 0

        # Ensure resolution index is valid (0-2)
        if not (0 <= settings.get('cam_resolution', 1) < 3):
            settings['cam_resolution'] = 1

        # Ensure lists have correct lengths
        if len(settings.get('class_register', [])) != 5:
            settings['class_register'] = [[False] * 5 for _ in range(5)]

        # Ensure class names matrix exists and has correct shape.
        class_names = settings.get('class_names', [])
        if not isinstance(class_names, list) or len(class_names) != 5:
            settings['class_names'] = [[''] * 5 for _ in range(5)]
        else:
            fixed = []
            for row in class_names:
                if not isinstance(row, list):
                    fixed.append([''] * 5)
                    continue
                row_fixed = [(str(v) if v is not None else '') for v in row[:5]]
                if len(row_fixed) < 5:
                    row_fixed += [''] * (5 - len(row_fixed))
                fixed.append(row_fixed)
            if len(fixed) < 5:
                fixed += [[''] * 5 for _ in range(5 - len(fixed))]
            settings['class_names'] = fixed

        if len(settings.get('rois', [])) != 5:
            settings['rois'] = [[0, 0, 0, 0] for _ in range(5)]

        if len(settings.get('deployed_rois', [])) != 5:
            settings['deployed_rois'] = [[0, 0, 0, 0] for _ in range(5)]

        return settings

    def get_setting(self, key: str, default=None) -> Any:
        """Get a single setting value.

        Args:
            key: Setting key
            default: Default value if key not found

        Returns:
            Setting value or default
        """
        settings = self.load_settings()
        return settings.get(key, default)

    def reset_to_defaults(self) -> bool:
        """Reset all settings to defaults.

        Returns:
            True if reset successful
        """
        self.logger.warning("Resetting settings to defaults")
        defaults = self._create_default_settings()
        return self.save_settings(defaults)
