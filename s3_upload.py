
from pathlib import Path
import boto3
from botocore.config import Config

BUCKET_NAME = "sage-photobooth-2026"
REGION = "us-east-2"

s3 = boto3.client(
    "s3",
    region_name=REGION,
    config=Config(
        signature_version="s3v4",
        s3={"addressing_style": "virtual"}
    )
)


def upload_photo(photo_path):
    photo_path = Path(photo_path)

    if not photo_path.is_file():
        raise FileNotFoundError(
            f"Photo not found: {photo_path}"
        )

    object_key = f"photos/{photo_path.name}"

    s3.upload_file(
        str(photo_path),
        BUCKET_NAME,
        object_key,
        ExtraArgs={"ContentType": "image/jpeg"}
    )

    download_url = s3.generate_presigned_url(
        ClientMethod="get_object",
        Params={
            "Bucket": BUCKET_NAME,
            "Key": object_key
        },
        ExpiresIn=3600,
        HttpMethod="GET"
    )

    return download_url
