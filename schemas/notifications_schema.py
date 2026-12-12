from pydantic import BaseModel


class DailyReminderRequest(BaseModel):
    dry_run: bool = False


class DailyReminderResponse(BaseModel):
    status: str
    message: str
    emails_sent: int
    dry_run: bool
