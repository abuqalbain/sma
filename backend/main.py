import os
import sys
# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from src.models.database import db
from src.routes.auth import auth_bp
from src.routes.companies import companies_bp
from src.routes.employees import employees_bp
from src.routes.conversations import conversations_bp
from src.routes.affiliates import affiliates_bp
from src.routes.admin import admin_bp
from src.routes.api_external import api_external_bp
from src.routes.analytics import analytics_bp
from src.routes.support import support_bp

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), 'static'))

# Configuration
app.config['SECRET_KEY'] = 'ai-saas-platform-secret-key-change-in-production'
app.config['JWT_SECRET_KEY'] = 'jwt-secret-key-change-in-production'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = False  # For development, set proper expiry in production

# Database configuration - PostgreSQL for production, SQLite for development
if os.getenv('DATABASE_URL'):
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(os.path.dirname(__file__), 'database', 'app.db')}"

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize extensions
CORS(app, origins="*")  # Allow all origins for development
jwt = JWTManager(app)
db.init_app(app)

# Register blueprints
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(companies_bp, url_prefix='/api/companies')
app.register_blueprint(employees_bp, url_prefix='/api/employees')
app.register_blueprint(conversations_bp, url_prefix='/api/conversations')
app.register_blueprint(affiliates_bp, url_prefix='/api/affiliates')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(api_external_bp, url_prefix='/api/v1')  # External API for customers
app.register_blueprint(analytics_bp, url_prefix='/api/analytics')
app.register_blueprint(support_bp, url_prefix='/api/support')

# Create database tables
with app.app_context():
    db.create_all()

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    """Serve frontend files and handle SPA routing"""
    static_folder_path = app.static_folder
    if static_folder_path is None:
        return "Static folder not configured", 404

    if path != "" and os.path.exists(os.path.join(static_folder_path, path)):
        return send_from_directory(static_folder_path, path)
    else:
        index_path = os.path.join(static_folder_path, 'index.html')
        if os.path.exists(index_path):
            return send_from_directory(static_folder_path, 'index.html')
        else:
            return "Frontend not built. Please build the frontend first.", 404

@app.route('/api/health')
def health_check():
    """Health check endpoint"""
    return {'status': 'healthy', 'service': 'AI SaaS Platform API'}

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

