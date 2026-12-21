import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from email_automation.attachments import save_attachment
from email_automation.config import Config
from email_automation.mail_client import process_inbox
from email_automation.cli import main, watch_inbox
from email_automation.parser import parse_message


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.config = Config("bot@example.com", "test-only", "imap.example.com", "smtp.example.com",
                             465, root / "attachments", root / "state.sqlite3", 1024,
                             frozenset({".pdf"}))

    def sample(self, filename="report.pdf"):
        message = EmailMessage()
        message["From"] = "Student <student@example.com>"
        message["To"] = "bot@example.com"
        message["Subject"] = "Sample report"
        message["Message-ID"] = "<sample@example.com>"
        message.set_content("Here is the report.")
        message.add_attachment(b"PDF content", maintype="application", subtype="pdf", filename=filename)
        return message

    def test_parses_sender_and_attachment(self):
        parsed = parse_message(self.sample())
        self.assertEqual(parsed.sender, "student@example.com")
        self.assertEqual(parsed.body, "Here is the report.")
        self.assertEqual(len(parsed.attachments), 1)

    def test_attachment_stays_inside_folder_and_has_limit(self):
        part = list(self.sample("../../report.pdf").iter_attachments())[0]
        saved = save_attachment(part, self.config.attachment_dir, "123_456", 1, 1024,
                                self.config.allowed_extensions)
        self.assertEqual(saved.parent, self.config.attachment_dir)
        self.assertEqual(saved.read_bytes(), b"PDF content")
        with self.assertRaises(ValueError):
            save_attachment(part, self.config.attachment_dir, "123_457", 1, 2,
                            self.config.allowed_extensions)

    def test_processes_once_and_retries_failed_reply(self):
        class FakeIMAP:
            def __init__(self, *args, **kwargs):
                self.stores = []
            def login(self, *args):
                pass
            def select(self, *args):
                return "OK", [b"1"]
            def response(self, *args):
                return "UIDVALIDITY", [b"42"]
            def uid(self, command, *args):
                if command == "SEARCH":
                    return "OK", [b"7"]
                if command == "FETCH":
                    return "OK", [(b"7 (BODY[])", sample_bytes)]
                if command == "STORE":
                    self.stores.append(args)
                    return "OK", [b"7"]
                raise AssertionError(command)
            def logout(self):
                pass

        sample_bytes = self.sample().as_bytes()
        instances = []
        def make_imap(*args, **kwargs):
            instance = FakeIMAP()
            instances.append(instance)
            return instance
        with patch("email_automation.mail_client.imaplib.IMAP4_SSL", side_effect=make_imap), patch(
            "email_automation.mail_client.send_acknowledgement", side_effect=[RuntimeError("SMTP down"), None]
        ) as send:
            self.assertEqual(process_inbox(self.config), (0, 1))
            self.assertEqual(instances[0].stores, [])
            self.assertEqual(process_inbox(self.config), (1, 0))
            self.assertEqual(process_inbox(self.config), (0, 0))
            self.assertEqual(send.call_count, 2)
            self.assertEqual(len(instances[1].stores), 1)
            self.assertEqual(len(instances[2].stores), 1)

    def test_watcher_scans_again_after_new_mail_arrives(self):
        with patch("email_automation.cli.process_inbox", side_effect=[(0, 0), (1, 0)]) as scan, patch(
            "email_automation.cli.time.sleep", side_effect=[None, KeyboardInterrupt]
        ) as sleep:
            with self.assertRaises(KeyboardInterrupt):
                watch_inbox(self.config, 5)
        self.assertEqual(scan.call_count, 2)
        self.assertEqual(sleep.call_count, 2)

    def test_skips_unsupported_attachment_and_saves_pdf(self):
        message = self.sample()
        message.add_attachment(b"embedded image", maintype="image", subtype="png",
                               filename="ice135b53cbddd9444aeb8749de782c32dc3c")

        class FakeIMAP:
            def login(self, *args):
                pass
            def select(self, *args):
                return "OK", [b"1"]
            def response(self, *args):
                return "UIDVALIDITY", [b"42"]
            def uid(self, command, *args):
                if command == "SEARCH":
                    return "OK", [b"7"]
                if command == "FETCH":
                    return "OK", [(b"7 (BODY[])", message.as_bytes())]
                if command == "STORE":
                    return "OK", [b"7"]
                raise AssertionError(command)
            def logout(self):
                pass

        with patch("email_automation.mail_client.imaplib.IMAP4_SSL", return_value=FakeIMAP()), patch(
            "email_automation.mail_client.send_acknowledgement"
        ) as send:
            self.assertEqual(process_inbox(self.config), (1, 0))
            send.assert_called_once()
        saved = list(self.config.attachment_dir.iterdir())
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].suffix, ".pdf")

    def test_extensionless_attachment_does_not_retry_forever(self):
        message = EmailMessage()
        message["From"] = "Tester <tester@example.com>"
        message.set_content("Example")
        message.add_attachment(b"embedded image", maintype="image", subtype="png",
                               filename="ice135b53cbddd9444aeb8749de782c32dc3c")

        class FakeIMAP:
            def login(self, *args):
                pass
            def select(self, *args):
                return "OK", [b"1"]
            def response(self, *args):
                return "UIDVALIDITY", [b"42"]
            def uid(self, command, *args):
                if command == "SEARCH":
                    return "OK", [b"298"]
                if command == "FETCH":
                    return "OK", [(b"298 (BODY[])", message.as_bytes())]
                if command == "STORE":
                    return "OK", [b"298"]
                raise AssertionError(command)
            def logout(self):
                pass

        with patch("email_automation.mail_client.imaplib.IMAP4_SSL", return_value=FakeIMAP()), patch(
            "email_automation.mail_client.send_acknowledgement"
        ) as send:
            self.assertEqual(process_inbox(self.config), (1, 0))
            self.assertEqual(process_inbox(self.config), (0, 0))
            send.assert_not_called()

    def test_no_unread_mail_does_not_fetch(self):
        class FakeIMAP:
            def login(self, *args):
                pass
            def select(self, *args):
                return "OK", [b"1"]
            def response(self, *args):
                return "UIDVALIDITY", [b"42"]
            def uid(self, command, *args):
                self_command = command
                if self_command == "SEARCH":
                    return "OK", [b""]
                raise AssertionError("No message should be fetched")
            def logout(self):
                pass

        with patch("email_automation.mail_client.imaplib.IMAP4_SSL", return_value=FakeIMAP()):
            self.assertEqual(process_inbox(self.config), (0, 0))

    def test_ctrl_c_during_mailbox_read_stops_cleanly(self):
        with patch("sys.argv", ["email-auto-responder"]), patch(
            "email_automation.cli.from_env", return_value=self.config
        ), patch("email_automation.cli.process_inbox", side_effect=KeyboardInterrupt):
            self.assertEqual(main(), 0)


if __name__ == "__main__":
    unittest.main()
