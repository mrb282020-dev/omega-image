from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    user_id: str = Field(min_length=1, max_length=200)


class TaskRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)
    user_id: str = Field(min_length=1, max_length=200)


class ApprovalDecision(BaseModel):
    admin_id: str = Field(min_length=1, max_length=200)
    decision: str = Field(pattern="^(approve|reject)$")
