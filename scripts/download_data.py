"""Download the pinned Ross GA4 extract without changing an existing raw file."""

import hashlib
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
COMMIT = "bc51f18ea40e3953f34c08d83382cc9ca4670600"
URL = (
    "https://raw.githubusercontent.com/ross-bi/02_Ecommerce_Customer_Journey/"
    f"{COMMIT}/data/raw_ga4_events.csv"
)
EXPECTED_SIZE = 37_413_480
EXPECTED_BLOB = "b46de419471ceb1c629a44798e8f58b4e03b1def"
DEST = ROOT / "data" / "raw" / "raw_ga4_events.csv"


def verify(path):
    size = path.stat().st_size
    if size != EXPECTED_SIZE:
        raise ValueError(f"文件大小为 {size:,} 字节，预期 {EXPECTED_SIZE:,}。")
    blob = hashlib.sha1(f"blob {size}\0".encode("ascii"))
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            blob.update(block)
            checksum.update(block)
    if blob.hexdigest() != EXPECTED_BLOB:
        raise ValueError("文件内容与固定版本的 Git blob 不符，请核查文件。")
    return checksum.hexdigest()


def main():
    if DEST.exists():
        digest = verify(DEST)
        print(f"已校验本地快照 {DEST}\nSHA-256 {digest}")
        return

    DEST.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(dir=DEST.parent, suffix=".part", delete=False) as tmp:
            temp_path = Path(tmp.name)
            with urlopen(URL, timeout=60) as response:
                while block := response.read(1024 * 1024):
                    tmp.write(block)
        digest = verify(temp_path)
        os.replace(temp_path, DEST)
        print(f"已下载并校验 {DEST}\nSHA-256 {digest}")
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, URLError, ValueError) as exc:
        sys.exit(f"数据准备失败：{exc}")
