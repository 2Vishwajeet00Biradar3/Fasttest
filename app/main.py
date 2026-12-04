from pathlib import Path
import secrets
import hashlib
import hmac

from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import Quiz, Question, Option, Participant, Attempt, StudentAnswer
from app.schemas import QuizCreate, StudentJoin, StudentStart, AnswerSave ,AnswerRestore, TestTimeCheck, TestSubmit

from datetime import datetime, timezone,timedelta
from app.models import Attempt, Participant

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="Fasttest")

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static"
)

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# Database session dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Homepage
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# Conduct a Test page
@app.get("/host")
def host_test(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="host.html",
        context={}
    )
# Take a Test page
@app.get("/take")
def take_test(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="take.html",
        context={}
    )
@app.get("/results")
def results_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="results.html",
        context={}
    )

# Publish a Test
@app.post("/api/quizzes")
def publish_quiz(
    quiz_data: QuizCreate,
    db: Session = Depends(get_db)
):
    # Generate unique quiz code
    while True:
        quiz_code = secrets.token_hex(4).upper()

        existing = db.query(Quiz).filter(
            Quiz.quiz_code == quiz_code
        ).first()

        if not existing:
            break

    # Generate private management key
    management_key = secrets.token_urlsafe(32)

    # Store only the hash of the key
    management_key_hash = hashlib.sha256(
        management_key.encode()
    ).hexdigest()

    try:
        # Create quiz
        quiz = Quiz(
            quiz_code=quiz_code,
            title=quiz_data.title,
            description=quiz_data.description,
            teacher_name=quiz_data.teacher_name,
            management_key_hash=management_key_hash,
            duration_minutes=quiz_data.duration_minutes,
            is_published=True
        )

        db.add(quiz)
        db.flush()

        # Save questions and options
        for index, question_data in enumerate(
            quiz_data.questions
        ):
            question = Question(
                quiz_id=quiz.id,
                question_text=question_data.question_text,
                marks=quiz_data.marks,
                question_order=index + 1
            )

            db.add(question)
            db.flush()

            for option_index, option_text in enumerate(
                question_data.options
            ):
                option = Option(
                    question_id=question.id,
                    option_text=option_text,
                    is_correct=(
                        option_index == question_data.correct_option
                    )
                )

                db.add(option)

        db.commit()

        return {
            "message": "Test published successfully!",
            "quiz_code": quiz_code,
            "management_key": management_key,
            "title": quiz.title
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to publish the test. Please try again."
        )
# Student registration
@app.post("/api/quizzes/join")
def join_quiz(
    student_data: StudentJoin,
    db: Session = Depends(get_db)
):
    # Find the published quiz
    quiz = db.query(Quiz).filter(
        Quiz.quiz_code == student_data.quiz_code,
        Quiz.is_published == True
    ).first()

    if not quiz:
        raise HTTPException(
            status_code=404,
            detail="Invalid test code or test is unavailable."
        )

    # Generate a private recovery token
    recovery_token = secrets.token_urlsafe(32)

    # Store only its hash
    recovery_token_hash = hashlib.sha256(
        recovery_token.encode()
    ).hexdigest()

    # Create participant
    participant = Participant(
        quiz_id=quiz.id,
        username=student_data.username,
        recovery_token_hash=recovery_token_hash
    )

    try:
        db.add(participant)
        db.commit()

        return {
    "message": "Registration successful!",
    "participant_id": participant.id,
    "quiz_code": quiz.quiz_code,
    "quiz_title": quiz.title,
    "username": participant.username,
    "recovery_token": recovery_token
        }

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="This username is already taken for this test."
        )

