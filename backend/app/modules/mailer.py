import logging
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path

from ..config import get_settings

logger = logging.getLogger(__name__)

STATUS_SUBJECTS = {
    "success": "Робот МАКС: рассылка выполнена",
    "no_plan": "Робот МАКС: контент-план не загружен",
    "no_plan_period": "Робот МАКС: контент-план не покрывает текущую дату",
    "no_material": "Робот МАКС: на сегодня нет материала в контент-плане",
    "no_channels": "Робот МАКС: в реестре нет активных каналов",
    "not_found": "Робот МАКС: файл не найден",
    "bad_format": "Робот МАКС: неверный формат файла",
    "empty_fields": "Робот МАКС: в файле есть незаполненные строки",
    "outdated": "Робот МАКС: план неактуален",
    "partial": "Робот МАКС: часть каналов не получила публикацию",
    "failed": "Робот МАКС: публикация не прошла",
}


def _recipients(value: str) -> list:
    return [item.strip() for item in re.split(r"[;,]", value) if item.strip()]


def send_email(subject: str, body: str, attachment: str = "") -> dict:
    settings = get_settings().mail
    recipients = _recipients(settings.notify_to)
    if not settings.host or not recipients:
        logger.info("Письмо не отправлено (SMTP не настроен): %s", subject)
        return {"status": "skipped", "message": "SMTP не настроен"}

    message = EmailMessage()
    message["From"] = settings.from_address or settings.username
    message["To"] = ", ".join(recipients)
    message["Subject"] = subject
    message.set_content(body)

    path = Path(attachment) if attachment else None
    if path and path.is_file():
        message.add_attachment(
            path.read_bytes(),
            maintype="text",
            subtype="csv",
            filename=path.name,
        )

    try:
        if settings.port == 465:
            server_ctx = smtplib.SMTP_SSL(settings.host, settings.port, timeout=30)
        else:
            server_ctx = smtplib.SMTP(settings.host, settings.port, timeout=30)
        with server_ctx as server:
            if settings.port != 465:
                server.starttls()
            if settings.username:
                server.login(settings.username, settings.password.get_secret_value())
            server.send_message(message)
    except Exception as exc:
        logger.error("Ошибка отправки письма: %s", exc)
        return {"status": "failed", "message": str(exc)}

    logger.info("Письмо отправлено: %s", message["To"])
    return {"status": "sent", "message": f"Письмо отправлено на {message['To']}"}


def notify_publication(result: dict) -> dict:
    status = result.get("status", "failed")
    subject = STATUS_SUBJECTS.get(status, "Робот МАКС: проблема с публикацией")
    lines = [result.get("message", "")]
    if result.get("publish_date"):
        lines.append(f"Дата: {result['publish_date']}")
    if result.get("total") is not None:
        lines.append(
            f"Каналов: {result['total']}, отправлено: {result['sent']}, "
            f"ошибок: {result['failed']}"
        )
    details = result.get("details") or {}
    if details.get("rows_with_errors"):
        lines.append(f"Строк с ошибками: {len(details['rows_with_errors'])}")
    if details.get("period_start"):
        lines.append(f"Период плана: {details['period_start']} — {details['period_end']}")
    if result.get("journal_path"):
        lines.append(f"Журнал публикаций: {result['journal_path']}")
    lines.append("")
    lines.append("Письмо сформировано роботом публикации.")

    return send_email(subject, "\n".join(lines), result.get("journal_path", ""))


def notify_plan(result: dict) -> dict:
    status = result.get("status", "")
    if status == "loaded":
        return {"status": "skipped", "message": "План загружен, письмо не требуется"}

    subject = STATUS_SUBJECTS.get(status, "Робот МАКС: проблема с контент-планом")
    lines = [result.get("message", "")]
    details = result.get("details") or {}
    if details.get("period_start"):
        lines.append(f"Период плана: {details['period_start']} — {details['period_end']}")
    for item in details.get("rows_with_errors") or []:
        lines.append(f"Строка {item.get('line')}: {item.get('empty_fields') or item.get('invalid_date')}")
    lines.append("")
    lines.append("Письмо сформировано роботом публикации.")

    return send_email(subject, "\n".join(lines))
