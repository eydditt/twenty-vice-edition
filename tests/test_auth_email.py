import os
import unittest
from unittest.mock import patch

from pydantic import SecretStr

from backend.auth_config import MailSettings, load_auth_settings
from backend.services.email import send_reset_email


class AuthEmailTests(unittest.TestCase):
    def load_settings(self, values):
        with (
            patch.dict(os.environ, clear=True),
            patch("backend.auth_config.dotenv_values", return_value=values),
        ):
            return load_auth_settings()

    def test_smtp_disabled_by_default_and_https_uses_secure_cookies(self):
        self.assertIsNone(self.load_settings({}).mail)
        config = self.load_settings({"FRONTEND_BASE_URL": "https://game.example.com"})
        self.assertTrue(config.secure_cookies)
        self.assertIsNone(config.mail)

    def test_local_mail_catcher_and_explicit_frontend_configuration(self):
        values = {
            "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1025", "SMTP_SECURITY": "none",
            "SMTP_FROM": "game@example.com",
        }
        with self.assertRaises(RuntimeError):
            self.load_settings(values)
        configured = self.load_settings({**values, "FRONTEND_BASE_URL": "http://127.0.0.1:3000/"})
        self.assertEqual(configured.frontend_url, "http://127.0.0.1:3000")
        self.assertEqual(configured.mail.port, 1025)
        for override in ({"SMTP_HOST": "smtp.example.com"}, {"SMTP_USERNAME": "test", "SMTP_PASSWORD": "test"}):
            with self.subTest(override=override), self.assertRaises(RuntimeError):
                self.load_settings({**values, **override, "FRONTEND_BASE_URL": "http://127.0.0.1:3000"})

    def test_smtp_starttls_precedes_authentication_and_sends_reset_link_in_body(self):
        password = SecretStr("synthetic-smtp-password")
        settings = MailSettings("smtp.example.com", 587, "starttls", "game@example.com", "test-user", password)
        url = "https://game.example.com/reset-password#token=synthetic"
        with patch("backend.services.email.smtplib.SMTP") as transport:
            send_reset_email(settings, "player@example.com", url)
        smtp = transport.return_value.__enter__.return_value
        self.assertEqual([call[0] for call in smtp.method_calls], ["starttls", "login", "send_message"])
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "player@example.com")
        self.assertIn(url, message.get_content())
        self.assertNotIn(password.get_secret_value(), message.as_string())
