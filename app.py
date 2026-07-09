import os
from flask import Flask, render_template, redirect, url_for, request, flash, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from application.models import db, Admin, Student, Company, PlacementDrive, Application


app = Flask(__name__)
app.config['SECRET_KEY'] = 'placement-portal-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///placement_portal.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024 

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'warning'


@login_manager.user_loader
def load_user(user_id):
    """Load user by composite id: 'role-id'."""
    try:
        role, uid = user_id.split('-', 1)
        uid = int(uid)
    except (ValueError, AttributeError):
        return None

    if role == 'admin':
        return Admin.query.get(uid)
    elif role == 'student':
        return Student.query.get(uid)
    elif role == 'company':
        return Company.query.get(uid)
    return None


def create_tables():
    """Create all tables and seed the admin user."""
    db.create_all()
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    if not Admin.query.first():
        admin = Admin(username='admin')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print("OK Admin user created (username: admin, password: admin123)")


@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif current_user.role == 'company':
            return redirect(url_for('company_dashboard'))
        elif current_user.role == 'student':
            return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))


@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        role = request.form.get('role')
        password = request.form.get('password')

        if role == 'admin':
            username = request.form.get('email')  # admin uses username field
            user = Admin.query.filter_by(username=username).first()
            if user and user.check_password(password):
                login_user(user)
                flash('Welcome, Admin!', 'success')
                return redirect(url_for('admin_dashboard'))
            else:
                flash('Invalid admin credentials.', 'danger')

        elif role == 'company':
            email = request.form.get('email')
            user = Company.query.filter_by(email=email).first()
            if not user:
                flash('Company not found. Please register first.', 'danger')
            elif not user.check_password(password):
                flash('Invalid password.', 'danger')
            elif not user.is_approved:
                flash('Your company registration is pending admin approval.', 'warning')
            elif not user.is_active:
                flash('Your company has been blacklisted. Contact admin.', 'danger')
            else:
                login_user(user)
                flash(f'Welcome, {user.name}!', 'success')
                return redirect(url_for('company_dashboard'))

        elif role == 'student':
            email = request.form.get('email')
            user = Student.query.filter_by(email=email).first()
            if not user:
                flash('Student not found. Please register first.', 'danger')
            elif not user.check_password(password):
                flash('Invalid password.', 'danger')
            elif not user.is_active:
                flash('Your account has been deactivated. Contact admin.', 'danger')
            else:
                login_user(user)
                flash(f'Welcome, {user.name}!', 'success')
                return redirect(url_for('student_dashboard'))
        else:
            flash('Please select a role.', 'warning')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        phone = request.form.get('phone', '').strip()
        branch = request.form.get('branch', '').strip()
        cgpa = request.form.get('cgpa', 0.0)

        if not name or not email or not password:
            flash('Name, email, and password are required.', 'danger')
            return render_template('register_student.html')

        if Student.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('register_student.html')

        try:
            cgpa = float(cgpa) if cgpa else 0.0
        except ValueError:
            cgpa = 0.0

        student = Student(name=name, email=email, phone=phone, branch=branch, cgpa=cgpa)
        student.set_password(password)
        db.session.add(student)
        db.session.commit()
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register_student.html')


@app.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        description = request.form.get('description', '').strip()
        website = request.form.get('website', '').strip()

        if not name or not email or not password:
            flash('Company name, email, and password are required.', 'danger')
            return render_template('register_company.html')

        if Company.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('register_company.html')

        company = Company(name=name, email=email, description=description, website=website)
        company.set_password(password)
        db.session.add(company)
        db.session.commit()
        flash('Registration submitted! Please wait for admin approval before logging in.', 'success')
        return redirect(url_for('login'))

    return render_template('register_company.html')





