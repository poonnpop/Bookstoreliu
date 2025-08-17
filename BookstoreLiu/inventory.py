from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response
from flask_login import login_required
from models import Product
from app import db
import csv
import io
import pandas as pd
import logging

inventory_bp = Blueprint('inventory', __name__)

@inventory_bp.route('/')
def index():
    """Display all products with filtering and search"""
    try:
        page = request.args.get('page', 1, type=int)
        search = request.args.get('search', '')
        low_stock = request.args.get('low_stock', False, type=bool)
        category = request.args.get('category', '')
        
        query = Product.query
        
        if search:
            query = query.filter(
                db.or_(
                    Product.name.contains(search),
                    Product.sku.contains(search),
                    Product.author.contains(search),
                    Product.isbn.contains(search)
                )
            )
        
        if low_stock:
            query = query.filter(Product.stock_quantity <= Product.low_stock_threshold)
        
        if category:
            query = query.filter(Product.category == category)
        
        products = query.order_by(Product.name).paginate(
            page=page, per_page=50, error_out=False
        )
        
        # Get all categories for filter
        categories = db.session.query(Product.category).distinct().filter(Product.category.isnot(None)).all()
        categories = [cat[0] for cat in categories if cat[0]]
        
        return render_template('inventory/index.html', 
                             products=products, 
                             search=search, 
                             low_stock=low_stock,
                             category=category,
                             categories=categories)
                             
    except Exception as e:
        logging.error(f"Error loading inventory: {e}")
        flash(f'Error loading inventory: {str(e)}', 'error')
        return render_template('inventory/index.html', products=None, search='', low_stock=False, category='', categories=[])

@inventory_bp.route('/create', methods=['GET', 'POST'])
def create():
    """Create a new product"""
    if request.method == 'POST':
        try:
            sku = request.form['sku'].strip().upper()
            
            # Check if SKU already exists
            if Product.query.filter_by(sku=sku).first():
                flash(f'Product with SKU {sku} already exists', 'error')
                return render_template('inventory/create.html')
            
            product = Product(
                name=request.form['name'].strip(),
                sku=sku,
                description=request.form.get('description', '').strip(),
                price=float(request.form['price']),
                stock_quantity=int(request.form['stock_quantity']),
                low_stock_threshold=int(request.form.get('low_stock_threshold', 5)),
                category=request.form.get('category', '').strip(),
                isbn=request.form.get('isbn', '').strip(),
                author=request.form.get('author', '').strip(),
                publisher=request.form.get('publisher', '').strip()
            )
            
            db.session.add(product)
            db.session.commit()
            
            flash(f'Product {product.name} created successfully', 'success')
            return redirect(url_for('inventory.view', id=product.id))
            
        except ValueError as e:
            flash(f'Invalid input: {str(e)}', 'error')
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error creating product: {e}")
            flash(f'Error creating product: {str(e)}', 'error')
    
    return render_template('inventory/create.html')

@inventory_bp.route('/<int:id>')
def view(id):
    """View product details"""
    try:
        product = Product.query.get_or_404(id)
        return render_template('inventory/view.html', product=product)
    except Exception as e:
        logging.error(f"Error loading product: {e}")
        flash(f'Error loading product: {str(e)}', 'error')
        return redirect(url_for('inventory.index'))

@inventory_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
def edit(id):
    """Edit an existing product"""
    try:
        product = Product.query.get_or_404(id)
        
        if request.method == 'POST':
            try:
                new_sku = request.form['sku'].strip().upper()
                
                # Check if SKU already exists (but allow current product's SKU)
                existing_product = Product.query.filter_by(sku=new_sku).first()
                if existing_product and existing_product.id != product.id:
                    flash(f'Product with SKU {new_sku} already exists', 'error')
                    return render_template('inventory/edit.html', product=product)
                
                product.name = request.form['name'].strip()
                product.sku = new_sku
                product.description = request.form.get('description', '').strip()
                product.price = float(request.form['price'])
                product.stock_quantity = int(request.form['stock_quantity'])
                product.low_stock_threshold = int(request.form.get('low_stock_threshold', 5))
                product.category = request.form.get('category', '').strip()
                product.isbn = request.form.get('isbn', '').strip()
                product.author = request.form.get('author', '').strip()
                product.publisher = request.form.get('publisher', '').strip()
                
                db.session.commit()
                flash('Product updated successfully', 'success')
                return redirect(url_for('inventory.view', id=product.id))
                
            except ValueError as e:
                flash(f'Invalid input: {str(e)}', 'error')
            except Exception as e:
                db.session.rollback()
                logging.error(f"Error updating product: {e}")
                flash(f'Error updating product: {str(e)}', 'error')
        
        return render_template('inventory/edit.html', product=product)
        
    except Exception as e:
        logging.error(f"Error loading product: {e}")
        flash(f'Error loading product: {str(e)}', 'error')
        return redirect(url_for('inventory.index'))

