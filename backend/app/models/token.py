from pydantic import BaseModel, Field


# Body expected by POST /auth/jwt/decode (learning tool)
class InspectTokenRequest(BaseModel):
    token: str = Field(min_length=10, examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjMifQ.signature"])
