
# basic core utilities 
import os
from functools import wraps
import smtplib 

# handling time and date 
from datetime import datetime, timedelta, date, time

# email utilities
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# flask framework
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

# database 
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from extensions import db

# security
from werkzeug.security import check_password_hash, generate_password_hash

# my app setup 
app = Flask(__name__)
base_dir = os.path.abspath(os.path.dirname(__file__))
instance_path = os.path.join(base_dir, "instance")
os.makedirs(instance_path, exist_ok=True)

app.config["APP_SECRET"] = os.environ.get("APP_SECRET", "devlopment of hms secret")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(instance_path, 'hms.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.jinja_env.trim_blocks = True
app.jinja_env.lstrip_blocks = True

# mail configuration
app.config["MAIL_ENABLED"] = os.environ.get("MAIL_ENABLED", "false").lower() == "true"
app.config["MAIL_SERVER"] = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"] = int(os.environ.get("MAIL_PORT", "587"))
app.config["MAIL_USE_TLS"] = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
app.config["MAIL_USERNAME"] = os.environ.get("MAIL_USERNAME", "")
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD", "")
app.config["MAIL_FROM"] = os.environ.get("MAIL_FROM", app.config["MAIL_USERNAME"])
app.secret_key = app.config["APP_SECRET"]
db.init_app(app)

#class definations to specify roles
class Role:
    ADMIN = "admin"
    DOCTOR = "doctor"
    PATIENT = "patient"

    ALL = (ADMIN, DOCTOR, PATIENT)

#class defination for the appointmnet status 
class AppointmentStatus:
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

    ALL = (SCHEDULED, COMPLETED, CANCELLED)


from models import Appointment, Availability, User  # noqa: E402  (import after db is defined)

#role function defining 
def role_login(role: str | None = None):
    def role_checker(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")
            current_role = session.get("role")
            if not user_id:
                flash("you have to sign in for accesing this page.", "warning")
                return redirect(url_for("login"))
            if role and current_role != role:
                flash("You'r role doesn't have  permission to access this section.", "danger")
                return redirect(url_for(f"{current_role}_dashboard"))
            return view_func(*args, **kwargs)

        return wrapped

    return role_checker


def go_back_to_default(default_view: str = "admin_dashboard"):
    # send the user back to where they come from 
    target = request.referrer
    if target:
        return redirect(target)
    return redirect(url_for(default_view))

#This function takes login information of doctor 

def doctor_login_information(doc_email: str, doc_name: str, password: str) -> bool:
    """Sends login details to  doctor and  returns true on success otherwise  return false """
    if not app.config["MAIL_ENABLED"] or not app.config["MAIL_USERNAME"]:
        return False

    try:
        msg = MIMEMultipart()
        msg["From"] = app.config["MAIL_FROM"]
        msg["To"] = doc_email
        msg["Subject"] = "Your account details for the portal"

        body = f"""
hello Dr. {doc_name},

Your profile is added in the Hospital Management System.

Your login details  are:
Email: {doc_email}
Password: {password}

you can access your log in here : {request.host_url}login
(Select your role as  Doctor)

Please update your password after signing just for the safety purpose.

Best wishes from Admin
"""
        msg.attach(MIMEText(body, "plain"))

        server = smtplib.SMTP(app.config["MAIL_SERVER"], app.config["MAIL_PORT"])
        if app.config["MAIL_USE_TLS"]:
            server.starttls()
        server.login(app.config["MAIL_USERNAME"], app.config["MAIL_PASSWORD"])
        server.send_message(msg)
        server.quit()
        return True
    except Exception as error:
        app.logger.error(f"email sending is failed: {error}")
        return False

# This function involves admin login details 
def create_admin():
    admin_email = os.environ.get("ADMIN_EMAIL", "sakshi.chavan23@gmail.com")
    admin_name = os.environ.get("ADMIN_NAME", "Sakshi Chavan")
    admin_password = os.environ.get("ADMIN_PASSWORD", "Sakshichavan@23")

    admin = User.query.filter_by(role=Role.ADMIN).first()
    if not admin:
        new_admin = User(
            name=admin_name,
            email=admin_email,
            role=Role.ADMIN,
            specialization=None,
            is_blacklisted=False,
        )
        new_admin.password_hash = generate_password_hash(admin_password)
        db.session.add(new_admin)
        db.session.commit()
        app.logger.info("Admin account created succesfully  %s", admin_email)

with app.app_context():
    db.create_all()
    create_admin()
# redirect home function 
@app.route("/")
def redirect_home():
    user_role = session.get("role")
    if user_role is None:
        return redirect(url_for("login"))
    return redirect(url_for(f'{user_role}_dashboard'))

# This function involes patient registration the patient is refered as user
@app.route("/register", methods=["GET", "POST"])
def user_registration():
    if request.method == "POST":
        u_name = request.form.get("name", "").strip()
        u_email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        u_age = request.form.get("age", "").strip()
        contact_number = request.form.get("phone", "").strip()

        if not all([u_name, u_email, password, confirm_password]):
            flash("please fill out all the required fileds.", "danger")
        elif password != confirm_password:
            flash("conform password is nto matching with enterd password.", "danger")
        elif User.query.filter_by(email=u_email).first():
            flash("This email Address already exists .", "danger")
        else:
            patient = User(
                name=u_name,
                email=u_email,
                role=Role.PATIENT,
                specialization=None,
                age=u_age or None,
                phone=contact_number or None,
                is_blacklisted=False,
            )
            patient.password_hash = generate_password_hash(password)
            db.session.add(patient)
            db.session.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))

    return render_template("register.html")
