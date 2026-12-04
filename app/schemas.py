
from pydantic import BaseModel, Field, field_validator


class QuestionCreate(BaseModel):
    question_text: str = Field(min_length=1, max_length=2000)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_option: int = Field(ge=0, le=3)

    @field_validator("options")
    @classmethod
    def validate_options(cls, options):
        cleaned = [option.strip() for option in options]

        if any(not option for option in cleaned):
            raise ValueError("All four options are required.")

        return cleaned

    @field_validator("question_text")
    @classmethod
    def validate_question(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Question cannot be empty.")

        return value


class QuizCreate(BaseModel):
    teacher_name: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    duration_minutes: int = Field(ge=1, le=600)
    marks: int = Field(ge=1, le=100)
    questions: list[QuestionCreate] = Field(min_length=1)

    @field_validator("teacher_name", "title")
    @classmethod
    def validate_required_text(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value
class StudentJoin(BaseModel):
    quiz_code: str = Field(min_length=8, max_length=8)
    username: str = Field(min_length=1, max_length=50)

    @field_validator("quiz_code")
    @classmethod
    def validate_quiz_code(cls, value):
        return value.strip().upper()

    @field_validator("username")
    @classmethod
    def validate_username(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Username cannot be empty.")

        return value
class StudentStart(BaseModel):    
    participant_id: int = Field(gt=0)
    recovery_token: str = Field(min_length=20)
class AnswerSave(BaseModel):
    participant_id: int = Field(gt=0)
    recovery_token: str = Field(min_length=20)
    question_id: int = Field(gt=0)
    selected_option_id: int = Field(gt=0)  
class AnswerRestore(BaseModel):
    participant_id: int = Field(gt=0)
    recovery_token: str = Field(min_length=20)   
class TestTimeCheck(BaseModel):
    participant_id: int = Field(gt=0)
    recovery_token: str = Field(min_length=20)   
class TestSubmit(BaseModel):
    participant_id: int = Field(gt=0)
    recovery_token: str = Field(min_length=20)