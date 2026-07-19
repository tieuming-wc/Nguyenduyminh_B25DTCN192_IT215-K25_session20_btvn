from sqlalchemy.orm import Session
from sqlalchemy import or_
from model import Student, Classroom
from schemas import StudentCreate, StudentUpdate
from typing import Optional

def get_classroom(db: Session, class_id: int):
    return db.query(Classroom).filter(Classroom.id == class_id).first()

def check_student_exists(db: Session, student_id: int):
    return db.query(Student).filter(Student.id == student_id).first()

def get_students_list(db: Session, search: Optional[str] = None, class_id: Optional[int] = None):
    query = db.query(Student)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if search:
        query = query.filter(
            or_(
                Student.full_name.contains(search),
                Student.student_code.contains(search),
                Student.email.contains(search)
            )
        )
    return query.all()

def check_duplicate_code_or_email(db: Session, student_code: str, email: str, exclude_id: Optional[int] = None):
    query_code = db.query(Student).filter(Student.student_code == student_code)
    query_email = db.query(Student).filter(Student.email == email)
    if exclude_id:
        query_code = query_code.filter(Student.id != exclude_id)
        query_email = query_email.filter(Student.id != exclude_id)
    return query_code.first(), query_email.first()

def create_student(db: Session, student_data: StudentCreate):
    new_student = Student(**student_data.model_dump())
    try:
        db.add(new_student)
        db.commit()
        db.refresh(new_student)
        return new_student
    except Exception as e:
        db.rollback()
        raise e

def update_student(db: Session, student_obj: Student, update_data: StudentUpdate):
    try:
        data = update_data.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(student_obj, key, value)
        db.commit()
        db.refresh(student_obj)
        return student_obj
    except Exception as e:
        db.rollback()
        raise e