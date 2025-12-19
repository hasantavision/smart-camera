"""Application state management with signals."""

from typing import Any, Dict
from PySide6.QtCore import QObject, Signal


class StateManager(QObject):
    """Centralized application state with signals for reactive updates."""

    state_changed = Signal(str, object)  # (key, new_value)

    def __init__(self):
        super().__init__()
        self._state: Dict[str, Any] = {
            'is_training': False,
            'is_capturing': False,
            'selected_program': 0,
            'selected_class': 0,
            'selected_camera': 0,
            'camera_connected': [False, False],
            'io_connected': False,
            'batch_counter': 0,
            'current_epoch': 0,
            'select_roi': False,
            'roi_drawn': False,
        }

    def get(self, key: str, default=None) -> Any:
        """Get state value.

        Args:
            key: State key
            default: Default value if key not found

        Returns:
            State value
        """
        return self._state.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set state value and emit signal if changed.

        Args:
            key: State key
            value: New value
        """
        old_value = self._state.get(key)
        if old_value != value:
            self._state[key] = value
            self.state_changed.emit(key, value)

    def update(self, updates: Dict[str, Any]) -> None:
        """Update multiple state values.

        Args:
            updates: Dictionary of state updates
        """
        for key, value in updates.items():
            self.set(key, value)

    def reset(self) -> None:
        """Reset all state to defaults."""
        for key in list(self._state.keys()):
            if key == 'selected_program':
                self.set(key, 0)
            elif key == 'selected_class':
                self.set(key, 0)
            elif key == 'selected_camera':
                self.set(key, 0)
            elif key == 'camera_connected':
                self.set(key, [False, False])
            elif isinstance(self._state[key], bool):
                self.set(key, False)
            elif isinstance(self._state[key], int):
                self.set(key, 0)
