from pydantic import BaseModel, EmailStr, Field


# Body expected by POST /auth/register
class RegisterUserRequest(BaseModel):
    name: str = Field(min_length=2, max_length=50, examples=["Abhik"])
    email: EmailStr = Field(examples=["abhik@example.com"])
    password: str = Field(min_length=8, max_length=72, examples=["StrongPass123"])


# Body expected by POST /auth/login
class LoginUserRequest(BaseModel):
    email: EmailStr = Field(examples=["abhik@example.com"])
    password: str = Field(min_length=1, examples=["StrongPass123"])