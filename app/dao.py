import hashlib
import calendar
from datetime import date
from models import Student, Health, User, UserRole, Classroom, Rules, FeePayment, MealRegis
from app import app, db
from sqlalchemy import func

# Tài khoản
def add_classroom(name):
    c = Classroom(name=name)
    db.session.add(c)
    db.session.commit()
    return c

def add_user(name, username, password, role=UserRole.USER, classroom_id=None):
    password = hashlib.md5(password.encode('utf-8')).hexdigest()
    u = User(name=name, username=username, password=password, role=role, classroom_id=classroom_id)
    db.session.add(u)
    db.session.commit()

def auth_user(username, password):
    password = hashlib.md5(password.encode('utf-8')).hexdigest()
    return User.query.filter(User.username.__eq__(username), User.password.__eq__(password)).first()

def get_user_by_id(id):
    return User.query.get(id)

# Xử lý tạo tài khoản và lớp
def get_user_by_username(username):
    return User.query.filter(User.username == username).first()

def get_all_users():
    return User.query.order_by(User.role.desc(), User.id.asc()).all()

def get_available_classrooms():
    # Chỉ lấy các lớp chưa có giáo viên phụ trách
    return Classroom.query.filter(~Classroom.teachers.any()).all()

def get_all_classrooms():
    return Classroom.query.order_by(Classroom.id.asc()).all()

def get_classroom_by_name(name):
    return Classroom.query.filter(func.lower(Classroom.name) == name.strip().lower()).first()

def delete_classroom(classroom_id):
    classroom = Classroom.query.get(classroom_id)
    if not classroom:
        return False, "Lớp học không tồn tại!"
    if classroom.teachers or classroom.students:
        return False, f"Không thể xóa lớp '{classroom.name}' vì đã có giáo viên hoặc học sinh!"

    db.session.delete(classroom)
    db.session.commit()
    return True, f"Đã xóa lớp '{classroom.name}' thành công!"

# Xử lý cài đặt
def get_next_month_str():
    today = date.today()
    if today.month == 12:
        return f"{today.year + 1}-01"
    return f"{today.year}-{str(today.month + 1).zfill(2)}"

def get_rules(month_year=None):
    rules = Rules.query.first()
    if not rules:
        default_rule = Rules(
            max_students=25,
            tuition_fee=1500000,
            fever_threshold=37.5,
            meal_fee=25000,
            effective_month='2000-01'
        )
        db.session.add(default_rule)
        db.session.commit()

    if month_year:
        rule = Rules.query.filter(Rules.effective_month <= month_year) \
            .order_by(Rules.effective_month.desc(), Rules.id.desc()).first()
        if rule:
            return rule
        return Rules.query.order_by(Rules.effective_month.asc(), Rules.id.asc()).first()

    return Rules.query.order_by(Rules.effective_month.desc(), Rules.id.desc()).first()

def update_rules(tuition_fee, meal_fee, max_students, fever_threshold):
    get_rules()
    next_month = get_next_month_str()

    rule = Rules.query.filter_by(effective_month=next_month).first()
    if rule:
        rule.max_students = max_students
        rule.tuition_fee = tuition_fee
        rule.fever_threshold = fever_threshold
        rule.meal_fee = meal_fee
    else:
        rule = Rules(
            max_students=max_students,
            tuition_fee=tuition_fee,
            fever_threshold=fever_threshold,
            meal_fee=meal_fee,
            effective_month = next_month
        )
        db.session.add(rule)

    db.session.commit()
    return rule

# Ds học sinh
def get_all_students(current_user, kw=Nonee):
    query = Student.query
    if current_user.role != UserRole.ADMIN:
        query = query.filter(Student.user_id == current_user.id)
    if kw:
        query = query.filter(Student.name.contains(kw.strip()))
    return query.all()

def get_max_students():
    return get_rules().max_students

def count_students_by_user(user_id):
    return Student.query.filter(Student.user_id == user_id).count()

def add_student(name, dob, gender, parent_name, phone, user_id, classroom_id=None):
    new_student = Student(
        name=name,
        dob=dob,
        gender=gender,
        parent_name=parent_name,
        phone=phone,
        user_id=user_id,
        classroom_id=classroom_id
    )

    db.session.add(new_student)
    db.session.commit()

def delete_student(student_id):
    student = Student.query.get(student_id)
    if not student:
        return

    Health.query.filter_by(student_id=student_id).delete()
    MealRegis.query.filter_by(student_id=student_id).delete()
    FeePayment.query.filter_by(student_id=student_id).delete()

    db.session.delete(student)
    db.session.commit()

# Xử lý sức khỏe
def add_health_record(student_id, record_date, weight, temperatures):
    fever_threshold = get_rules().fever_threshold
    for s_id, w, t in zip(student_id, weight, temperatures):
        if w.strip() and t.strip():
            weight_val = float(w)
            temperature_val = float(t)
            note_val = "Cảnh báo sốt" if temperature_val > fever_threshold else "Bình thường"

            existing_record = Health.query.filter(
                Health.student_id == int(s_id),
                Health.record_date == record_date
            ).first()

            if existing_record:
                existing_record.weight = weight_val
                existing_record.temperature = temperature_val
                existing_record.note = note_val
            else:
                record = Health(
                    student_id=int(s_id),
                    record_date=record_date,
                    weight=weight_val,
                    temperature=temperature_val,
                    note=note_val
                )
                db.session.add(record)
    db.session.commit()

