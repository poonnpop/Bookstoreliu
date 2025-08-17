from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response
from flask_login import login_required
from models import Order, Customer
from app import db
import csv
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import pandas as pd
from datetime import datetime
import logging

shipping_bp = Blueprint('shipping', __name__)

@shipping_bp.route('/')
def index():
    """Display orders ready for shipping"""
    try:
        page = request.args.get('page', 1, type=int)
        status_filter = request.args.get('status', 'confirmed')
        
        query = Order.query.filter(Order.status.in_(['confirmed', 'shipped']))
        
        if status_filter and status_filter != 'all':
            query = query.filter(Order.status == status_filter)
        
        orders = query.order_by(Order.order_date.desc()).paginate(
            page=page, per_page=20, error_out=False
        )
        
        return render_template('shipping/index.html', orders=orders, status_filter=status_filter)
        
    except Exception as e:
        logging.error(f"Error loading shipping orders: {e}")
        flash(f'Error loading shipping orders: {str(e)}', 'error')
        return render_template('shipping/index.html', orders=None, status_filter='confirmed')

@shipping_bp.route('/labels')
def labels():
    """Generate shipping labels"""
    try:
        selected_orders = request.args.getlist('order_ids')
        
        if not selected_orders:
            flash('Please select orders to generate labels', 'error')
            return redirect(url_for('shipping.index'))
        
        orders = Order.query.filter(Order.id.in_(selected_orders)).all()
        
        if not orders:
            flash('No valid orders found', 'error')
            return redirect(url_for('shipping.index'))
        
        return render_template('shipping/labels.html', orders=orders)
        
    except Exception as e:
        logging.error(f"Error loading shipping labels: {e}")
        flash(f'Error loading shipping labels: {str(e)}', 'error')
        return redirect(url_for('shipping.index'))

@shipping_bp.route('/generate-labels-pdf')
def generate_labels_pdf():
    """Generate PDF shipping labels"""
    try:
        selected_orders = request.args.getlist('order_ids')
        
        if not selected_orders:
            flash('Please select orders to generate labels', 'error')
            return redirect(url_for('shipping.index'))
        
        orders = Order.query.filter(Order.id.in_(selected_orders)).all()
        
        if not orders:
            flash('No valid orders found', 'error')
            return redirect(url_for('shipping.index'))
        
        # Create PDF in memory
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
        
        # Container for the 'Flowable' objects
        elements = []
        
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            spaceAfter=30,
            textColor=colors.black
        )
        
        for i, order in enumerate(orders):
            if i > 0:
                elements.append(Spacer(1, 0.5*inch))
            
            # Order title
            title = Paragraph(f"Shipping Label - Order #{order.order_number}", title_style)
            elements.append(title)
            
            # Customer and shipping information
            data = [
                ['Order Number:', order.order_number],
                ['Customer:', order.customer.name],
                ['Email:', order.customer.email or 'N/A'],
                ['Phone:', order.customer.phone or 'N/A'],
                ['', ''],
                ['Ship To:', ''],
                ['', order.customer.address_line1 or ''],
            ]
            
            if order.customer.address_line2:
                data.append(['', order.customer.address_line2])
            
            city_state_zip = []
            if order.customer.city:
                city_state_zip.append(order.customer.city)
            if order.customer.state:
                city_state_zip.append(order.customer.state)
            if order.customer.postal_code:
                city_state_zip.append(order.customer.postal_code)
            
            if city_state_zip:
                data.append(['', ', '.join(city_state_zip)])
            
            if order.customer.country:
                data.append(['', order.customer.country])
            
            data.extend([
                ['', ''],
                ['Tracking:', order.tracking_number or 'Not assigned'],
                ['Total Items:', str(sum(item.quantity for item in order.order_items))],
                ['Total Weight:', 'Calculate based on items']
            ])
            
            table = Table(data, colWidths=[2*inch, 4*inch])
            table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ]))
            
            elements.append(table)
            
            # Add items table
            elements.append(Spacer(1, 0.2*inch))
            items_title = Paragraph("Items:", styles['Heading3'])
            elements.append(items_title)
            
            items_data = [['SKU', 'Product Name', 'Quantity']]
            for item in order.order_items:
                items_data.append([
                    item.product.sku,
                    item.product.name,
                    str(item.quantity)
                ])
            
            items_table = Table(items_data, colWidths=[1.5*inch, 3.5*inch, 1*inch])
            items_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ]))
            
            elements.append(items_table)
            
            # Page break after each label except the last one
            if i < len(orders) - 1:
                elements.append(Spacer(1, 2*inch))
        
        # Build PDF
        doc.build(elements)
        
        # Get the value of the BytesIO buffer and write it to the response
        buffer.seek(0)
        pdf_data = buffer.getvalue()
        buffer.close()
        
        response = make_response(pdf_data)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = 'attachment; filename=shipping_labels.pdf'
        
        return response
        
    except Exception as e:
        logging.error(f"Error generating PDF labels: {e}")
        flash(f'Error generating PDF labels: {str(e)}', 'error')
        return redirect(url_for('shipping.index'))

