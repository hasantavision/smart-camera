"""Qt utility functions and classes for PySide6."""

import cv2
import numpy as np
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import QRunnable, Slot, Signal, QObject
from typing import Callable, Any


class WorkerSignals(QObject):
    """Signals for QRunnable workers."""

    finished = Signal()
    error = Signal(Exception)
    result = Signal(object)
    progress = Signal(int)


class Worker(QRunnable):
    """Thread pool worker for background tasks.

    Example:
        worker = Worker(my_function, arg1, arg2, kwarg1=value)
        worker.signals.result.connect(handle_result)
        worker.signals.finished.connect(cleanup)
        threadpool.start(worker)
    """

    def __init__(self, fn: Callable, *args, **kwargs):
        """Initialize worker.

        Args:
            fn: Function to run in background
            *args: Positional arguments for function
            **kwargs: Keyword arguments for function
        """
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        """Execute the worker function."""
        try:
            result = self.fn(*self.args, **self.kwargs)
            self.signals.result.emit(result)
        except Exception as e:
            self.signals.error.emit(e)
        finally:
            self.signals.finished.emit()


def numpy_to_qimage(image: np.ndarray) -> QImage:
    """Convert numpy array to QImage.

    Args:
        image: Numpy array (BGR for color, grayscale for single channel)

    Returns:
        QImage instance
    """
    if len(image.shape) == 2:  # Grayscale
        height, width = image.shape
        bytes_per_line = width
        return QImage(
            image.data,
            width,
            height,
            bytes_per_line,
            QImage.Format.Format_Grayscale8
        )
    else:  # Color (BGR to RGB conversion)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        height, width, channels = image_rgb.shape
        bytes_per_line = channels * width
        return QImage(
            image_rgb.data,
            width,
            height,
            bytes_per_line,
            QImage.Format.Format_RGB888
        )


def numpy_to_qpixmap(image: np.ndarray) -> QPixmap:
    """Convert numpy array to QPixmap.

    Args:
        image: Numpy array (BGR for color, grayscale for single channel)

    Returns:
        QPixmap instance
    """
    return QPixmap.fromImage(numpy_to_qimage(image))


def qimage_to_numpy(qimage: QImage) -> np.ndarray:
    """Convert QImage to numpy array.

    Args:
        qimage: QImage instance

    Returns:
        Numpy array (RGB format)
    """
    width = qimage.width()
    height = qimage.height()

    if qimage.format() == QImage.Format.Format_RGB888:
        channels = 3
    elif qimage.format() == QImage.Format.Format_Grayscale8:
        channels = 1
    else:
        # Convert to RGB888 first
        qimage = qimage.convertToFormat(QImage.Format.Format_RGB888)
        channels = 3

    ptr = qimage.constBits()
    arr = np.array(ptr).reshape(height, width, channels) if channels > 1 else np.array(ptr).reshape(height, width)

    return arr
