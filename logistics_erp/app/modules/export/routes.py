from flask import Blueprint, request, jsonify, render_template, make_response, send_file
import io
import csv
import json
try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except Exception:
    openpyxl = None
from datetime import datetime
from app import db
from .models import ShippingBill, ShippingBillItem

# Define the Blueprint
export_bp = Blueprint('export', __name__, url_prefix='/export')

# Test endpoint
@export_bp.route('/api/test', methods=['GET', 'POST'])
def test_endpoint():
    if request.method == 'GET':
        return jsonify({'message': 'API is working', 'method': 'GET'}), 200
    else:
        data = request.get_json()
        return jsonify({'message': 'API received POST', 'received_data': data}), 200

# 1. Page Route: Show the HTML Form
@export_bp.route('/create-sb', methods=['GET'])
def view_create_sb():
    return render_template('export/create_sb.html')

# 1.5. Page Route: View all Shipping Bills
@export_bp.route('/bills', methods=['GET'])
def view_bills():
    bills = ShippingBill.query.filter_by(is_deleted=False).all()
    return render_template('export/bills_list.html', bills=bills)

# 1.6. Page Route: View specific Shipping Bill
@export_bp.route('/bills/<int:bill_id>', methods=['GET'])
def view_bill_detail(bill_id):
    bill = ShippingBill.query.filter_by(id=bill_id, is_deleted=False).first_or_404()
    items = ShippingBillItem.query.filter_by(shipping_bill_id=bill_id).all()
    return render_template('export/bill_detail.html', bill=bill, items=items)

# 2. API Route: Save the Data
@export_bp.route('/api/shipping-bill', methods=['POST'])
def create_shipping_bill():
    data = request.get_json()
    
    # Validate required fields
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    required_fields = ['sb_number', 'sb_date', 'exporter_name', 'iec_code', 'consignee_name', 
                      'invoice_number', 'items']
    
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        return jsonify({'error': f'Missing fields: {", ".join(missing)}'}), 400
    
    if not isinstance(data.get('items'), list) or len(data['items']) == 0:
        return jsonify({'error': 'At least one item is required'}), 400
    
    try:
        # A. Create the Header
        sb = ShippingBill(
            sb_number=data.get('sb_number'),
            sb_date=data.get('sb_date'),
            exporter_name=data['exporter_name'],
            iec_code=data['iec_code'],
            consignee_name=data['consignee_name'],
            port_of_loading=data.get('port_of_loading', ''),
            port_of_discharge=data.get('port_of_discharge', ''),
            invoice_number=data['invoice_number'],
            currency=data.get('currency', 'USD'),
            exchange_rate=float(data.get('exchange_rate', 1.0))
        )
        db.session.add(sb)
        db.session.flush() # Get ID without committing

        # B. Process Items and Calculate Totals
        grand_total_fob = 0.0
        
        for item in data['items']:
            qty = float(item['quantity'])
            price = float(item['unit_price'])
            line_total = qty * price
            grand_total_fob += line_total
            
            new_item = ShippingBillItem(
                shipping_bill_id=sb.id,
                hs_code=item['hs_code'],
                product_name=item['product_name'],
                quantity=qty,
                unit_price=price,
                total_amount=line_total
            )
            db.session.add(new_item)

        # C. Update Header Total and Commit
        sb.total_fob_value = grand_total_fob
        db.session.commit()

        return jsonify({
            'message': 'Shipping Bill Saved Successfully', 
            'sb_id': sb.id, 
            'total_fob': grand_total_fob
        }), 201

    except ValueError as ve:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Invalid number format: {str(ve)}'}), 400
    except Exception as e:
        db.session.rollback() # Undo changes if error
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# Download single bill as JSON
@export_bp.route('/bills/<int:bill_id>/download/json', methods=['GET'])
def download_bill_json(bill_id):
    bill = ShippingBill.query.filter_by(id=bill_id, is_deleted=False).first_or_404()
    items = ShippingBillItem.query.filter_by(shipping_bill_id=bill_id).all()

    bill_data = {
        'id': bill.id,
        'sb_number': bill.sb_number,
        'sb_date': bill.sb_date.isoformat() if bill.sb_date else None,
        'exporter_name': bill.exporter_name,
        'iec_code': bill.iec_code,
        'consignee_name': bill.consignee_name,
        'port_of_loading': bill.port_of_loading,
        'port_of_discharge': bill.port_of_discharge,
        'invoice_number': bill.invoice_number,
        'currency': bill.currency,
        'exchange_rate': bill.exchange_rate,
        'total_fob_value': bill.total_fob_value,
        'items': []
    }

    for it in items:
        bill_data['items'].append({
            'hs_code': it.hs_code,
            'product_name': it.product_name,
            'quantity': it.quantity,
            'unit_price': it.unit_price,
            'total_amount': it.total_amount
        })

    resp = make_response(json.dumps(bill_data, indent=2))
    resp.headers['Content-Type'] = 'application/json'
    resp.headers['Content-Disposition'] = f'attachment; filename=bill_{bill_id}.json'
    return resp


