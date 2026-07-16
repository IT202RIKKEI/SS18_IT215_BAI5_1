from fastapi import FastAPI, HTTPException, status, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    create_engine,
    String,
    Integer,
    DateTime,
    ForeignKey,
    Enum as SQLEnum
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
    Session
)
from enum import Enum
from datetime import datetime


# =====================================================
# DATABASE
# =====================================================

DATABASE_URL = "mysql+pymysql://root:123456@localhost/workshop_db"

engine = create_engine(
    DATABASE_URL,
    echo=True
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# =====================================================
# ENUMS
# =====================================================

class StudentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class WorkshopStatus(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class RegistrationStatus(str, Enum):
    REGISTERED = "REGISTERED"
    CANCELLED = "CANCELLED"


# =====================================================
# MODELS
# =====================================================

class Student(Base):

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True
    )

    student_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    status: Mapped[StudentStatus] = mapped_column(
        SQLEnum(StudentStatus),
        default=StudentStatus.ACTIVE,
        nullable=False
    )

    registrations: Mapped[list["Registration"]] = relationship(
        back_populates="student"
    )


class Workshop(Base):

    __tablename__ = "workshops"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        String(1000),
        nullable=False
    )

    maximum_participants: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    status: Mapped[WorkshopStatus] = mapped_column(
        SQLEnum(WorkshopStatus),
        default=WorkshopStatus.OPEN,
        nullable=False
    )

    start_time: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    registrations: Mapped[list["Registration"]] = relationship(
        back_populates="workshop"
    )


class Registration(Base):

    __tablename__ = "registrations"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True
    )

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"),
        nullable=False
    )

    workshop_id: Mapped[int] = mapped_column(
        ForeignKey("workshops.id"),
        nullable=False
    )

    registered_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    status: Mapped[RegistrationStatus] = mapped_column(
        SQLEnum(RegistrationStatus),
        default=RegistrationStatus.REGISTERED
    )

    student: Mapped["Student"] = relationship(
        back_populates="registrations"
    )

    workshop: Mapped["Workshop"] = relationship(
        back_populates="registrations"
    )


# =====================================================
# CREATE TABLES
# =====================================================

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Workshop Registration System"
)



# =====================================================
# PYDANTIC SCHEMAS
# =====================================================

class StudentCreate(BaseModel):
    student_code: str = Field(min_length=3, max_length=50)
    full_name: str = Field(min_length=3)
    email: EmailStr
    status: StudentStatus = StudentStatus.ACTIVE


class WorkshopCreate(BaseModel):
    title: str
    description: str
    maximum_participants: int = Field(gt=0)
    status: WorkshopStatus = WorkshopStatus.OPEN
    start_time: datetime


class RegistrationCreate(BaseModel):
    student_id: int
    workshop_id: int


# =====================================================
# STUDENT APIs
# =====================================================

@app.post(
    "/students",
    status_code=status.HTTP_201_CREATED
)
def create_student(
    student: StudentCreate,
    db: Session = Depends(get_db)
):

    duplicated_code = db.query(Student).filter(
        Student.student_code == student.student_code
    ).first()

    if duplicated_code:
        raise HTTPException(
            status_code=409,
            detail="Student code already exists."
        )

    duplicated_email = db.query(Student).filter(
        Student.email == student.email
    ).first()

    if duplicated_email:
        raise HTTPException(
            status_code=409,
            detail="Email already exists."
        )

    new_student = Student(
        student_code=student.student_code,
        full_name=student.full_name,
        email=student.email,
        status=student.status
    )

    db.add(new_student)
    db.commit()
    db.refresh(new_student)

    return {
        "message": "Student created successfully.",
        "data": {
            "id": new_student.id,
            "student_code": new_student.student_code,
            "full_name": new_student.full_name,
            "email": new_student.email,
            "status": new_student.status
        }
    }


@app.get("/students")
def get_students(
    db: Session = Depends(get_db)
):

    students = db.query(Student).all()

    return {
        "total": len(students),
        "data": [
            {
                "id": student.id,
                "student_code": student.student_code,
                "full_name": student.full_name,
                "email": student.email,
                "status": student.status
            }
            for student in students
        ]
    }


