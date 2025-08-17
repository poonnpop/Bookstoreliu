from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response
from flask_login import login_required, current_user
from models import Order, OrderItem, Customer, Product
from app import db
from datetime import datetime
import csv
import io
import random
import logging

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('/')
def index():
    """Display all orders with filtering and pagination"""
    try:
        page = request.args.get('page', 1, type=int)
        status_filter = request.args.get('status', '')
        search = request.args.get('search', '')
        
        query = Order.query
        
        if status_filter:
            query = query.filter(Order.status == status_filter)
        
        if search:
            query = query.join(Customer).filter(
                db.or_(
                    Order.order_number.contains(search),
                    Customer.name.contains(search),
                    Customer.email.contains(search)
                )
            )
        
        orders = query.order_by(Order.order_date.desc()).paginate(
            page=page, per_page=20, error_out=False
        )
        
        return render_template('orders/index.html', orders=orders, status_filter=status_filter, search=search)
        
    except Exception as e:
        logging.error(f"Error loading orders: {e}")
        flash(f'Error loading orders: {str(e)}', 'error')
        return render_template('orders/index.html', orders=None, status_filter='', search='')

@orders_bp.route('/create', methods=['GET', 'POST'])
def create():
    """Create a new order"""
    if request.method == 'POST':
        try:
            # Get customer information
            customer_id = request.form.get('customer_id')
            if not customer_id:
                # Parse customer data from text input
                customer_data = request.form.get('customer_text', '').strip()
                if customer_data:
                    customer = parse_customer_data(customer_data)
                    db.session.add(customer)
                    db.session.flush()  # Get the ID
                    customer_id = customer.id
                else:
                    flash('Customer information is required', 'error')
                    customers = Customer.query.all()
                    products = Product.query.filter(Product.stock_quantity > 0).all()
                    return render_template('orders/create.html', customers=customers, products=products)
            
            # Generate order number
            order_number = generate_order_number()
            
            # Create order
            order = Order(
                order_number=order_number,
                customer_id=customer_id,
                status='pending',
                total_amount=0,
                shipping_cost=float(request.form.get('shipping_cost', 0))
            )
            
            db.session.add(order)
            db.session.flush()  # Get the order ID
            
            # Add order items
            total_amount = 0
            product_ids = request.form.getlist('product_id[]')
            quantities = request.form.getlist('quantity[]')
            
            if not product_ids or not any(product_ids):
                flash('At least one product must be added to the order', 'error')
                db.session.rollback()
                customers = Customer.query.all()
                products = Product.query.filter(Product.stock_quantity > 0).all()
                return render_template('orders/create.html', customers=customers, products=products)
            
            for product_id, quantity in zip(product_ids, quantities):
                if product_id and quantity:
                    product = Product.query.get(product_id)
                    if product and int(quantity) > 0:
                        if product.available_quantity < int(quantity):
                            flash(f'Insufficient stock for {product.name}. Available: {product.available_quantity}', 'error')
                            db.session.rollback()
                            customers = Customer.query.all()
                            products = Product.query.filter(Product.stock_quantity > 0).all()
                            return render_template('orders/create.html', customers=customers, products=products)
                        
                        unit_price = product.price
                        total_price = unit_price * int(quantity)
                        
                        order_item = OrderItem(
                            order_id=order.id,
                            product_id=product_id,
                            quantity=int(quantity),
                            unit_price=unit_price,
                            total_price=total_price
                        )
                        
                        db.session.add(order_item)
                        total_amount += total_price
                        
                        # Reserve inventory
                        product.reserved_quantity += int(quantity)
            
            order.total_amount = total_amount + order.shipping_cost
            db.session.commit()
            
            flash(f'Order {order_number} created successfully', 'success')
            return redirect(url_for('orders.view', id=order.id))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error creating order: {e}")
            flash(f'Error creating order: {str(e)}', 'error')
    
    try:
        customers = Customer.query.all()
        products = Product.query.filter(Product.stock_quantity > 0).all()
        return render_template('orders/create.html', customers=customers, products=products)
    except Exception as e:
        logging.error(f"Error loading form data: {e}")
        flash(f'Error loading form data: {str(e)}', 'error')
        return render_template('orders/create.html', customers=[], products=[])

