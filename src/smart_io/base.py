"""Abstract base class for I/O communication."""

from abc import ABC, abstractmethod
from utils.logger import setup_logger
from core.exceptions import IOError as SmartCameraIOError


class IOBase(ABC):
    """Abstract base class for industrial I/O communication.

    All I/O implementations (Modbus, Socket, etc.) must inherit
    from this class and implement the abstract methods.
    """

    def __init__(self):
        """Initialize I/O base."""
        self._connected = False
        self.logger = setup_logger(f'io.{self.__class__.__name__}')

    @abstractmethod
    def connect(self) -> bool:
        """Connect to I/O device.

        Returns:
            True if connection successful

        Raises:
            SmartCameraIOError: If connection fails
        """
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """Disconnect from I/O device."""
        pass

    @abstractmethod
    def read_input(self, address: int) -> bool:
        """Read digital input.

        Args:
            address: Input address

        Returns:
            Input state (True/False)
        """
        pass

    @abstractmethod
    def write_output(self, address: int, value: int) -> bool:
        """Write to output register.

        Args:
            address: Output address
            value: Value to write

        Returns:
            True if write successful
        """
        pass

    @property
    def is_connected(self) -> bool:
        """Check if connected to I/O device.

        Returns:
            True if connected
        """
        return self._connected

    def __enter__(self):
        """Context manager entry.

        Returns:
            Self for use in with statement
        """
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit.

        Args:
            exc_type: Exception type if any
            exc_val: Exception value if any
            exc_tb: Exception traceback if any
        """
        self.disconnect()