# Xử lý học phí
def get_fee_list(month, year, current_user):
    month_str = f"{year}-{str(month).zfill(2)}"
    r = get_rules(month_str)
    tuition_fee = r.tuition_fee
    meal_fee = r.meal_fee

    if current_user.role == UserRole.ADMIN:
        students = Student.query.all()
    else:
        students = Student.query.filter(Student.user_id == current_user.id).all()

    fee_list = []

    for s in students:
        days_attended = Health.query.filter(
            Health.student_id == s.id,
            Health.record_date.startswith(month_str)
        ).count()

        meal_regis = MealRegis.query.filter_by(
            student_id=s.id,
            month_year=month_str
        ).first()
        is_registered = meal_regis.is_registered if meal_regis else False

        total_meal_fee = (days_attended * meal_fee) if is_registered else 0
        calculated_total = tuition_fee + total_meal_fee

        payment = FeePayment.query.filter_by(
            student_id=s.id,
            month_year=month_str
        ).first()
        is_paid = payment.is_paid if payment else False
        paid_date = payment.paid_date if (payment and payment.is_paid) else None

        total_fee = payment.total_amount if is_paid else calculated_total

        fee_list.append({
            'student_id': s.id,
            'name': s.name,
            'classroom': s.classroom.name,
            'days_attended': days_attended,
            'is_registered': is_registered,
            'tuition_fee': tuition_fee,
            'total_meal_fee': total_meal_fee,
            'total_fee': total_fee,
            'is_paid': is_paid,
            'paid_date': paid_date
        })
    return fee_list

def update_fee_payment(student_id, month_year, is_paid, total_amount):
    payment = FeePayment.query.filter_by(
        student_id=student_id,
        month_year=month_year
    ).first()

    paid_date_val = None
    if is_paid:
        today = date.today()
        year, month = map(int, month_year.split("-"))
        last_day = calendar.monthrange(year, month)[1]
        end_of_month = date(year, month, last_day)

        paid_date_val = end_of_month if today > end_of_month else today

    if payment:
        payment.is_paid = is_paid
        payment.total_amount = total_amount
        payment.paid_date = paid_date_val
    else:
        payment = FeePayment(
            student_id=student_id,
            month_year=month_year,
            is_paid=is_paid,
            total_amount=total_amount,
            paid_date=paid_date_val if is_paid else None
        )
        db.session.add(payment)

    db.session.commit()

def update_meal_registration(student_id, month_year, is_registered):
    reg = MealRegis.query.filter_by(
        student_id=student_id,
        month_year=month_year
    ).first()

    if reg:
        reg.is_registered = is_registered
    else:
        reg = MealRegis(
            student_id=student_id,
            month_year=month_year,
            is_registered=is_registered
        )
        db.session.add(reg)

    db.session.commit()

def get_gender_stats(month, year):
    month_str = f"{year}-{str(month).zfill(2)}"
    records = db.session.query(FeePayment, Student).join(
        Student, FeePayment.student_id == Student.id
    ).filter(
        FeePayment.month_year == month_str,
        FeePayment.is_paid == True
    ).all()

    total = len(records)
    male = 0
    female = 0
    for payment, s in records:
        if s.gender == 'Nam':
            male += 1
        elif s.gender == 'Nữ':
            female += 1

    return {
        'total_students': total,
        'total_male': male,
        'total_female': female,
        'male_percent': round((male / total) * 100, 1) if total > 0 else 0,
        'female_percent': round((female / total) * 100, 1) if total > 0 else 0
    }

def get_classroom_stats(month, year, current_user=None):
    month_str = f"{year}-{str(month).zfill(2)}"
    records = db.session.query(FeePayment, Student).join(
        Student, FeePayment.student_id == Student.id
    ).filter(
        FeePayment.month_year == month_str,
        FeePayment.is_paid == True
    ).all()

    stats_by_class = {}
    for payment, s in records:
        cid = s.classroom_id
        if cid not in stats_by_class:
            stats_by_class[cid] = {'male': 0, 'female': 0, 'revenue': 0}

        if s.gender == 'Nam':
            stats_by_class[cid]['male'] += 1
        elif s.gender == 'Nữ':
            stats_by_class[cid]['female'] += 1

        stats_by_class[cid]['revenue'] += payment.total_amount

    class_stats = []
    for c in Classroom.query.all():
        data = stats_by_class.get(c.id, {'male': 0, 'female': 0, 'revenue': 0})
        male_count = data['male']
        female_count = data['female']
        teacher_name = c.teachers[0].name if c.teachers else "Chưa phân công"

        class_stats.append({
            'classroom_id': c.id,
            'classroom_name': c.name,
            'teacher_name': teacher_name,
            'student_count': male_count + female_count,
            'male_count': male_count,
            'female_count': female_count,
            'revenue': data['revenue']
        })

    return class_stats

if __name__ == "__main__":
    with app.app_context():
        # Test tạo user
        # add_user(name="Quản Trị Viên", username="admin", password="123", role=UserRole.ADMIN)
        #
        # c1 = add_classroom(name="Mầm 1")
        # c2 = add_classroom(name="Chồi 1")
        #
        # add_user(name="Cô Lan", username="gv1", password="123", role=UserRole.USER, classroom_id=c1.id)
        # add_user(name="Cô Mai", username="gv2", password="123", role=UserRole.USER, classroom_id=c2.id)
        print("Tạo Thành Công")
