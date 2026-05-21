from pydantic import BaseModel, EmailStr, Field


class AccessRequestBody(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    company_name: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    message: str | None = Field(default=None, max_length=2000)


class ForgotPasswordBody(BaseModel):
    email: EmailStr


class AuthPublicMessageResponse(BaseModel):
    message: str
