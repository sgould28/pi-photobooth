
from pathlib import Path
import boto3
from botocore.config import Config

BUCKET_NAME = "sage-photobooth-2026"
REGION = "us-east-2"

s3 = boto3.client(
    "s3",
    region_name=REGION,
    config=Config(signature_version="s3v4")
)


def upload_photo(photo_path):
    photo_path = Path(photo_path)

    if not photo_path.is_file():
        raise FileNotFoundError(
            f"Photo not found: {photo_path}"
        )

    object_key = f"photos/{photo_path.name}"

    # Upload the full-quality JPEG
    s3.upload_file(
        str(photo_path),
        BUCKET_NAME,
        object_key,
        ExtraArgs={
            "ContentType": "image/jpeg"
        }
    )

    # Create a private download link valid for 24 hours
    download_url = s3.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": BUCKET_NAME,
            "Key": object_key,
            "ResponseContentDisposition":
                f'attachment; filename="{photo_path.name}"'
        },
        ExpiresIn=86400
    )

    return download_url
