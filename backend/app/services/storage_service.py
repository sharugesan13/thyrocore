import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from app.core.config import settings


def get_s3_client():
    protocol = "https" if settings.MINIO_SECURE else "http"
    return boto3.client(
        "s3",
        endpoint_url=f"{protocol}://{settings.MINIO_ENDPOINT}",
        aws_access_key_id=settings.MINIO_ROOT_USER,
        aws_secret_access_key=settings.MINIO_ROOT_PASSWORD,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def ensure_buckets_exist() -> None:
    s3 = get_s3_client()
    for bucket in [settings.MINIO_BUCKET_LABS, settings.MINIO_BUCKET_ULTRASOUNDS]:
        try:
            s3.head_bucket(Bucket=bucket)
        except ClientError:
            s3.create_bucket(Bucket=bucket)


def upload_bytes_to_minio(bucket: str, object_key: str, data: bytes, content_type: str) -> str:
    s3 = get_s3_client()
    s3.put_object(Bucket=bucket, Key=object_key, Body=data, ContentType=content_type)
    return object_key


def download_bytes_from_minio(bucket: str, object_key: str) -> bytes:
    s3 = get_s3_client()
    response = s3.get_object(Bucket=bucket, Key=object_key)
    return response["Body"].read()
