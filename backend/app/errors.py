"""Errors the API turns into clean HTTP responses with a user-readable message."""


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadInput(AppError):
    status_code = 400


class NotFound(AppError):
    status_code = 404


class Conflict(AppError):
    status_code = 409


class RejectedContent(AppError):
    """The content was read but is not something the app supports (not a resume/JD, injection, ...)."""

    status_code = 422
