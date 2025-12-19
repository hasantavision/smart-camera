"""Custom exceptions for the smart camera application."""


class SmartCameraError(Exception):
    """Base exception for smart camera application."""
    pass


class CameraError(SmartCameraError):
    """Camera-related errors."""
    pass


class CameraConnectionError(CameraError):
    """Camera connection failed."""
    pass


class CameraNotConnectedError(CameraError):
    """Operation attempted on disconnected camera."""
    pass


class InferenceError(SmartCameraError):
    """Inference-related errors."""
    pass


class ModelLoadError(InferenceError):
    """Model loading failed."""
    pass


class PredictionError(InferenceError):
    """Prediction failed."""
    pass


class ConfigError(SmartCameraError):
    """Configuration errors."""
    pass


class IOError(SmartCameraError):
    """I/O communication errors."""
    pass


class TrainingError(SmartCameraError):
    """Training-related errors."""
    pass
