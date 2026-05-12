from database import SessionLocal, engine, Base
import models

Base.metadata.create_all(bind=engine)

db = SessionLocal()

db.query(models.Question).delete()

questions_data = []

questions_data = []

for i in range(1, 51):
    questions_data.append(
        {
            "question_text": f"Question {i}?",
            "option_a": "Option A",
            "option_b": "Option B",
            "option_c": "Option C",
            "option_d": "Option D",
            "correct_option": ["A", "B", "C", "D"][(i - 1) % 4],
            "sort_order": i,
        }
    )


questions = [models.Question(**q) for q in questions_data]

db.add_all(questions)
db.commit()
db.close()

print("50 questions inserted successfully")
