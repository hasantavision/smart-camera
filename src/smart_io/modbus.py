"""Modbus TCP I/O implementation."""

from typing import Optional
from pymodbus.client import ModbusTcpClient
from smart_io.base import IOBase
from core.exceptions import IOError as SmartCameraIOError


class ModbusIO(IOBase):
    """Modbus TCP I/O communication.

    Attributes:
        ip_address: Modbus server IP address
        port: Modbus server port (default: 502)
        timeout: Connection timeout in seconds
    """

    def __init__(
        self,
        ip_address: str,
        port: int = 502,
        timeout: float = 1.0
    ):
        """Initialize Modbus I/O.

        Args:
            ip_address: Modbus server IP address
            port: Modbus server port (default: 502)
            timeout: Connection timeout in seconds (default: 1.0)
        """
        super().__init__()
        self.ip_address = ip_address
        self.port = port
        self.timeout = timeout
        self._client: Optional[ModbusTcpClient] = None

    def connect(self) -> bool:
        """Connect to Modbus server.

        Returns:
            True if connection successful

        Raises:
            SmartCameraIOError: If connection fails
        """
        try:
            self._client = ModbusTcpClient(
                host=self.ip_address,
                port=self.port,
                timeout=self.timeout
            )

            # Attempt connection
            connected = self._client.connect()

            if not connected:
                raise SmartCameraIOError(
                    f"Failed to connect to Modbus server at {self.ip_address}:{self.port}"
                )

            self._connected = True
            self.logger.info(f"Connected to Modbus server at {self.ip_address}:{self.port}")
            return True

        except Exception as e:
            self._connected = False
            self.logger.error(f"Modbus connection failed: {e}")
            raise SmartCameraIOError(f"Modbus connection failed: {e}")

    def disconnect(self) -> None:
        """Disconnect from Modbus server."""
        if self._client:
            try:
                self._client.close()
                self._connected = False
                self.logger.info("Disconnected from Modbus server")
            except Exception as e:
                self.logger.error(f"Error disconnecting: {e}")
        self._client = None

    def read_input(self, address: int) -> bool:
        """Read digital input (coil).

        Args:
            address: Coil address to read

        Returns:
            Coil state (True/False)

        Raises:
            SmartCameraIOError: If read fails or not connected
        """
        if not self._connected or not self._client:
            raise SmartCameraIOError("Not connected to Modbus server")

        try:
            # Read coil (digital input)
            result = self._client.read_coils(address, count=1)

            if result.isError():
                self.logger.error(f"Error reading coil at address {address}")
                return False

            return result.bits[0]

        except Exception as e:
            self.logger.error(f"Failed to read coil at address {address}: {e}")
            return False

    def write_output(self, address: int, value: int) -> bool:
        """Write to output register.

        Args:
            address: Register address
            value: Value to write

        Returns:
            True if write successful

        Raises:
            SmartCameraIOError: If write fails or not connected
        """
        if not self._connected or not self._client:
            raise SmartCameraIOError("Not connected to Modbus server")

        try:
            # Write holding register
            result = self._client.write_register(address, value)

            if result.isError():
                self.logger.error(
                    f"Error writing register at address {address} with value {value}"
                )
                return False

            self.logger.debug(f"Wrote {value} to register {address}")
            return True

        except Exception as e:
            self.logger.error(
                f"Failed to write register at address {address}: {e}"
            )
            return False

    def read_coils(self, address: int, count: int = 1) -> list:
        """Read multiple coils.

        Args:
            address: Starting coil address
            count: Number of coils to read

        Returns:
            List of coil states

        Raises:
            SmartCameraIOError: If read fails
        """
        if not self._connected or not self._client:
            raise SmartCameraIOError("Not connected to Modbus server")

        try:
            result = self._client.read_coils(address, count=count)

            if result.isError():
                self.logger.error(f"Error reading coils at address {address}")
                return [False] * count

            return result.bits[:count]

        except Exception as e:
            self.logger.error(f"Failed to read coils: {e}")
            return [False] * count

    def read_holding_registers(self, address: int, count: int = 1) -> list:
        """Read holding registers.

        Args:
            address: Starting register address
            count: Number of registers to read

        Returns:
            List of register values

        Raises:
            SmartCameraIOError: If read fails
        """
        if not self._connected or not self._client:
            raise SmartCameraIOError("Not connected to Modbus server")

        try:
            result = self._client.read_holding_registers(address, count=count)

            if result.isError():
                self.logger.error(f"Error reading registers at address {address}")
                return [0] * count

            return result.registers

        except Exception as e:
            self.logger.error(f"Failed to read holding registers: {e}")
            return [0] * count

    def write_coil(self, address: int, value: bool) -> bool:
        """Write single coil.

        Args:
            address: Coil address
            value: Coil state (True/False)

        Returns:
            True if write successful
        """
        if not self._connected or not self._client:
            raise SmartCameraIOError("Not connected to Modbus server")

        try:
            result = self._client.write_coil(address, value)

            if result.isError():
                self.logger.error(f"Error writing coil at address {address}")
                return False

            return True

        except Exception as e:
            self.logger.error(f"Failed to write coil: {e}")
            return False
