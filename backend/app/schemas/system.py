from datetime import datetime

from backend.app.schemas.base import ApiModel


class BrowserStatus(ApiModel):
    browser: str
    installed: bool


class CapacityStatus(ApiModel):
    max_concurrent_jobs: int
    running_jobs: int
    queued_jobs: int


class Features(ApiModel):
    email_notifications: bool


class HealthResponse(ApiModel):
    service: str
    status: str
    version: str
    timestamp: datetime
    browser: BrowserStatus
    capacity: CapacityStatus
    features: Features
