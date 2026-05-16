import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logger(
    name: str = "server_test",
    log_dir: str = "logs",
    run_id: str | None = None,
) -> logging.Logger:
    """Create a logger that writes to both console and a timestamped log file."""
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    if logger.handlers:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()

    timestamp = run_id or datetime.now().strftime("%Y%m%d_%H%M%S")
    file_handler = logging.FileHandler(
        log_path / f"test_{timestamp}.log",
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.WARNING)

    file_formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
    )
    console_formatter = logging.Formatter("%(levelname)s - %(message)s")
    file_handler.setFormatter(file_formatter)
    console_handler.setFormatter(console_formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.log_file = str(log_path / f"test_{timestamp}.log")
    logger.run_id = timestamp

    return logger
