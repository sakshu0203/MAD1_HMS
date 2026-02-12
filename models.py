from datetime import datetime, date, time
from extensions import db

#simple user table 
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    # Basic Information
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    # Role Information (admin/doctor/patient)
    role = db.Column(db.String(20), nullable=False)

    # extra  Details
    specialization = db.Column(db.String(120))     # Only for doctors
    phone = db.Column(db.String(20), index=True)
    age = db.Column(db.String(3))

    # Account status
    is_blacklisted = db.Column(db.Boolean, default=False, nullable=False)

    # record created time
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships - doctor side appointments
    appointments_as_doctor = db.relationship(
        "Appointment",
        foreign_keys="Appointment.doctor_id",
        back_populates="doctor",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    #relationship- patient side appointment
    appointments_as_patient = db.relationship(
        "Appointment",
        foreign_keys="Appointment.patient_id",
        back_populates="patient",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User {self.email} role={self.role}>"


#records between doctor and patient
class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)

    # Foreign keys
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    # Appointment details
    scheduled_at = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(30), default="scheduled", nullable=False)

    # Details
    reason = db.Column(db.String(255))
    notes = db.Column(db.Text)
    diagnosis = db.Column(db.Text)
    treatment = db.Column(db.Text)
    prescriptions = db.Column(db.Text)

    # Timings
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relation to fetch doctor and patient details 
    doctor = db.relationship(
        "User",
        foreign_keys=[doctor_id],
        back_populates="appointments_as_doctor",
    )
    patient = db.relationship(
        "User",
        foreign_keys=[patient_id],
        back_populates="appointments_as_patient",
    )

    def __repr__(self) -> str:
        return f"<Appointment doctor={self.doctor_id} patient={self.patient_id} at={self.scheduled_at}>"


#checks doctor availibilty
class Availability(db.Model):
    __tablename__ = "availability"

    id = db.Column(db.Integer, primary_key=True)

    # Foreign key
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    # Availability Data
    date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    is_available = db.Column(db.Boolean, default=True, nullable=False)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationship
    doctor = db.relationship("User", foreign_keys=[doctor_id])

    def __repr__(self) -> str:
        return (
            f"<Availability doctor={self.doctor_id} "
            f"date={self.date} {self.start_time}-{self.end_time}>"
        )
