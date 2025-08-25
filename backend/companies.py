from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import db, User, Company, SubscriptionPlan, CompanyEmployee, DefinedEmployee
from datetime import datetime

companies_bp = Blueprint('companies', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@companies_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_company_profile():
    """Get company profile"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        company = user.company
        
        return jsonify({
            'company': {
                'id': company.id,
                'name': company.name,
                'email': company.email,
                'phone': company.phone,
                'website': company.website,
                'industry': company.industry,
                'company_size': company.company_size,
                'subscription_status': company.subscription_status,
                'subscription_plan': {
                    'id': company.subscription_plan.id,
                    'name': company.subscription_plan.name,
                    'price_monthly': float(company.subscription_plan.price_monthly),
                    'features': company.subscription_plan.features,
                    'max_employees': company.subscription_plan.max_employees,
                    'max_users': company.subscription_plan.max_users,
                    'api_access': company.subscription_plan.api_access
                } if company.subscription_plan else None,
                'api_key': company.api_key,
                'settings': company.settings,
                'created_at': company.created_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_company_profile():
    """Update company profile"""
    try:
        user = get_current_user()
        if not user or user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        company = user.company
        data = request.get_json()
        
        # Update allowed fields
        if 'name' in data:
            company.name = data['name']
        if 'phone' in data:
            company.phone = data['phone']
        if 'website' in data:
            company.website = data['website']
        if 'industry' in data:
            company.industry = data['industry']
        if 'company_size' in data:
            company.company_size = data['company_size']
        if 'settings' in data:
            company.settings = data['settings']
        
        company.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Company profile updated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/users', methods=['GET'])
@jwt_required()
def get_company_users():
    """Get all users in the company"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        users = User.query.filter_by(company_id=user.company_id).all()
        
        return jsonify({
            'users': [{
                'id': u.id,
                'email': u.email,
                'first_name': u.first_name,
                'last_name': u.last_name,
                'role': u.role,
                'last_login': u.last_login.isoformat() if u.last_login else None,
                'email_verified': u.email_verified,
                'created_at': u.created_at.isoformat()
            } for u in users]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/users', methods=['POST'])
@jwt_required()
def create_user():
    """Create a new user in the company"""
    try:
        user = get_current_user()
        if not user or user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['email', 'password', 'first_name', 'last_name']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        # Check if email already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email already registered'}), 400
        
        # Check user limit
        company = user.company
        current_user_count = User.query.filter_by(company_id=company.id).count()
        if company.subscription_plan.max_users != -1 and current_user_count >= company.subscription_plan.max_users:
            return jsonify({'error': 'User limit reached for current plan'}), 400
        
        from werkzeug.security import generate_password_hash
        import secrets
        
        new_user = User(
            company_id=user.company_id,
            email=data['email'],
            password_hash=generate_password_hash(data['password']),
            first_name=data['first_name'],
            last_name=data['last_name'],
            role=data.get('role', 'user'),
            permissions=data.get('permissions', {}),
            email_verification_token=secrets.token_urlsafe(32)
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        return jsonify({
            'message': 'User created successfully',
            'user': {
                'id': new_user.id,
                'email': new_user.email,
                'first_name': new_user.first_name,
                'last_name': new_user.last_name,
                'role': new_user.role
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/users/<user_id>', methods=['PUT'])
@jwt_required()
def update_user(user_id):
    """Update a user in the company"""
    try:
        current_user = get_current_user()
        if not current_user or current_user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        target_user = User.query.filter_by(id=user_id, company_id=current_user.company_id).first()
        if not target_user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        if 'first_name' in data:
            target_user.first_name = data['first_name']
        if 'last_name' in data:
            target_user.last_name = data['last_name']
        if 'role' in data and current_user.role == 'admin':
            target_user.role = data['role']
        if 'permissions' in data and current_user.role == 'admin':
            target_user.permissions = data['permissions']
        
        target_user.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'User updated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/users/<user_id>', methods=['DELETE'])
@jwt_required()
def delete_user(user_id):
    """Delete a user from the company"""
    try:
        current_user = get_current_user()
        if not current_user or current_user.role != 'admin':
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        target_user = User.query.filter_by(id=user_id, company_id=current_user.company_id).first()
        if not target_user:
            return jsonify({'error': 'User not found'}), 404
        
        if target_user.id == current_user.id:
            return jsonify({'error': 'Cannot delete yourself'}), 400
        
        db.session.delete(target_user)
        db.session.commit()
        
        return jsonify({'message': 'User deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/subscription/plans', methods=['GET'])
@jwt_required()
def get_subscription_plans():
    """Get all available subscription plans"""
    try:
        plans = SubscriptionPlan.query.all()
        
        return jsonify({
            'plans': [{
                'id': plan.id,
                'name': plan.name,
                'price_monthly': float(plan.price_monthly),
                'price_yearly': float(plan.price_yearly) if plan.price_yearly else None,
                'features': plan.features,
                'max_employees': plan.max_employees,
                'max_users': plan.max_users,
                'api_access': plan.api_access
            } for plan in plans]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/subscription/upgrade', methods=['POST'])
@jwt_required()
def upgrade_subscription():
    """Upgrade company subscription"""
    try:
        user = get_current_user()
        if not user or user.role != 'admin':
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        data = request.get_json()
        plan_id = data.get('plan_id')
        
        if not plan_id:
            return jsonify({'error': 'Plan ID is required'}), 400
        
        plan = SubscriptionPlan.query.get(plan_id)
        if not plan:
            return jsonify({'error': 'Plan not found'}), 404
        
        company = user.company
        company.subscription_plan_id = plan_id
        company.subscription_status = 'active'
        company.subscription_start_date = datetime.utcnow()
        # TODO: Calculate end date based on billing cycle
        company.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({'message': 'Subscription upgraded successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@companies_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_company_stats():
    """Get company statistics"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        company = user.company
        
        # Get basic counts
        user_count = User.query.filter_by(company_id=company.id).count()
        employee_count = CompanyEmployee.query.filter_by(company_id=company.id, is_active=True).count()
        
        # Get usage stats for current month
        from datetime import date
        from sqlalchemy import func
        from src.models.database import UsageStats, Conversation
        
        current_month = date.today().replace(day=1)
        
        monthly_stats = db.session.query(
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens'),
            func.sum(UsageStats.api_calls).label('total_api_calls'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).filter(
            UsageStats.company_id == company.id,
            UsageStats.date >= current_month
        ).first()
        
        conversation_count = Conversation.query.join(CompanyEmployee).filter(
            CompanyEmployee.company_id == company.id
        ).count()
        
        return jsonify({
            'stats': {
                'user_count': user_count,
                'employee_count': employee_count,
                'conversation_count': conversation_count,
                'monthly_messages': int(monthly_stats.total_messages or 0),
                'monthly_tokens': int(monthly_stats.total_tokens or 0),
                'monthly_api_calls': int(monthly_stats.total_api_calls or 0),
                'monthly_cost': float(monthly_stats.total_cost or 0),
                'subscription_status': company.subscription_status,
                'plan_name': company.subscription_plan.name if company.subscription_plan else None
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

