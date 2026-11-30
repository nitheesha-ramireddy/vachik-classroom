from fastapi import HTTPException, status


UNPROCESSABLE_STATUS = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)


class AppError(HTTPException):
    def __init__(self, status_code: int, detail: str, code: str = "app_error"):
        super().__init__(status_code=status_code, detail={"message": detail, "code": code})


class NotFoundError(AppError):
    def __init__(self, detail: str = "Resource not found"):
        super().__init__(status.HTTP_404_NOT_FOUND, detail, "not_found")


class ValidationAppError(AppError):
    def __init__(self, detail: str):
        super().__init__(UNPROCESSABLE_STATUS, detail, "validation_error")


class TTSGenerationError(AppError):
    def __init__(self, detail: str = "Audio generation failed"):
        super().__init__(status.HTTP_500_INTERNAL_SERVER_ERROR, detail, "tts_generation_error")


class TTSUnavailableError(AppError):
    def __init__(self, detail: str = "TTS provider unavailable"):
        super().__init__(status.HTTP_503_SERVICE_UNAVAILABLE, detail, "tts_unavailable")
