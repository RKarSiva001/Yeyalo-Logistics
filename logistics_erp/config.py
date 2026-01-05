import os

class Config:
    # Security Key (Keep this secret in production)
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-key-logistics-2024'
    
    # Database Configuration (SQLite for now)
    SQLALCHEMY_DATABASE_URI = 'sqlite:///logistics.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False