@orders_bp.route('/<int:id>')
def view(id):
    """View order details"""
    try:
        order = Order.query.get_or_404(id)
        return render_template('orders/view.html', order=order)
    except Exception as e:
        logging.error(f"Error loading order: {e}")
        flash(f'Error loading order: {str(e)}', 'error')
        return redirect(url_for('orders.index'))

@orders_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
def edit(id):
    """Edit an existing order"""
    try:
        order = Order.query.get_or_404(id)
        
        if request.method == 'POST':
            try:
                old_status = order.status
                order.status = request.form['status']
                order.tracking_number = request.form.get('tracking_number', '').strip()
                order.notes = request.form.get('notes', '').strip()
                order.shipping_cost = float(request.form.get('shipping_cost', 0))
                
                # Update shipped date if status changed to shipped
                if order.status == 'shipped' and old_status != 'shipped' and not order.shipped_date:
                    order.shipped_date = datetime.utcnow()
                
                # Update delivered date if status changed to delivered
                if order.status == 'delivered' and old_status != 'delivered' and not order.delivered_date:
                    order.delivered_date = datetime.utcnow()
                
                db.session.commit()
                flash('Order updated successfully', 'success')
                return redirect(url_for('orders.view', id=order.id))
                
            except Exception as e:
                db.session.rollback()
                logging.error(f"Error updating order: {e}")
                flash(f'Error updating order: {str(e)}', 'error')
        
        return render_template('orders/edit.html', order=order)
        
    except Exception as e:
        logging.error(f"Error loading order: {e}")
        flash(f'Error loading order: {str(e)}', 'error')
        return redirect(url_for('orders.index'))

@orders_bp.route('/<int:id>/confirm', methods=['POST'])
def confirm(id):
    """Confirm an order and deduct inventory"""
    try:
        order = Order.query.get_or_404(id)
        
        if order.status != 'pending':
            flash('Order can only be confirmed if it is pending', 'error')
            return redirect(url_for('orders.view', id=order.id))
        
        # Check inventory availability
        for item in order.order_items:
            if item.product.available_quantity < item.quantity:
                flash(f'Insufficient stock for {item.product.name}. Available: {item.product.available_quantity}', 'error')
                return redirect(url_for('orders.view', id=order.id))
        
        # Deduct inventory and update reservations
        for item in order.order_items:
            item.product.stock_quantity -= item.quantity
            item.product.reserved_quantity -= item.quantity
        
        order.status = 'confirmed'
        db.session.commit()
        
        flash('Order confirmed successfully', 'success')
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error confirming order: {e}")
        flash(f'Error confirming order: {str(e)}', 'error')
    
    return redirect(url_for('orders.view', id=order.id))

@orders_bp.route('/export')
def export_csv():
    """Export orders to CSV"""
    try:
        orders = Order.query.join(Customer).all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Order Number', 'Customer Name', 'Customer Email', 'Status',
            'Total Amount', 'Order Date', 'Tracking Number'
        ])
        
        # Write data
        for order in orders:
            writer.writerow([
                order.order_number,
                order.customer.name,
                order.customer.email or '',
                order.status,
                str(order.total_amount),
                order.order_date.strftime('%Y-%m-%d %H:%M:%S'),
                order.tracking_number or ''
            ])
        
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=orders.csv'
        
        return response
        
    except Exception as e:
        logging.error(f"Error exporting orders: {e}")
        flash(f'Error exporting orders: {str(e)}', 'error')
        return redirect(url_for('orders.index'))

def generate_order_number():
    """Generate a unique order number"""
    date_str = datetime.now().strftime('%Y%m%d')
    random_num = random.randint(1000, 9999)
    return f'ORD-{date_str}-{random_num}'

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
