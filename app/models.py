from typing import Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field, HttpUrl


class ApplicantData(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    resume_path: str
    resume_markdown: Optional[str] = None
    extra_answers: Dict[str, str] = Field(default_factory=dict)


class ApplyRequest(BaseModel):
    job_url: HttpUrl
    applicant: ApplicantData
    headless: bool = True
    dry_run: bool = True
    timeout_seconds: int = 90


class ApplyResponse(BaseModel):
    run_id: str
    status: str
    final_state: str
    fields_filled: List[str]
    questions_answered: List[str]
    screenshot_path: Optional[str] = None
    log_path: Optional[str] = None
    message: str