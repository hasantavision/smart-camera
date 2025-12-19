"""Keras 3 inference engine (JAX backend)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np

from core.exceptions import ModelLoadError, PredictionError
from inference.base import InferenceEngine
from utils.image_utils import resize_with_padding


os.environ.setdefault("KERAS_BACKEND", "jax")

import keras


class KerasInferenceEngine(InferenceEngine):
    """Keras `.keras` model inference implementation."""

    def __init__(
        self,
        model_path: Path,
        img_size: Tuple[int, int],
        auto_warmup: bool = True,
    ):
        super().__init__(model_path, img_size)
        self.load_model()

        if auto_warmup:
            self.warmup()

    def load_model(self) -> None:
        """Load Keras model.

        Raises:
            ModelLoadError: If model loading fails
        """
        try:
            if not self.model_path.exists():
                raise FileNotFoundError(f"Model not found: {self.model_path}")

            self._model = keras.saving.load_model(str(self.model_path))
            self.logger.info(f"Loaded Keras model from {self.model_path}")

        except Exception as e:
            self.logger.error(f"Failed to load Keras model: {e}")
            raise ModelLoadError(f"Keras model load failed: {e}")

    def predict(self, image: np.ndarray) -> int:
        """Run inference on image.

        Args:
            image: Input BGR image

        Returns:
            Predicted class index

        Raises:
            PredictionError: If prediction fails
        """
        if self._model is None:
            raise PredictionError("Model not loaded")

        try:
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            if self.img_size[0] > 0:
                image_rgb = resize_with_padding(image_rgb, self.img_size)

            image_batch = np.expand_dims(image_rgb.astype("float32"), 0)

            preds = self._model(image_batch, training=False)
            preds_np = np.asarray(preds)[0]
            return int(np.argmax(preds_np))

        except Exception as e:
            self.logger.error(f"Prediction failed: {e}")
            raise PredictionError(f"Keras prediction failed: {e}")

    def predict_with_confidence(self, image: np.ndarray) -> Tuple[int, float]:
        """Run inference and return class with confidence score."""
        if self._model is None:
            raise PredictionError("Model not loaded")

        try:
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            if self.img_size[0] > 0:
                image_rgb = resize_with_padding(image_rgb, self.img_size)

            image_batch = np.expand_dims(image_rgb.astype("float32"), 0)

            preds = self._model(image_batch, training=False)
            preds_np = np.asarray(preds)[0]

            class_idx = int(np.argmax(preds_np))
            confidence = float(preds_np[class_idx])
            return class_idx, confidence

        except Exception as e:
            self.logger.error(f"Prediction failed: {e}")
            raise PredictionError(f"Keras prediction failed: {e}")

