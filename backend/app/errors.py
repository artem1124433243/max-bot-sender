from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class MaxBotError(Exception):
    code = "internal_error"
    http_status = 500
    default_message = "Непредвиденная ошибка"

    def __init__(self, message: Optional[str] = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


class ContentPlanError(MaxBotError):
    code = "content_plan_error"
    http_status = 409


class ChannelError(MaxBotError):
    code = "channel_error"
    http_status = 409


class PublicationError(MaxBotError):
    code = "publication_error"
    http_status = 502


class JournalError(MaxBotError):
    code = "journal_error"


class MailError(MaxBotError):
    code = "mail_error"
    http_status = 502


class NotFoundError(MaxBotError):
    code = "not_found"
    http_status = 404


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(MaxBotError)
    async def handle_domain_error(_: Request, exc: MaxBotError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content={"error": exc.to_dict()})

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Внутренняя ошибка сервера"}},
        )
