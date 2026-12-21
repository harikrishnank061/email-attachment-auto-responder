"""Command-line entry point."""
import argparse
import logging
import time
from .config import from_env
from .mail_client import process_inbox

def watch_inbox(config, interval: int) -> None:
    """Reconnect for each scan so a stale IMAP session cannot stop the watcher."""
    logging.info("Watching inbox every %d seconds. Press Ctrl+C to stop.", interval)
    while True:
        try:
            processed, failed = process_inbox(config)
            if processed or failed:
                logging.info("Scan finished: %d processed, %d failed", processed, failed)
        except Exception as exc:
            logging.error("Scan failed; retrying after %d seconds: %s", interval, exc)
        time.sleep(interval)

def main() -> int:
    parser = argparse.ArgumentParser(description="Save email attachments and acknowledge their senders")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--once", action="store_true", help="Check once and exit instead of watching")
    parser.add_argument("--interval", type=int, default=60,
                        help="Seconds between scans while watching (default: 60)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(levelname)s %(message)s")
    try:
        config = from_env()
        if args.interval < 1:
            raise ValueError("--interval must be at least 1 second")
        if not args.once:
            try:
                watch_inbox(config, args.interval)
            except KeyboardInterrupt:
                logging.info("Watcher stopped")
            return 0
        processed, failed = process_inbox(config)
    except Exception as exc:
        logging.error("Run failed: %s", exc)
        return 1
    logging.info("Finished: %d processed, %d failed", processed, failed)
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