@app.get("/students/{student_id}")
def get_student_detail(
    student_id: int,
    db: Session = Depends(get_db)
):

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    return {
        "id": student.id,
        "student_code": student.student_code,
        "full_name": student.full_name,
        "email": student.email,
        "status": student.status
    }


@app.delete("/students/{student_id}")
def delete_student(
    student_id: int,
    db: Session = Depends(get_db)
):

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    db.delete(student)
    db.commit()

    return {
        "message": "Student deleted successfully."
    }

# =====================================================
# WORKSHOP APIs
# =====================================================

@app.post(
    "/workshops",
    status_code=status.HTTP_201_CREATED
)
def create_workshop(
    workshop: WorkshopCreate,
    db: Session = Depends(get_db)
):

    if workshop.start_time <= datetime.utcnow():
        raise HTTPException(
            status_code=400,
            detail="Start time must be in the future."
        )

    new_workshop = Workshop(
        title=workshop.title,
        description=workshop.description,
        maximum_participants=workshop.maximum_participants,
        status=workshop.status,
        start_time=workshop.start_time
    )

    db.add(new_workshop)
    db.commit()
    db.refresh(new_workshop)

    return {
        "message": "Workshop created successfully.",
        "data": {
            "id": new_workshop.id,
            "title": new_workshop.title,
            "status": new_workshop.status
        }
    }


@app.get("/workshops")
def get_workshops(
    db: Session = Depends(get_db)
):

    workshops = db.query(Workshop).all()

    data = []

    for workshop in workshops:

        registered = db.query(Registration).filter(
            Registration.workshop_id == workshop.id,
            Registration.status == RegistrationStatus.REGISTERED
        ).count()

        data.append(
            {
                "id": workshop.id,
                "title": workshop.title,
                "description": workshop.description,
                "maximum_participants": workshop.maximum_participants,
                "registered": registered,
                "remaining_slots": workshop.maximum_participants - registered,
                "status": workshop.status,
                "start_time": workshop.start_time
            }
        )

    return {
        "total": len(data),
        "data": data
    }


@app.get("/workshops/{workshop_id}")
def get_workshop_detail(
    workshop_id: int,
    db: Session = Depends(get_db)
):

    workshop = db.query(Workshop).filter(
        Workshop.id == workshop_id
    ).first()

    if not workshop:
        raise HTTPException(
            status_code=404,
            detail="Workshop not found."
        )

    registered = db.query(Registration).filter(
        Registration.workshop_id == workshop.id,
        Registration.status == RegistrationStatus.REGISTERED
    ).count()

    return {
        "id": workshop.id,
        "title": workshop.title,
        "description": workshop.description,
        "maximum_participants": workshop.maximum_participants,
        "registered": registered,
        "remaining_slots": workshop.maximum_participants - registered,
        "status": workshop.status,
        "start_time": workshop.start_time
    }


@app.put("/workshops/{workshop_id}/close")
def close_workshop(
    workshop_id: int,
    db: Session = Depends(get_db)
):

    workshop = db.query(Workshop).filter(
        Workshop.id == workshop_id
    ).first()

    if not workshop:
        raise HTTPException(
            status_code=404,
            detail="Workshop not found."
        )

    workshop.status = WorkshopStatus.CLOSED

    db.commit()

    return {
        "message": "Workshop closed successfully."
    }


@app.delete("/workshops/{workshop_id}")
def cancel_workshop(
    workshop_id: int,
    db: Session = Depends(get_db)
):

    workshop = db.query(Workshop).filter(
        Workshop.id == workshop_id
    ).first()

    if not workshop:
        raise HTTPException(
            status_code=404,
            detail="Workshop not found."
        )

    workshop.status = WorkshopStatus.CANCELLED

    db.commit()

    return {
        "message": "Workshop cancelled successfully."
    }
    
# =====================================================
# REGISTRATION APIs
# =====================================================

