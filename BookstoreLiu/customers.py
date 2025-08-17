from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response
from flask_login import login_required
from models import Customer, Order
from app import db
import csv
import io
import logging

customers_bp = Blueprint('customers', __name__)

@customers_bp.route('/')
def index():
    """Display all customers with search and pagination"""
    try:
        page = request.args.get('page', 1, type=int)
        search = request.args.get('search', '')
        
        query = Customer.query
        
        if search:
            query = query.filter(
                db.or_(
                    Customer.name.contains(search),
                    Customer.email.contains(search),
                    Customer.phone.contains(search),
                    Customer.city.contains(search)
                )
            )
        
        customers = query.order_by(Customer.name).paginate(
            page=page, per_page=50, error_out=False
        )
        
        return render_template('customers/index.html', customers=customers, search=search)
        
    except Exception as e:
        logging.error(f"Error loading customers: {e}")
        flash(f'Error loading customers: {str(e)}', 'error')
        return render_template('customers/index.html', customers=None, search='')

@customers_bp.route('/create', methods=['GET', 'POST'])
def create():
    """Create a new customer"""
    if request.method == 'POST':
        try:
            # Check if using text input or form fields
            customer_text = request.form.get('customer_text', '').strip()
            
            if customer_text:
                # Parse customer data from text input
                customer = parse_customer_data(customer_text)
            else:
                # Use individual form fields
                customer = Customer(
                    name=request.form['name'].strip(),
                    email=request.form.get('email', '').strip() or None,
                    phone=request.form.get('phone', '').strip() or None,
                    address_line1=request.form.get('address_line1', '').strip() or None,
                    address_line2=request.form.get('address_line2', '').strip() or None,
                    city=request.form.get('city', '').strip() or None,
                    state=request.form.get('state', '').strip() or None,
                    postal_code=request.form.get('postal_code', '').strip() or None,
                    country=request.form.get('country', '').strip() or None
                )
            
            db.session.add(customer)
            db.session.commit()
            
            flash(f'Customer {customer.name} created successfully', 'success')
            return redirect(url_for('customers.view', id=customer.id))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error creating customer: {e}")
            flash(f'Error creating customer: {str(e)}', 'error')
    
    return render_template('customers/create.html')

@customers_bp.route('/<int:id>')
def view(id):
    """View customer details and order history"""
    try:
        customer = Customer.query.get_or_404(id)
        orders = Order.query.filter_by(customer_id=id).order_by(Order.order_date.desc()).all()
        
        # Calculate customer statistics
        total_orders = len(orders)
        total_spent = sum(order.total_amount for order in orders)
        last_order_date = orders[0].order_date if orders else None
        
        return render_template('customers/view.html', 
                             customer=customer, 
                             orders=orders,
                             total_orders=total_orders,
                             total_spent=total_spent,
                             last_order_date=last_order_date)
                             
    except Exception as e:
        logging.error(f"Error loading customer: {e}")
        flash(f'Error loading customer: {str(e)}', 'error')
        return redirect(url_for('customers.index'))

@customers_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
def edit(id):
    """Edit an existing customer"""
    try:
        customer = Customer.query.get_or_404(id)
        
        if request.method == 'POST':
            try:
                # Check if using text input or form fields
                customer_text = request.form.get('customer_text', '').strip()
                
                if customer_text:
                    # Parse customer data from text input and update existing customer
                    parsed_data = parse_customer_data(customer_text)
                    customer.name = parsed_data.name
                    customer.email = parsed_data.email
                    customer.phone = parsed_data.phone
                    customer.address_line1 = parsed_data.address_line1
                    customer.address_line2 = parsed_data.address_line2
                    customer.city = parsed_data.city
                    customer.state = parsed_data.state
                    customer.postal_code = parsed_data.postal_code
                    customer.country = parsed_data.country
                else:
                    # Use individual form fields
                    customer.name = request.form['name'].strip()
                    customer.email = request.form.get('email', '').strip() or None
                    customer.phone = request.form.get('phone', '').strip() or None
                    customer.address_line1 = request.form.get('address_line1', '').strip() or None
                    customer.address_line2 = request.form.get('address_line2', '').strip() or None
                    customer.city = request.form.get('city', '').strip() or None
                    customer.state = request.form.get('state', '').strip() or None
                    customer.postal_code = request.form.get('postal_code', '').strip() or None
                    customer.country = request.form.get('country', '').strip() or None
                
                db.session.commit()
                flash('Customer updated successfully', 'success')
                return redirect(url_for('customers.view', id=customer.id))
                
            except Exception as e:
                db.session.rollback()
                logging.error(f"Error updating customer: {e}")
                flash(f'Error updating customer: {str(e)}', 'error')
        
        return render_template('customers/edit.html', customer=customer)
        
    except Exception as e:
        logging.error(f"Error loading customer: {e}")
        flash(f'Error loading customer: {str(e)}', 'error')
        return redirect(url_for('customers.index'))

@customers_bp.route('/<int:id>/delete', methods=['POST'])
def delete(id):
    """Delete a customer (only if no orders)"""
    try:
        customer = Customer.query.get_or_404(id)
        
        # Check if customer has any orders
        order_count = Order.query.filter_by(customer_id=id).count()
        
        if order_count > 0:
            flash(f'Cannot delete customer {customer.name}: {order_count} orders exist', 'error')
            return redirect(url_for('customers.view', id=customer.id))
        
        name = customer.name
        db.session.delete(customer)
        db.session.commit()
        flash(f'Customer {name} deleted successfully', 'success')
        return redirect(url_for('customers.index'))
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error deleting customer: {e}")
        flash(f'Error deleting customer: {str(e)}', 'error')
        return redirect(url_for('customers.view', id=id))

@customers_bp.route('/export')
def export_csv():
    """Export customers to CSV"""
    try:
        customers = Customer.query.all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Name', 'Email', 'Phone', 'Address Line 1', 'Address Line 2',
            'City', 'State', 'Postal Code', 'Country', 'Total Orders', 'Total Spent'
        ])
        
        # Write data
        for customer in customers:
            orders = Order.query.filter_by(customer_id=customer.id).all()
            total_orders = len(orders)
            total_spent = sum(order.total_amount for order in orders)
            
            writer.writerow([
                customer.name,
                customer.email or '',
                customer.phone or '',
                customer.address_line1 or '',
                customer.address_line2 or '',
                customer.city or '',
                customer.state or '',
                customer.postal_code or '',
                customer.country or '',
                total_orders,
                str(total_spent)
            ])
        
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=customers.csv'
        
        return response
        
    except Exception as e:
        logging.error(f"Error exporting customers: {e}")
        flash(f'Error exporting customers: {str(e)}', 'error')
        return redirect(url_for('customers.index'))

def parse_customer_data(text):
    """Parse customer data from a single text input"""
    from utils import extract_email, extract_phone, parse_address
    
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    
    if not lines:
        raise ValueError('Customer data is empty')
    
    # First line is usually the name
    name = lines[0]
    
    # Extract email and phone from all lines
    email = extract_email(text)
    phone = extract_phone(text)
    
    # Parse address from remaining lines
    address_lines = [line for line in lines[1:] if line and not (email and email in line) and not (phone and phone in line)]
    address_data = parse_address('\n'.join(address_lines))
    
    return Customer(
        name=name,
        email=email,
        phone=phone,
        **address_data
    )
