"""EfficientNet model training implementation (Keras 3 + JAX backend)."""

from __future__ import annotations

import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, List, Tuple, Sequence

import cv2
import numpy as np

from core.config import TrainingConfig
from core.exceptions import TrainingError
from utils.image_utils import resize_with_padding
from utils.logger import setup_logger


os.environ.setdefault("KERAS_BACKEND", "jax")

import keras


_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")


@dataclass(frozen=True)
class _LabeledImage:
    path: Path
    label: int


class _ImageFolderSequence(keras.utils.Sequence):
    """Simple image folder dataset for Keras (backend-agnostic)."""

    def __init__(
        self,
        items: Sequence[_LabeledImage],
        img_size: Tuple[int, int],
        batch_size: int,
        shuffle: bool,
        seed: int = 17,
    ) -> None:
        self._items = list(items)
        self._img_size = img_size
        self._batch_size = int(batch_size)
        self._shuffle = shuffle
        self._rng = random.Random(seed)
        self.on_epoch_end()

    def __len__(self) -> int:
        return (len(self._items) + self._batch_size - 1) // self._batch_size

    def __getitem__(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        start = index * self._batch_size
        end = min(start + self._batch_size, len(self._items))
        batch = self._items[start:end]

        images: list[np.ndarray] = []
        labels: list[int] = []

        for item in batch:
            image_bgr = cv2.imread(str(item.path))
            if image_bgr is None:
                raise TrainingError(f"Failed to read image: {item.path}")

            image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)

            if self._img_size[0] > 0:
                image_rgb = resize_with_padding(image_rgb, self._img_size)

            images.append(image_rgb.astype("float32"))
            labels.append(int(item.label))

        x = np.stack(images, axis=0)
        y = np.asarray(labels, dtype="int32")
        return x, y

    def on_epoch_end(self) -> None:
        if self._shuffle:
            self._rng.shuffle(self._items)


