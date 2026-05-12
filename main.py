from datetime import datetime, timedelta, timezone
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

import models
import schemas
from database import Base, engine, SessionLocal

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def root():
    return {"message": "Aptitude Test API is running"}


@app.post("/candidates", response_model=schemas.CandidateCreateResponse)
def create_candidate(candidate: schemas.CandidateCreate, db: Session = Depends(get_db)):
    normalized_email = candidate.email.strip().lower()

    existing_candidate = (
        db.query(models.Candidate)
        .filter(models.Candidate.email == normalized_email)
        .first()
    )
    if existing_candidate:
        raise HTTPException(
            status_code=400, detail="A candidate with this email already exists"
        )

    new_candidate = models.Candidate(
        full_name=candidate.full_name.strip(),
        contact_number=candidate.contact_number.strip(),
        email=candidate.email.strip().lower(),
        class_year=candidate.class_year.strip() if candidate.class_year else None,
        home_address=candidate.home_address.strip(),
    )

    db.add(new_candidate)
    db.commit()
    db.refresh(new_candidate)

    start_time = datetime.now()
    end_time = start_time + timedelta(minutes=45)  # Here to change the timer duration

    new_session = models.TestSession(
        candidate_id=new_candidate.id,
        start_time=start_time,
        end_time=end_time,
        status="in_progress",
        last_question_index=1,
    )

    db.add(new_session)
    db.commit()

    return {
        "candidate_id": new_candidate.id,
        "message": "Candidate registered and test session created successfully",
    }


@app.get("/questions", response_model=list[schemas.QuestionResponse])
def get_questions(db: Session = Depends(get_db)):
    questions = db.query(models.Question).order_by(models.Question.sort_order).all()
    return questions