#login defination

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")
        role = request.form.get("role")

        if role not in Role.ALL:
            flash("Please choose a correct role.", "danger")
            return render_template("login.html")

        user = User.query.filter_by(email=email, role=role).first()
        if not user or not check_password_hash(user.password_hash, password):
            flash("Invalid credentials.", "danger")
            return render_template("login.html")

        if user.is_blacklisted:
            flash("This  account is restricted . contact the administrator.", "danger")
            return render_template("login.html")

        session["user_id"] = user.id
        session["role"] = user.role
        session["name"] = user.name
        flash(f"Welcome back, {user.name}!", "success")
        return redirect(url_for(f"{role}_dashboard"))

    return render_template("login.html")

#logout defination
@app.route("/logout")
def logout():
    session.clear()
    flash("logout successful.", "info")
    return redirect(url_for("login"))

# admin panal creation
@app.route("/admin/dashboard")
@role_login(Role.ADMIN)
def admin_dashboard():
    doctor_query = request.args.get("doctor_query", "").strip()
    specialization_query = request.args.get("specialization_filter", "").strip()
    patient_query = request.args.get("patient_query", "").strip()

    doctor_count = User.query.filter_by(role=Role.DOCTOR).count()
    patient_count = User.query.filter_by(role=Role.PATIENT).count()
    appointment_count = Appointment.query.count()

    doctor_search = User.query.filter_by(role=Role.DOCTOR)
    if doctor_query:
        doctor_search = doctor_search.filter(
            or_(
                User.name.ilike(f"%{doctor_query}%"),
                User.email.ilike(f"%{doctor_query}%"),
            )
        )
    if specialization_query:
        doctor_search = doctor_search.filter(User.specialization.ilike(f"%{specialization_query}%"))
    doctors = doctor_search.order_by(User.created_at.desc()).all()

    patient_search = User.query.filter_by(role=Role.PATIENT)
    if patient_query:
        search_pattern = f"%{patient_query}%"
        patient_filters = [
            User.name.ilike(search_pattern),
            User.email.ilike(search_pattern),
            User.phone.ilike(search_pattern),
        ]
        if patient_query.isdigit():
            patient_filters.append(User.id == int(patient_query))
        patient_search = patient_search.filter(or_(*patient_filters))
    patients = patient_search.order_by(User.created_at.desc()).limit(25).all()

    now = datetime.utcnow()
    upcoming_appointments = (
        Appointment.query.filter(Appointment.scheduled_at >= now)
        .order_by(Appointment.scheduled_at.asc())
        .options(joinedload(Appointment.doctor), joinedload(Appointment.patient))
        .limit(5)
        .all()
    )
    past_appointments = (
        Appointment.query.filter(Appointment.scheduled_at < now)
        .order_by(Appointment.scheduled_at.desc())
        .options(joinedload(Appointment.doctor), joinedload(Appointment.patient))
        .limit(5)
        .all()
    )

    return render_template(
        "admin_dashboard.html",
        doctor_count=doctor_count,
        patient_count=patient_count,
        appointment_count=appointment_count,
        doctors=doctors,
        patients=patients,
        doctor_query=doctor_query,
        specialization_filter=specialization_query,
        patient_query=patient_query,
        upcoming_appointments=upcoming_appointments,
        past_appointments=past_appointments,
    )

