from flask import Blueprint, render_template, request, jsonify, flash
from flask_login import login_required
from models import Order, Product, Customer, OrderItem
from app import db
from datetime import datetime, timedelta
from sqlalchemy import func, and_
import logging

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/')
@reports_bp.route('/dashboard')
def dashboard():
    """Main dashboard with key metrics and charts"""
    try:
        # Date range for filtering
        days = request.args.get('days', 30, type=int)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Key metrics
        total_orders = Order.query.count()
        orders_this_period = Order.query.filter(Order.order_date >= start_date).count()
        
        total_revenue = db.session.query(func.sum(Order.total_amount)).scalar() or 0
        revenue_this_period = db.session.query(func.sum(Order.total_amount)).filter(
            Order.order_date >= start_date
        ).scalar() or 0
        
        low_stock_count = Product.query.filter(
            Product.stock_quantity <= Product.low_stock_threshold
        ).count()
        
        pending_orders = Order.query.filter(Order.status == 'pending').count()
        confirmed_orders = Order.query.filter(Order.status == 'confirmed').count()
        shipped_orders = Order.query.filter(Order.status == 'shipped').count()
        
        # Recent orders
        recent_orders = Order.query.order_by(Order.order_date.desc()).limit(10).all()
        
        # Low stock products
        low_stock_products = Product.query.filter(
            Product.stock_quantity <= Product.low_stock_threshold
        ).limit(10).all()
        
        # Order status distribution
        status_data = db.session.query(
            Order.status,
            func.count(Order.id).label('count')
        ).group_by(Order.status).all()
        
        # Daily sales for the chart (last 30 days)
        daily_sales = db.session.query(
            func.date(Order.order_date).label('date'),
            func.sum(Order.total_amount).label('total'),
            func.count(Order.id).label('orders')
        ).filter(
            Order.order_date >= (end_date - timedelta(days=30))
        ).group_by(
            func.date(Order.order_date)
        ).order_by('date').all()
        
        # Top selling products
        top_products = db.session.query(
            Product.name,
            func.sum(OrderItem.quantity).label('total_sold')
        ).join(OrderItem).join(Order).filter(
            Order.order_date >= start_date
        ).group_by(Product.id, Product.name).order_by(
            func.sum(OrderItem.quantity).desc()
        ).limit(10).all()
        
        return render_template('reports/index.html',
                             total_orders=total_orders,
                             orders_this_period=orders_this_period,
                             total_revenue=total_revenue,
                             revenue_this_period=revenue_this_period,
                             low_stock_count=low_stock_count,
                             pending_orders=pending_orders,
                             confirmed_orders=confirmed_orders,
                             shipped_orders=shipped_orders,
                             recent_orders=recent_orders,
                             low_stock_products=low_stock_products,
                             status_data=status_data,
                             daily_sales=daily_sales,
                             top_products=top_products,
                             days=days)
                             
    except Exception as e:
        logging.error(f"Error loading dashboard: {e}")
        flash(f'Error loading dashboard: {str(e)}', 'error')
        return render_template('reports/index.html', 
                             total_orders=0, orders_this_period=0, total_revenue=0, 
                             revenue_this_period=0, low_stock_count=0, pending_orders=0,
                             confirmed_orders=0, shipped_orders=0, recent_orders=[],
                             low_stock_products=[], status_data=[], daily_sales=[],
                             top_products=[], days=30)

@reports_bp.route('/sales')
def sales():
    """Sales reports with filtering options"""
    try:
        # Get filter parameters
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        status = request.args.get('status', '')
        
        # Build query
        query = Order.query
        
        if start_date:
            try:
                start_date_parsed = datetime.strptime(start_date, '%Y-%m-%d')
                query = query.filter(Order.order_date >= start_date_parsed)
            except ValueError:
                flash('Invalid start date format', 'error')
                start_date = None
        
        if end_date:
            try:
                end_date_parsed = datetime.strptime(end_date, '%Y-%m-%d')
                # Add one day to include the end date
                end_date_parsed = end_date_parsed + timedelta(days=1)
                query = query.filter(Order.order_date < end_date_parsed)
            except ValueError:
                flash('Invalid end date format', 'error')
                end_date = None
        
        if status:
            query = query.filter(Order.status == status)
        
        # Get orders
        orders = query.order_by(Order.order_date.desc()).all()
        
        # Calculate totals
        total_orders = len(orders)
        total_revenue = sum(order.total_amount for order in orders)
        total_items = sum(sum(item.quantity for item in order.order_items) for order in orders)
        
        # Group by date for chart
        sales_by_date = {}
        for order in orders:
            date_key = order.order_date.date()
            if date_key not in sales_by_date:
                sales_by_date[date_key] = {'revenue': 0, 'orders': 0}
            sales_by_date[date_key]['revenue'] += float(order.total_amount)
            sales_by_date[date_key]['orders'] += 1
        
        # Sort by date
        sales_chart_data = []
        for date in sorted(sales_by_date.keys()):
            sales_chart_data.append({
                'date': date.strftime('%Y-%m-%d'),
                'revenue': sales_by_date[date]['revenue'],
                'orders': sales_by_date[date]['orders']
            })
        
        return render_template('reports/sales.html',
                             orders=orders,
                             total_orders=total_orders,
                             total_revenue=total_revenue,
                             total_items=total_items,
                             sales_chart_data=sales_chart_data,
                             start_date=start_date or '',
                             end_date=end_date or '',
                             status=status)
                             
    except Exception as e:
        logging.error(f"Error loading sales report: {e}")
        flash(f'Error loading sales report: {str(e)}', 'error')
        return render_template('reports/sales.html', orders=[], total_orders=0,
                             total_revenue=0, total_items=0, sales_chart_data=[],
                             start_date='', end_date='', status='')

