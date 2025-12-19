"""ROI (Region of Interest) selector widget for PySide6."""

from typing import List, Tuple, Optional
from PySide6.QtCore import Signal, Qt, QRect
from PySide6.QtWidgets import QLabel, QGraphicsView, QGraphicsScene, QGraphicsRectItem
from PySide6.QtGui import QPixmap, QPen, QColor, QBrush, QMouseEvent


class ROISelector(QLabel):
    """Interactive ROI selection widget.

    Allows user to draw rectangles on images by clicking two points.

    Signals:
        point_selected: Emitted when a point is clicked (x, y)
        roi_selected: Emitted when ROI is complete [x1, y1, x2, y2]
    """

    point_selected = Signal(tuple)  # (x, y)
    roi_selected = Signal(list)     # [x1, y1, x2, y2]

    def __init__(self, parent=None):
        """Initialize ROI selector.

        Args:
            parent: Parent widget
        """
        super().__init__(parent)
        self._selection_enabled = False
        self._roi_drawn = False
        self._start_drawing = False
        self._points: List[Tuple[int, int]] = []

    def enable_selection(self, enable: bool = True):
        """Enable or disable ROI selection mode.

        Args:
            enable: True to enable selection, False to disable
        """
        self._selection_enabled = enable
        if not enable:
            self._start_drawing = False
            self._points.clear()

    def is_selection_enabled(self) -> bool:
        """Check if selection mode is enabled.

        Returns:
            True if selection is enabled
        """
        return self._selection_enabled

    def is_roi_drawn(self) -> bool:
        """Check if ROI has been drawn.

        Returns:
            True if ROI is complete
        """
        return self._roi_drawn

    def clear_roi(self):
        """Clear current ROI selection."""
        self._roi_drawn = False
        self._start_drawing = False
        self._points.clear()

    def mousePressEvent(self, event: QMouseEvent):
        """Handle mouse press for ROI drawing.

        Args:
            event: Mouse event
        """
        # Check if selection is enabled and ROI not already drawn
        if not self._selection_enabled or self._roi_drawn:
            super().mousePressEvent(event)
            return

        x, y = event.pos().x(), event.pos().y()

        if not self._start_drawing:
            # First click - start drawing
            self._start_drawing = True
            self._points.clear()
            self._points.append((x, y))
            self.point_selected.emit((x, y))
        else:
            # Second click - finish drawing
            self._start_drawing = False
            self._points.append((x, y))
            self._roi_drawn = True

            # Emit ROI as [x1, y1, x2, y2]
            roi = [
                self._points[0][0],
                self._points[0][1],
                self._points[1][0],
                self._points[1][1]
            ]
            self.roi_selected.emit(roi)

        super().mousePressEvent(event)

    def get_roi(self) -> Optional[List[int]]:
        """Get current ROI coordinates.

        Returns:
            [x1, y1, x2, y2] if ROI is drawn, None otherwise
        """
        if self._roi_drawn and len(self._points) == 2:
            return [
                self._points[0][0],
                self._points[0][1],
                self._points[1][0],
                self._points[1][1]
            ]
        return None


class ROIGraphicsSelector(QGraphicsView):
    """Advanced ROI selector using QGraphicsView.

    Provides visual feedback with rectangle drawing on a graphics scene.

    Signals:
        roi_selected: Emitted when ROI is complete [x1, y1, x2, y2]
    """

    roi_selected = Signal(list)  # [x1, y1, x2, y2]

    def __init__(self, parent=None):
        """Initialize graphics-based ROI selector.

        Args:
            parent: Parent widget
        """
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._selection_enabled = False
        self._start_point: Optional[Tuple[int, int]] = None
        self._current_rect: Optional[QGraphicsRectItem] = None

        # ROI rectangle appearance
        self._pen = QPen(QColor(255, 0, 0, 255))  # Red outline
        self._pen.setWidth(2)
        self._brush = QBrush(QColor(255, 0, 0, 50))  # Semi-transparent red fill

    def enable_selection(self, enable: bool = True):
        """Enable or disable ROI selection mode.

        Args:
            enable: True to enable selection
        """
        self._selection_enabled = enable
        if not enable:
            self._start_point = None
            if self._current_rect:
                self._scene.removeItem(self._current_rect)
                self._current_rect = None

    def clear_roi(self):
        """Clear current ROI selection."""
        self._start_point = None
        if self._current_rect:
            self._scene.removeItem(self._current_rect)
            self._current_rect = None

    def set_image(self, pixmap: QPixmap):
        """Set background image for ROI selection.

        Args:
            pixmap: Image to display
        """
        self._scene.clear()
        self._scene.addPixmap(pixmap)
        self._current_rect = None
        self._start_point = None

    def mousePressEvent(self, event: QMouseEvent):
        """Handle mouse press for ROI drawing start.

        Args:
            event: Mouse event
        """
        if not self._selection_enabled:
            super().mousePressEvent(event)
            return

        # Clear previous rectangle
        if self._current_rect:
            self._scene.removeItem(self._current_rect)

        # Get scene position
        scene_pos = self.mapToScene(event.pos())
        self._start_point = (scene_pos.x(), scene_pos.y())

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        """Handle mouse move for ROI rectangle preview.

        Args:
            event: Mouse event
        """
        if not self._selection_enabled or not self._start_point:
            super().mouseMoveEvent(event)
            return

        # Remove previous preview rectangle
        if self._current_rect:
            self._scene.removeItem(self._current_rect)

        # Draw preview rectangle
        scene_pos = self.mapToScene(event.pos())
        x1, y1 = self._start_point
        x2, y2 = scene_pos.x(), scene_pos.y()

        rect = QRect(int(min(x1, x2)), int(min(y1, y2)),
                     int(abs(x2 - x1)), int(abs(y2 - y1)))

        self._current_rect = self._scene.addRect(
            rect, self._pen, self._brush
        )

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """Handle mouse release for ROI drawing completion.

        Args:
            event: Mouse event
        """
        if not self._selection_enabled or not self._start_point:
            super().mouseReleaseEvent(event)
            return

        # Get end point
        scene_pos = self.mapToScene(event.pos())
        x1, y1 = self._start_point
        x2, y2 = scene_pos.x(), scene_pos.y()

        # Normalize coordinates (x1 < x2, y1 < y2)
        roi = [
            int(min(x1, x2)),
            int(min(y1, y2)),
            int(max(x1, x2)),
            int(max(y1, y2))
        ]

        # Emit ROI
        self.roi_selected.emit(roi)
        self._start_point = None

        super().mouseReleaseEvent(event)