# Download single bill as CSV (Excel-compatible)
@export_bp.route('/bills/<int:bill_id>/download/csv', methods=['GET'])
def download_bill_csv(bill_id):
    bill = ShippingBill.query.filter_by(id=bill_id, is_deleted=False).first_or_404()
    items = ShippingBillItem.query.filter_by(shipping_bill_id=bill_id).all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Header info
    writer.writerow(['Shipping Bill', f'{bill.id}'])
    writer.writerow(['Date', bill.sb_date.strftime('%Y-%m-%d') if bill.sb_date else ''])
    writer.writerow(['Exporter', bill.exporter_name])
    writer.writerow(['IEC', bill.iec_code])
    writer.writerow(['Consignee', bill.consignee_name])
    writer.writerow(['Port of Loading', bill.port_of_loading])
    writer.writerow(['Port of Discharge', bill.port_of_discharge])
    writer.writerow(['Invoice Number', bill.invoice_number])
    writer.writerow([])

    # Items table header
    writer.writerow(['HS Code', 'Product Name', 'Quantity', 'Unit Price', 'Total Amount'])
    for it in items:
        writer.writerow([it.hs_code, it.product_name, it.quantity, it.unit_price, it.total_amount])

    writer.writerow([])
    writer.writerow(['Grand Total', bill.total_fob_value])

    mem = io.BytesIO()
    mem.write(output.getvalue().encode('utf-8'))
    mem.seek(0)

    return send_file(mem, mimetype='text/csv', as_attachment=True, download_name=f'bill_{bill_id}.csv')


# Download single bill as XLSX (Excel)
@export_bp.route('/bills/<int:bill_id>/download/xlsx', methods=['GET'])
def download_bill_xlsx(bill_id):
    if openpyxl is None:
        return jsonify({'error': 'openpyxl is required for XLSX export. Install with `pip install openpyxl`'}), 500

    bill = ShippingBill.query.filter_by(id=bill_id, is_deleted=False).first_or_404()
    items = ShippingBillItem.query.filter_by(shipping_bill_id=bill_id).all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f'Bill_{bill_id}'

    # Header rows
    ws.append(['Shipping Bill', bill.id])
    ws.append(['Date', bill.sb_date.strftime('%Y-%m-%d') if bill.sb_date else ''])
    ws.append(['Exporter', bill.exporter_name])
    ws.append(['IEC', bill.iec_code])
    ws.append(['Consignee', bill.consignee_name])
    ws.append(['Port of Loading', bill.port_of_loading])
    ws.append(['Port of Discharge', bill.port_of_discharge])
    ws.append(['Invoice Number', bill.invoice_number])
    ws.append([])

    # Items header
    headers = ['HS Code', 'Product Name', 'Quantity', 'Unit Price', 'Total Amount']
    ws.append(headers)

    for it in items:
        ws.append([it.hs_code, it.product_name, it.quantity, it.unit_price, it.total_amount])

    # Grand total row
    ws.append([])
    ws.append(['Grand Total', '', '', '', bill.total_fob_value])

    # Auto column width
    for i, col in enumerate(ws.columns, 1):
        max_length = 0
        column = get_column_letter(i)
        for cell in col:
            try:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            except Exception:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column].width = adjusted_width

    mem = io.BytesIO()
    wb.save(mem)
    mem.seek(0)

    return send_file(mem, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name=f'bill_{bill_id}.xlsx')


# Delete a shipping bill (and its items)
@export_bp.route('/bills/<int:bill_id>/delete', methods=['POST', 'DELETE'])
def delete_bill(bill_id):
    bill = ShippingBill.query.get_or_404(bill_id)
    try:
        # Soft-delete
        bill.is_deleted = True
        bill.deleted_at = datetime.utcnow()
        db.session.add(bill)
        db.session.commit()
        return jsonify({'message': 'Moved to trash'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500