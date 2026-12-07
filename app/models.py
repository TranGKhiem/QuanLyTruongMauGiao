from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Float, Enum
from sqlalchemy.orm import relationship
from app import app, db
from enum import Enum as RoleEnum
from flask_login import UserMixin


# Data Quy định
class Rules(db.Model):
    __tablename__ = 'rules'
    id = Column(Integer, primary_key=True, autoincrement=True)
    max_students = Column(Integer, nullable=False, default=25)
    tuition_fee = Column(Integer, nullable=False, default=1500000)
    fever_threshold = Column(Float, nullable=False, default=37.5)
    meal_fee = Column(Integer, nullable=False, default=25000)
    effective_month = Column(String(7), nullable=False, default='2000-01')

# Data login
class UserRole(RoleEnum):
    USER = 1
    ADMIN = 2

class User(db.Model, UserMixin):
    __tablename__ = 'user'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)
    username = Column(String(50), nullable=False, unique=True)
    password = Column(String(100), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.USER)

    classroom_id = Column(Integer, ForeignKey('classroom.id'), nullable=True)
    students = relationship('Student', backref='teacher', lazy=True)

    def __str__(self):
        return self.name

# Data danh sách lớp
class Student(db.Model):
    __tablename__ = 'student'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)
    dob = Column(String(20), nullable=False)  # yyyy-MM-dd
    gender = Column(String(10), nullable=False)
    parent_name = Column(String(50), nullable=False)
    phone=Column(String(20), nullable=False)

    classroom_id = Column(Integer, ForeignKey('classroom.id'), nullable=True)
    user_id = Column(Integer, ForeignKey('user.id'), nullable=False)
    health_records = relationship('Health', backref='student', lazy=True)

    def __str__(self):
        return self.name


class Classroom(db.Model):
    __tablename__ = 'classroom'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(20), nullable=False, unique=True)

    teachers = relationship('User', backref='classroom', lazy=True)
    students = relationship('Student', backref='classroom', lazy=True)

    def __str__(self):
        return self.name

#Data sức khỏe
class Health(db.Model):
    __tablename__ = 'health'
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey('student.id'), nullable=False)
    record_date=Column(String(20), nullable=False) # yyyy-MM-dd
    weight = Column(Float, nullable=False)
    temperature = Column(Float, nullable=False)
    note=Column(String(50), default='Bình Thường')

#Data học phí
class FeePayment(db.Model):
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    month_year = db.Column(db.String(7), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    is_paid = db.Column(db.Boolean, default=False)
    paid_date = db.Column(db.Date, nullable=True)

class MealRegis(db.Model):
    __tablename__ = 'meal_regis'
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey('student.id'), nullable=False)
    month_year = Column(String(7), nullable=False)  # YYYY-MM
    is_registered = Column(Boolean, default=True)

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        print("Đã tạo bảng")