@reports_bp.route('/inventory')
def inventory():
    """Inventory reports and analytics"""
    try:
        # Inventory summary
        total_products = Product.query.count()
        total_stock_value = db.session.query(
            func.sum(Product.price * Product.stock_quantity)
        ).scalar() or 0
        
        low_stock_products = Product.query.filter(
            Product.stock_quantity <= Product.low_stock_threshold
        ).all()
        
        out_of_stock_products = Product.query.filter(Product.stock_quantity == 0).all()
        
        # Products by category
        category_data = db.session.query(
            Product.category,
            func.count(Product.id).label('count'),
            func.sum(Product.stock_quantity).label('total_stock'),
            func.sum(Product.price * Product.stock_quantity).label('total_value')
        ).filter(Product.category.isnot(None)).group_by(Product.category).all()
        
        # Top selling products (all time)
        top_selling = db.session.query(
            Product.name,
            Product.sku,
            func.sum(OrderItem.quantity).label('total_sold'),
            func.sum(OrderItem.total_price).label('total_revenue')
        ).join(OrderItem).group_by(
            Product.id, Product.name, Product.sku
        ).order_by(
            func.sum(OrderItem.quantity).desc()
        ).limit(20).all()
        
        return render_template('reports/inventory.html',
                             total_products=total_products,
                             total_stock_value=total_stock_value,
                             low_stock_products=low_stock_products,
                             out_of_stock_products=out_of_stock_products,
                             category_data=category_data,
                             top_selling=top_selling)
                             
    except Exception as e:
        logging.error(f"Error loading inventory report: {e}")
        flash(f'Error loading inventory report: {str(e)}', 'error')
        return render_template('reports/inventory.html', total_products=0,
                             total_stock_value=0, low_stock_products=[],
                             out_of_stock_products=[], category_data=[], top_selling=[])

@reports_bp.route('/api/chart-data')
def chart_data():
    """API endpoint for chart data"""
    try:
        chart_type = request.args.get('type', 'daily_sales')
        days = request.args.get('days', 30, type=int)
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        if chart_type == 'daily_sales':
            # Daily sales data
            data = db.session.query(
                func.date(Order.order_date).label('date'),
                func.sum(Order.total_amount).label('revenue'),
                func.count(Order.id).label('orders')
            ).filter(
                Order.order_date >= start_date
            ).group_by(
                func.date(Order.order_date)
            ).order_by('date').all()
            
            return jsonify([{
                'date': item.date.strftime('%Y-%m-%d'),
                'revenue': float(item.revenue) if item.revenue else 0,
                'orders': item.orders
            } for item in data])
        
        elif chart_type == 'order_status':
            # Order status distribution
            data = db.session.query(
                Order.status,
                func.count(Order.id).label('count')
            ).group_by(Order.status).all()
            
            return jsonify([{
                'status': item.status,
                'count': item.count
            } for item in data])
        
        elif chart_type == 'top_products':
            # Top selling products
            data = db.session.query(
                Product.name,
                func.sum(OrderItem.quantity).label('total_sold')
            ).join(OrderItem).join(Order).filter(
                Order.order_date >= start_date
            ).group_by(Product.id, Product.name).order_by(
                func.sum(OrderItem.quantity).desc()
            ).limit(10).all()
            
            return jsonify([{
                'product': item.name,
                'quantity': item.total_sold
            } for item in data])
        
        return jsonify({'error': 'Invalid chart type'})
        
    except Exception as e:
        logging.error(f"Error generating chart data: {e}")
        return jsonify({'error': str(e)})
