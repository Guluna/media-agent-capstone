"""Object storage: local directory for dev, any S3-compatible bucket (Nebius Object Storage) for runs."""

import os
import shutil
from pathlib import Path
from typing import Protocol


class Storage(Protocol):
    def put_file(self, local_path: str, key: str) -> str: ...


class LocalStorage:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def put_file(self, local_path: str, key: str) -> str:
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(local_path, dest)
        return str(dest)


class S3Storage:
    def __init__(self, bucket: str | None = None, endpoint_url: str | None = None):
        import boto3

        self.bucket = bucket or os.environ["S3_BUCKET"]
        self.s3 = boto3.client("s3", endpoint_url=endpoint_url or os.environ.get("S3_ENDPOINT_URL"))

    def put_file(self, local_path: str, key: str) -> str:
        self.s3.upload_file(local_path, self.bucket, key)
        return f"s3://{self.bucket}/{key}"
