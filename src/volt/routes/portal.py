"""Department portal routes, isolated from the robot application bootstrap."""

from __future__ import annotations

import hmac
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from ..repositories.portal_repository import PortalRepository


def _verify_user_password(stored_password: str, supplied_password: str) -> tuple[bool, bool]:
    """Accept a legacy plaintext password once and request its hash upgrade."""
    if not stored_password.startswith(('scrypt:', 'pbkdf2:', 'argon2:')):
        return hmac.compare_digest(stored_password, supplied_password), True
    try:
        return check_password_hash(stored_password, supplied_password), False
    except (TypeError, ValueError):
        return hmac.compare_digest(stored_password, supplied_password), True


def create_portal_blueprint(
    repository: PortalRepository,
    base_dir: Path,
    allowed_upload_extensions: set[str],
) -> Blueprint:
    portal = Blueprint('portal', __name__)

    def announcements():
        try:
            return repository.active_announcements()
        except sqlite3.Error:
            return []

    def login_required(roles: set[str] | None = None):
        if 'user_code' not in session or (roles and session.get('user_role') not in roles):
            return redirect(url_for('.portal_login'))
        return None

    @portal.route('/department-portal')
    def department_portal():
        return render_template('department_portal.html', announcements=announcements())

    @portal.route('/portal-courses')
    def portal_courses():
        return render_template('portal_courses.html', materials=repository.materials_by_year())

    @portal.route('/portal-faculty')
    def portal_faculty():
        return render_template('portal_faculty.html', doctors=repository.doctors())

    @portal.route('/portal-login', methods=['GET', 'POST'])
    def portal_login():
        if request.method == 'POST':
            code = request.form.get('code', '').strip()
            password = request.form.get('password', '').strip()
            role = request.form.get('role', '')
            user = repository.find_user(code, role)
            valid = False
            if user:
                valid, upgrade_hash = _verify_user_password(user['password'], password)
                if valid and upgrade_hash:
                    repository.update_password(user['code'], generate_password_hash(password))
            if user and valid:
                session['user_code'] = user['code']
                session['user_name'] = user['name']
                session['user_role'] = user['role']
                return redirect(url_for('.portal_dashboard'))
            flash('❌ بيانات الدخول غير صحيحة، تأكد من الكود، كلمة المرور والفئة', 'error')
        return render_template('portal_login.html')

    @portal.route('/portal-dashboard')
    def portal_dashboard():
        denied = login_required()
        if denied:
            return denied
        context = repository.dashboard_data(session['user_code'], session['user_role'])
        if not context:
            session.clear()
            flash('❌ الحساب لم يعد متاحاً.', 'error')
            return redirect(url_for('.portal_login'))
        return render_template(
            'portal_dashboard.html', role=session['user_role'], announcements=announcements(), **context
        )

    @portal.route('/portal-add-announcement', methods=['POST'])
    def portal_add_announcement():
        denied = login_required({'doctor', 'admin'})
        if denied:
            return denied
        content = request.form.get('content', '').strip()
        if content:
            repository.add_announcement(
                content, session['user_code'], session.get('user_name', ''), request.form.get('expiry_datetime', '').strip()
            )
            flash('✅ تم نشر الإعلان بنجاح وتحديد فترة الصلاحية!', 'success')
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-add-course-material', methods=['POST'])
    def portal_add_course_material():
        denied = login_required({'admin'})
        if denied:
            return denied
        year = request.form.get('year')
        title = request.form.get('title', '').strip()
        material_type = request.form.get('mat_type')
        path_or_link = request.form.get('link_url', '').strip() if material_type == 'link' else ''
        if material_type != 'link':
            upload = request.files.get('material_file')
            if upload and upload.filename:
                safe_name = secure_filename(upload.filename)
                extension = os.path.splitext(safe_name)[1].lower()
                if not safe_name or extension not in allowed_upload_extensions:
                    flash('❌ نوع الملف غير مسموح. ارفع PDF أو صورة فقط.', 'error')
                    return redirect(url_for('.portal_dashboard'))
                upload_dir = base_dir / 'static' / 'uploads'
                upload_dir.mkdir(exist_ok=True)
                stored_name = f'{uuid4().hex}{extension}'
                upload.save(upload_dir / stored_name)
                path_or_link = f'/static/uploads/{stored_name}'
        if title and path_or_link:
            repository.add_material(year, title, material_type, path_or_link)
            flash('✅ تم إضافة ورفع المقرر الدراسي بنجاح!', 'success')
        else:
            flash('❌ فشل إضافة المقرر، تأكد من تعبئة كافة الحقول أو اختيار الملف.', 'error')
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-delete-course-material/<int:mat_id>', methods=['POST'])
    def portal_delete_course_material(mat_id: int):
        denied = login_required({'admin'})
        if denied:
            return denied
        material = repository.delete_material(mat_id)
        if material and material['type'] == 'file' and material['link'].startswith('/static/uploads/'):
            path = base_dir / 'static' / 'uploads' / os.path.basename(material['link'])
            if path.is_file():
                path.unlink()
        flash('✅ تم مسح وحذف الملف الدراسي بنجاح.', 'success')
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-edit-announcement/<int:ann_id>', methods=['POST'])
    def portal_edit_announcement(ann_id: int):
        denied = login_required({'doctor', 'admin'})
        if denied:
            return denied
        changed = repository.update_announcement(
            ann_id, request.form.get('content', '').strip(), request.form.get('expiry_datetime', '').strip(),
            session['user_code'], is_admin=session['user_role'] == 'admin',
        )
        flash(
            '✅ تم تعديل الإعلان بواسطة مدير النظام.' if changed and session['user_role'] == 'admin'
            else '✅ تم تعديل إعلانك بنجاح.' if changed else '❌ خطأ: ليس لديك صلاحية لتعديل هذا الإعلان.',
            'success' if changed else 'error',
        )
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-delete-announcement/<int:ann_id>', methods=['POST'])
    def portal_delete_announcement(ann_id: int):
        denied = login_required({'doctor', 'admin'})
        if denied:
            return denied
        deleted = repository.delete_announcement(ann_id, session['user_code'], session['user_role'] == 'admin')
        flash(
            '✅ تم حذف الإعلان بواسطة مدير النظام.' if deleted and session['user_role'] == 'admin'
            else '✅ تم حذف الإعلان بنجاح.' if deleted else '❌ خطأ: لا تملك الصلاحية لحذف هذا الإعلان.',
            'success' if deleted else 'error',
        )
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-add-grade', methods=['POST'])
    def portal_add_grade():
        denied = login_required({'admin'})
        if denied:
            return denied

        def positive_int(value, default=0):
            try:
                value = int(value)
                return value if value >= 0 else default
            except (TypeError, ValueError):
                return default

        student_code, subject = request.form.get('student_code', '').strip(), request.form.get('subject', '').strip()
        if not student_code or not subject:
            flash('❌ يرجى التأكد من إدخال كود الطالب واسم المادة بشكل صحيح.', 'error')
            return redirect(url_for('.portal_dashboard'))
        grade = {
            'term': positive_int(request.form.get('term', 0)), 'term_total': positive_int(request.form.get('term_total', 100), 100),
            'midterm': positive_int(request.form.get('midterm', 0)), 'midterm_total': positive_int(request.form.get('midterm_total', 100), 100),
            'final': positive_int(request.form.get('final', 0)), 'final_total': positive_int(request.form.get('final_total', 100), 100),
        }
        if repository.save_grade(student_code, subject, grade):
            flash(f'✅ تم إضافة/تحديث درجات مادة "{subject}" للطالب "{student_code}" بنجاح!', 'success')
        else:
            flash('❌ كود الطالب غير صحيح أو أنه ليس مسجلاً كطالب.', 'error')
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-import-excel', methods=['POST'])
    def portal_import_excel():
        denied = login_required({'admin'})
        if denied:
            return denied
        upload = request.files.get('excel_file')
        role_type = request.form.get('role_type')
        if upload and upload.filename:
            try:
                import pandas as pd
                dataframe = pd.read_csv(upload) if upload.filename.lower().endswith('.csv') else pd.read_excel(upload)
                repository.import_users(dataframe.to_dict('records'), role_type, generate_password_hash)
                flash('✅ تم استيراد ودمج البيانات بنجاح!', 'success')
            except Exception as error:
                flash(f'❌ حدث خطأ أثناء معالجة شيت الإكسيل: {error}', 'error')
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-delete-user/<string:user_code>', methods=['POST'])
    def portal_delete_user(user_code: str):
        denied = login_required({'admin'})
        if denied:
            return denied
        repository.delete_user(user_code)
        flash(f'✅ تم مسح الكود {user_code} نهائياً.', 'success')
        return redirect(url_for('.portal_dashboard'))

    @portal.route('/portal-logout')
    def portal_logout():
        session.clear()
        return redirect(url_for('.department_portal'))

    return portal