@inventory_bp.route('/<int:id>/adjust-stock', methods=['POST'])
def adjust_stock(id):
    """Adjust product stock quantity"""
    try:
        product = Product.query.get_or_404(id)
        
        adjustment = int(request.form['adjustment'])
        reason = request.form.get('reason', '').strip()
        
        old_quantity = product.stock_quantity
        new_quantity = max(0, product.stock_quantity + adjustment)
        product.stock_quantity = new_quantity
        
        db.session.commit()
        
        flash(f'Stock adjusted from {old_quantity} to {new_quantity}. Reason: {reason}', 'success')
        
    except ValueError as e:
        flash(f'Invalid adjustment value: {str(e)}', 'error')
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error adjusting stock: {e}")
        flash(f'Error adjusting stock: {str(e)}', 'error')
    
    return redirect(url_for('inventory.view', id=id))

@inventory_bp.route('/import', methods=['GET', 'POST'])
def import_csv():
    """Import products from CSV file"""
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
                required_columns = ['sku', 'name', 'price']
                missing_columns = [col for col in required_columns if col not in df.columns]
                if missing_columns:
                    flash(f'Missing required columns: {", ".join(missing_columns)}', 'error')
                    return render_template('inventory/import.html')
                
                for index, row in df.iterrows():
                    try:
                        # Check if SKU already exists
                        sku = str(row.get('sku', '')).strip().upper()
                        if not sku:
                            errors.append(f'Row {index + 1}: SKU is required')
                            error_count += 1
                            continue
                        
                        existing_product = Product.query.filter_by(sku=sku).first()
                        
                        if existing_product:
                            # Update existing product
                            existing_product.name = str(row.get('name', existing_product.name)).strip()
                            existing_product.price = float(row.get('price', existing_product.price))
                            existing_product.stock_quantity = int(row.get('stock_quantity', existing_product.stock_quantity))
                            existing_product.description = str(row.get('description', existing_product.description or '')).strip()
                            existing_product.category = str(row.get('category', existing_product.category or '')).strip()
                            existing_product.author = str(row.get('author', existing_product.author or '')).strip()
                            existing_product.publisher = str(row.get('publisher', existing_product.publisher or '')).strip()
                            existing_product.isbn = str(row.get('isbn', existing_product.isbn or '')).strip()
                            existing_product.low_stock_threshold = int(row.get('low_stock_threshold', existing_product.low_stock_threshold))
                        else:
                            # Create new product
                            product = Product(
                                sku=sku,
                                name=str(row.get('name', '')).strip(),
                                price=float(row.get('price', 0)),
                                stock_quantity=int(row.get('stock_quantity', 0)),
                                description=str(row.get('description', '')).strip(),
                                category=str(row.get('category', '')).strip(),
                                author=str(row.get('author', '')).strip(),
                                publisher=str(row.get('publisher', '')).strip(),
                                isbn=str(row.get('isbn', '')).strip(),
                                low_stock_threshold=int(row.get('low_stock_threshold', 5))
                            )
                            db.session.add(product)
                        
                        success_count += 1
                        
                    except Exception as e:
                        errors.append(f'Row {index + 1}: {str(e)}')
                        error_count += 1
                
                if error_count == 0:
                    db.session.commit()
                    flash(f'Successfully imported/updated {success_count} products', 'success')
                    return redirect(url_for('inventory.index'))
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
    
    return render_template('inventory/import.html')

@inventory_bp.route('/export')
def export_csv():
    """Export products to CSV"""
    try:
        products = Product.query.all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'sku', 'name', 'description', 'price', 'stock_quantity', 
            'low_stock_threshold', 'category', 'isbn', 'author', 'publisher'
        ])
        
        # Write data
        for product in products:
            writer.writerow([
                product.sku,
                product.name,
                product.description or '',
                str(product.price),
                product.stock_quantity,
                product.low_stock_threshold,
                product.category or '',
                product.isbn or '',
                product.author or '',
                product.publisher or ''
            ])
        
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=inventory.csv'
        
        return response
        
    except Exception as e:
        logging.error(f"Error exporting inventory: {e}")
        flash(f'Error exporting inventory: {str(e)}', 'error')
        return redirect(url_for('inventory.index'))

@inventory_bp.route('/low-stock')
def low_stock():
    """Display products with low stock"""
    try:
        products = Product.query.filter(Product.stock_quantity <= Product.low_stock_threshold).all()
        return render_template('inventory/low_stock.html', products=products)
    except Exception as e:
        logging.error(f"Error loading low stock report: {e}")
        flash(f'Error loading low stock report: {str(e)}', 'error')
        return redirect(url_for('inventory.index'))
