from flask import Flask, redirect, url_for, render_template
from flask_sqlalchemy import SQLAlchemy
import os
import sys

# Add the parent directory to the path so we can import config
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from config import Config

# Initialize Plugins
db = SQLAlchemy()

def create_app():
    # Get the absolute path to the templates folder
    template_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'templates'))
    app = Flask(__name__, template_folder=template_dir)
    app.config.from_object(Config)

    # Initialize DB
    db.init_app(app)

    # Root Route - Landing Page
    @app.route('/')
    def home():
        return render_template('landing.html')

    # Alias for home
    @app.route('/home')
    def home_alias():
        return render_template('landing.html')

    # Import and Register Blueprints (Modules)
    from app.modules.export.routes import export_bp
    app.register_blueprint(export_bp)

    # Create Tables
    with app.app_context():
        db.create_all()

    return app