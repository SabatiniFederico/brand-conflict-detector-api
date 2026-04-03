class AppError(Exception):
    """Base exception for all application errors."""

    status_code: int = 500
    message: str = "Internal server error"

    def __init__(self, message: str | None = None):
        self.message = message or self.__class__.message
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    message = "Resource not found"


class UnauthorizedError(AppError):
    status_code = 401
    message = "Authentication required"


class ForbiddenError(AppError):
    status_code = 403
    message = "Access denied"


class WhitelistError(ForbiddenError):
    message = "Your account is not authorized to access this service"


class ValidationError(AppError):
    status_code = 422
    message = "Validation error"


class ConflictError(AppError):
    status_code = 409
    message = "Resource already exists"


class QuotaExceededError(AppError):
    status_code = 429
    message = "Usage quota exceeded for your current plan"


class AlgorithmError(AppError):
    status_code = 500
    message = "Error running conflict detection algorithm"


class ImageProcessingError(AppError):
    status_code = 422
    message = "Could not process the uploaded image"
