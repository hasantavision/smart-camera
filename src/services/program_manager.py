"""Program management service for training programs."""

from pathlib import Path
from typing import Dict, List, Optional
from core.config import AppConfig
from core.state import StateManager
from utils.logger import setup_logger


class ProgramManager:
    """Manages training programs and their metadata.

    Handles:
    - Program directory structure
    - Model file paths
    - Image counting and organization
    - Program validation
    """

    def __init__(self, app_config: AppConfig, state: StateManager):
        """Initialize program manager.

        Args:
            app_config: Application configuration
            state: State manager instance
        """
        self.config = app_config
        self.state = state
        self.logger = setup_logger('service.program')
        self._ensure_directories()

    def _ensure_directories(self) -> None:
        """Create necessary directories for programs."""
        self.config.images_folder.mkdir(parents=True, exist_ok=True)
        self.config.models_folder.mkdir(parents=True, exist_ok=True)
        self.logger.info("Program directories initialized")

    def get_program_path(self, program_id: int) -> Path:
        """Get program image directory path.

        Args:
            program_id: Program ID (0-4)

        Returns:
            Path to program directory
        """
        return self.config.images_folder / str(program_id)

    def get_class_path(self, program_id: int, class_id: int) -> Path:
        """Get class image directory path.

        Args:
            program_id: Program ID (0-4)
            class_id: Class ID (0-4)

        Returns:
            Path to class directory
        """
        return self.get_program_path(program_id) / str(class_id)

    def get_model_path(self, program_id: int, model_type: str = 'keras') -> Path:
        """Get program model file path.

        Args:
            program_id: Program ID (0-4)
            model_type: Model file extension (default: 'keras')

        Returns:
            Path to model file
        """
        return self.config.models_folder / f'{program_id}.{model_type}'

    def is_program_trained(self, program_id: int) -> bool:
        """Check if program has a trained Keras model.

        Args:
            program_id: Program ID (0-4)

        Returns:
            True if Keras model exists
        """
        model_path = self.get_model_path(program_id, 'keras')
        return model_path.exists()

    def is_program_exists(self, program_id: int) -> bool:
        """Check if program directory exists.

        Args:
            program_id: Program ID (0-4)

        Returns:
            True if program directory exists
        """
        program_path = self.get_program_path(program_id)
        return program_path.exists()

    def count_classes(self, program_id: int) -> int:
        """Count number of classes in program.

        Args:
            program_id: Program ID (0-4)

        Returns:
            Number of class directories
        """
        program_path = self.get_program_path(program_id)
        if not program_path.exists():
            return 0

        class_dirs = [
            d for d in program_path.iterdir()
            if d.is_dir() and d.name.isdigit()
        ]
        return len(class_dirs)

    def count_images(self, program_id: int, class_id: int) -> int:
        """Count images in a specific class.

        Args:
            program_id: Program ID (0-4)
            class_id: Class ID (0-4)

        Returns:
            Number of images in class directory
        """
        class_path = self.get_class_path(program_id, class_id)
        if not class_path.exists():
            return 0

        image_files = list(class_path.glob('*.jpg')) + list(class_path.glob('*.png'))
        return len(image_files)

    def get_program_info(self, program_id: int) -> Dict[str, any]:
        """Get comprehensive program information.

        Args:
            program_id: Program ID (0-4)

        Returns:
            Dictionary with program metadata
        """
        return {
            'exists': self.is_program_exists(program_id),
            'trained': self.is_program_trained(program_id),
            'num_classes': self.count_classes(program_id),
            'model_keras_path': self.get_model_path(program_id, 'keras'),
            'program_path': self.get_program_path(program_id)
        }

    def create_program(self, program_id: int, num_classes: int = 2) -> bool:
        """Create program directory structure.

        Args:
            program_id: Program ID (0-4)
            num_classes: Number of classes to create (default: 2)

        Returns:
            True if successful
        """
        try:
            program_path = self.get_program_path(program_id)

            # Create class directories
            for class_id in range(num_classes):
                class_path = self.get_class_path(program_id, class_id)
                class_path.mkdir(parents=True, exist_ok=True)

            self.logger.info(
                f"Created program {program_id} with {num_classes} classes"
            )
            return True

        except Exception as e:
            self.logger.error(f"Failed to create program {program_id}: {e}")
            return False

    def delete_program_images(self, program_id: int, class_id: Optional[int] = None) -> bool:
        """Delete images from program or specific class.

        Args:
            program_id: Program ID (0-4)
            class_id: Optional class ID to delete only that class

        Returns:
            True if successful
        """
        try:
            if class_id is not None:
                # Delete specific class
                class_path = self.get_class_path(program_id, class_id)
                if class_path.exists():
                    for img_file in class_path.glob('*'):
                        img_file.unlink()
                    self.logger.info(
                        f"Deleted images from program {program_id}, class {class_id}"
                    )
            else:
                # Delete all program images
                program_path = self.get_program_path(program_id)
                if program_path.exists():
                    for class_dir in program_path.iterdir():
                        if class_dir.is_dir():
                            for img_file in class_dir.glob('*'):
                                img_file.unlink()
                    self.logger.info(f"Deleted all images from program {program_id}")

            return True

        except Exception as e:
            self.logger.error(f"Failed to delete images: {e}")
            return False

    def get_image_list(self, program_id: int, class_id: int) -> List[Path]:
        """Get list of image files in a class.

        Args:
            program_id: Program ID (0-4)
            class_id: Class ID (0-4)

        Returns:
            List of image file paths
        """
        class_path = self.get_class_path(program_id, class_id)
        if not class_path.exists():
            return []

        images = list(class_path.glob('*.jpg')) + list(class_path.glob('*.png'))
        return sorted(images)

    def get_all_programs_status(self) -> List[Dict[str, any]]:
        """Get status of all programs.

        Returns:
            List of program info dictionaries
        """
        return [self.get_program_info(i) for i in range(5)]