@shipping_bp.route('/export-addresses')
def export_addresses():
    """Export shipping addresses to CSV"""
    try:
        status_filter = request.args.get('status', 'confirmed')
        
        query = Order.query.join(Customer)
        
        if status_filter and status_filter != 'all':
            query = query.filter(Order.status == status_filter)
        
        orders = query.all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Order Number', 'Customer Name', 'Email', 'Phone',
            'Address Line 1', 'Address Line 2', 'City', 'State', 
            'Postal Code', 'Country', 'Total Items', 'Tracking Number'
        ])
        
        # Write data
        for order in orders:
            writer.writerow([
                order.order_number,
                order.customer.name,
                order.customer.email or '',
                order.customer.phone or '',
                order.customer.address_line1 or '',
                order.customer.address_line2 or '',
                order.customer.city or '',
                order.customer.state or '',
                order.customer.postal_code or '',
                order.customer.country or '',
                sum(item.quantity for item in order.order_items),
                order.tracking_number or ''
            ])
        
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=shipping_addresses.csv'
        
        return response
        
    except Exception as e:
        logging.error(f"Error exporting addresses: {e}")
        flash(f'Error exporting addresses: {str(e)}', 'error')
        return redirect(url_for('shipping.index'))

@shipping_bp.route('/import-tracking', methods=['GET', 'POST'])
def import_tracking():
    """Import tracking numbers from CSV/Excel"""
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(request.url)
        
        if file and file.filename.lower().endswith(('.csv', '.xlsx')):
            try:
                # Read file based on extension
                if file.filename.lower().endswith('.csv'):
                    df = pd.read_csv(file)
                else:
                    df = pd.read_excel(file)
                
                success_count = 0
                error_count = 0
                errors = []
                
                # Validate required columns
                required_columns = ['order_number', 'tracking_number']
                missing_columns = [col for col in required_columns if col not in df.columns]
                if missing_columns:
                    flash(f'Missing required columns: {", ".join(missing_columns)}', 'error')
                    return render_template('shipping/import_tracking.html')
                
                for index, row in df.iterrows():
                    try:
                        order_number = str(row.get('order_number', '')).strip()
                        tracking_number = str(row.get('tracking_number', '')).strip()
                        
                        if not order_number or not tracking_number:
                            errors.append(f'Row {index + 1}: Order number and tracking number are required')
                            error_count += 1
                            continue
                        
                        order = Order.query.filter_by(order_number=order_number).first()
                        if not order:
                            errors.append(f'Row {index + 1}: Order {order_number} not found')
                            error_count += 1
                            continue
                        
                        order.tracking_number = tracking_number
                        
                        # Update status to shipped if it's confirmed
                        if order.status == 'confirmed':
                            order.status = 'shipped'
                            if not order.shipped_date:
                                order.shipped_date = datetime.utcnow()
                        
                        success_count += 1
                        
                    except Exception as e:
                        errors.append(f'Row {index + 1}: {str(e)}')
                        error_count += 1
                
                if error_count == 0:
                    db.session.commit()
                    flash(f'Successfully updated {success_count} orders with tracking numbers', 'success')
                    return redirect(url_for('shipping.index'))
                else:
                    db.session.rollback()
                    flash(f'Import failed. {error_count} errors found:', 'error')
                    for error in errors[:10]:  # Show first 10 errors
                        flash(error, 'error')
                    if len(errors) > 10:
                        flash(f'... and {len(errors) - 10} more errors', 'error')
                
            except Exception as e:
                logging.error(f"Error reading file: {e}")
                flash(f'Error reading file: {str(e)}', 'error')
        else:
            flash('Please upload a CSV or Excel file', 'error')
    
    return render_template('shipping/import_tracking.html')

@shipping_bp.route('/bulk-ship', methods=['POST'])
def bulk_ship():
    """Mark multiple orders as shipped"""
    try:
        selected_orders = request.form.getlist('order_ids')
        
        if not selected_orders:
            flash('Please select orders to mark as shipped', 'error')
            return redirect(url_for('shipping.index'))
        
        updated_count = 0
        
        for order_id in selected_orders:
            order = Order.query.get(order_id)
            if order and order.status == 'confirmed':
                order.status = 'shipped'
                if not order.shipped_date:
                    order.shipped_date = datetime.utcnow()
                updated_count += 1
        
        db.session.commit()
        flash(f'Successfully marked {updated_count} orders as shipped', 'success')
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error updating orders: {e}")
        flash(f'Error updating orders: {str(e)}', 'error')
    
    return redirect(url_for('shipping.index'))