class EfficientNetTrainer:
    """EfficientNetB0 transfer learning trainer.

    Trains image classification models using EfficientNetB0 as base.
    Saves models in native Keras `.keras` format for deployment.
    """

    def __init__(
        self,
        data_path: Path,
        num_classes: int,
        img_size: Tuple[int, int],
        config: TrainingConfig,
        augmentations: Optional[List[bool]] = None,
    ):
        self.logger = setup_logger("training.efficientnet")
        self.data_path = data_path
        self.num_classes = num_classes
        self.img_size = img_size
        self.config = config
        self.augmentations = (augmentations or [False] * 7)[:7]

        self.train_dataset: Optional[_ImageFolderSequence] = None
        self.val_dataset: Optional[_ImageFolderSequence] = None
        self.model: Optional[keras.Model] = None

        self.logger.info(f"Initialized trainer for {num_classes} classes at {img_size}")

    def _scan_images(self) -> list[_LabeledImage]:
        items: list[_LabeledImage] = []

        if not self.data_path.exists():
            raise TrainingError(f"Training folder not found: {self.data_path}")

        for class_dir in sorted(
            (p for p in self.data_path.iterdir() if p.is_dir() and p.name.isdigit()),
            key=lambda p: int(p.name),
        ):
            label = int(class_dir.name)
            for img_path in class_dir.rglob("*"):
                if img_path.is_file() and img_path.suffix.lower() in _IMAGE_EXTS:
                    items.append(_LabeledImage(path=img_path, label=label))

        return items

    def load_datasets(self, validation_split: float = 0.2, seed: int = 17) -> None:
        """Load training and validation datasets."""
        try:
            items = self._scan_images()
            if not items:
                raise TrainingError(f"No training images found in: {self.data_path}")

            rng = random.Random(seed)
            rng.shuffle(items)

            split_idx = max(1, int(len(items) * (1 - validation_split)))
            train_items = items[:split_idx]
            val_items = items[split_idx:] if split_idx < len(items) else items[:1]

            self.train_dataset = _ImageFolderSequence(
                train_items,
                img_size=self.img_size,
                batch_size=self.config.batch_size,
                shuffle=True,
                seed=seed,
            )
            self.val_dataset = _ImageFolderSequence(
                val_items,
                img_size=self.img_size,
                batch_size=self.config.batch_size,
                shuffle=False,
                seed=seed,
            )

            self.logger.info(
                f"Datasets loaded: train={len(train_items)} images, val={len(val_items)} images"
            )

        except Exception as e:
            self.logger.error(f"Failed to load datasets: {e}")
            raise TrainingError(f"Dataset loading failed: {e}")

    def _build_augmentation_layers(self) -> List[keras.layers.Layer]:
        """Build augmentation layers based on flags.

        augmentations: [flip_h, flip_v, zoom, noise, contrast, brightness, rotate]
        """
        layers: List[keras.layers.Layer] = []

        flip_h, flip_v, zoom, noise, contrast, brightness, rotate = (
            self.augmentations + [False] * 7
        )[:7]

        if flip_h and flip_v:
            layers.append(keras.layers.RandomFlip(mode="horizontal_and_vertical"))
        elif flip_h:
            layers.append(keras.layers.RandomFlip(mode="horizontal"))
        elif flip_v:
            layers.append(keras.layers.RandomFlip(mode="vertical"))

        if zoom:
            layers.append(keras.layers.RandomZoom(height_factor=0.1, width_factor=0.1))

        if rotate:
            layers.append(keras.layers.RandomRotation(factor=0.05))

        if contrast:
            layers.append(keras.layers.RandomContrast(factor=0.1))

        if brightness and hasattr(keras.layers, "RandomBrightness"):
            layers.append(keras.layers.RandomBrightness(factor=0.1))

        if noise:
            layers.append(keras.layers.GaussianNoise(stddev=0.01))

        return layers

    def build_model(self) -> keras.Model:
        """Build EfficientNetB0 model with optional augmentation."""
        try:
            keras.utils.set_random_seed(17)

            inputs = keras.Input(shape=(*self.img_size, 3), name="input")

            aug_layers = self._build_augmentation_layers()
            x = inputs
            if aug_layers:
                x = keras.Sequential(aug_layers, name="augment")(x)
                self.logger.info("Model built with data augmentation")
            else:
                self.logger.info("Model built without data augmentation")

            try:
                base_model = keras.applications.efficientnet.EfficientNetB0(
                    include_top=False,
                    weights="imagenet",
                    input_shape=(*self.img_size, 3),
                )
            except Exception as e:
                self.logger.warning(f"Failed to load ImageNet weights, using random init: {e}")
                base_model = keras.applications.efficientnet.EfficientNetB0(
                    include_top=False,
                    weights=None,
                    input_shape=(*self.img_size, 3),
                )

            base_model.trainable = False
            x = base_model(x, training=False)

            x = keras.layers.GlobalAveragePooling2D()(x)
            x = keras.layers.Dropout(0.2)(x)
            x = keras.layers.Dense(128, activation="relu")(x)
            x = keras.layers.Dropout(0.2)(x)
            x = keras.layers.Dense(max(self.num_classes, 2))(x)
            outputs = keras.layers.Activation("softmax", dtype="float32", name="predictions")(x)

            model = keras.Model(inputs, outputs, name="smartcam_efficientnetb0")
            self.logger.info("Model built successfully")
            return model

        except Exception as e:
            self.logger.error(f"Model building failed: {e}")
            raise TrainingError(f"Model building failed: {e}")

    def compile_model(self, model: keras.Model) -> keras.Model:
        optimizer = keras.optimizers.Nadam(learning_rate=self.config.learning_rate)

        model.compile(
            optimizer=optimizer,
            loss=keras.losses.SparseCategoricalCrossentropy(from_logits=False),
            metrics=[keras.metrics.SparseCategoricalAccuracy(name="accuracy")],
        )

        self.logger.info(f"Model compiled with LR={self.config.learning_rate}")
        return model

    def train(
        self,
        model_save_path: Path,
        on_epoch_end: Optional[Callable[[int], None]] = None,
    ) -> keras.callbacks.History:
        """Train the model and save the best checkpoint to `model_save_path`."""
        try:
            if self.train_dataset is None or self.val_dataset is None:
                self.load_datasets()

            self.model = self.compile_model(self.build_model())

            callbacks: list[keras.callbacks.Callback] = [
                keras.callbacks.ModelCheckpoint(
                    filepath=str(model_save_path),
                    save_best_only=True,
                    monitor="val_loss",
                )
            ]

            if on_epoch_end:
                callbacks.append(_EpochCallback(on_epoch_end))

            self.logger.info(f"Starting training for {self.config.epochs} epochs")

            history = self.model.fit(
                self.train_dataset,
                validation_data=self.val_dataset,
                epochs=self.config.epochs,
                callbacks=callbacks,
                verbose=2,
            )

            self.logger.info("Training completed successfully")
            return history

        except Exception as e:
            self.logger.error(f"Training failed: {e}")
            raise TrainingError(f"Training failed: {e}")

        finally:
            keras.backend.clear_session()


class _EpochCallback(keras.callbacks.Callback):
    """Internal callback for epoch progress reporting."""

    def __init__(self, callback: Callable[[int], None]):
        super().__init__()
        self.callback = callback

    def on_epoch_end(self, epoch: int, logs=None):
        self.callback(epoch + 1)

