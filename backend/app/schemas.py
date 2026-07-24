from pydantic import BaseModel, Field, HttpUrl


class UrlImport(BaseModel):
    url: HttpUrl


class QuestionRequest(BaseModel):
    document_id: int
    question: str = Field(min_length=3, max_length=1000)


class ExplainRequest(BaseModel):
    selection: str = Field(min_length=10, max_length=6000)


class QuizSubmission(BaseModel):
    question_id: int
    answer: str = Field(min_length=1, max_length=6000)