# Start a Test
@app.post("/api/quizzes/start")
def start_quiz(
    student_data: StudentStart,
    db: Session = Depends(get_db)
):
    # Find the registered student
    participant = db.query(Participant).filter(
        Participant.id == student_data.participant_id
    ).first()

    if not participant:
        raise HTTPException(
            status_code=404,
            detail="Student registration not found."
        )

    # Verify recovery token
    submitted_hash = hashlib.sha256(
        student_data.recovery_token.encode()
    ).hexdigest()

    if not hmac.compare_digest(
        submitted_hash,
        participant.recovery_token_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid recovery token."
        )

    # Find the published quiz
    quiz = db.query(Quiz).filter(
        Quiz.id == participant.quiz_id,
        Quiz.is_published == True
    ).first()

    if not quiz:
        raise HTTPException(
            status_code=404,
            detail="Test is unavailable."
        )

    # Check whether an attempt already exists
    existing_attempt = db.query(Attempt).filter(
        Attempt.participant_id == participant.id
    ).first()

    if existing_attempt:
        raise HTTPException(
            status_code=409,
            detail="You have already started this test."
        )

    try:
        # Create the attempt and record its start time
        attempt = Attempt(
            participant_id=participant.id,
            started_at=datetime.now(timezone.utc),
            status="in_progress",
            score=0
        )

        db.add(attempt)

        # Get questions
        questions = db.query(Question).filter(
            Question.quiz_id == quiz.id
        ).all()

        if not questions:
            raise HTTPException(
                status_code=400,
                detail="This test has no questions."
            )

        # Randomize question order
        secrets.SystemRandom().shuffle(questions)

        question_list = []

        for question in questions:

            # Get options for this question
            options = db.query(Option).filter(
                Option.question_id == question.id
            ).all()

            # Randomize option order
            secrets.SystemRandom().shuffle(options)

            question_list.append({
                "question_id": question.id,
                "question_text": question.question_text,
                "marks": question.marks,
                "options": [
                    {
                        "option_id": option.id,
                        "option_text": option.option_text
                    }
                    for option in options
                ]
            })

        db.commit()

        return {
            "message": "Test started successfully!",
            "quiz_title": quiz.title,
            "duration_minutes": quiz.duration_minutes,
            "started_at": attempt.started_at,
            "questions": question_list
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
        status_code=500,
        detail="Unable to start the test."
    )

# Save Student Answer
@app.post("/api/quizzes/answer")
def save_answer(
    answer_data: AnswerSave,
    db: Session = Depends(get_db)
):
    # Find the participant
    participant = db.query(Participant).filter(
        Participant.id == answer_data.participant_id
    ).first()

    if not participant:
        raise HTTPException(
            status_code=404,
            detail="Student registration not found."
        )

    # Verify recovery token
    submitted_hash = hashlib.sha256(
        answer_data.recovery_token.encode()
    ).hexdigest()

    if not hmac.compare_digest(
        submitted_hash,
        participant.recovery_token_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid recovery token."
        )

    # Find the student's attempt
    attempt = db.query(Attempt).filter(
        Attempt.participant_id == participant.id
    ).first()

    if not attempt or attempt.status != "in_progress":
        raise HTTPException(
            status_code=409,
            detail="No active test attempt found."
        )
    # Check test deadline
    quiz = db.query(Quiz).filter(
        Quiz.id == participant.quiz_id
    ).first()

    if not quiz:
        raise HTTPException(
        status_code=404,
        detail="Test not found."
    )

    deadline = attempt.started_at + timedelta(
        minutes=quiz.duration_minutes
    )

    if datetime.now(timezone.utc) >= deadline:
        raise HTTPException(
        status_code=409,
        detail="Test time has expired. Answers can no longer be saved."
    )

    # Find the question and verify it belongs to this quiz
    question = db.query(Question).filter(
        Question.id == answer_data.question_id,
        Question.quiz_id == participant.quiz_id
    ).first()

    if not question:
        raise HTTPException(
            status_code=404,
            detail="Question not found."
        )

    # Verify the selected option belongs to this question
    option = db.query(Option).filter(
        Option.id == answer_data.selected_option_id,
        Option.question_id == question.id
    ).first()

    if not option:
        raise HTTPException(
            status_code=400,
            detail="Invalid option for this question."
        )

    try:
        # Check whether an answer already exists
        existing_answer = db.query(StudentAnswer).filter(
            StudentAnswer.attempt_id == participant.id,
            StudentAnswer.question_id == question.id
        ).first()

        if existing_answer:
            # Update the existing answer
            existing_answer.selected_option_id = option.id

        else:
            # Save a new answer
            new_answer = StudentAnswer(
                attempt_id=participant.id,
                question_id=question.id,
                selected_option_id=option.id
            )

            db.add(new_answer)

        db.commit()

        return {
            "message": "Answer saved successfully!",
            "question_id": question.id,
            "selected_option_id": option.id
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save the answer."
        )

