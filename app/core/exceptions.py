"""Core exceptions for the application."""

class StartupError(Exception):
    """
    Exception raised when the application fails a critical startup check.
    
    This exception indicates a misconfiguration or environment issue that MUST
    be resolved before the application can serve requests. The application
    should abort startup when this is raised.
    """
    pass
