"""Image processing utilities."""

import cv2
import numpy as np
from pathlib import Path
from typing import Tuple, List, Optional


def crop_roi(image: np.ndarray, roi: List[int]) -> np.ndarray:
    """Crop image to Region of Interest.

    Args:
        image: Input BGR image
        roi: [x1, y1, x2, y2] coordinates

    Returns:
        Cropped image
    """
    x1, y1, x2, y2 = roi
    return image[y1:y2, x1:x2]


def resize_with_padding(
    image: np.ndarray,
    target_size: Tuple[int, int],
    padding_color: Tuple[int, int, int] = (0, 0, 0)
) -> np.ndarray:
    """Resize image maintaining aspect ratio with padding.

    Args:
        image: Input image (BGR)
        target_size: (height, width) target dimensions
        padding_color: RGB color for padding (default: black)

    Returns:
        Resized and padded image
    """
    old_h, old_w = image.shape[:2]
    target_h, target_w = target_size

    # Calculate scaling factor to maintain aspect ratio
    scale = min(target_w / old_w, target_h / old_h)
    new_w = int(old_w * scale)
    new_h = int(old_h * scale)

    # Resize image
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

    # Create canvas with padding color
    if len(image.shape) == 3:  # Color image
        canvas = np.full((target_h, target_w, 3), padding_color, dtype=np.uint8)
    else:  # Grayscale
        canvas = np.full((target_h, target_w), padding_color[0], dtype=np.uint8)

    # Center image on canvas
    y_offset = (target_h - new_h) // 2
    x_offset = (target_w - new_w) // 2
    canvas[y_offset:y_offset + new_h, x_offset:x_offset + new_w] = resized

    return canvas


def save_image(
    image: np.ndarray,
    save_path: Path,
    create_dirs: bool = True
) -> bool:
    """Save image to disk.

    Args:
        image: Image to save (BGR format)
        save_path: Destination file path
        create_dirs: Create parent directories if they don't exist

    Returns:
        True if save successful, False otherwise
    """
    try:
        if create_dirs:
            save_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(save_path), image)
        return True
    except Exception:
        return False


def load_image(image_path: Path) -> Optional[np.ndarray]:
    """Load image from disk.

    Args:
        image_path: Path to image file

    Returns:
        Loaded image (BGR format) or None if failed
    """
    try:
        if not image_path.exists():
            return None
        image = cv2.imread(str(image_path))
        return image
    except Exception:
        return None


def validate_roi(roi: List[int], image_shape: Tuple[int, int]) -> bool:
    """Validate ROI coordinates.

    Args:
        roi: [x1, y1, x2, y2] coordinates
        image_shape: (height, width) of image

    Returns:
        True if ROI is valid
    """
    if len(roi) != 4:
        return False

    x1, y1, x2, y2 = roi
    height, width = image_shape[:2]

    # Check bounds
    if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
        return False

    # Check order
    if x1 >= x2 or y1 >= y2:
        return False

    return True


def normalize_roi(roi: List[int]) -> List[int]:
    """Normalize ROI coordinates to ensure x1<x2 and y1<y2.

    Args:
        roi: [x1, y1, x2, y2] coordinates

    Returns:
        Normalized ROI coordinates
    """
    x1, y1, x2, y2 = roi
    return [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
