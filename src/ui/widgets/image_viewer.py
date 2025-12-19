"""Zoomable image viewer widget for PySide6."""

from typing import Optional
import numpy as np
from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsPixmapItem
from PySide6.QtGui import QPixmap, QWheelEvent, QMouseEvent, QTransform
from utils.qt_utils import numpy_to_qpixmap


class ImageViewer(QGraphicsView):
    """Zoomable and pannable image viewer.

    Supports:
    - Mouse wheel zoom
    - Click and drag panning
    - Fit to view
    - Reset zoom

    Signals:
        image_clicked: Emitted when image is clicked (x, y)
    """

    image_clicked = Signal(int, int)  # (x, y) in image coordinates

    def __init__(self, parent=None):
        """Initialize image viewer.

        Args:
            parent: Parent widget
        """
        super().__init__(parent)

        # Setup scene
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        # Setup view properties
        self.setRenderHint(self.renderHints())
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

        # Image item
        self._image_item: Optional[QGraphicsPixmapItem] = None

        # Zoom settings
        self._zoom_factor = 1.2
        self._min_zoom = 0.1
        self._max_zoom = 10.0
        self._current_zoom = 1.0

        # Pan settings
        self._pan_active = False
        self._pan_start: Optional[QPoint] = None

    def set_image(self, image: np.ndarray):
        """Set image to display.

        Args:
            image: Numpy array (BGR format)
        """
        pixmap = numpy_to_qpixmap(image)
        self.set_pixmap(pixmap)

    def set_pixmap(self, pixmap: QPixmap):
        """Set pixmap to display.

        Args:
            pixmap: QPixmap to display
        """
        if self._image_item is None:
            self._image_item = QGraphicsPixmapItem(pixmap)
            self._image_item.setZValue(0)
            self._scene.addItem(self._image_item)
            self._scene.setSceneRect(self._scene.itemsBoundingRect())
            self._current_zoom = 1.0
            self.fit_to_view()
            return

        self._image_item.setPixmap(pixmap)
        self._scene.setSceneRect(self._scene.itemsBoundingRect())

    def clear(self):
        """Clear the viewer."""
        self._scene.clear()
        self._image_item = None
        self._current_zoom = 1.0

    def has_image(self) -> bool:
        """Check if viewer has an image.

        Returns:
            True if image is displayed
        """
        return self._image_item is not None

    def fit_to_view(self):
        """Fit image to view."""
        if self._image_item:
            self.fitInView(self._image_item, Qt.AspectRatioMode.KeepAspectRatio)
            self._current_zoom = 1.0

    def reset_zoom(self):
        """Reset zoom to 100%."""
        if self._image_item:
            self.resetTransform()
            self._current_zoom = 1.0

    def zoom_in(self):
        """Zoom in by zoom factor."""
        if self._current_zoom * self._zoom_factor <= self._max_zoom:
            self.scale(self._zoom_factor, self._zoom_factor)
            self._current_zoom *= self._zoom_factor

    def zoom_out(self):
        """Zoom out by zoom factor."""
        if self._current_zoom / self._zoom_factor >= self._min_zoom:
            self.scale(1 / self._zoom_factor, 1 / self._zoom_factor)
            self._current_zoom /= self._zoom_factor

    def set_zoom_factor(self, factor: float):
        """Set zoom in/out factor.

        Args:
            factor: Zoom factor (e.g., 1.2 for 20% increments)
        """
        self._zoom_factor = max(1.01, factor)

    def get_current_zoom(self) -> float:
        """Get current zoom level.

        Returns:
            Current zoom level (1.0 = 100%)
        """
        return self._current_zoom

    def wheelEvent(self, event: QWheelEvent):
        """Handle mouse wheel for zooming.

        Args:
            event: Wheel event
        """
        if not self._image_item:
            super().wheelEvent(event)
            return

        # Get wheel delta
        delta = event.angleDelta().y()

        if delta > 0:
            self.zoom_in()
        else:
            self.zoom_out()

        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        """Handle mouse press for panning and clicking.

        Args:
            event: Mouse event
        """
        if event.button() == Qt.MouseButton.LeftButton:
            # Emit click position in scene coordinates
            if self._image_item:
                scene_pos = self.mapToScene(event.pos())
                self.image_clicked.emit(int(scene_pos.x()), int(scene_pos.y()))

        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """Handle mouse release.

        Args:
            event: Mouse event
        """
        self._pan_active = False
        self._pan_start = None
        super().mouseReleaseEvent(event)

    def set_min_zoom(self, min_zoom: float):
        """Set minimum zoom level.

        Args:
            min_zoom: Minimum zoom (e.g., 0.1 for 10%)
        """
        self._min_zoom = max(0.01, min_zoom)

    def set_max_zoom(self, max_zoom: float):
        """Set maximum zoom level.

        Args:
            max_zoom: Maximum zoom (e.g., 10.0 for 1000%)
        """
        self._max_zoom = max(1.0, max_zoom)


class SimpleImageViewer(QGraphicsView):
    """Simplified image viewer without advanced features.

    For basic image display with minimal overhead.
    """

    def __init__(self, parent=None):
        """Initialize simple image viewer.

        Args:
            parent: Parent widget
        """
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

    def set_image(self, image: np.ndarray):
        """Set image to display.

        Args:
            image: Numpy array (BGR format)
        """
        pixmap = numpy_to_qpixmap(image)
        self._scene.clear()
        self._scene.addPixmap(pixmap)

    def set_pixmap(self, pixmap: QPixmap):
        """Set pixmap to display.

        Args:
            pixmap: QPixmap to display
        """
        self._scene.clear()
        self._scene.addPixmap(pixmap)

    def clear(self):
        """Clear the viewer."""
        self._scene.clear()