# Restore Student Answers
@app.post("/api/quizzes/answers/restore")
def restore_answers(
    data: AnswerRestore,
    db: Session = Depends(get_db)
):
    # Find participant
    participant = db.query(Participant).filter(
        Participant.id == data.participant_id
    ).first()

    if not participant:
        raise HTTPException(
            status_code=404,
            detail="Student registration not found."
        )

    # Verify recovery token
    submitted_hash = hashlib.sha256(
        data.recovery_token.encode()
    ).hexdigest()

    if not hmac.compare_digest(
        submitted_hash,
        participant.recovery_token_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid recovery token."
        )

    # Find active attempt
    attempt = db.query(Attempt).filter(
        Attempt.participant_id == participant.id
    ).first()

    if not attempt or attempt.status != "in_progress":
        raise HTTPException(
            status_code=409,
            detail="No active test attempt found."
        )

    # Retrieve saved answers
    saved_answers = db.query(StudentAnswer).filter(
        StudentAnswer.attempt_id == participant.id
    ).all()

    return {
        "message": "Answers retrieved successfully!",
        "answers": [
            {
                "question_id": answer.question_id,
                "selected_option_id": answer.selected_option_id
            }
            for answer in saved_answers
        ]
    }

# Check remaining test time
@app.post("/api/quizzes/time")
def check_test_time(
    data: TestTimeCheck,
    db: Session = Depends(get_db)
):
    participant = db.query(Participant).filter(
        Participant.id == data.participant_id
    ).first()

    if not participant:
        raise HTTPException(
            status_code=404,
            detail="Student registration not found."
        )

    # Verify recovery token
    submitted_hash = hashlib.sha256(
        data.recovery_token.encode()
    ).hexdigest()

    if not hmac.compare_digest(
        submitted_hash,
        participant.recovery_token_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid recovery token."
        )

    # Find active attempt
    attempt = db.query(Attempt).filter(
        Attempt.participant_id == participant.id
    ).first()

    if not attempt or attempt.status != "in_progress":
        raise HTTPException(
            status_code=409,
            detail="No active test attempt found."
        )

    quiz = db.query(Quiz).filter(
        Quiz.id == participant.quiz_id
    ).first()

    if not quiz:
        raise HTTPException(
            status_code=404,
            detail="Test not found."
        )

    # Calculate remaining time using server time
    now = datetime.now(timezone.utc)

    deadline = attempt.started_at + timedelta(
        minutes=quiz.duration_minutes
    )

    remaining_seconds = max(
        0,
        int((deadline - now).total_seconds())
    )

    return {
        "remaining_seconds": remaining_seconds,
        "expired": remaining_seconds <= 0
    }

