from dataclasses import dataclass
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parseaddr
from html.parser import HTMLParser

class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

def decoded_header(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except (UnicodeError, LookupError):
        return value

@dataclass(frozen=True)
class ParsedMail:
    sender: str
    subject: str
    message_id: str | None
    body: str
    attachments: list[Message]

def parse_message(message: Message) -> ParsedMail:
    sender = parseaddr(decoded_header(message.get("Reply-To") or message.get("From")))[1]
    if not sender or "@" not in sender or "\n" in sender or "\r" in sender:
        raise ValueError("Message has no valid sender address")
    text_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[Message] = []
    for part in message.walk():
        if part.is_multipart():
            continue
        if part.get_content_disposition() == "attachment" or part.get_filename():
            attachments.append(part)
            continue
        if part.get_content_type() not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        try:
            content = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except LookupError:
            content = payload.decode("utf-8", errors="replace")
        if part.get_content_type() == "text/plain":
            text_parts.append(content)
        else:
            extractor = _TextExtractor()
            extractor.feed(content)
            html_parts.append(" ".join(extractor.parts))
    return ParsedMail(sender, decoded_header(message.get("Subject")), message.get("Message-ID"),
                      "\n".join(text_parts or html_parts).strip(), attachments)