# funtion to add doctor 
@app.route("/admin/doctors/new", methods=["GET", "POST"])
@role_login(Role.ADMIN)
def add_doctor():
    if request.method == "POST":
        doc_name = request.form.get("name", "").strip()
        doc_email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")
        specialization = request.form.get("specialization", "").strip()
        contact_number = request.form.get("phone_no", "").strip()
        send_email = request.form.get("send_email") == "1"

        if not all([doc_name, doc_email, password]):
            flash("Please fill out all the requird feilds.", "danger")
        elif User.query.filter_by(email=doc_email).first():
            flash("This email address already exists.", "danger")
        else:
            doctor = User(
                name=doc_name,
                email=doc_email,
                role=Role.DOCTOR,
                specialization=specialization or "General",
                phone=contact_number or None,
                is_blacklisted=False,
            )
            doctor.password_hash = generate_password_hash(password)
            db.session.add(doctor)
            db.session.commit()

            email_sent = False
            if send_email:
                email_sent = doctor_login_information(doc_email, doc_name, password)
                if email_sent:
                    flash("Doctor  is added successfully. Login credentials  will sent to you via email.", "success")
                else:
                    flash("Doctor is added successfully but Failed to send email check email or place credentials manually.", "warning")
            else:
                flash("Doctor added successfully. Credentials are in the database.", "success")

            return redirect(url_for("admin_dashboard"))

    return render_template("doctor_form.html", doctor=None, is_edit=False, mail_enabled=app.config["MAIL_ENABLED"])

# function to edit doctor information
@app.route("/admin/doctors/<int:doctor_id>/edit", methods=["GET", "POST"])
@role_login(Role.ADMIN)
def edit_doctor(doctor_id: int):
    doctor = User.query.filter_by(id=doctor_id, role=Role.DOCTOR).first_or_404()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")
        specialization = request.form.get("specialization", "").strip()
        phone = request.form.get("phone", "").strip()

        if not all([name, email]):
            flash("Name and email are required.", "danger")
        else:
            email_conflict = User.query.filter(User.email == email, User.id != doctor.id).first()
            if email_conflict:
                flash("Another account already uses that email address.", "danger")
            else:
                doctor.name = name
                doctor.email = email
                doctor.specialization = specialization or "General"
                doctor.phone = phone or None
                if password:
                    doctor.password_hash = generate_password_hash(password)

                db.session.commit()
                flash("Doctor profile updated.", "success")
                return redirect(url_for("admin_dashboard"))

    return render_template("doctor_form.html", doctor=doctor, is_edit=True, mail_enabled=app.config["MAIL_ENABLED"])