@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    total_students = Student.query.count()
    total_companies = Company.query.count()
    total_drives = PlacementDrive.query.count()
    total_applications = Application.query.count()
    pending_companies = Company.query.filter_by(is_approved=False, is_active=True).count()
    pending_drives = PlacementDrive.query.filter_by(status='pending').count()

    # Additional data for wireframe sections
    pending_companies_list = Company.query.filter_by(is_approved=False, is_active=True).order_by(Company.created_at.desc()).all()
    registered_companies = Company.query.filter_by(is_approved=True).order_by(Company.created_at.desc()).limit(5).all()
    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    pending_drives_list = PlacementDrive.query.filter_by(status='pending').order_by(PlacementDrive.created_at.desc()).all()
    ongoing_drives = PlacementDrive.query.filter_by(status='approved').order_by(PlacementDrive.created_at.desc()).all()
    recent_applications = Application.query.order_by(Application.applied_at.desc()).limit(5).all()

    return render_template('admin_dashboard.html',
                           total_students=total_students,
                           total_companies=total_companies,
                           total_drives=total_drives,
                           total_applications=total_applications,
                           pending_companies=pending_companies,
                           pending_drives=pending_drives,
                           pending_companies_list=pending_companies_list,
                           registered_companies=registered_companies,
                           recent_students=recent_students,
                           pending_drives_list=pending_drives_list,
                           ongoing_drives=ongoing_drives,
                           recent_applications=recent_applications)


@app.route('/admin/companies')
@login_required
def admin_companies():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    search = request.args.get('search', '').strip()
    if search:
        companies = Company.query.filter(Company.name.ilike(f'%{search}%')).all()
    else:
        companies = Company.query.order_by(Company.created_at.desc()).all()
    return render_template('admin_companies.html', companies=companies, search=search)


