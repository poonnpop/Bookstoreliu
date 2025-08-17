# BookflowAdmin - Flask Bookstore Management System

## Overview

BookflowAdmin is a comprehensive Flask-based web application designed for managing bookstore operations. The system provides complete management capabilities for inventory, orders, customers, and shipping operations. It's built as a multi-module Flask application with a focus on ease of use and comprehensive business functionality.

The application serves as a complete business management solution for bookstores, offering features like intelligent data parsing (allowing users to paste customer information that gets automatically parsed), bulk import/export capabilities, reporting dashboards, and shipping label generation.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Architecture
- **Framework**: Flask with modular blueprint structure
- **Database ORM**: SQLAlchemy with declarative base model design
- **Authentication**: Flask-Login for session management with role-based access
- **Session Management**: Secure session configuration with proxy fix for deployment environments
- **Modular Design**: Separate blueprints for each functional area (auth, customers, inventory, orders, reports, shipping, debug)

### Data Layer
- **Database**: SQLAlchemy ORM with support for both SQLite (development) and PostgreSQL (production via DATABASE_URL)
- **Models**: User, Customer, Product, Order, OrderItem with proper relationships
- **Connection Pooling**: Configured with pool recycling and pre-ping for reliability

### Frontend Architecture
- **Templating**: Jinja2 templates with Bootstrap 5 dark theme
- **UI Framework**: Bootstrap 5 with Font Awesome icons
- **Data Tables**: DataTables.js for enhanced table functionality
- **Charts**: Chart.js for dashboard visualizations
- **Responsive Design**: Mobile-first responsive layout

### Key Features Architecture
- **Smart Data Parsing**: Utility functions for extracting emails, phone numbers, and addresses from pasted text
- **Bulk Operations**: CSV/Excel import and export functionality using pandas
- **Document Generation**: PDF generation using ReportLab for shipping labels and reports
- **Search and Filtering**: Advanced search capabilities across all modules
- **Pagination**: Built-in pagination for large datasets

### Security Architecture
- **Authentication**: Password hashing using Werkzeug security
- **Session Security**: HTTP-only cookies, CSRF protection considerations
- **Development Features**: Debug blueprint with auto-login (marked for production removal)
- **Input Validation**: Form validation and SQL injection prevention through ORM

### Application Structure
- **Main Application**: app.py handles core Flask setup and configuration
- **Blueprints**: Modular organization (auth, customers, inventory, orders, reports, shipping)
- **Models**: Centralized database models with relationships
- **Utilities**: Helper functions for data parsing and processing
- **Templates**: Hierarchical template structure with base template and module-specific views

## External Dependencies

### Core Framework Dependencies
- **Flask**: Main web framework
- **Flask-SQLAlchemy**: Database ORM integration
- **Flask-Login**: User authentication and session management
- **Werkzeug**: Security utilities and middleware

### Data Processing Libraries
- **pandas**: Excel/CSV processing for import/export operations
- **ReportLab**: PDF generation for shipping labels and reports

### Frontend Libraries (CDN-based)
- **Bootstrap 5**: UI framework with dark theme variant
- **Font Awesome**: Icon library
- **DataTables.js**: Enhanced table functionality
- **Chart.js**: Dashboard charts and visualizations

### Database Support
- **SQLite**: Default development database
- **PostgreSQL**: Production database support (via DATABASE_URL configuration)

### Development Tools
- **Python logging**: Comprehensive error tracking and debugging
- **Debug blueprint**: Development utilities (auto-login, session info, database testing)

The application is designed to be environment-flexible, automatically adapting between development (SQLite) and production (PostgreSQL) configurations based on environment variables.