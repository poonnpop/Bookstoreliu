from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, current_user
from models import User, Customer, Product, Order
from app import db
import logging

debug_bp = Blueprint('debug', __name__)

@debug_bp.route('/auto-login')
def auto_login():
    """Auto-login as admin for development (REMOVE IN PRODUCTION)"""
    try:
        admin_user = User.query.filter_by(username='admin').first()
        
        if admin_user:
            login_user(admin_user)
            flash('Auto-logged in as admin (DEBUG MODE)', 'success')
            return redirect(url_for('reports.dashboard'))
        else:
            flash('Admin user not found', 'error')
            return redirect(url_for('auth.login'))
    except Exception as e:
        logging.error(f"Auto-login error: {e}")
        flash(f'Auto-login error: {str(e)}', 'error')
        return redirect(url_for('auth.login'))

@debug_bp.route('/session-info')
def session_info():
    """Display session and user information for debugging"""
    try:
        user_info = {
            'is_authenticated': current_user.is_authenticated,
            'username': current_user.username if current_user.is_authenticated else 'Anonymous',
            'user_id': current_user.id if current_user.is_authenticated else None,
            'role': current_user.role if current_user.is_authenticated else None
        }
        
        return render_template('debug/session_info.html', user_info=user_info)
    except Exception as e:
        logging.error(f"Error getting session info: {e}")
        return render_template('debug/session_info.html', user_info={'error': str(e)})

@debug_bp.route('/test-db')
def test_db():
    """Test database connectivity and show table counts"""
    try:
        counts = {
            'users': User.query.count(),
            'customers': Customer.query.count(),
            'products': Product.query.count(),
            'orders': Order.query.count()
        }
        
        return render_template('debug/db_test.html', counts=counts, error=None)
        
    except Exception as e:
        logging.error(f"Database test error: {e}")
        return render_template('debug/db_test.html', counts={}, error=str(e))

@debug_bp.route('/create-test-data')
def create_test_data():
    """Create test data for development"""
    try:
        from werkzeug.security import generate_password_hash
        from datetime import datetime, timedelta
        import random
        
        # Create test customers
        test_customers = [
            {
                'name': 'John Doe',
                'email': 'john@example.com',
                'phone': '555-0123',
                'address_line1': '123 Main St',
                'city': 'Anytown',
                'state': 'NY',
                'postal_code': '12345',
                'country': 'USA'
            },
            {
                'name': 'Jane Smith', 
                'email': 'jane@example.com',
                'phone': '555-0456',
                'address_line1': '456 Oak Ave',
                'city': 'Springfield',
                'state': 'CA',
                'postal_code': '67890',
                'country': 'USA'
            }
        ]
        
        for customer_data in test_customers:
            if not Customer.query.filter_by(email=customer_data['email']).first():
                customer = Customer(**customer_data)
                db.session.add(customer)
        
        # Create additional test products if they don't exist
        test_products = [
            {
                'name': 'Advanced Flask Development',
                'sku': 'BOOK-FL002', 
                'price': 39.99,
                'stock_quantity': 20,
                'category': 'Web Development',
                'author': 'Sarah Developer',
                'isbn': '978-0123456789'
            },
            {
                'name': 'Database Design Fundamentals',
                'sku': 'BOOK-DB001',
                'price': 34.99,
                'stock_quantity': 15,
                'category': 'Database',
                'author': 'Mike Data',
                'isbn': '978-0987654321'
            }
        ]
        
        for product_data in test_products:
            if not Product.query.filter_by(sku=product_data['sku']).first():
                product = Product(**product_data)
                db.session.add(product)
        
        db.session.commit()
        flash('Test data created successfully', 'success')
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error creating test data: {e}")
        flash(f'Error creating test data: {str(e)}', 'error')
    
    return redirect(url_for('debug.test_db'))

@debug_bp.route('/reset-database')
def reset_database():
    """Reset database - WARNING: This will delete all data!"""
    try:
        # This is a dangerous operation, only for development
        db.drop_all()
        db.create_all()
        
        # Recreate default admin user
        from werkzeug.security import generate_password_hash
        admin_user = User(
            username='admin',
            email='admin@bookstore.com',
            password_hash=generate_password_hash('admin123'),
            role='admin'
        )
        db.session.add(admin_user)
        db.session.commit()
        
        flash('Database reset successfully. Default admin user created.', 'success')
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error resetting database: {e}")
        flash(f'Error resetting database: {str(e)}', 'error')
    
    return redirect(url_for('debug.test_db'))
