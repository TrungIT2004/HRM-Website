"""
S3/RustFS Storage Service for AI Service
Handles document storage in tai-lieu-doanh-nghiep bucket
"""
import os
import logging
from pathlib import Path
from typing import Optional, BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from src.storage.object_keys import document_object_key

logger = logging.getLogger(__name__)


class S3StorageService:
    """S3-compatible storage service for documents (RustFS local / R2 production)"""
    
    def __init__(self):
        self.endpoint_url = os.getenv("R2_ENDPOINT", "http://localhost:9000")
        self.access_key = os.getenv("R2_ACCESS_KEY_ID", "minioadmin")
        self.secret_key = os.getenv("R2_SECRET_ACCESS_KEY", "minioadmin")
        self.region = os.getenv("R2_REGION", "auto")
        self.bucket_name = os.getenv("R2_BUCKET_DOCS", "tai-lieu-doanh-nghiep")

        # Initialize S3 client if credentials are provided
        self.s3_client = None
        self._init_client()
    
    def _init_client(self):
        """Initialize S3 client"""
        try:
            self.s3_client = boto3.client(
                's3',
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region,
                config=Config(
                    s3={'addressing_style': 'path'},  # Path-style for RustFS/R2
                    signature_version='s3v4',
                    # Timeout ngắn: RustFS có thể chưa lên lúc container start, không được treo request.
                    connect_timeout=3,
                    read_timeout=15,
                    retries={'max_attempts': 1},
                )
            )
            # Test connection
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            logger.info(f"S3 Storage initialized: bucket={self.bucket_name}, endpoint={self.endpoint_url}")
        except Exception as e:
            logger.warning(f"S3 client initialization failed, using local fallback: {e}")
            self.s3_client = None
    
    def is_s3_enabled(self) -> bool:
        """S3 sẵn sàng chưa. Thử lại khi client chưa init được (RustFS có thể lên sau container)."""
        if self.s3_client is None:
            self._init_client()
        return self.s3_client is not None

    def upload_file(self, file_obj: BinaryIO, object_key: str, content_type: str) -> bool:
        """Upload file to S3 bucket"""
        if not self.is_s3_enabled():
            logger.error(
                "S3 không khả dụng — file CHỈ lưu trên đĩa local, bucket sẽ không có object này: %s",
                object_key,
            )
            return False
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=object_key,
                Body=file_obj,
                ContentType=content_type
            )
            logger.info(f"Uploaded to S3: {self.bucket_name}/{object_key}")
            return True
        except ClientError as e:
            logger.error(f"S3 upload failed: {e}")
            return False
    
    def upload_file_from_path(self, file_path: Path, object_key: str, content_type: str) -> bool:
        """Upload file from local path to S3 bucket"""
        if not self.is_s3_enabled():
            return False
        try:
            with open(file_path, 'rb') as f:
                self.s3_client.put_object(
                    Bucket=self.bucket_name,
                    Key=object_key,
                    Body=f,
                    ContentType=content_type
                )
            logger.info(f"Uploaded to S3: {self.bucket_name}/{object_key}")
            return True
        except ClientError as e:
            logger.error(f"S3 upload failed: {e}")
            return False
    
    def download_file(self, object_key: str, destination_path: Path) -> bool:
        """Download file from S3 to local path"""
        if not self.is_s3_enabled():
            return False
        try:
            self.s3_client.download_file(
                Bucket=self.bucket_name,
                Key=object_key,
                Filename=str(destination_path)
            )
            logger.info(f"Downloaded from S3: {self.bucket_name}/{object_key}")
            return True
        except ClientError as e:
            logger.error(f"S3 download failed: {e}")
            return False
    
    def delete_file(self, object_key: str, bucket_name: Optional[str] = None) -> bool:
        """Delete file from S3 bucket"""
        if not self.is_s3_enabled():
            return False
        bucket = bucket_name or self.bucket_name
        try:
            self.s3_client.delete_object(
                Bucket=bucket,
                Key=object_key
            )
            logger.info(f"Deleted from S3: {bucket}/{object_key}")
            return True
        except ClientError as e:
            logger.error(f"S3 delete failed: {e}")
            return False
    
    def generate_presigned_url(self, object_key: str, expiration: int = 3600) -> Optional[str]:
        """Generate presigned URL for file access (for Google Doc Viewer)"""
        if not self.is_s3_enabled():
            return None
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': object_key},
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error(f"Presigned URL generation failed: {e}")
            return None
    
    def build_object_key(self, filename: str) -> str:
        """Key cố định `documents/<tên bỏ dấu>` — khớp object đã có trong bucket."""
        return document_object_key(filename)


# Global instance
s3_storage = S3StorageService()