@app.post(
    "/registrations",
    status_code=status.HTTP_201_CREATED
)
def register_workshop(
    registration: RegistrationCreate,
    db: Session = Depends(get_db)
):

    # ==========================================
    # 1. Kiểm tra Student
    # ==========================================

    student = db.query(Student).filter(
        Student.id == registration.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    if student.status != StudentStatus.ACTIVE:
        raise HTTPException(
            status_code=400,
            detail="Student is inactive."
        )

    # ==========================================
    # 2. Kiểm tra Workshop
    # ==========================================

    workshop = db.query(Workshop).filter(
        Workshop.id == registration.workshop_id
    ).first()

    if not workshop:
        raise HTTPException(
            status_code=404,
            detail="Workshop not found."
        )

    if workshop.status != WorkshopStatus.OPEN:
        raise HTTPException(
            status_code=400,
            detail="Workshop is closed."
        )

    # ==========================================
    # Workshop đã bắt đầu?
    # ==========================================

    if workshop.start_time <= datetime.utcnow():
        raise HTTPException(
            status_code=400,
            detail="Workshop has already started."
        )

    # ==========================================
    # Đăng ký trùng?
    # ==========================================

    duplicated = db.query(Registration).filter(
        Registration.student_id == registration.student_id,
        Registration.workshop_id == registration.workshop_id,
        Registration.status == RegistrationStatus.REGISTERED
    ).first()

    if duplicated:
        raise HTTPException(
            status_code=409,
            detail="Student already registered."
        )

    # ==========================================
    # Workshop đầy?
    # ==========================================

    current_participants = db.query(Registration).filter(
        Registration.workshop_id == registration.workshop_id,
        Registration.status == RegistrationStatus.REGISTERED
    ).count()

    if current_participants >= workshop.maximum_participants:
        raise HTTPException(
            status_code=400,
            detail="Workshop is full."
        )

    # ==========================================
    # Đăng ký
    # ==========================================

    new_registration = Registration(
        student_id=registration.student_id,
        workshop_id=registration.workshop_id
    )

    db.add(new_registration)
    db.commit()
    db.refresh(new_registration)

    return {
        "message": "Registration successful.",
        "data": {
            "registration_id": new_registration.id,
            "student": student.full_name,
            "workshop": workshop.title,
            "registered_at": new_registration.registered_at
        }
    }


# =====================================================
# GET WORKSHOPS OF STUDENT
# =====================================================

@app.get("/students/{student_id}/workshops")
def get_student_workshops(
    student_id: int,
    db: Session = Depends(get_db)
):

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    workshops = []

    for registration in student.registrations:

        if registration.status == RegistrationStatus.REGISTERED:

            workshops.append(
                {
                    "id": registration.workshop.id,
                    "title": registration.workshop.title,
                    "status": registration.workshop.status,
                    "start_time": registration.workshop.start_time
                }
            )

    return {
        "student": student.full_name,
        "total": len(workshops),
        "workshops": workshops
    }


# =====================================================
# GET STUDENTS OF WORKSHOP
# =====================================================

@app.get("/workshops/{workshop_id}/students")
def get_workshop_students(
    workshop_id: int,
    db: Session = Depends(get_db)
):

    workshop = db.query(Workshop).filter(
        Workshop.id == workshop_id
    ).first()

    if not workshop:
        raise HTTPException(
            status_code=404,
            detail="Workshop not found."
        )

    students = []

    for registration in workshop.registrations:

        if registration.status == RegistrationStatus.REGISTERED:

            students.append(
                {
                    "id": registration.student.id,
                    "student_code": registration.student.student_code,
                    "full_name": registration.student.full_name,
                    "email": registration.student.email
                }
            )

    return {
        "workshop": workshop.title,
        "participants": len(students),
        "students": students
    }


# =====================================================
# CANCEL REGISTRATION
# =====================================================

@app.delete("/registrations/{registration_id}")
def cancel_registration(
    registration_id: int,
    db: Session = Depends(get_db)
):

    registration = db.query(Registration).filter(
        Registration.id == registration_id
    ).first()

    if not registration:
        raise HTTPException(
            status_code=404,
            detail="Registration not found."
        )

    registration.status = RegistrationStatus.CANCELLED

    db.commit()

    return {
        "message": "Registration cancelled successfully."
    }