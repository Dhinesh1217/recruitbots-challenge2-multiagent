from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    topic: str = Field(min_length=2, examples=["RAG for AI applications"])
    question: str = Field(min_length=5, examples=["Should we use RAG to reduce unsupported claims?"])
    high_impact: bool = False


class DocumentIn(BaseModel):
    title: str = Field(min_length=2)
    text: str = Field(min_length=20)
    source_type: str = "user_document"
    reliability: float = Field(default=0.7, ge=0.0, le=1.0)
    topic: str = ""
