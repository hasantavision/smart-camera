"""Abstract base class for inference engines."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple, Optional
import numpy as np
from utils.logger import setup_logger
from core.exceptions import ModelLoadError


class InferenceEngine(ABC):
    """Abstract base class for ML inference engines.

    All inference engines (Keras, etc.) must inherit
    from this class and implement the abstract methods.
    """

    def __init__(self, model_path: Path, img_size: Tuple[int, int]):
        """Initialize inference engine.

        Args:
            model_path: Path to model file
            img_size: (height, width) for input images
        """
        self.model_path = model_path
        self.img_size = img_size
        self._model = None
        self.logger = setup_logger(f'inference.{self.__class__.__name__}')

    @abstractmethod
    def load_model(self) -> None:
        """Load model from path.

        Raises:
            ModelLoadError: If model loading fails
        """
        pass

    @abstractmethod
    def predict(self, image: np.ndarray) -> int:
        """Run inference on image.

        Args:
            image: Input BGR image

        Returns:
            Predicted class index

        Raises:
            PredictionError: If prediction fails
        """
        pass

    def warmup(self) -> None:
        """Warmup model with dummy input for faster first inference."""
        if self.img_size[0] > 0:
            dummy = np.zeros((self.img_size[0], self.img_size[1], 3), dtype='float32')
            try:
                self.predict(dummy)
                self.logger.info("Model warmup complete")
            except Exception as e:
                self.logger.warning(f"Warmup failed: {e}")

    @property
    def is_loaded(self) -> bool:
        """Check if model is loaded.

        Returns:
            True if model is loaded
        """
        return self._model is not None