# function defination to switch blacklist status 
@app.route("/admin/users/<int:user_id>/update_blacklist", methods=["POST"])
@role_login(Role.ADMIN)
def update_blacklist(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.role == Role.ADMIN:
        flash("Admin accounts cannot be blacklisted.", "warning")
        return go_back_to_default()

    user.is_blacklisted = not user.is_blacklisted
    db.session.commit()
    state = "blacklisted" if user.is_blacklisted else "removed from the blacklist"
    flash(f"{user.name} has been {state}.", "success")
    return go_back_to_default()

# function to remove user from the system
@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@role_login(Role.ADMIN)
def remove_user(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.role == Role.ADMIN:
        flash("you cannot delete admin accounts from the system.", "danger")
        return go_back_to_default()

    has_related_records = user.appointments_as_doctor.count() or user.appointments_as_patient.count()
    if has_related_records:
        flash(
            "Cannot delete user because existing appointment records are associated with this account . use blacklis option.",
        )
        return go_back_to_default()

    db.session.delete(user)
    db.session.commit()
    flash(f"{user.name} profile is deleted succesfully.", "success")
    return go_back_to_default()

# This part shows the doctor's dashboard and loads the appointments for the selected day or week.
@app.route("/doctor/dashboard")
@role_login(Role.DOCTOR)
def doctor_dashboard():
    doctor_id = session.get("user_id")
    view_type = request.args.get("view", "daily").lower()
    selected_date = request.args.get("date", "")

    now = datetime.utcnow()
    query = Appointment.query.filter_by(doctor_id=doctor_id).options(
        joinedload(Appointment.patient),
    )

    if view_type == "weekly":
        if selected_date:
            try:
                start_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
            except ValueError:
                start_date = now.date()
        else:
            start_date = now.date()
        
        end_date = start_date + timedelta(days=6)
        end_datetime = datetime.combine(end_date, datetime.max.time())
        
        query = query.filter(
            Appointment.scheduled_at >= datetime.combine(start_date, datetime.min.time()),
            Appointment.scheduled_at <= end_datetime,
        ).order_by(Appointment.scheduled_at.asc())
    else:
        if selected_date:
            try:
                filter_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
            except ValueError:
                filter_date = now.date()
        else:
            filter_date = now.date()
        
        start_datetime = datetime.combine(filter_date, datetime.min.time())
        end_datetime = datetime.combine(filter_date, datetime.max.time())
        query = query.filter(
            Appointment.scheduled_at >= start_datetime,
            Appointment.scheduled_at <= end_datetime,
        ).order_by(Appointment.scheduled_at.asc())

    appointments = query.all()
    
    today_appointments = (
        Appointment.query.filter_by(doctor_id=doctor_id)
        .filter(
            Appointment.scheduled_at >= datetime.combine(now.date(), datetime.min.time()),
            Appointment.scheduled_at < datetime.combine(now.date() + timedelta(days=1), datetime.min.time()),
        )
        .count()
    )

    return render_template(
        "doctor_dashboard.html",
        appointments=appointments,
        view_type=view_type,
        date_filter=selected_date or now.strftime("%Y-%m-%d"),
        today_appointments=today_appointments,
    )

#This  function shows details of appointments.
@app.route("/doctor/appointments/<int:appointment_id>")
@role_login(Role.DOCTOR)
def doctor_appointment_detail(appointment_id: int):
    doctor_id = session.get("user_id")
    appointment = (
        Appointment.query.filter_by(id=appointment_id, doctor_id=doctor_id)
        .options(joinedload(Appointment.patient))
        .first_or_404()
    )
    return render_template("doctor_appointment_detail.html", appointment=appointment)


@app.route("/doctor/appointments/<int:appointment_id>/update", methods=["POST"])
@role_login(Role.DOCTOR)
def doctor_update_appointment(appointment_id: int):
    doctor_id = session.get("user_id")
    appointment = Appointment.query.filter_by(id=appointment_id, doctor_id=doctor_id).first_or_404()

    status = request.form.get("status", "").strip()
    diagnosis = request.form.get("diagnosis", "").strip()
    treatment = request.form.get("treatment", "").strip()
    prescriptions = request.form.get("prescriptions", "").strip()
    notes = request.form.get("notes", "").strip()

    if status in AppointmentStatus.ALL:
        appointment.status = status
    appointment.diagnosis = diagnosis or None
    appointment.treatment = treatment or None
    appointment.prescriptions = prescriptions or None
    appointment.notes = notes or appointment.notes
    appointment.updated_at = datetime.utcnow()

    db.session.commit()
    flash("Appointment updated successfully.", "success")
    return redirect(url_for("doctor_appointment_detail", appointment_id=appointment_id))

#This function loads list of patients
@app.route("/doctor/patients")
@role_login(Role.DOCTOR)
def doctor_patients_list():
    doctor_id = session.get("user_id")
    search_query = request.args.get("search", "").strip()

    query = User.query.filter_by(role=Role.PATIENT, is_blacklisted=False)

    if search_query:
        search_pattern = f"%{search_query}%"
        query = query.filter(
            or_(
                User.name.ilike(search_pattern),
                User.email.ilike(search_pattern),
                User.phone.ilike(search_pattern),
            )
        )

    patients = query.order_by(User.name).all()

    return render_template("doctor_patients_list.html", patients=patients, search_query=search_query)

#This funtion is used to show history of patient
@app.route("/doctor/patients/<int:patient_id>/history")
@role_login(Role.DOCTOR)
def doctor_patient_history(patient_id: int):
    doctor_id = session.get("user_id")
    patient = User.query.filter_by(id=patient_id, role=Role.PATIENT).first_or_404()

    appointments = (
        Appointment.query.filter_by(doctor_id=doctor_id, patient_id=patient_id)
        .order_by(Appointment.scheduled_at.desc())
        .all()
    )

    return render_template("doctor_patient_history.html", patient=patient, appointments=appointments)

#This function checks the avalibility of doctor
@app.route("/doctor/availability")
@role_login(Role.DOCTOR)
def doctor_availability():
    doctor_id = session.get("user_id")
    today = date.today()
    end_date = today + timedelta(days=7)

    availability = (
        Availability.query.filter_by(doctor_id=doctor_id)
        .filter(Availability.date >= today, Availability.date <= end_date)
        .order_by(Availability.date.asc(), Availability.start_time.asc())
        .all()
    )

    availability_dict = {(a.date, a.start_time, a.end_time): a for a in availability}

    return render_template(
        "doctor_availability.html",
        availability=availability,
        availability_dict=availability_dict,
        today=today,
        end_date=end_date,
    )


@app.route("/doctor/availability/update", methods=["POST"])
@role_login(Role.DOCTOR)
def doctor_update_availability():
    doctor_id = session.get("user_id")
    availability_date_str = request.form.get("date", "").strip()
    start_time_str = request.form.get("start_time", "").strip()
    end_time_str = request.form.get("end_time", "").strip()
    is_available = request.form.get("is_available") == "1"

    try:
        availability_date = datetime.strptime(availability_date_str, "%Y-%m-%d").date()
        start_time = datetime.strptime(start_time_str, "%H:%M").time()
        end_time = datetime.strptime(end_time_str, "%H:%M").time()
    except ValueError:
        flash("Invalid date or time format.", "danger")
        return redirect(url_for("doctor_availability"))

    if availability_date < date.today() or availability_date > date.today() + timedelta(days=7):
        flash("Availability can only be set for the next 7 days.", "danger")
        return redirect(url_for("doctor_availability"))

    existing = Availability.query.filter_by(
        doctor_id=doctor_id,
        date=availability_date,
        start_time=start_time,
        end_time=end_time,
    ).first()

    if existing:
        if not is_available:
            db.session.delete(existing)
        else:
            existing.is_available = True
    else:
        if is_available:
            new_availability = Availability(
                doctor_id=doctor_id,
                date=availability_date,
                start_time=start_time,
                end_time=end_time,
                is_available=True,
            )
            db.session.add(new_availability)

    db.session.commit()
    flash("Availability updated successfully.", "success")
    return redirect(url_for("doctor_availability"))


@app.route("/patient/dashboard")
@role_login(Role.PATIENT)
def patient_dashboard():
    doctor_list = (
        User.query.filter_by(role=Role.DOCTOR, is_blacklisted=False)
        .order_by(User.name)
        .all()
    )
    return render_template("patient_dashboard.html", doctors=doctor_list)

#This function shows list of doctoers to the patient
@app.route('/patient/doctors')
@role_login(Role.PATIENT)
def patient_doctors():
    query = request.args.get('q', '').strip()
    specialization = request.args.get('specialization', '').strip()

    doctors = User.query.filter_by(role=Role.DOCTOR, is_blacklisted=False)
    if query:
        q = f"%{query}%"
        doctors = doctors.filter(or_(User.name.ilike(q), User.email.ilike(q)))
    if specialization:
        doctors = doctors.filter(User.specialization.ilike(f"%{specialization}%"))

    doctors = doctors.order_by(User.name).all()
    return render_template('patient_doctors.html', doctors=doctors, query=query, specialization=specialization)

#This function shows details of doctor
@app.route('/patient/doctors/<int:doctor_id>')
@role_login(Role.PATIENT)
def patient_doctor_detail(doctor_id: int):
    doctor = User.query.filter_by(id=doctor_id, role=Role.DOCTOR, is_blacklisted=False).first_or_404()
    # show availability for next 7 days
    today = date.today()
    end_date = today + timedelta(days=7)
    availability = (
        Availability.query.filter_by(doctor_id=doctor.id, is_available=True)
        .filter(Availability.date >= today, Availability.date <= end_date)
        .order_by(Availability.date.asc(), Availability.start_time.asc())
        .all()
    )
    return render_template('doctor_detail.html', doctor=doctor, availability=availability, today=today, end_date=end_date)


@app.route('/patient/appointments/book', methods=['POST'])
@role_login(Role.PATIENT)
def patient_book_appointment():
    patient_id = session.get('user_id')
    doctor_id = request.form.get('doctor_id')
    date_str = request.form.get('date')
    time_str = request.form.get('time')
    reason = request.form.get('reason', '').strip()

    if not (doctor_id and date_str and time_str):
        flash('Missing booking information.', 'danger')
        return go_back_to_default('patient_doctors')

    try:
        scheduled_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        scheduled_time = datetime.strptime(time_str, '%H:%M').time()
        scheduled_dt = datetime.combine(scheduled_date, scheduled_time)
    except ValueError:
        flash('Invalid date or time format.', 'danger')
        return go_back_to_default('patient_doctors')

    doctor = User.query.filter_by(id=int(doctor_id), role=Role.DOCTOR, is_blacklisted=False).first_or_404()

    # check if avalibity exists or not 
    avail = Availability.query.filter_by(
        doctor_id=doctor.id,
        date=scheduled_date,
        start_time=scheduled_time,
        is_available=True,
    ).first()

    if not avail:
        flash('Selected slot is not available. Please choose another time.', 'danger')
        return redirect(url_for('patient_doctor_detail', doctor_id=doctor.id))

    # check that another appointments exists
    conflict = Appointment.query.filter_by(doctor_id=doctor.id, scheduled_at=scheduled_dt).filter(Appointment.status != AppointmentStatus.CANCELLED).first()
    if conflict:
        flash('Doctor already has an appointment at that time.', 'danger')
        return redirect(url_for('patient_doctor_detail', doctor_id=doctor.id))

    patient_conflict = Appointment.query.filter_by(patient_id=patient_id, scheduled_at=scheduled_dt).filter(Appointment.status != AppointmentStatus.CANCELLED).first()
    if patient_conflict:
        flash('You already have an appointment at that time.', 'danger')
        return redirect(url_for('patient_doctor_detail', doctor_id=doctor.id))

    appt = Appointment(
        doctor_id=doctor.id,
        patient_id=patient_id,
        scheduled_at=scheduled_dt,
        reason=reason or None,
    )
    db.session.add(appt)
    # mark  as taken
    try:
        avail.is_available = False
        db.session.add(avail)
    except Exception:
        pass
    db.session.commit()
    flash('Appointment is  booked successfully.', 'success')
    return redirect(url_for('patient_appointments'))

#This function shows list of appointment 
@app.route('/patient/appointments')
@role_login(Role.PATIENT)
def patient_appointments():
    patient_id = session.get('user_id')
    scope = request.args.get('scope', 'upcoming').lower()
    now = datetime.utcnow()
    query = Appointment.query.filter_by(patient_id=patient_id).options(joinedload(Appointment.doctor))
    if scope == 'past':
        appointments = query.filter(Appointment.scheduled_at < now).order_by(Appointment.scheduled_at.desc()).all()
    else:
        appointments = query.filter(Appointment.scheduled_at >= now).order_by(Appointment.scheduled_at.asc()).all()

    return render_template('patient_appointments.html', appointments=appointments, scope=scope)

#function to show rescheduled appointments
@app.route('/patient/appointments/<int:appointment_id>/reschedule', methods=['POST'])
@role_login(Role.PATIENT)
def patient_reschedule_appointment(appointment_id: int):
    patient_id = session.get('user_id')
    appt = Appointment.query.filter_by(id=appointment_id, patient_id=patient_id).first_or_404()
    new_date = request.form.get('new_date')
    new_time = request.form.get('new_time')

    try:
        nd = datetime.strptime(new_date, '%Y-%m-%d').date()
        nt = datetime.strptime(new_time, '%H:%M').time()
        new_dt = datetime.combine(nd, nt)
    except Exception:
        flash('Invalid date/time for reschedule.', 'danger')
        return go_back_to_default('patient_appointments')

    # check availability 
    new_avail = Availability.query.filter_by(doctor_id=appt.doctor_id, date=nd, start_time=nt, is_available=True).first()
    if not new_avail:
        flash(' new slot is not available.', 'danger')
        return go_back_to_default('patient_appointments')

    conflict = Appointment.query.filter_by(doctor_id=appt.doctor_id, scheduled_at=new_dt).filter(Appointment.status != AppointmentStatus.CANCELLED).first()
    if conflict:
        flash('Doctoris not available for this selected time.', 'danger')
        return go_back_to_default('patient_appointments')

    # free the old availability if present
    try:
        old_dt = appt.scheduled_at
        old_avail = Availability.query.filter_by(
            doctor_id=appt.doctor_id,
            date=old_dt.date(),
            start_time=old_dt.time(),
        ).first()
        if old_avail:
            old_avail.is_available = True
            db.session.add(old_avail)
    except Exception:
        pass

    # new availability
    try:
        new_avail.is_available = False
        db.session.add(new_avail)
    except Exception:
        pass

    appt.scheduled_at = new_dt
    db.session.commit()
    flash('Appointment rescheduled successfully.', 'success')
    return redirect(url_for('patient_appointments'))

#function to cancel appointments
@app.route('/patient/appointments/<int:appointment_id>/cancel', methods=['POST'])
@role_login(Role.PATIENT)
def patient_cancel_appointment(appointment_id: int):
    patient_id = session.get('user_id')
    appt = Appointment.query.filter_by(id=appointment_id, patient_id=patient_id).first_or_404()
    appt.status = AppointmentStatus.CANCELLED
    # free availability slot if present
    try:
        dt = appt.scheduled_at
        avail = Availability.query.filter_by(doctor_id=appt.doctor_id, date=dt.date(), start_time=dt.time()).first()
        if avail:
            avail.is_available = True
            db.session.add(avail)
    except Exception:
        pass

    db.session.commit()
    flash('Appointment  is cancelled succesfully.', 'info')
    return redirect(url_for('patient_appointments'))

#shows patient profile
@app.route('/patient/profile', methods=['GET', 'POST'])
@role_login(Role.PATIENT)
def patient_profile():
    user = User.query.filter_by(id=session.get('user_id'), role=Role.PATIENT).first_or_404()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        age = request.form.get('age', '').strip()
        password = request.form.get('password', '')

        if not name:
            flash('Name is required.', 'danger')
        else:
            user.name = name
            user.phone = phone or None
            user.age = age or None
            if password:
                user.password_hash = generate_password_hash(password)
            db.session.commit()
            session['name'] = user.name
            flash('Profile updated.', 'success')
            return redirect(url_for('patient_profile'))

    return render_template('patient_profile.html', user=user)

@app.route("/admin/appointments")
@role_login(Role.ADMIN)
def admin_appointments():
    scope = request.args.get("scope", "upcoming").lower()
    status_filter = request.args.get("status", "").strip().lower()
    doctor_id = request.args.get("doctor_id", "").strip()
    patient_id = request.args.get("patient_id", "").strip()

    query = Appointment.query.options(
        joinedload(Appointment.doctor),
        joinedload(Appointment.patient),
    )

    now = datetime.utcnow()
    if scope == "past":
        query = query.filter(Appointment.scheduled_at < now).order_by(Appointment.scheduled_at.desc())
    else:
        scope = "upcoming"
        query = query.filter(Appointment.scheduled_at >= now).order_by(Appointment.scheduled_at.asc())

    if status_filter in AppointmentStatus.ALL:
        query = query.filter(Appointment.status == status_filter)
    else:
        status_filter = ""

    if doctor_id.isdigit():
        query = query.filter(Appointment.doctor_id == int(doctor_id))
    if patient_id.isdigit():
        query = query.filter(Appointment.patient_id == int(patient_id))

    appointments = query.all()

    return render_template(
        "admin_appointments.html",
        appointments=appointments,
        scope=scope,
        status_filter=status_filter,
        doctor_id=doctor_id,
        patient_id=patient_id,
        statuses=AppointmentStatus.ALL,
    )
@app.route('/admin/patients/<int:patient_id>/history')
@role_login(Role.ADMIN)
def admin_patient_history(patient_id: int):
    patient = User.query.filter_by(id=patient_id, role=Role.PATIENT).first_or_404()
    appointments = (
        Appointment.query.filter_by(patient_id=patient_id)
        .order_by(Appointment.scheduled_at.desc())
        .all()
    )
    return render_template('doctor_patient_history.html', patient=patient, appointments=appointments, back_url=url_for('admin_dashboard'), back_label='Back to Admin')


if __name__ == "__main__":
    app.run(debug=True)
