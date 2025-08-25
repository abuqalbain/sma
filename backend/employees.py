from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import db, User, CompanyEmployee, DefinedEmployee, KnowledgeBase
from datetime import datetime

employees_bp = Blueprint('employees', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@employees_bp.route('/available', methods=['GET'])
@jwt_required()
def get_available_employees():
    """Get all available employee templates"""
    try:
        employees = DefinedEmployee.query.filter_by(is_active=True).all()
        
        return jsonify({
            'employees': [{
                'id': emp.id,
                'name': emp.name,
                'specialization': emp.specialization,
                'description': emp.description,
                'available_tools': emp.available_tools,
                'llm_engine': emp.llm_engine,
                'model_name': emp.model_name
            } for emp in employees]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/', methods=['GET'])
@jwt_required()
def get_company_employees():
    """Get all employees for the current company"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        employees = CompanyEmployee.query.filter_by(
            company_id=user.company_id,
            is_active=True
        ).all()
        
        return jsonify({
            'employees': [{
                'id': emp.id,
                'nickname': emp.nickname or emp.defined_employee.name,
                'specialization': emp.defined_employee.specialization,
                'description': emp.defined_employee.description,
                'llm_engine': emp.llm_engine or emp.defined_employee.llm_engine,
                'model_name': emp.model_name or emp.defined_employee.model_name,
                'has_custom_prompt': bool(emp.custom_prompt_layer),
                'has_knowledge_base': bool(emp.knowledge_base_id),
                'knowledge_base_name': emp.knowledge_base.name if emp.knowledge_base else None,
                'settings': emp.settings,
                'created_at': emp.created_at.isoformat()
            } for emp in employees]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/', methods=['POST'])
@jwt_required()
def add_employee():
    """Add a new employee to the company"""
    try:
        user = get_current_user()
        if not user or user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        data = request.get_json()
        
        if not data.get('defined_employee_id'):
            return jsonify({'error': 'defined_employee_id is required'}), 400
        
        # Check if defined employee exists
        defined_employee = DefinedEmployee.query.get(data['defined_employee_id'])
        if not defined_employee or not defined_employee.is_active:
            return jsonify({'error': 'Employee template not found or inactive'}), 404
        
        # Check employee limit
        company = user.company
        current_employee_count = CompanyEmployee.query.filter_by(
            company_id=company.id, 
            is_active=True
        ).count()
        
        if (company.subscription_plan.max_employees != -1 and 
            current_employee_count >= company.subscription_plan.max_employees):
            return jsonify({'error': 'Employee limit reached for current plan'}), 400
        
        # Check if employee already exists for this company
        existing = CompanyEmployee.query.filter_by(
            company_id=user.company_id,
            defined_employee_id=data['defined_employee_id'],
            is_active=True
        ).first()
        
        if existing:
            return jsonify({'error': 'This employee type is already added to your company'}), 400
        
        # Create company employee
        company_employee = CompanyEmployee(
            company_id=user.company_id,
            defined_employee_id=data['defined_employee_id'],
            nickname=data.get('nickname'),
            custom_prompt_layer=data.get('custom_prompt_layer'),
            knowledge_base_id=data.get('knowledge_base_id'),
            llm_engine=data.get('llm_engine'),
            model_name=data.get('model_name'),
            settings=data.get('settings', {})
        )
        
        db.session.add(company_employee)
        db.session.commit()
        
        return jsonify({
            'message': 'Employee added successfully',
            'employee': {
                'id': company_employee.id,
                'nickname': company_employee.nickname or defined_employee.name,
                'specialization': defined_employee.specialization
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/<employee_id>', methods=['GET'])
@jwt_required()
def get_employee_details(employee_id):
    """Get detailed information about a specific employee"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=user.company_id
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
        
        return jsonify({
            'employee': {
                'id': employee.id,
                'nickname': employee.nickname,
                'defined_employee': {
                    'id': employee.defined_employee.id,
                    'name': employee.defined_employee.name,
                    'specialization': employee.defined_employee.specialization,
                    'description': employee.defined_employee.description,
                    'base_prompt': employee.defined_employee.base_prompt,
                    'available_tools': employee.defined_employee.available_tools,
                    'llm_engine': employee.defined_employee.llm_engine,
                    'model_name': employee.defined_employee.model_name
                },
                'custom_prompt_layer': employee.custom_prompt_layer,
                'knowledge_base': {
                    'id': employee.knowledge_base.id,
                    'name': employee.knowledge_base.name,
                    'description': employee.knowledge_base.description,
                    'files': employee.knowledge_base.files
                } if employee.knowledge_base else None,
                'llm_engine': employee.llm_engine,
                'model_name': employee.model_name,
                'settings': employee.settings,
                'is_active': employee.is_active,
                'created_at': employee.created_at.isoformat(),
                'updated_at': employee.updated_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/<employee_id>', methods=['PUT'])
@jwt_required()
def update_employee(employee_id):
    """Update employee configuration"""
    try:
        user = get_current_user()
        if not user or user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=user.company_id
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        if 'nickname' in data:
            employee.nickname = data['nickname']
        if 'custom_prompt_layer' in data:
            employee.custom_prompt_layer = data['custom_prompt_layer']
        if 'knowledge_base_id' in data:
            # Validate knowledge base belongs to company
            if data['knowledge_base_id']:
                kb = KnowledgeBase.query.filter_by(
                    id=data['knowledge_base_id'],
                    company_id=user.company_id
                ).first()
                if not kb:
                    return jsonify({'error': 'Knowledge base not found'}), 404
            employee.knowledge_base_id = data['knowledge_base_id']
        if 'llm_engine' in data:
            employee.llm_engine = data['llm_engine']
        if 'model_name' in data:
            employee.model_name = data['model_name']
        if 'settings' in data:
            employee.settings = data['settings']
        
        employee.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Employee updated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/<employee_id>', methods=['DELETE'])
@jwt_required()
def remove_employee(employee_id):
    """Remove employee from company (soft delete)"""
    try:
        user = get_current_user()
        if not user or user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=user.company_id
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
        
        employee.is_active = False
        employee.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Employee removed successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/<employee_id>/activate', methods=['POST'])
@jwt_required()
def activate_employee(employee_id):
    """Reactivate a removed employee"""
    try:
        user = get_current_user()
        if not user or user.role not in ['admin', 'supervisor']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=user.company_id
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
        
        # Check employee limit
        if employee.is_active:
            return jsonify({'error': 'Employee is already active'}), 400
        
        company = user.company
        current_employee_count = CompanyEmployee.query.filter_by(
            company_id=company.id, 
            is_active=True
        ).count()
        
        if (company.subscription_plan.max_employees != -1 and 
            current_employee_count >= company.subscription_plan.max_employees):
            return jsonify({'error': 'Employee limit reached for current plan'}), 400
        
        employee.is_active = True
        employee.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Employee activated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@employees_bp.route('/<employee_id>/stats', methods=['GET'])
@jwt_required()
def get_employee_stats(employee_id):
    """Get usage statistics for a specific employee"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=user.company_id
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
        
        from datetime import date, timedelta
        from sqlalchemy import func
        from src.models.database import UsageStats, Conversation, Message
        
        # Get stats for last 30 days
        thirty_days_ago = date.today() - timedelta(days=30)
        
        usage_stats = db.session.query(
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens'),
            func.sum(UsageStats.api_calls).label('total_api_calls'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).filter(
            UsageStats.company_employee_id == employee_id,
            UsageStats.date >= thirty_days_ago
        ).first()
        
        # Get conversation count
        conversation_count = Conversation.query.filter_by(
            company_employee_id=employee_id
        ).count()
        
        # Get active conversations
        active_conversations = Conversation.query.filter_by(
            company_employee_id=employee_id,
            status='active'
        ).count()
        
        return jsonify({
            'stats': {
                'conversation_count': conversation_count,
                'active_conversations': active_conversations,
                'messages_last_30_days': int(usage_stats.total_messages or 0),
                'tokens_last_30_days': int(usage_stats.total_tokens or 0),
                'api_calls_last_30_days': int(usage_stats.total_api_calls or 0),
                'cost_last_30_days': float(usage_stats.total_cost or 0)
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

