from typing import Literal
from datetime import datetime 
from pydantic import (
    BaseModel,
    EmailStr,
    ConfigDict,
    HttpUrl,
    Field
)


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    email: EmailStr
    password: str

class CompanyCreate(BaseModel):
    name: str


class CompanyResponse(BaseModel):
    id: int
    name: str
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

class KnowledgeBaseCreate(BaseModel):
    name: str
    website_url: HttpUrl
    company_id: int
    contact_phone: str | None = None
    contact_email: str | None = None


class KnowledgeBaseResponse(BaseModel):
    id: int
    name: str
    website_url: str
    company_id: int | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    created_at: datetime | None = None

    class Config:
        from_attributes = True

class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    history: list[ChatHistoryMessage] = Field(
        default_factory=list,
        max_length=10
    )


# Website Integration Schemas


class WebsiteIntegrationCreate(BaseModel):
    allowed_domain: HttpUrl
    display_name: str | None = None
    logo_url: HttpUrl | None = None
    primary_color: str | None = None
    welcome_message: str | None = None
    suggested_questions: list[dict[str, str]] | None = None
    


class WebsiteIntegrationUpdate(BaseModel):
    is_active: bool | None = None
    display_name: str | None = None
    logo_url: HttpUrl | None = None
    primary_color: str | None = None
    welcome_message: str | None = None
    suggested_questions: list[dict[str, str]] | None = None
    

class WebsiteIntegrationResponse(BaseModel):
    id: int
    knowledge_base_id: int
    public_widget_id: str
    allowed_domain: str
    display_name: str | None = None
    logo_url: str | None = None
    primary_color: str | None = None
    welcome_message: str | None = None
    suggested_questions: list[dict[str, str]] | None = None
    is_active: bool
    created_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)
