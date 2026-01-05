from app import db
from datetime import datetime

class ShippingBill(db.Model):
    __tablename__ = 'shipping_bills'

    id = db.Column(db.Integer, primary_key=True)
    sb_number = db.Column(db.String(50), unique=True, nullable=True) 
    sb_date = db.Column(db.Date, default=datetime.utcnow)
    
    exporter_name = db.Column(db.String(100), nullable=False)
    iec_code = db.Column(db.String(10), nullable=False)
    consignee_name = db.Column(db.String(100), nullable=False)
    
    port_of_loading = db.Column(db.String(6), nullable=False)
    port_of_discharge = db.Column(db.String(6), nullable=False)
    
    invoice_number = db.Column(db.String(50), nullable=False)
    currency = db.Column(db.String(3), default='USD')
    exchange_rate = db.Column(db.Float, default=1.0)
    
    total_fob_value = db.Column(db.Float, default=0.0)

    # Soft-delete flag and timestamp
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)
    deleted_at = db.Column(db.DateTime, nullable=True)

    items = db.relationship('ShippingBillItem', backref='bill', lazy=True, cascade="all, delete-orphan")

class ShippingBillItem(db.Model):
    __tablename__ = 'shipping_bill_items'

    id = db.Column(db.Integer, primary_key=True)
    shipping_bill_id = db.Column(db.Integer, db.ForeignKey('shipping_bills.id'), nullable=False)
    
    hs_code = db.Column(db.String(10), nullable=False)
    product_name = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