@app.post("/api/quizzes/submit")
def submit_test(data: TestSubmit):

    db = SessionLocal()

    try:
        # 1. Find participant
        participant = db.query(Participant).filter(
            Participant.id == data.participant_id
        ).first()

        if not participant:
            raise HTTPException(
                status_code=404,
                detail="Participant not found."
            )

        # 2. Verify recovery token
        token_hash = hashlib.sha256(
            data.recovery_token.encode()
        ).hexdigest()

        if not hmac.compare_digest(
            participant.recovery_token_hash,
            token_hash
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid recovery token."
            )

        # 3. Find attempt
        attempt = db.query(Attempt).filter(
            Attempt.participant_id == participant.id
        ).first()

        if not attempt:
            raise HTTPException(
                status_code=404,
                detail="Test attempt not found."
            )

        # 4. Get all questions
        questions = db.query(Question).filter(
            Question.quiz_id == participant.quiz_id
        ).all()

        if not questions:
            raise HTTPException(
                status_code=400,
                detail="This quiz has no questions."
            )

        question_ids = [q.id for q in questions]

        # 5. Get correct options
        correct_options = db.query(Option).filter(
            Option.question_id.in_(question_ids),
            Option.is_correct == True
        ).all()

        correct_option_map = {
            option.question_id: option.id
            for option in correct_options
        }

        # 6. Get student's saved answers
        answers = db.query(StudentAnswer).filter(
            StudentAnswer.attempt_id == participant.id,
            StudentAnswer.question_id.in_(question_ids)
        ).all()

        answer_map = {
            answer.question_id: answer.selected_option_id
            for answer in answers
        }

        # 7. Calculate result
        total_marks = sum(q.marks for q in questions)
        score = 0
        correct_count = 0
        incorrect_count = 0
        unanswered_count = 0

        for question in questions:

            selected_option_id = answer_map.get(question.id)
            correct_option_id = correct_option_map.get(question.id)

            if selected_option_id is None:
                unanswered_count += 1

            elif selected_option_id == correct_option_id:
                correct_count += 1
                score += question.marks

            else:
                incorrect_count += 1

        percentage = (
            round((score / total_marks) * 100, 2)
            if total_marks > 0 else 0
        )

        # 8. Mark attempt as submitted
        if attempt.status != "submitted":

            attempt.score = score
            attempt.status = "submitted"
            attempt.submitted_at = datetime.now(timezone.utc)

            db.commit()

        # 9. Return result summary
        return {
            "message": "Test submitted successfully.",
            "status": "submitted",
            "score": score,
            "total_marks": total_marks,
            "percentage": percentage,
            "total_questions": len(questions),
            "correct_answers": correct_count,
            "incorrect_answers": incorrect_count,
            "unanswered_questions": unanswered_count
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to submit test."
        )

    finally:
        db.close()


@app.get("/api/quizzes/{quiz_code}/leaderboard")
def get_leaderboard(quiz_code: str):

    db = SessionLocal()

    try:
        # 1. Find quiz
        quiz = db.query(Quiz).filter(
            Quiz.quiz_code == quiz_code.upper()
        ).first()

        if not quiz:
            raise HTTPException(
                status_code=404,
                detail="Quiz not found."
            )

        # 2. Get participants with submitted attempts
        results = db.query(
            Participant.username,
            Attempt.score,
            Attempt.started_at,
            Attempt.submitted_at
        ).join(
            Attempt,
            Attempt.participant_id == Participant.id
        ).filter(
            Participant.quiz_id == quiz.id,
            Attempt.status == "submitted"
        ).order_by(
            Attempt.score.desc(),
            (Attempt.submitted_at - Attempt.started_at).asc()
        ).all()

        # 3. Prepare leaderboard
        leaderboard = []
        previous_score = None
        previous_time = None
        current_rank = 0

        for index, result in enumerate(results):

            duration = (
                result.submitted_at - result.started_at
            ).total_seconds()

            if (
                result.score != previous_score
                or duration != previous_time
            ):
                current_rank = index + 1

            previous_score = result.score
            previous_time = duration

            # Format completion time
            total_seconds = max(0, int(duration))

            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60

            if hours > 0:
                time_taken = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            else:
                time_taken = f"{minutes:02d}:{seconds:02d}"
                leaderboard.append({
                    "rank": current_rank,
                    "username": result.username,
                    "score": result.score,
                    "time_taken": time_taken,
                    "submitted_at": (
                        result.submitted_at.isoformat()
                        if result.submitted_at else None
                )
            })

        # 4. Return leaderboard
        return {
            "quiz_title": quiz.title,
            "quiz_code": quiz.quiz_code,
            "total_participants": len(leaderboard),
            "leaderboard": leaderboard
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve leaderboard."
        )

    finally:
        db.close()

# Health check
@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
