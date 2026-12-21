"""One-pass IMAP processing."""
from email import policy
from email.parser import BytesParser
import imaplib
import logging
from .attachments import save_attachment
from .config import Config
from .parser import parse_message
from .responder import send_acknowledgement
from .state import State

logger = logging.getLogger(__name__)

def process_inbox(config: Config) -> tuple[int, int]:
    processed = failed = 0
    state = State(config.state_db)
    client = None
    try:
        client = imaplib.IMAP4_SSL(config.imap_host, timeout=30)
        client.login(config.account, config.password)
        status, _ = client.select(config.mailbox)
        if status != "OK":
            raise RuntimeError("Could not select mailbox")
        _, validity_data = client.response("UIDVALIDITY")
        if not validity_data or not validity_data[0]:
            raise RuntimeError("Server did not provide UIDVALIDITY")
        validity = validity_data[0].decode("ascii")
        status, results = client.uid("SEARCH", None, "UNSEEN")
        if status != "OK":
            raise RuntimeError("Could not search mailbox")
        unread_ids = results[0].split() if results and results[0] else []
        if not unread_ids:
            logger.debug("No unread messages; nothing to fetch")
            return 0, 0
        logger.info("Found %d unread message(s)", len(unread_ids))
        for uid_bytes in unread_ids:
            uid = uid_bytes.decode("ascii")
            key = f"{validity}_{uid}"
            try:
                if state.contains(config.account, config.mailbox, validity, uid):
                    client.uid("STORE", uid, "+FLAGS", "(\\Seen)")
                    continue
                status, data = client.uid("FETCH", uid, "(BODY.PEEK[])")
                if status != "OK":
                    raise RuntimeError("Could not fetch message")
                raw = next((item[1] for item in data if isinstance(item, tuple)), None)
                if not raw:
                    raise RuntimeError("Message content missing")
                message = BytesParser(policy=policy.default).parsebytes(raw)
                mail = parse_message(message)
                auto_submitted = (message.get("Auto-Submitted") or "no").lower()
                precedence = (message.get("Precedence") or "").lower()
                if (mail.sender.casefold() == config.account.casefold()
                        or auto_submitted != "no" or precedence in {"bulk", "list", "junk"}):
                    logger.info("Skipping automated or own message UID %s", uid)
                else:
                    saved = []
                    for index, part in enumerate(mail.attachments, 1):
                        try:
                            saved.append(save_attachment(part, config.attachment_dir, key, index,
                                                         config.max_attachment_bytes,
                                                         config.allowed_extensions))
                        except ValueError as exc:
                            logger.warning("UID %s: skipping attachment %d: %s", uid, index, exc)
                    if saved:
                        send_acknowledgement(config, mail)
                    logger.info("Processed UID %s: %d attachments", uid, len(saved))
                state.add(config.account, config.mailbox, validity, uid)
                status, _ = client.uid("STORE", uid, "+FLAGS", "(\\Seen)")
                if status != "OK":
                    raise RuntimeError("Could not mark message seen")
                processed += 1
            except Exception as exc:
                failed += 1
                logger.error("UID %s failed: %s", uid, exc)
        return processed, failed
    finally:
        if client is not None:
            try:
                client.logout()
            except (OSError, imaplib.IMAP4.error):
                pass
        state.close()
