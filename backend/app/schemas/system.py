from datetime import datetime

from pydantic import BaseModel


class BrowserStatus(BaseModel):
    browser: str
    installed: bool


class CapacityStatus(BaseModel):
    max_concurrent_jobs: int
    running_jobs: int
    queued_jobs: int


class HealthResponse(BaseModel):
    service: str
    status: str
    version: str
    timestamp: datetime
    browser: BrowserStatus
    capacity: CapacityStatus
