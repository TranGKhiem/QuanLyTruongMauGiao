from flask import render_template, request, redirect, flash
from flask_sqlalchemy import record_queries

import dao
from app import app, login
from flask_login import login_user, logout_user, current_user, login_required
from models import User, UserRole, Health, Rules, MealRegis
from datetime import datetime

login.login_view = 'login_my_user'

#============= Danh sách lớp ==================
@app.route("/")
@login_required
def index():
    kw = request.args.get('kw', '').strip()
    students_list = dao.get_all_students(current_user, kw=kw)
    max_students = dao.get_max_students()
    current_count = dao.count_students_by_user(current_user.id) if current_user.role == UserRole.USER else len(students_list)
    return render_template("index.html",
                           kw=kw,
                           students=students_list,
                           max_students=max_students,
                           current_count=current_count)


@app.route("/add-student", methods=['POST'])
@login_required
def add_student_route():
    if current_user.role != UserRole.USER:
        return redirect("/")

    max_students = dao.get_max_students()
    current_count = dao.count_students_by_user(current_user.id)
    if current_count >= max_students:
        flash(f"Lớp đã đạt sĩ số tối đa ({max_students} học sinh), không thể thêm mới!", "danger")
        return redirect("/")

    name = request.form.get('name')
    dob = request.form.get('dob')
    gender = request.form.get('gender')
    parent_name = request.form.get('parent_name')
    phone = request.form.get('phone')

    dao.add_student(
        name=name,
        dob=dob,
        gender=gender,
        parent_name=parent_name,
        phone=phone,
        user_id=current_user.id,
        classroom_id=current_user.classroom_id
    )

    return redirect("/")


@app.route("/delete-student/<int:student_id>")
@login_required
def delete_student_route(student_id):
    dao.delete_student(student_id)
    return redirect("/")

#============= login ==================
@app.route("/login", methods=["GET","POST"])
def login_my_user():
    err_msg = None
    if request.method.__eq__("POST"):
        user = request.form.get("username")
        password = request.form.get("password")

        u = dao.auth_user(username=user, password=password)

        if u:
            login_user(u)
            return redirect("/")
        else:
            err_msg = "Tài khoản hoặc mật khẩu chưa đúng!"

    return render_template("login.html", err_msg=err_msg)

@login.user_loader
def load_user(user_id):
    return dao.get_user_by_id(user_id)

#============= Logout ==================
@app.route("/logout")
def logout():
    logout_user()
    return redirect("/login")

