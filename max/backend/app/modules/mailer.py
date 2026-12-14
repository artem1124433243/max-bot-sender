import logging
import smtplib
from email.message import EmailMessage

from ..config import get_settings

logger = logging.getLogger(__name__)

STATUS_SUBJECTS = {
    "success": "",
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


def send_email(subject: str, body: str) -> dict:
    settings = get_settings().mail
    if not settings.host or not settings.notify_to:
        logger.info("Письмо не отправлено (SMTP не настроен): %s", subject)
        return {"status": "skipped", "message": "SMTP не настроен"}

    message = EmailMessage()
    message["From"] = settings.from_address or settings.username
    message["To"] = settings.notify_to
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.host, settings.port, timeout=30) as server:
            server.starttls()
            if settings.username:
                server.login(settings.username, settings.password.get_secret_value())
            server.send_message(message)
    except Exception as exc:
        logger.error("Ошибка отправки письма: %s", exc)
        return {"status": "failed", "message": str(exc)}

    logger.info("Письмо отправлено: %s", settings.notify_to)
    return {"status": "sent", "message": f"Письмо отправлено на {settings.notify_to}"}


def notify_publication(result: dict) -> dict:
    status = result.get("status", "failed")
    if status == "success":
        return {"status": "skipped", "message": "Публикация успешна, письмо не требуется"}

    subject = STATUS_SUBJECTS.get(status, "Робот МАКС: проблема с публикацией")
    lines = [result.get("message", "")]
    if result.get("publish_date"):
        lines.append(f"Дата: {result['publish_date']}")
    if result.get("total") is not None:
        lines.append(f"Каналов: {result['total']}, отправлено: {result['sent']}, ошибок: {result['failed']}")
    details = result.get("details") or {}
    if details.get("rows_with_errors"):
        lines.append(f"Строк с ошибками: {len(details['rows_with_errors'])}")
    if details.get("period_start"):
        lines.append(f"Период плана: {details['period_start']} — {details['period_end']}")
    lines.append("")
    lines.append("Письмо сформировано роботом публикации.")

    return send_email(subject, "\n".join(lines))
