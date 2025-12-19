"""Settings dialog for PySide6 Smart Camera application."""

from functools import partial
from typing import Dict, Any, List, Optional
from PySide6.QtWidgets import QDialog, QLineEdit, QComboBox, QCheckBox, QPushButton
from PySide6.QtCore import Signal

from ui.generated.ui_settings import Ui_main_setting
from services.settings_service import SettingsService
from core.config import AppConfig
from core.state import StateManager
from ui.styles.stylesheet import BUTTON_STYLE, BUTTON_ACTIVE_STYLE
from utils.logger import setup_logger


class SettingsDialog(QDialog, Ui_main_setting):
    """Settings dialog for configuring application parameters.

    Manages four configuration categories:
    - Training: Model training parameters
    - Auto: Automatic inference settings
    - Camera: Camera selection and configuration
    - I/O: Industrial I/O settings (Modbus, etc.)

    Signals:
        settings_updated: Emitted when settings are saved
    """

    settings_updated = Signal()

    def __init__(
        self,
        config: AppConfig,
        state: StateManager,
        settings_service: SettingsService,
        parent=None
    ):
        """Initialize settings dialog.

        Args:
            config: Application configuration
            state: Application state manager
            settings_service: Settings persistence service
            parent: Parent widget
        """
        super().__init__(parent)
        self.setupUi(self)

        self.config = config
        self.state = state
        self.settings_service = settings_service
        self.logger = setup_logger('ui.settings_dialog')

        # Load current settings
        self.settings = self.settings_service.load_settings()

        # Setup UI
        self._setup_menu_buttons()
        self._setup_connections()
        self._organize_io_widgets()
        self._load_form_values()

        self.logger.info("Settings dialog initialized")

    def _setup_menu_buttons(self) -> None:
        """Setup side menu navigation buttons."""
        self.menu_buttons = [
            self.menu_train,
            self.menu_auto,
            self.menu_io,
            self.menu_camera
        ]

        for i, button in enumerate(self.menu_buttons):
            button.clicked.connect(partial(self._switch_tab, i))

        # Set initial active style
        self.menu_buttons[0].setStyleSheet(BUTTON_ACTIVE_STYLE)

    def _setup_connections(self) -> None:
        """Connect signals to slots."""
        self.b_setting_save.clicked.connect(self._save_settings)
        self.b_setting_cancel.clicked.connect(self.close)

    def _organize_io_widgets(self) -> None:
        """Organize I/O widgets into structured lists for easier access."""
        # Input trigger widgets (5 programs)
        self.io_input_widgets = [
            self.l_io_p1_trigger,
            self.l_io_p2_trigger,
            self.l_io_p3_trigger,
            self.l_io_p4_trigger,
            self.l_io_p5_trigger
        ]

        # Output address widgets (5 programs x 5 outputs)
        self.io_output_widgets = [
            [self.l_io_p1_o0, self.l_io_p1_o1, self.l_io_p1_o2, self.l_io_p1_o3, self.l_io_p1_o4],
            [self.l_io_p2_o0, self.l_io_p2_o1, self.l_io_p2_o2, self.l_io_p2_o3, self.l_io_p2_o4],
            [self.l_io_p3_o0, self.l_io_p3_o1, self.l_io_p3_o2, self.l_io_p3_o3, self.l_io_p3_o4],
            [self.l_io_p4_o0, self.l_io_p4_o1, self.l_io_p4_o2, self.l_io_p4_o3, self.l_io_p4_o4],
            [self.l_io_p5_o0, self.l_io_p5_o1, self.l_io_p5_o2, self.l_io_p5_o3, self.l_io_p5_o4]
        ]

        # Output label widgets (5 programs x 5 outputs)
        self.io_label_widgets = [
            [self.l_io_p1_o0_2, self.l_io_p1_o1_2, self.l_io_p1_o2_2, self.l_io_p1_o3_2, self.l_io_p1_o4_2],
            [self.l_io_p2_o0_2, self.l_io_p2_o1_2, self.l_io_p2_o2_2, self.l_io_p2_o3_2, self.l_io_p2_o4_2],
            [self.l_io_p3_o0_2, self.l_io_p3_o1_2, self.l_io_p3_o2_2, self.l_io_p3_o3_2, self.l_io_p3_o4_2],
            [self.l_io_p4_o0_2, self.l_io_p4_o1_2, self.l_io_p4_o2_2, self.l_io_p4_o3_2, self.l_io_p4_o4_2],
            [self.l_io_p5_o0_2, self.l_io_p5_o1_2, self.l_io_p5_o2_2, self.l_io_p5_o3_2, self.l_io_p5_o4_2]
        ]

        # Output value widgets (5 programs x 5 outputs)
        self.io_value_widgets = [
            [self.l_io_p1_o0_3, self.l_io_p1_o1_3, self.l_io_p1_o2_3, self.l_io_p1_o3_3, self.l_io_p1_o4_3],
            [self.l_io_p2_o0_3, self.l_io_p2_o1_3, self.l_io_p2_o2_3, self.l_io_p2_o3_3, self.l_io_p2_o4_3],
            [self.l_io_p3_o0_3, self.l_io_p3_o1_3, self.l_io_p3_o2_3, self.l_io_p3_o3_3, self.l_io_p3_o4_3],
            [self.l_io_p4_o0_3, self.l_io_p4_o1_3, self.l_io_p4_o2_3, self.l_io_p4_o3_3, self.l_io_p4_o4_3],
            [self.l_io_p5_o0_3, self.l_io_p5_o1_3, self.l_io_p5_o2_3, self.l_io_p5_o3_3, self.l_io_p5_o4_3]
        ]

    def _load_form_values(self) -> None:
        """Load current settings into form widgets."""
        self._load_training_settings()
        self._load_auto_settings()
        self._load_camera_settings()
        self._load_io_settings()

    def _load_training_settings(self) -> None:
        """Load training-related settings."""
        self.cb_train_program.setCurrentIndex(
            self.settings.get('selected_train_program', 0)
        )
        self.cb_train_model.setCurrentIndex(
            self.settings.get('selected_train_model', 0)
        )
        self.sb_lr.setValue(
            self.settings.get('train_learning_rate', 0.001)
        )
        self.sb_epoch.setValue(
            self.settings.get('train_epoch', 20)
        )
        self.cb_train_img_size.setCurrentIndex(
            self.settings.get('selected_size', 0)
        )
        self.cb_selected_cam.setCurrentIndex(
            self.settings.get('selected_cam', 0)
        )

    def _load_auto_settings(self) -> None:
        """Load automatic inference settings."""
        self.cb_num_camera_auto.setCurrentIndex(
            self.settings.get('num_camera_auto', 0)
        )
        self.cb_auto_program.setCurrentIndex(
            self.settings.get('selected_auto_program', 0)
        )
        self.sb_thres.setValue(
            self.settings.get('auto_threshold', 0.5)
        )
        self.ch_save_img.setChecked(
            self.settings.get('auto_save_image', False)
        )

    def _load_camera_settings(self) -> None:
        """Load camera configuration settings."""
        self.cb_num_camera.setCurrentIndex(
            self.settings.get('num_camera', 0)
        )
        self.cb_camera_type.setCurrentIndex(
            self.settings.get('camera_type', 0)
        )
        self.cb_cam_resolution.setCurrentIndex(
            self.settings.get('cam_resolution', 1)
        )
        self.l_cam1_ip.setText(
            self.settings.get('gige_cam1_ip', '192.168.0.20')
        )
        self.l_cam2_ip.setText(
            self.settings.get('gige_cam2_ip', '192.168.0.21')
        )

    def _load_io_settings(self) -> None:
        """Load I/O configuration settings."""
        self.cb_io_usage.setCurrentIndex(
            self.settings.get('use_io', 0)
        )
        self.cb_io_protocol.setCurrentIndex(
            self.settings.get('io_type', 0)
        )
        self.l_io_ip.setText(
            self.settings.get('io_ip_address', '192.168.0.10')
        )
        self.l_io_port.setText(
            str(self.settings.get('io_port', 502))
        )

        # Load input trigger addresses
        input_addresses = self.settings.get('io_input_address', [''] * 5)
        for program, widget in enumerate(self.io_input_widgets):
            if program < len(input_addresses):
                widget.setText(input_addresses[program])

        # Load output addresses
        output_addresses = self.settings.get('io_outputs', [[''] * 5 for _ in range(5)])
        for program, widgets in enumerate(self.io_output_widgets):
            if program < len(output_addresses):
                for output, widget in enumerate(widgets):
                    if output < len(output_addresses[program]):
                        widget.setText(output_addresses[program][output])

        # Load output labels
        output_labels = self.settings.get('io_labels', [[''] * 5 for _ in range(5)])
        for program, widgets in enumerate(self.io_label_widgets):
            if program < len(output_labels):
                for label, widget in enumerate(widgets):
                    if label < len(output_labels[program]):
                        widget.setText(output_labels[program][label])

        # Load output values
        output_values = self.settings.get('io_values', [[''] * 5 for _ in range(5)])
        for program, widgets in enumerate(self.io_value_widgets):
            if program < len(output_values):
                for value, widget in enumerate(widgets):
                    if value < len(output_values[program]):
                        widget.setText(output_values[program][value])

    def _switch_tab(self, index: int) -> None:
        """Switch to tab at given index and update button styles.

        Args:
            index: Tab index (0=train, 1=auto, 2=io, 3=camera)
        """
        self.tabWidget.setCurrentIndex(index)

        # Update button styles
        for button in self.menu_buttons:
            button.setStyleSheet(BUTTON_STYLE)
        self.menu_buttons[index].setStyleSheet(BUTTON_ACTIVE_STYLE)

    def _collect_io_data(self) -> Dict[str, Any]:
        """Collect I/O configuration from widgets.

        Returns:
            Dictionary with I/O settings
        """
        # Collect input trigger addresses
        io_input_addresses = [
            widget.text() for widget in self.io_input_widgets
        ]

        # Collect output addresses
        io_outputs = []
        for program_widgets in self.io_output_widgets:
            io_outputs.append([widget.text() for widget in program_widgets])

        # Collect output labels
        io_labels = []
        for program_widgets in self.io_label_widgets:
            io_labels.append([widget.text() for widget in program_widgets])

        # Collect output values
        io_values = []
        for program_widgets in self.io_value_widgets:
            io_values.append([widget.text() for widget in program_widgets])

        return {
            'io_input_address': io_input_addresses,
            'io_outputs': io_outputs,
            'io_labels': io_labels,
            'io_values': io_values
        }

    def _save_settings(self) -> None:
        """Collect form data and save settings."""
        try:
            # Collect I/O data
            io_data = self._collect_io_data()

            # Build settings dictionary
            updated_settings = {
                # Training settings
                'selected_train_program': self.cb_train_program.currentIndex(),
                'selected_train_model': self.cb_train_model.currentIndex(),
                'train_learning_rate': self.sb_lr.value(),
                'train_epoch': self.sb_epoch.value(),
                'selected_size': self.cb_train_img_size.currentIndex(),
                'selected_cam': self.cb_selected_cam.currentIndex(),

                # Auto settings
                'selected_auto_program': self.cb_auto_program.currentIndex(),
                'auto_threshold': self.sb_thres.value(),
                'auto_save_image': self.ch_save_img.isChecked(),
                'num_camera_auto': self.cb_num_camera_auto.currentIndex(),

                # Camera settings
                'camera_type': self.cb_camera_type.currentIndex(),
                'cam_resolution': self.cb_cam_resolution.currentIndex(),
                'num_camera': self.cb_num_camera.currentIndex(),
                'gige_cam1_ip': self.l_cam1_ip.text(),
                'gige_cam2_ip': self.l_cam2_ip.text(),

                # I/O settings
                'use_io': self.cb_io_usage.currentIndex(),
                'io_type': self.cb_io_protocol.currentIndex(),
                'io_ip_address': self.l_io_ip.text(),
                'io_port': int(self.l_io_port.text()) if self.l_io_port.text().isdigit() else 502,
                **io_data
            }

            # Merge with existing settings
            merged_settings = {**self.settings, **updated_settings}

            # Save to file
            if self.settings_service.save_settings(merged_settings):
                self.logger.info("Settings saved successfully")
                self.settings_updated.emit()
                self.close()
            else:
                self.logger.error("Failed to save settings")

        except Exception as e:
            self.logger.error(f"Error saving settings: {e}")
