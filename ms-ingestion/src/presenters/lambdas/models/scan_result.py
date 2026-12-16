"""The GuardDuty Malware Protection for S3 "Object Scan Result" event, as EventBridge delivers it.

TODO: check these field names against a real event.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class S3ObjectDetailsBody(BaseModel):
    bucket_name: str = Field(alias="bucketName")
    object_key: str = Field(alias="objectKey")


class ScanResultDetailsBody(BaseModel):
    scan_result_status: str = Field(alias="scanResultStatus")


class ScanResultDetailBody(BaseModel):
    s3_object_details: S3ObjectDetailsBody = Field(alias="s3ObjectDetails")
    scan_result_details: ScanResultDetailsBody = Field(alias="scanResultDetails")


class ScanResultEventBody(BaseModel):
    detail: ScanResultDetailBody


class ScanResultResultBody(BaseModel):
    action: str
    execution_arn: str | None = None
