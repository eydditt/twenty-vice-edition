from email.message import EmailMessage
import logging
import smtplib
import ssl

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.auth_config import MailSettings
from backend.services.authentication import issue_reset

logger = logging.getLogger(__name__)


def send_reset_email(mail: MailSettings, recipient: str, reset_url: str) -> None:
    message = EmailMessage()
    message["From"] = mail.sender
    message["To"] = recipient
    message["Subject"] = "Reset your Twenty Questions password"
    message.set_content(
        "This password reset link expires in 30 minutes. If you did not request it, ignore this email.\n\n"
        f"{reset_url}\n"
    )
    send_mail(mail, message)


def send_mail(mail: MailSettings, message: EmailMessage) -> None:
    context = ssl.create_default_context()
    transport = (
        smtplib.SMTP_SSL(mail.host, mail.port, timeout=5, context=context)
        if mail.security == "ssl"
        else smtplib.SMTP(mail.host, mail.port, timeout=5)
    )
    with transport as smtp:
        if mail.security == "starttls":
            smtp.starttls(context=context)
        if mail.username:
            smtp.login(mail.username, mail.password.get_secret_value())
        smtp.send_message(message)


def deliver_password_reset(
    factory: sessionmaker[Session], mail: MailSettings, frontend_url: str, email: str,
) -> None:
    try:
        with factory() as db:
            issued = issue_reset(db, email)
        if issued is not None:
            recipient, token = issued
            send_reset_email(mail, recipient, f"{frontend_url}/reset-password#token={token}")
    except (SQLAlchemyError, OSError, smtplib.SMTPException, ValueError):
        logger.warning("Password reset delivery failed.")