@app.route('/admin/company/<int:company_id>/approve', methods=['POST'])
@login_required
def admin_approve_company(company_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    company = Company.query.get_or_404(company_id)
    company.is_approved = True
    db.session.commit()
    flash(f'Company "{company.name}" has been approved.', 'success')
    return redirect(url_for('admin_companies'))


@app.route('/admin/company/<int:company_id>/reject', methods=['POST'])
@login_required
def admin_reject_company(company_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    company = Company.query.get_or_404(company_id)
    company.is_approved = False
    db.session.commit()
    flash(f'Company "{company.name}" has been rejected.', 'warning')
    return redirect(url_for('admin_companies'))


@app.route('/admin/company/<int:company_id>/blacklist', methods=['POST'])
@login_required
def admin_blacklist_company(company_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    company = Company.query.get_or_404(company_id)
    company.is_active = not company.is_active
    db.session.commit()
    status = 'reactivated' if company.is_active else 'blacklisted'
    flash(f'Company "{company.name}" has been {status}.', 'info')
    return redirect(url_for('admin_companies'))


@app.route('/admin/students')
@login_required
def admin_students():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    search = request.args.get('search', '').strip()
    if search:
        students = Student.query.filter(
            db.or_(
                Student.name.ilike(f'%{search}%'),
                Student.email.ilike(f'%{search}%'),
                Student.phone.ilike(f'%{search}%')
            )
        ).all()
    else:
        students = Student.query.order_by(Student.created_at.desc()).all()
    return render_template('admin_students.html', students=students, search=search)


@app.route('/admin/student/<int:student_id>/blacklist', methods=['POST'])
@login_required
def admin_blacklist_student(student_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    student = Student.query.get_or_404(student_id)
    student.is_active = not student.is_active
    db.session.commit()
    status = 'reactivated' if student.is_active else 'deactivated'
    flash(f'Student "{student.name}" has been {status}.', 'info')
    return redirect(url_for('admin_students'))


@app.route('/admin/student/<int:student_id>/profile')
@login_required
def admin_student_profile(student_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    student = Student.query.get_or_404(student_id)
    applications = Application.query.filter_by(student_id=student.id).order_by(
        Application.applied_at.desc()
    ).all()
    return render_template('admin_student_profile.html', student=student, applications=applications)


@app.route('/admin/drives')
@login_required
def admin_drives():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drives = PlacementDrive.query.order_by(PlacementDrive.created_at.desc()).all()
    return render_template('admin_drives.html', drives=drives)


@app.route('/admin/drive/<int:drive_id>/approve', methods=['POST'])
@login_required
def admin_approve_drive(drive_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    drive.status = 'approved'
    db.session.commit()
    flash(f'Drive "{drive.title}" has been approved.', 'success')
    return redirect(url_for('admin_drives'))


@app.route('/admin/drive/<int:drive_id>/reject', methods=['POST'])
@login_required
def admin_reject_drive(drive_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    drive.status = 'rejected'
    db.session.commit()
    flash(f'Drive "{drive.title}" has been rejected.', 'warning')
    return redirect(url_for('admin_drives'))


@app.route('/admin/drive/<int:drive_id>/close', methods=['POST'])
@login_required
def admin_close_drive(drive_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    drive.status = 'closed'
    db.session.commit()
    flash(f'Drive "{drive.title}" has been marked as complete.', 'info')
    return redirect(url_for('admin_drives'))


@app.route('/admin/drive/<int:drive_id>')
@login_required
def admin_drive_detail(drive_id):
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    applications = Application.query.filter_by(drive_id=drive.id).order_by(
        Application.applied_at.desc()
    ).all()
    return render_template('admin_drive_detail.html', drive=drive, applications=applications)


@app.route('/admin/applications')
@login_required
def admin_applications():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    applications = Application.query.order_by(Application.applied_at.desc()).all()
    return render_template('admin_applications.html', applications=applications)


@app.route('/admin/placement-history')
@login_required
def admin_placement_history():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    # Show all selected/rejected/shortlisted applications as history
    history = Application.query.filter(
        Application.status.in_(['selected', 'rejected', 'shortlisted'])
    ).order_by(Application.applied_at.desc()).all()
    return render_template('admin_placement_history.html', history=history)


@app.route('/company/dashboard')
@login_required
def company_dashboard():
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drives = PlacementDrive.query.filter_by(company_id=current_user.id).all()
    total_drives = len(drives)
    total_applicants = sum(len(d.applications) for d in drives)
    active_drives = sum(1 for d in drives if d.status == 'approved')
    return render_template('company_dashboard.html',
                           drives=drives,
                           total_drives=total_drives,
                           total_applicants=total_applicants,
                           active_drives=active_drives)


@app.route('/company/drives')
@login_required
def company_drives():
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drives = PlacementDrive.query.filter_by(company_id=current_user.id).order_by(
        PlacementDrive.created_at.desc()
    ).all()
    return render_template('company_drives.html', drives=drives)


@app.route('/company/drive/create', methods=['GET', 'POST'])
@login_required
def company_create_drive():
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    if not current_user.is_approved:
        flash('Your company must be approved before creating drives.', 'warning')
        return redirect(url_for('company_dashboard'))

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        job_title = request.form.get('job_title', '').strip()
        description = request.form.get('description', '').strip()
        eligibility_criteria = request.form.get('eligibility_criteria', '').strip()
        min_cgpa = request.form.get('min_cgpa', 0.0)
        salary_package = request.form.get('salary_package', '').strip()
        location = request.form.get('location', '').strip()
        last_date = request.form.get('last_date', '').strip()

        if not title:
            flash('Drive title is required.', 'danger')
            return render_template('company_drive_form.html', drive=None)

        try:
            min_cgpa = float(min_cgpa) if min_cgpa else 0.0
        except ValueError:
            min_cgpa = 0.0

        from datetime import datetime as dt
        parsed_date = None
        if last_date:
            try:
                parsed_date = dt.strptime(last_date, '%Y-%m-%d').date()
            except ValueError:
                parsed_date = None

        drive = PlacementDrive(
            company_id=current_user.id,
            title=title,
            job_title=job_title,
            description=description,
            eligibility_criteria=eligibility_criteria,
            min_cgpa=min_cgpa,
            salary_package=salary_package,
            location=location,
            last_date=parsed_date,
            status='pending'
        )
        db.session.add(drive)
        db.session.commit()
        flash('Placement drive created! It will be visible after admin approval.', 'success')
        return redirect(url_for('company_drives'))

    return render_template('company_drive_form.html', drive=None)


@app.route('/company/drive/<int:drive_id>/edit', methods=['GET', 'POST'])
@login_required
def company_edit_drive(drive_id):
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    if drive.company_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company_drives'))

    if request.method == 'POST':
        drive.title = request.form.get('title', '').strip()
        drive.job_title = request.form.get('job_title', '').strip()
        drive.description = request.form.get('description', '').strip()
        drive.eligibility_criteria = request.form.get('eligibility_criteria', '').strip()
        drive.salary_package = request.form.get('salary_package', '').strip()
        drive.location = request.form.get('location', '').strip()

        min_cgpa = request.form.get('min_cgpa', 0.0)
        try:
            drive.min_cgpa = float(min_cgpa) if min_cgpa else 0.0
        except ValueError:
            drive.min_cgpa = 0.0

        last_date = request.form.get('last_date', '').strip()
        from datetime import datetime as dt
        if last_date:
            try:
                drive.last_date = dt.strptime(last_date, '%Y-%m-%d').date()
            except ValueError:
                pass

        db.session.commit()
        flash('Drive updated successfully.', 'success')
        return redirect(url_for('company_drives'))

    return render_template('company_drive_form.html', drive=drive)


@app.route('/company/drive/<int:drive_id>/delete', methods=['POST'])
@login_required
def company_delete_drive(drive_id):
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    if drive.company_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company_drives'))
    # Delete associated applications first
    Application.query.filter_by(drive_id=drive.id).delete()
    db.session.delete(drive)
    db.session.commit()
    flash('Drive deleted successfully.', 'info')
    return redirect(url_for('company_drives'))


@app.route('/company/drive/<int:drive_id>/close', methods=['POST'])
@login_required
def company_close_drive(drive_id):
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    if drive.company_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company_drives'))
    drive.status = 'closed'
    db.session.commit()
    flash('Drive closed successfully.', 'info')
    return redirect(url_for('company_drives'))


@app.route('/company/drive/<int:drive_id>/applicants')
@login_required
def company_applicants(drive_id):
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    if drive.company_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company_drives'))
    applications = Application.query.filter_by(drive_id=drive.id).all()
    return render_template('company_applicants.html', drive=drive, applications=applications)


@app.route('/company/application/<int:app_id>/update', methods=['POST'])
@login_required
def company_update_application(app_id):
    if current_user.role != 'company':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    application = Application.query.get_or_404(app_id)
    # Verify the drive belongs to this company
    if application.drive.company_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company_drives'))

    new_status = request.form.get('status')
    interview_type = request.form.get('interview_type', '').strip()
    remark = request.form.get('remark', '').strip()
    if new_status in ['shortlisted', 'selected', 'rejected']:
        application.status = new_status
        if interview_type:
            application.interview_type = interview_type
        if remark:
            application.remark = remark
        db.session.commit()
        flash(f'Application status updated to {new_status}.', 'success')
    else:
        flash('Invalid status.', 'danger')
    return redirect(url_for('company_applicants', drive_id=application.drive_id))



@app.route('/student/dashboard')
@login_required
def student_dashboard():
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    total_applications = Application.query.filter_by(student_id=current_user.id).count()
    selected_count = Application.query.filter_by(student_id=current_user.id, status='selected').count()
    pending_count = Application.query.filter_by(student_id=current_user.id, status='applied').count()

  
    applied_drives = Application.query.filter_by(student_id=current_user.id).order_by(
        Application.applied_at.desc()
    ).limit(5).all()


    current_drives = PlacementDrive.query.filter_by(status='approved').join(Company).filter(
        Company.is_active == True
    ).order_by(PlacementDrive.created_at.desc()).limit(5).all()

    return render_template('student_dashboard.html',
                           total_applications=total_applications,
                           selected_count=selected_count,
                           pending_count=pending_count,
                           applied_drives=applied_drives,
                           current_drives=current_drives)


@app.route('/student/profile', methods=['GET', 'POST'])
@login_required
def student_profile():
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        current_user.name = request.form.get('name', '').strip() or current_user.name
        current_user.phone = request.form.get('phone', '').strip()
        current_user.branch = request.form.get('branch', '').strip()

        cgpa = request.form.get('cgpa', 0.0)
        try:
            current_user.cgpa = float(cgpa) if cgpa else current_user.cgpa
        except ValueError:
            pass

        # Handle resume upload
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename:
                filename = secure_filename(file.filename)
                # Prefix with student id to avoid collisions
                filename = f"student_{current_user.id}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                current_user.resume_path = os.path.join('uploads', filename)
                flash('Resume uploaded successfully.', 'success')

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('student_profile'))

    return render_template('student_profile.html')


@app.route('/student/drives')
@login_required
def student_drives():
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    # Show only approved drives from active companies
    drives = PlacementDrive.query.filter_by(status='approved').join(Company).filter(
        Company.is_active == True
    ).order_by(PlacementDrive.created_at.desc()).all()
    # Get list of drive IDs the student already applied to
    applied_drive_ids = [a.drive_id for a in Application.query.filter_by(student_id=current_user.id).all()]
    return render_template('student_drives.html', drives=drives, applied_drive_ids=applied_drive_ids)


@app.route('/student/apply/<int:drive_id>', methods=['POST'])
@login_required
def student_apply(drive_id):
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    if not current_user.is_active:
        flash('Your account is deactivated.', 'danger')
        return redirect(url_for('student_drives'))

    drive = PlacementDrive.query.get_or_404(drive_id)
    if drive.status != 'approved':
        flash('This drive is not accepting applications.', 'warning')
        return redirect(url_for('student_drives'))

    # Check if CGPA meets minimum requirement
    student_cgpa = current_user.cgpa or 0.0
    if student_cgpa < drive.min_cgpa:
        flash(f'Your CGPA ({student_cgpa}) does not meet the minimum requirement ({drive.min_cgpa}).', 'danger')
        return redirect(url_for('student_drives'))

    # Check for duplicate application
    existing = Application.query.filter_by(student_id=current_user.id, drive_id=drive_id).first()
    if existing:
        flash('You have already applied to this drive.', 'warning')
        return redirect(url_for('student_drives'))

    application = Application(student_id=current_user.id, drive_id=drive_id, status='applied')
    db.session.add(application)
    db.session.commit()
    flash(f'Successfully applied to "{drive.title}"!', 'success')
    return redirect(url_for('student_applications'))


@app.route('/student/applications')
@login_required
def student_applications():
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    applications = Application.query.filter_by(student_id=current_user.id).order_by(
        Application.applied_at.desc()
    ).all()
    return render_template('student_applications.html', applications=applications)


@app.route('/student/drive/<int:drive_id>')
@login_required
def student_drive_detail(drive_id):
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get_or_404(drive_id)
    if drive.status != 'approved':
        flash('This drive is not available.', 'warning')
        return redirect(url_for('student_drives'))
    already_applied = Application.query.filter_by(
        student_id=current_user.id, drive_id=drive_id
    ).first() is not None
    return render_template('student_drive_detail.html', drive=drive, already_applied=already_applied)


@app.route('/student/companies')
@login_required
def student_companies():
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    companies = Company.query.filter_by(is_approved=True, is_active=True).order_by(Company.name).all()
    return render_template('student_companies.html', companies=companies)


@app.route('/student/company/<int:company_id>')
@login_required
def student_company_detail(company_id):
    if current_user.role != 'student':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    company = Company.query.get_or_404(company_id)
    if not company.is_approved or not company.is_active:
        flash('Company not available.', 'warning')
        return redirect(url_for('student_companies'))
    drives = PlacementDrive.query.filter_by(
        company_id=company.id, status='approved'
    ).order_by(PlacementDrive.created_at.desc()).all()
    return render_template('student_company_detail.html', company=company, drives=drives)


if __name__ == '__main__':
    with app.app_context():
        create_tables()
    app.run(debug=True)
