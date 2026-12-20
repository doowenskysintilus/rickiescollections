"""Where uploaded photos and videos are kept: a local folder, or a Cloudflare R2 bucket."""

from pathlib import Path
from typing import Any, Protocol

MEDIA_TYPES = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "mp4": "video/mp4",
    "webm": "video/webm",
}


class MediaStore(Protocol):
    def save(self, name: str, content: bytes) -> None: ...

    def read(self, name: str) -> bytes: ...

    def delete(self, name: str) -> None: ...

    def public_url(self, name: str) -> str | None:
        """Address to redirect readers to, or None when this process serves the file itself."""
        ...


class LocalMediaStore:
    """A folder on the server. Only for development: hosts like Render wipe it on redeploy."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def save(self, name: str, content: bytes) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_bytes(content)

    def read(self, name: str) -> bytes:
        return (self.root / Path(name).name).read_bytes()

    def delete(self, name: str) -> None:
        (self.root / Path(name).name).unlink(missing_ok=True)

    def public_url(self, name: str) -> str | None:
        return None


def r2_client(account_id: str, access_key_id: str, secret_access_key: str) -> Any:
    import boto3  # noqa: PLC0415  (only needed when R2 is configured)

    return boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        region_name="auto",
    )


class R2MediaStore:
    """Cloudflare R2 through its S3-compatible API. Files are read from `public_url`."""

    def __init__(self, client: Any, bucket: str, public_base_url: str) -> None:
        self._client = client
        self._bucket = bucket
        self._base = public_base_url.rstrip("/")

    @classmethod
    def connect(
        cls, account_id: str, bucket: str, access_key_id: str, secret_access_key: str, base_url: str
    ) -> "R2MediaStore":
        return cls(r2_client(account_id, access_key_id, secret_access_key), bucket, base_url)

    def save(self, name: str, content: bytes) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=name,
            Body=content,
            ContentType=MEDIA_TYPES.get(name.rsplit(".", 1)[-1], "application/octet-stream"),
            CacheControl="public, max-age=31536000, immutable",
        )

    def read(self, name: str) -> bytes:
        stored = self._client.get_object(Bucket=self._bucket, Key=Path(name).name)
        content: bytes = stored["Body"].read()
        return content

    def delete(self, name: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=Path(name).name)

    def public_url(self, name: str) -> str | None:
        return f"{self._base}/{name}"
