from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from typing import Optional
import service
import schemas
from database import Base, engine, get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Student Management API")

def json_envelope(status_code: int, message: str, path: str, data=None, error=None):
    return JSONResponse(
        status_code=status_code,
        content={
            "statusCode": status_code,
            "message": message,
            "data": data,
            "error": error,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "path": path
        }
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return json_envelope(
        status_code=exc.status_code,
        message=exc.detail,
        error="Client Error" if exc.status_code != 500 else "Internal Server Error",
        path=request.url.path
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return json_envelope(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Validation Error",
        error="Unprocessable Entity",
        path=request.url.path
    )

@app.get("/students", tags=["Students"])
def get_students(request: Request, search: Optional[str] = None, class_id: Optional[int] = None, db: Session = Depends(get_db)):
    students = service.get_students_list(db, search=search, class_id=class_id)
    response_data = [schemas.StudentResponse.from_attributes(s).model_dump() for s in students]
    return json_envelope(
        status_code=status.HTTP_200_OK,
        message="Success",
        data=response_data,
        path=request.url.path
    )

@app.get("/students/{student_id}", tags=["Students"])
def get_student_by_id(student_id: int, request: Request, db: Session = Depends(get_db)):
    student = service.check_student_exists(db, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    response_data = schemas.StudentResponse.from_attributes(student).model_dump()
    return json_envelope(
        status_code=status.HTTP_200_OK,
        message="Success",
        data=response_data,
        path=request.url.path
    )

@app.post("/students", tags=["Students"])
def create_student(request: Request, payload: schemas.StudentCreate, db: Session = Depends(get_db)):
    classroom = service.get_classroom(db, payload.class_id)
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")
    if classroom.status.upper() != "ACTIVE":
        raise HTTPException(status_code=400, detail="Classroom is inactive")
        
    if len(classroom.students) >= classroom.max_students:
        raise HTTPException(status_code=400, detail="Classroom is full")

    dup_code, dup_email = service.check_duplicate_code_or_email(db, payload.student_code, payload.email)
    if dup_code:
        raise HTTPException(status_code=400, detail="Student code already exists")
    if dup_email:
        raise HTTPException(status_code=400, detail="Email already exists")

    new_student = service.create_student(db, payload)
    response_data = schemas.StudentResponse.from_attributes(new_student).model_dump()
    return json_envelope(
        status_code=status.HTTP_201_CREATED,
        message="Success",
        data=response_data,
        path=request.url.path
    )

@app.put("/students/{student_id}", tags=["Students"])
def update_student(student_id: int, request: Request, payload: schemas.StudentUpdate, db: Session = Depends(get_db)):
    student = service.check_student_exists(db, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if payload.class_id and payload.class_id != student.class_id:
        new_classroom = service.get_classroom(db, payload.class_id)
        if not new_classroom:
            raise HTTPException(status_code=404, detail="Classroom not found")
        if new_classroom.status.upper() != "ACTIVE":
            raise HTTPException(status_code=400, detail="Classroom is inactive")
        if len(new_classroom.students) >= new_classroom.max_students:
            raise HTTPException(status_code=400, detail="Classroom is full")

    code_check = payload.student_code or student.student_code
    email_check = payload.email or student.email
    dup_code, dup_email = service.check_duplicate_code_or_email(db, code_check, email_check, exclude_id=student_id)
    if dup_code:
        raise HTTPException(status_code=400, detail="Studen t code conflict")
    if dup_email:
        raise HTTPException(status_code=400, detail="Email conflict")

    updated_student = service.update_student(db, student, payload)
    response_data = schemas.StudentResponse.from_attributes(updated_student).model_dump()
    return json_envelope(
        status_code=status.HTTP_200_OK,
        message="Success",
        data=response_data,
        path=request.url.path
    )