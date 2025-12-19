"""Training orchestration service."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Callable, Tuple
from PySide6.QtCore import QObject, Signal
from training.efficientnet import EfficientNetTrainer
from core.config import AppConfig, TrainingConfig
from core.state import StateManager
from services.program_manager import ProgramManager
from utils.logger import setup_logger

os.environ.setdefault("KERAS_BACKEND", "jax")

import keras


class ModelTrainer:
    """Simplified model training wrapper.

    Handles:
    - Training data preparation
    - Model training
    - Model saving
    """

    def __init__(
        self,
        data_path: Path,
        num_classes: int,
        img_size: Tuple[int, int],
        epochs: int = 20,
        learning_rate: float = 0.001,
        batch_size: int = 16
    ):
        """Initialize model trainer.

        Args:
            data_path: Path to training data directory
            num_classes: Number of classification classes
            img_size: Image size (height, width)
            epochs: Number of training epochs
            learning_rate: Learning rate for optimizer
            batch_size: Batch size for training
        """
        self.data_path = data_path
        self.num_classes = num_classes
        self.img_size = img_size
        self.epochs = epochs
        self.learning_rate = learning_rate
        self.batch_size = batch_size

        self.logger = setup_logger('training.model_trainer')

        # Create training config
        training_config = TrainingConfig(
            epochs=epochs,
            learning_rate=learning_rate,
            batch_size=batch_size
        )

        # Create EfficientNet trainer
        self.effnet_trainer = EfficientNetTrainer(
            data_path=data_path,
            num_classes=num_classes,
            img_size=img_size,
            config=training_config
        )

        self.model: Optional[keras.Model] = None

    def train(
        self,
        model_save_path: Path,
        on_epoch_end: Optional[Callable[[int, int], None]] = None
    ) -> keras.callbacks.History:
        """Train the model.

        Args:
            model_save_path: Path to save trained Keras model
            on_epoch_end: Optional callback called after each epoch (epoch, total_epochs)

        Returns:
            Training history

        Raises:
            ValueError: If data path is invalid
        """
        if not self.data_path.exists():
            raise ValueError(f"Data path does not exist: {self.data_path}")

        # Create epoch callback wrapper
        # Train model
        self.logger.info(f"Starting training: {self.epochs} epochs, {self.num_classes} classes")

        history = self.effnet_trainer.train(
            model_save_path=model_save_path,
            on_epoch_end=lambda epoch: on_epoch_end(epoch, self.epochs) if on_epoch_end else None
        )

        self.model = self.effnet_trainer.model

        self.logger.info("Training complete")
        return history

    def clear_session(self) -> None:
        """Clear Keras backend session to free memory."""
        keras.backend.clear_session()
        self.model = None
        self.logger.info("Keras session cleared")


class TrainingOrchestrator(QObject):
    """Orchestrates model training workflow.

    Handles:
    - Training configuration
    - Progress tracking
    - Model saving

    Signals:
        training_started: Emitted when training starts
        epoch_progress: Emitted at end of each epoch (epoch_num)
        training_complete: Emitted when training finishes (model_path)
        training_error: Emitted on error (error_message)
    """

    training_started = Signal()
    epoch_progress = Signal(int)  # Current epoch
    training_complete = Signal(str)  # Model path
    training_error = Signal(str)  # Error message

    def __init__(
        self,
        app_config: AppConfig,
        state: StateManager,
        program_manager: ProgramManager
    ):
        """Initialize training orchestrator.

        Args:
            app_config: Application configuration
            state: State manager
            program_manager: Program manager for paths
        """
        super().__init__()
        self.config = app_config
        self.state = state
        self.program_manager = program_manager
        self.logger = setup_logger('training.orchestrator')

    def train_program(
        self,
        program_id: int,
        num_classes: int,
        img_size: Tuple[int, int],
        epochs: int,
        learning_rate: float,
        augmentations: Optional[list] = None
    ) -> bool:
        """Train a program's classification model.

        Args:
            program_id: Program ID (0-4)
            num_classes: Number of classes
            img_size: (height, width) for training
            epochs: Number of training epochs
            learning_rate: Learning rate
            augmentations: Optional augmentation flags

        Returns:
            True if training successful
        """
        try:
            # Validate inputs
            if not (0 <= program_id < 5):
                raise ValueError(f"Invalid program ID: {program_id}")

            if num_classes < 2:
                raise ValueError(f"Invalid number of classes: {num_classes}")

            # Get data path
            data_path = self.program_manager.get_program_path(program_id)
            if not data_path.exists():
                raise FileNotFoundError(f"Training data not found at {data_path}")

            # Validate sufficient images
            if not self._validate_training_data(program_id, num_classes):
                raise ValueError("Insufficient training data")

            # Update state
            self.state.set('is_training', True)
            self.state.set('current_epoch', 0)
            self.training_started.emit()

            # Create training config
            training_config = TrainingConfig(
                epochs=epochs,
                learning_rate=learning_rate,
                batch_size=16
            )

            # Initialize trainer
            trainer = EfficientNetTrainer(
                data_path=data_path,
                num_classes=num_classes,
                img_size=img_size,
                config=training_config,
                augmentations=augmentations
            )

            # Model save paths
            keras_path = self.program_manager.get_model_path(program_id, 'keras')

            self.logger.info(
                f"Starting training for program {program_id}: "
                f"{num_classes} classes, {img_size}, {epochs} epochs"
            )

            # Train model
            trainer.train(
                model_save_path=keras_path,
                on_epoch_end=self._on_epoch_end
            )

            # Training complete
            self.state.set('is_training', False)
            self.state.set('current_epoch', 0)
            self.training_complete.emit(str(keras_path))

            self.logger.info(f"Training completed: {keras_path}")
            return True

        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            self.state.set('is_training', False)
            self.state.set('current_epoch', 0)
            self.training_error.emit(str(e))
            return False

    def _on_epoch_end(self, epoch: int) -> None:
        """Handle epoch completion.

        Args:
            epoch: Completed epoch number (1-indexed)
        """
        self.state.set('current_epoch', epoch)
        self.epoch_progress.emit(epoch)
        self.logger.debug(f"Epoch {epoch} completed")

    def _validate_training_data(
        self,
        program_id: int,
        num_classes: int,
        min_images_per_class: int = 10
    ) -> bool:
        """Validate training data exists and is sufficient.

        Args:
            program_id: Program ID
            num_classes: Expected number of classes
            min_images_per_class: Minimum images required per class

        Returns:
            True if data is valid
        """
        try:
            # Check each class has minimum images
            for class_id in range(num_classes):
                count = self.program_manager.count_images(program_id, class_id)

                if count < min_images_per_class:
                    self.logger.error(
                        f"Class {class_id} has only {count} images "
                        f"(minimum {min_images_per_class} required)"
                    )
                    return False

            return True

        except Exception as e:
            self.logger.error(f"Data validation failed: {e}")
            return False

    def get_training_status(self) -> dict:
        """Get current training status.

        Returns:
            Dictionary with training status
        """
        return {
            'is_training': self.state.get('is_training', False),
            'current_epoch': self.state.get('current_epoch', 0)
        }

    def cancel_training(self) -> None:
        """Cancel ongoing training.

        Note: Keras training cannot be easily interrupted in this app.
        This sets the state flag but training will complete current epoch.
        """
        self.logger.warning("Training cancellation requested")
        self.state.set('is_training', False)
        # Note: Actual cancellation requires more complex implementation
        # with threading control
