from typing import List, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel

class NotificationResponse(BaseModel):
    id: UUID
    user_id: UUID
    type: str
    content: str
    related_id: Optional[UUID] = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True

class NotificationUpdate(BaseModel):
    is_read: bool
