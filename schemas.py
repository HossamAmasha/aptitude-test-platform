from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
import re


class CandidateCreate(BaseModel):
    full_name: str 
    contact_number: str 
    email: EmailStr
    class_year: Optional[str] = None
    home_address: str 

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()

        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters long")
        
        if any(char.isdigit() for char in cleaned):
            raise ValueError("Full name must not contain numbers")

        return cleaned
    
    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value: str) -> str:
        cleaned = value.strip()
        pattern = r"^\+?\d{8,15}$"
        if not re.match(pattern, cleaned):
            raise ValueError("Contact number must contain only digits and may start with +")
        return cleaned
    
    @field_validator("home_address")
    @classmethod
    def validate_home_address(cls, value: str) -> str:
        cleaned = value.strip()

        if len(cleaned) < 5:
            raise ValueError("Home address must be at least 5 characters long")

        return cleaned  

class CandidateCreateResponse(BaseModel):
    candidate_id: int
    message: str

class CandidateResponse(BaseModel):
    id: int
    full_name: str
    contact_number: str
    email: EmailStr
    class_year: Optional[str] = None
    home_address: str

    class Config:
        from_attributes = True


class QuestionResponse(BaseModel):
    id: int
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    sort_order: int

    class Config:
        from_attributes = True


class AnswerCreate(BaseModel):
    candidate_id: int
    question_id: int
    selected_option: str

    @field_validator("selected_option")
    @classmethod
    def validate_selected_option(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if cleaned not in {"A", "B", "C", "D"}:
            raise ValueError("Selected option must be A, B, C, or D")
        return cleaned
    
class AnswerResponse(BaseModel):
    message: str
    candidate_id: int
    question_id: int
    selected_option: str



class SavedAnswerResponse(BaseModel):
    question_id: int
    selected_option: str

    class Config:
        from_attributes = True


class SessionResponse(BaseModel):
    candidate_id: int
    start_time: datetime
    end_time: datetime
    submitted_at: Optional[datetime] = None
    status: str
    last_question_index: int
    total_score: Optional[int] = None

    class Config:
        from_attributes = True


class ProgressUpdateResponse(BaseModel):
    message: str
    last_question_index: int


class SessionProgressUpdate(BaseModel):
    last_question_index: int = Field(...,ge=1, le=50)


class SubmitTestRequest(BaseModel):
    candidate_id: int


class SubmitTestResponse(BaseModel):
    message: str
    candidate_id: int
    total_score: int
    status: str


class CandidateResultSummary(BaseModel):
    candidate_id: int
    full_name: str
    email: EmailStr
    contact_number: str
    class_year: Optional[str] = None
    home_address: str
    status: str
    total_score: Optional[int] = None
    start_time: datetime
    submitted_at: Optional[datetime] = None
    time_taken_minutes: Optional[int] = None


class CandidateAnswerReview(BaseModel):
    question_no: int
    question_text: str
    candidate_answer: Optional[str] = None
    correct_answer: str
    is_correct: bool


class CandidateResultDetail(BaseModel):
    candidate_id: int
    full_name: str
    email: EmailStr
    contact_number: str
    class_year: Optional[str] = None
    home_address: str
    status: str
    total_score: Optional[int] = None
    start_time: datetime
    submitted_at: Optional[datetime] = None
    time_taken_minutes: Optional[int] = None
    answers: list[CandidateAnswerReview]