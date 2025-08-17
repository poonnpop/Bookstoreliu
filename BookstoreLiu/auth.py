from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from models import User
from app import db
import logging

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # Redirect if already logged in
    if current_user.is_authenticated:
        return redirect(url_for('reports.dashboard'))
        
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            remember = bool(request.form.get('remember'))
            
            if not username or not password:
                flash('Username and password are required', 'error')
                return render_template('login.html')
            
            user = User.query.filter_by(username=username).first()
            
            if user and user.is_active and check_password_hash(user.password_hash, password):
                login_user(user, remember=remember)
                next_page = request.args.get('next')
                if next_page:
                    return redirect(next_page)
                flash(f'Welcome back, {user.username}!', 'success')
                return redirect(url_for('reports.dashboard'))
            else:
                flash('Invalid username or password', 'error')
                
        except Exception as e:
            logging.error(f"Login error: {e}")
            flash('Login error occurred. Please try again.', 'error')
    
    return render_template('login.html')

@auth_bp.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    # Only admin users can register new users
    if current_user.role != 'admin':
        flash('Access denied: Admin privileges required', 'error')
        return redirect(url_for('reports.dashboard'))
    
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            confirm_password = request.form.get('confirm_password', '')
            role = request.form.get('role', 'staff')
            
            # Validation
            if not username or not email or not password:
                flash('All fields are required', 'error')
                return render_template('auth/register.html')
            
            if password != confirm_password:
                flash('Passwords do not match', 'error')
                return render_template('auth/register.html')
            
            if len(password) < 6:
                flash('Password must be at least 6 characters long', 'error')
                return render_template('auth/register.html')
            
            # Check if username already exists
            if User.query.filter_by(username=username).first():
                flash('Username already exists', 'error')
                return render_template('auth/register.html')
            
            # Check if email already exists
            if User.query.filter_by(email=email).first():
                flash('Email already exists', 'error')
                return render_template('auth/register.html')
            
            # Create new user
            new_user = User(
                username=username,
                email=email,
                password_hash=generate_password_hash(password),
                role=role if role in ['admin', 'staff'] else 'staff'
            )
            
            db.session.add(new_user)
            db.session.commit()
            
            flash(f'User {username} created successfully', 'success')
            return redirect(url_for('auth.users'))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error creating user: {e}")
            flash(f'Error creating user: {str(e)}', 'error')
    
    return render_template('auth/register.html')

@auth_bp.route('/users')
@login_required
def users():
    if current_user.role != 'admin':
        flash('Access denied: Admin privileges required', 'error')
        return redirect(url_for('reports.dashboard'))
    
    try:
        users = User.query.order_by(User.username).all()
        return render_template('auth/users.html', users=users)
    except Exception as e:
        logging.error(f"Error loading users: {e}")
        flash(f'Error loading users: {str(e)}', 'error')
        return redirect(url_for('reports.dashboard'))

@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        try:
            current_password = request.form.get('current_password', '')
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            if not current_password or not new_password or not confirm_password:
                flash('All fields are required', 'error')
                return render_template('auth/change_password.html')
            
            if not check_password_hash(current_user.password_hash, current_password):
                flash('Current password is incorrect', 'error')
                return render_template('auth/change_password.html')
            
            if new_password != confirm_password:
                flash('New passwords do not match', 'error')
                return render_template('auth/change_password.html')
                
            if len(new_password) < 6:
                flash('Password must be at least 6 characters long', 'error')
                return render_template('auth/change_password.html')
            
            current_user.password_hash = generate_password_hash(new_password)
            db.session.commit()
            
            flash('Password changed successfully', 'success')
            return redirect(url_for('reports.dashboard'))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error changing password: {e}")
            flash(f'Error changing password: {str(e)}', 'error')
    
    return render_template('auth/change_password.html')

@auth_bp.route('/users/<int:user_id>/toggle-status', methods=['POST'])
@login_required
def toggle_user_status(user_id):
    if current_user.role != 'admin':
        flash('Access denied: Admin privileges required', 'error')
        return redirect(url_for('auth.users'))
    
    if current_user.id == user_id:
        flash('You cannot deactivate your own account', 'error')
        return redirect(url_for('auth.users'))
    
    try:
        user = User.query.get_or_404(user_id)
        user.is_active = not user.is_active
        db.session.commit()
        
        status = 'activated' if user.is_active else 'deactivated'
        flash(f'User {user.username} has been {status}', 'success')
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error updating user status: {e}")
        flash(f'Error updating user status: {str(e)}', 'error')
    
    return redirect(url_for('auth.users'))
