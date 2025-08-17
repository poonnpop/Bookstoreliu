import os
import logging
from flask import Flask, render_template, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")
app.config['SESSION_COOKIE_SECURE'] = False  # Allow HTTP for development
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour
app.config['REMEMBER_COOKIE_SECURE'] = False
app.config['REMEMBER_COOKIE_HTTPONLY'] = True
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configure the database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///bookstore.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'

@login_manager.user_loader
def load_user(user_id):
    try:
        from models import User
        return User.query.get(int(user_id))
    except Exception as e:
        logging.error(f"Error loading user {user_id}: {e}")
        return None

# Main dashboard route - redirect to reports dashboard
@app.route('/')
def dashboard():
    return redirect(url_for('reports.dashboard'))

@app.route('/test-login')
def test_login():
    return render_template('login_test.html')

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500

def create_default_data():
    """Create default admin user and sample data if none exists"""
    try:
        from models import User, Product, Customer
        from werkzeug.security import generate_password_hash
        
        # Create default admin user if none exists
        if not User.query.filter_by(username='admin').first():
            admin_user = User(
                username='admin',
                email='admin@bookstore.com',
                password_hash=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(admin_user)
            logging.info("Default admin user created: username='admin', password='admin123'")
        
        # Create some sample products if none exist
        if not Product.query.first():
            sample_products = [
                Product(name='The Great Gatsby', sku='BOOK001', price=12.99, stock_quantity=50, low_stock_threshold=10, category='Fiction', author='F. Scott Fitzgerald'),
                Product(name='To Kill a Mockingbird', sku='BOOK002', price=14.99, stock_quantity=30, low_stock_threshold=5, category='Fiction', author='Harper Lee'),
                Product(name='1984', sku='BOOK003', price=13.99, stock_quantity=25, low_stock_threshold=5, category='Fiction', author='George Orwell'),
                Product(name='Python Programming', sku='BOOK004', price=29.99, stock_quantity=15, low_stock_threshold=3, category='Programming', author='John Smith'),
            ]
            for product in sample_products:
                db.session.add(product)
            logging.info("Sample products created")
        
        db.session.commit()
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error creating default data: {e}")

def register_blueprints():
    """Register all blueprints"""
    try:
        from auth import auth_bp
        from orders import orders_bp
        from inventory import inventory_bp
        from shipping import shipping_bp
        from reports import reports_bp
        from debug_auth import debug_bp
        from customers import customers_bp
        
        app.register_blueprint(auth_bp, url_prefix='/auth')
        app.register_blueprint(orders_bp, url_prefix='/orders')
        app.register_blueprint(inventory_bp, url_prefix='/inventory')
        app.register_blueprint(shipping_bp, url_prefix='/shipping')
        app.register_blueprint(reports_bp, url_prefix='/reports')
        app.register_blueprint(debug_bp, url_prefix='/debug')
        app.register_blueprint(customers_bp, url_prefix='/customers')
        
        logging.info("All blueprints registered successfully")
        
    except Exception as e:
        logging.error(f"Error registering blueprints: {e}")
        raise

# Initialize the application
def init_app():
    """Initialize the application"""
    try:
        with app.app_context():
            # Import models to ensure they're registered
            import models
            
            # Create all tables
            db.create_all()
            logging.info("Database tables created successfully")
            
            # Create default data
            create_default_data()
            
            # Register blueprints
            register_blueprints()
            
            logging.info("Application initialized successfully")
            
    except Exception as e:
        logging.error(f"Error initializing application: {e}")
        raise

# Initialize on import
init_app()