#============= Register ==================
@app.route("/register", methods=['GET', 'POST'])
@login_required
def register():
    if current_user.role != UserRole.ADMIN:
        return redirect("/")

    err_msg = request.args.get('err_msg')
    success_msg = request.args.get('success_msg')

    if request.method == 'POST':
        err_msg = None
        success_msg = None

        name = request.form.get('name', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        role_str = request.form.get('role', 'USER')
        classroom_id_raw = request.form.get('classroom_id', '').strip()

        if not name or not username or not password:
            err_msg = "Vui lòng nhập đầy đủ họ tên, tài khoản và mật khẩu!"
        elif password != confirm_password:
            err_msg = "Mật khẩu xác nhận không khớp!"
        elif dao.get_user_by_username(username):
            err_msg = f"Tên đăng nhập '{username}' đã tồn tại!"
        else:
            role = UserRole.ADMIN if role_str == 'ADMIN' else UserRole.USER
            classroom_id = None

            if role == UserRole.USER:
                try:
                    classroom_id = int(classroom_id_raw)
                except ValueError:
                    err_msg = "Vui lòng chọn lớp phụ trách cho giáo viên!"

            if not err_msg:
                dao.add_user(
                    name=name,
                    username=username,
                    password=password,
                    role=role,
                    classroom_id=classroom_id
                )
                success_msg = f"Đã cấp tài khoản '{username}' thành công!"

    return render_template("register.html",
                           classrooms=dao.get_available_classrooms(),
                           all_classrooms=dao.get_all_classrooms(),
                           users=dao.get_all_users(),
                           err_msg=err_msg,
                           success_msg=success_msg)

@app.route("/add-classroom", methods=['POST'])
@login_required
def add_classroom_route():
    if current_user.role != UserRole.ADMIN:
        return redirect("/")

    class_name = request.form.get('classroom_name', '').strip()
    if not class_name:
        return redirect("/register?err_msg=Tên lớp không được để trống!")
    if len(class_name) > 20:
        return redirect("/register?err_msg=Tên lớp tối đa 20 ký tự!")
    if dao.get_classroom_by_name(class_name):
        return redirect(f"/register?err_msg=Lớp '{class_name}' đã tồn tại!")

    dao.add_classroom(class_name)
    return redirect(f"/register?success_msg=Đã thêm lớp '{class_name}' thành công!")

@app.route("/delete-classroom/<int:classroom_id>", methods=['POST'])
@login_required
def delete_classroom_route(classroom_id):
    if current_user.role != UserRole.ADMIN:
        return redirect("/")

    ok, msg = dao.delete_classroom(classroom_id)
    if ok:
        return redirect(f"/register?success_msg={msg}")
    return redirect(f"/register?err_msg={msg}")

#============= Sức khỏe ==================
@app.route("/health")
@login_required
def health():
    today_str = datetime.now().strftime("%Y-%m-%d")
    selected_date = request.args.get('date') or today_str
    students_list = dao.get_all_students(current_user)

    records = Health.query.filter(Health.record_date == selected_date).all()
    health_data = {}
    if selected_date:
        for r in records:
            health_data[r.student_id] = r

    return render_template("health.html",
                           students=students_list,
                           selected_date=selected_date,
                           today_str=today_str,
                           health_data=health_data,
                           fever_threshold=dao.get_rules().fever_threshold)


@app.route('/save-all-health', methods=['POST'])
@login_required
def save_all_health():
    if current_user.role != UserRole.USER:
        return redirect("/health")
    today_str = datetime.now().strftime("%Y-%m-%d")
    record_date = request.form.get('record_date')

    if record_date != today_str:
        return redirect(f"/health?date={record_date}" if record_date else "/health")

    student_ids = request.form.getlist('student_id[]')
    weights = request.form.getlist('weight[]')
    temperatures = request.form.getlist('temperature[]')

    dao.add_health_record(student_ids, record_date, weights, temperatures)
    return redirect(f'/health?date={record_date}' if record_date else '/health')  # Chuyển hướng lại về trang sức khỏe

#============= Học phí ==================
@app.route("/fee")
@login_required
def fee():
    current_month_year = datetime.now().strftime("%Y-%m")
    selected_month_year = request.args.get('month_year') or current_month_year
    year, month = selected_month_year.split("-")

    fee_list = dao.get_fee_list(int(month), int(year), current_user)
    rule = dao.get_rules(selected_month_year)

    return render_template("fee.html",
                           fee_list=fee_list,
                           current_month_year=current_month_year,
                           selected_month_year=selected_month_year,
                           tuition_fee=rule.tuition_fee,
                           meal_fee=rule.meal_fee)

@app.route("/toggle-meal", methods=['POST'])
@login_required
def toggle_meal():
    student_id = request.form.get('student_id')
    month_year = request.form.get('month_year')
    current_month_year = datetime.now().strftime("%Y-%m")

    # Chặn sửa đổi nếu là tháng cũ
    if month_year < current_month_year:
        return redirect(f"/fee?month_year={month_year}")

    is_registered = True if request.form.get('is_registered') else False
    dao.update_meal_registration(student_id, month_year, is_registered)

    return redirect(f"/fee?month_year={month_year}")

@app.route("/toggle-payment", methods=['POST'])
@login_required
def toggle_payment():
    student_id = int(request.form.get('student_id'))
    month_year = request.form.get('month_year')
    total_amount = float(request.form.get('total_amount', 0))
    is_paid = True if request.form.get('is_paid') else False

    dao.update_fee_payment(student_id, month_year, is_paid, total_amount)
    return redirect(f"/fee?month_year={month_year}")

#============= Báo cáo - Thống kê ==================
@app.route("/statistics")
@login_required
def statistics():
    if current_user.role != UserRole.ADMIN:
        return redirect("/")
    current_month_year = datetime.now().strftime("%Y-%m")
    selected_month_year = request.args.get('month_year') or current_month_year
    year, month = selected_month_year.split("-")

    gender_stats = dao.get_gender_stats(int(month), int(year))
    class_stats = dao.get_classroom_stats(int(month), int(year), current_user)
    max_students = dao.get_max_students()

    total_classrooms = len(class_stats)
    total_revenue = sum(c['revenue'] for c in class_stats)

    return render_template("statistics.html",
                           gender_stats=gender_stats,
                           class_stats=class_stats,
                           total_classrooms=total_classrooms,
                           total_revenue=total_revenue,
                           max_students=max_students,
                           selected_month_year=selected_month_year)

#============= Cài đặt quy định ==================
@app.route("/setting", methods=['GET', 'POST'])
@login_required
def setting():
    if current_user.role != UserRole.ADMIN:
        return redirect("/")

    if request.method == 'POST':
        try:
            tuition_fee = int(request.form.get('basic_tuition', 0))
            meal_fee = int(request.form.get('meal_fee', 0))
            max_students = int(request.form.get('max_students', 25))
            fever_threshold = float(request.form.get('fever_threshold', 37.5))

            if tuition_fee >= 0 and meal_fee >= 0 and (5 <= max_students <= 50) and (36.5 <= fever_threshold <= 40.0):
                dao.update_rules(tuition_fee, meal_fee, max_students, fever_threshold)
                return redirect("/setting")
        except ValueError:
            pass

    next_y, next_m = dao.get_next_month_str().split("-")

    return render_template("setting.html",
                           rules=dao.get_rules(),
                           next_month_label=f"{next_m}/{next_y}")

if __name__=="__main__":
    app.run(debug=True)