@app.post("/answers", response_model=schemas.AnswerResponse)
def save_answer(answer: schemas.AnswerCreate, db: Session = Depends(get_db)):
    candidate = (
        db.query(models.Candidate)
        .filter(models.Candidate.id == answer.candidate_id)
        .first()
    )
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    question = (
        db.query(models.Question)
        .filter(models.Question.id == answer.question_id)
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    session = (
        db.query(models.TestSession)
        .filter(models.TestSession.candidate_id == answer.candidate_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Test session not found")

    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="Test is already completed")

    current_time = datetime.now()

    if current_time >= session.end_time:
        raise HTTPException(status_code=400, detail="Time is over. Cannot save answer")

    existing_answer = (
        db.query(models.Answer)
        .filter(
            models.Answer.candidate_id == answer.candidate_id,
            models.Answer.question_id == answer.question_id,
        )
        .first()
    )

    if existing_answer:
        existing_answer.selected_option = answer.selected_option
        db.commit()
        db.refresh(existing_answer)

        return {
            "message": "Answer updated successfully",
            "candidate_id": existing_answer.candidate_id,
            "question_id": existing_answer.question_id,
            "selected_option": existing_answer.selected_option,
        }

    new_answer = models.Answer(
        candidate_id=answer.candidate_id,
        question_id=answer.question_id,
        selected_option=answer.selected_option,
    )

    db.add(new_answer)
    db.commit()
    db.refresh(new_answer)

    return {
        "message": "Answer saved successfully",
        "candidate_id": new_answer.candidate_id,
        "question_id": new_answer.question_id,
        "selected_option": new_answer.selected_option,
    }


@app.get(
    "/candidate/{candidate_id}/answers",
    response_model=list[schemas.SavedAnswerResponse],
)
def get_candidate_answers(candidate_id: int, db: Session = Depends(get_db)):
    candidate = (
        db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
    )
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    answers = (
        db.query(models.Answer).filter(models.Answer.candidate_id == candidate_id).all()
    )

    return answers


@app.get("/candidate/{candidate_id}/session", response_model=schemas.SessionResponse)
def get_candidate_session(candidate_id: int, db: Session = Depends(get_db)):
    candidate = (
        db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
    )
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    session = (
        db.query(models.TestSession)
        .filter(models.TestSession.candidate_id == candidate_id)
        .first()
    )

    if not session:
        raise HTTPException(status_code=404, detail="Test session not found")

    return session


@app.post(
    "/candidate/{candidate_id}/session/progress",
    response_model=schemas.ProgressUpdateResponse,
)
def update_session_progress(
    candidate_id: int,
    progress: schemas.SessionProgressUpdate,
    db: Session = Depends(get_db),
):
    candidate = (
        db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
    )
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    session = (
        db.query(models.TestSession)
        .filter(models.TestSession.candidate_id == candidate_id)
        .first()
    )

    if not session:
        raise HTTPException(status_code=404, detail="Test session not found")

    if session.status != "in_progress":
        raise HTTPException(
            status_code=400, detail="Cannot update progress for a completed test"
        )

    current_time = datetime.now()

    if current_time >= session.end_time:
        raise HTTPException(
            status_code=400, detail="Time is over. Cannot update progress"
        )

    session.last_question_index = progress.last_question_index
    db.commit()
    db.refresh(session)

    return {
        "message": "Progress updated successfully",
        "last_question_index": session.last_question_index,
    }


@app.post("/submit-test", response_model=schemas.SubmitTestResponse)
def submit_test(payload: schemas.SubmitTestRequest, db: Session = Depends(get_db)):
    candidate = (
        db.query(models.Candidate)
        .filter(models.Candidate.id == payload.candidate_id)
        .first()
    )
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    session = (
        db.query(models.TestSession)
        .filter(models.TestSession.candidate_id == payload.candidate_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Test session not found")

    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="Test already submitted")

    questions = db.query(models.Question).order_by(models.Question.sort_order).all()
    answers = (
        db.query(models.Answer)
        .filter(models.Answer.candidate_id == payload.candidate_id)
        .all()
    )

    answers_map = {answer.question_id: answer.selected_option for answer in answers}

    total_score = 0

    for question in questions:
        selected_option = answers_map.get(question.id)

        if selected_option and selected_option == question.correct_option:
            total_score += 1

    session.total_score = total_score

    session.status = "completed"
    session.submitted_at = datetime.now()

    db.commit()
    db.refresh(session)

    return {
        "message": "Test submitted successfully",
        "candidate_id": payload.candidate_id,
        "total_score": total_score,
        "status": session.status,
    }


@app.get("/results", response_model=list[schemas.CandidateResultSummary])
def get_all_results(db: Session = Depends(get_db)):
    candidates = db.query(models.Candidate).all()
    results = []

    for candidate in candidates:
        session = (
            db.query(models.TestSession)
            .filter(models.TestSession.candidate_id == candidate.id)
            .first()
        )

        if not session:
            continue

        time_taken_minutes = None
        if session.submitted_at:
            time_taken_minutes = int(
                (session.submitted_at - session.start_time).total_seconds() // 60
            )

        results.append(
            {
                "candidate_id": candidate.id,
                "full_name": candidate.full_name,
                "email": candidate.email,
                "contact_number": candidate.contact_number,
                "class_year": candidate.class_year,
                "home_address": candidate.home_address,
                "status": session.status,
                "total_score": session.total_score,
                "start_time": session.start_time,
                "submitted_at": session.submitted_at,
                "time_taken_minutes": time_taken_minutes,
            }
        )

    return results


@app.get("/results/{candidate_id}", response_model=schemas.CandidateResultDetail)
def get_candidate_result_detail(candidate_id: int, db: Session = Depends(get_db)):
    candidate = (
        db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
    )
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    session = (
        db.query(models.TestSession)
        .filter(models.TestSession.candidate_id == candidate_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Test session not found")

    questions = db.query(models.Question).order_by(models.Question.sort_order).all()
    answers = (
        db.query(models.Answer).filter(models.Answer.candidate_id == candidate_id).all()
    )

    answers_map = {answer.question_id: answer.selected_option for answer in answers}

    reviewed_answers = []
    for q in questions:
        candidate_answer = answers_map.get(q.id)
        reviewed_answers.append(
            {
                "question_no": q.sort_order,
                "question_text": q.question_text,
                "candidate_answer": candidate_answer,
                "correct_answer": q.correct_option,
                "is_correct": (
                    candidate_answer == q.correct_option if candidate_answer else False
                ),
            }
        )

    time_taken_minutes = None
    if session.submitted_at:
        time_taken_minutes = int(
            (session.submitted_at - session.start_time).total_seconds() // 60
        )

    return {
        "candidate_id": candidate.id,
        "full_name": candidate.full_name,
        "email": candidate.email,
        "contact_number": candidate.contact_number,
        "class_year": candidate.class_year,
        "home_address": candidate.home_address,
        "status": session.status,
        "total_score": session.total_score,
        "start_time": session.start_time,
        "submitted_at": session.submitted_at,
        "time_taken_minutes": time_taken_minutes,
        "answers": reviewed_answers,
    }
