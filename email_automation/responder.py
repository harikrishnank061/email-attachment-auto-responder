"""SMTP acknowledgement."""
from email.message import EmailMessage
import smtplib
from .config import Config
from .parser import ParsedMail

def send_acknowledgement(config: Config, mail: ParsedMail) -> None:
    reply = EmailMessage()
    reply["From"] = config.account
    reply["To"] = mail.sender
    reply["Subject"] = f"Re: {mail.subject}" if mail.subject else "Re: Your email"
    if mail.message_id and "\n" not in mail.message_id and "\r" not in mail.message_id:
        reply["In-Reply-To"] = mail.message_id
        reply["References"] = mail.message_id
    reply["Auto-Submitted"] = "auto-replied"
    reply.set_content("Your message and attachment were received. We will reply soon.")
    with smtplib.SMTP_SSL(config.smtp_host, config.smtp_port, timeout=30) as server:
        server.login(config.account, config.password)
        server.send_message(reply)
