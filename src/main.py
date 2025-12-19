"""Smart Camera Application - Main Entry Point.

This is the main entry point for the refactored smart camera application.
Run this file to start the application.
"""

import sys
from pathlib import Path

# Add src to path for imports
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from core.config import AppConfig
from core.state import StateManager
from services.settings_service import SettingsService
from services.program_manager import ProgramManager
from utils.logger import setup_logger


def main():
    """Main application entry point."""

    # Setup logging
    log_file = Path.home() / 'Documents' / 'MapinAI' / 'SmartCam' / 'app.log'
    logger = setup_logger('main', log_file)
    logger.info("=" * 60)
    logger.info("Smart Camera Application Starting")
    logger.info("=" * 60)

    try:
        # Create Qt application
        app = QApplication(sys.argv)
        app.setApplicationName("Smart Camera")
        app.setStyle('Fusion')

        # Initialize core components
        logger.info("Initializing core components...")
        config = AppConfig()
        state = StateManager()
        settings_service = SettingsService(config)
        program_manager = ProgramManager(config, state)

        # Load settings (backward compatible with existing settings.json)
        logger.info("Loading settings...")
        settings = settings_service.load_settings()
        logger.info(f"Settings loaded: {len(settings)} entries")

        # Log configuration
        logger.info(f"Root folder: {config.root_folder}")
        logger.info(f"Camera type: {config.camera.camera_type}")
        logger.info(f"Resolution: {config.camera.resolution_tuple}")

        # Create and show main window
        logger.info("Creating main window...")
        from ui.main_window import MainWindow

        window = MainWindow(config, state, settings_service)
        window.setWindowTitle("Smart Camera - Training")
        window.show()

        logger.info("Application ready")

        # Run event loop
        return app.exec()

    except Exception as e:
        logger.critical(f"Application failed to start: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")
        print("Check log file for details")
        return 1


if __name__ == '__main__':
    sys.exit(main())
