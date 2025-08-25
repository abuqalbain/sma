from flask import Blueprint, request, jsonify
from src.models.database import db, CompanyEmployee, Conversation, Message, UsageStats
from src.services.ai_service import ai_service
from src.middleware.security import require_api_key, rate_limit, audit_log
from datetime import datetime, date
import uuid

api_external_bp = Blueprint('api_external', __name__)

@api_external_bp.route('/employees', methods=['GET'])
@require_api_key
@rate_limit('api_list_employees', 100)
@audit_log('api_list_employees', 'api')
def list_employees():
    """List all active employees for the company"""
    try:
        company = request.company
        
        employees = CompanyEmployee.query.filter_by(
            company_id=company.id,
            is_active=True
        ).all()
        
        return jsonify({
            'success': True,
            'employees': [{
                'id': emp.id,
                'name': emp.nickname or emp.defined_employee.name,
                'specialization': emp.defined_employee.specialization,
                'description': emp.defined_employee.description,
                'available_tools': emp.defined_employee.available_tools,
                'created_at': emp.created_at.isoformat()
            } for emp in employees]
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/employees/<employee_id>', methods=['GET'])
@require_api_key
@rate_limit('api_get_employee', 200)
@audit_log('api_get_employee', 'api')
def get_employee(employee_id):
    """Get detailed information about a specific employee"""
    try:
        company = request.company
        
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=company.id,
            is_active=True
        ).first()
        
        if not employee:
            return jsonify({
                'success': False,
                'error': 'Employee not found'
            }), 404
        
        return jsonify({
            'success': True,
            'employee': {
                'id': employee.id,
                'name': employee.nickname or employee.defined_employee.name,
                'specialization': employee.defined_employee.specialization,
                'description': employee.defined_employee.description,
                'available_tools': employee.defined_employee.available_tools,
                'llm_engine': employee.llm_engine or employee.defined_employee.llm_engine,
                'model_name': employee.model_name or employee.defined_employee.model_name,
                'has_custom_prompt': bool(employee.custom_prompt_layer),
                'has_knowledge_base': bool(employee.knowledge_base_id),
                'created_at': employee.created_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/conversations', methods=['POST'])
@require_api_key
@rate_limit('api_create_conversation', 50)
@audit_log('api_create_conversation', 'api')
def create_conversation():
    """Create a new conversation with an employee"""
    try:
        company = request.company
        data = request.get_json()
        
        if not data or not data.get('employee_id'):
            return jsonify({
                'success': False,
                'error': 'employee_id is required'
            }), 400
        
        # Verify employee belongs to company
        employee = CompanyEmployee.query.filter_by(
            id=data['employee_id'],
            company_id=company.id,
            is_active=True
        ).first()
        
        if not employee:
            return jsonify({
                'success': False,
                'error': 'Employee not found or inactive'
            }), 404
        
        # Create conversation
        conversation = Conversation(
            company_employee_id=data['employee_id'],
            user_id=None,  # API conversations don't have a specific user
            title=data.get('title', f"API Chat with {employee.nickname or employee.defined_employee.name}"),
            status='active'
        )
        
        db.session.add(conversation)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'conversation': {
                'id': conversation.id,
                'title': conversation.title,
                'employee': {
                    'id': employee.id,
                    'name': employee.nickname or employee.defined_employee.name,
                    'specialization': employee.defined_employee.specialization
                },
                'created_at': conversation.created_at.isoformat()
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/conversations/<conversation_id>/messages', methods=['POST'])
@require_api_key
@rate_limit('api_send_message', 200)
@audit_log('api_send_message', 'api')
def send_message(conversation_id):
    """Send a message in a conversation"""
    try:
        company = request.company
        data = request.get_json()
        
        if not data or not data.get('message'):
            return jsonify({
                'success': False,
                'error': 'message is required'
            }), 400
        
        # Verify conversation belongs to company
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            CompanyEmployee.company_id == company.id
        ).first()
        
        if not conversation:
            return jsonify({
                'success': False,
                'error': 'Conversation not found'
            }), 404
        
        if conversation.status != 'active':
            return jsonify({
                'success': False,
                'error': 'Conversation is not active'
            }), 400
        
        # Create user message
        user_message = Message(
            conversation_id=conversation_id,
            role='user',
            content=data['message']
        )
        db.session.add(user_message)
        db.session.flush()
        
        # Get conversation history for context
        previous_messages = Message.query.filter_by(
            conversation_id=conversation_id
        ).order_by(Message.created_at.asc()).all()
        
        conversation_history = []
        for msg in previous_messages[:-1]:  # Exclude the current message
            conversation_history.append({
                'role': msg.role,
                'content': msg.content
            })
        
        # Generate AI response
        ai_response = ai_service.generate_response(
            company_employee_id=conversation.company_employee_id,
            conversation_id=conversation_id,
            user_message=data['message'],
            conversation_history=conversation_history
        )
        
        # Create AI message
        ai_message = Message(
            conversation_id=conversation_id,
            role='assistant',
            content=ai_response['response'],
            metadata={
                'tokens_used': ai_response.get('tokens_used', 0),
                'model_used': ai_response.get('model_used', 'unknown'),
                'cost_usd': ai_response.get('cost_usd', 0.0),
                'compliant': ai_response.get('compliant', True),
                'api_request': True
            }
        )
        db.session.add(ai_message)
        
        # Update conversation timestamp
        conversation.updated_at = datetime.utcnow()
        
        # Update usage statistics for API calls
        today = date.today()
        usage_stat = UsageStats.query.filter_by(
            company_id=company.id,
            company_employee_id=conversation.company_employee_id,
            date=today
        ).first()
        
        if usage_stat:
            usage_stat.api_calls += 1
            usage_stat.messages_count += 1
            usage_stat.tokens_used += ai_response.get('tokens_used', 0)
            usage_stat.cost_usd += ai_response.get('cost_usd', 0.0)
        else:
            usage_stat = UsageStats(
                company_id=company.id,
                company_employee_id=conversation.company_employee_id,
                date=today,
                api_calls=1,
                messages_count=1,
                tokens_used=ai_response.get('tokens_used', 0),
                cost_usd=ai_response.get('cost_usd', 0.0)
            )
            db.session.add(usage_stat)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'response': {
                'message': ai_response['response'],
                'message_id': ai_message.id,
                'tokens_used': ai_response.get('tokens_used', 0),
                'model_used': ai_response.get('model_used', 'unknown'),
                'compliant': ai_response.get('compliant', True),
                'timestamp': ai_message.created_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/conversations/<conversation_id>', methods=['GET'])
@require_api_key
@rate_limit('api_get_conversation', 100)
@audit_log('api_get_conversation', 'api')
def get_conversation(conversation_id):
    """Get conversation details with messages"""
    try:
        company = request.company
        
        # Verify conversation belongs to company
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            CompanyEmployee.company_id == company.id
        ).first()
        
        if not conversation:
            return jsonify({
                'success': False,
                'error': 'Conversation not found'
            }), 404
        
        # Get messages with pagination
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 100)
        
        messages = Message.query.filter_by(
            conversation_id=conversation_id
        ).order_by(Message.created_at.asc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'success': True,
            'conversation': {
                'id': conversation.id,
                'title': conversation.title,
                'status': conversation.status,
                'employee': {
                    'id': conversation.employee.id,
                    'name': conversation.employee.nickname or conversation.employee.defined_employee.name,
                    'specialization': conversation.employee.defined_employee.specialization
                },
                'created_at': conversation.created_at.isoformat(),
                'updated_at': conversation.updated_at.isoformat()
            },
            'messages': [{
                'id': msg.id,
                'role': msg.role,
                'content': msg.content,
                'metadata': msg.metadata,
                'created_at': msg.created_at.isoformat()
            } for msg in messages.items],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': messages.total,
                'pages': messages.pages,
                'has_next': messages.has_next,
                'has_prev': messages.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/conversations', methods=['GET'])
@require_api_key
@rate_limit('api_list_conversations', 50)
@audit_log('api_list_conversations', 'api')
def list_conversations():
    """List all conversations for the company"""
    try:
        company = request.company
        
        # Get conversations with pagination
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        status = request.args.get('status', 'active')
        
        conversations = db.session.query(Conversation).join(CompanyEmployee).filter(
            CompanyEmployee.company_id == company.id,
            Conversation.status == status
        ).order_by(Conversation.updated_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'success': True,
            'conversations': [{
                'id': conv.id,
                'title': conv.title,
                'status': conv.status,
                'employee': {
                    'id': conv.employee.id,
                    'name': conv.employee.nickname or conv.employee.defined_employee.name,
                    'specialization': conv.employee.defined_employee.specialization
                },
                'last_message_at': conv.updated_at.isoformat(),
                'created_at': conv.created_at.isoformat()
            } for conv in conversations.items],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': conversations.total,
                'pages': conversations.pages,
                'has_next': conversations.has_next,
                'has_prev': conversations.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/usage', methods=['GET'])
@require_api_key
@rate_limit('api_get_usage', 20)
@audit_log('api_get_usage', 'api')
def get_usage_statistics():
    """Get usage statistics for the company"""
    try:
        company = request.company
        
        # Get date range from query parameters
        from datetime import datetime, timedelta
        end_date = datetime.strptime(request.args.get('end_date', datetime.now().strftime('%Y-%m-%d')), '%Y-%m-%d').date()
        start_date = datetime.strptime(request.args.get('start_date', (end_date - timedelta(days=30)).strftime('%Y-%m-%d')), '%Y-%m-%d').date()
        
        # Get usage statistics
        from sqlalchemy import func
        usage_stats = db.session.query(
            UsageStats.date,
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens'),
            func.sum(UsageStats.api_calls).label('total_api_calls'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).filter(
            UsageStats.company_id == company.id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).group_by(UsageStats.date).order_by(UsageStats.date).all()
        
        # Get employee-wise statistics
        employee_stats = db.session.query(
            CompanyEmployee.id,
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens'),
            func.sum(UsageStats.api_calls).label('total_api_calls'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).join(UsageStats).join(CompanyEmployee.defined_employee).filter(
            UsageStats.company_id == company.id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).group_by(CompanyEmployee.id).all()
        
        # Get employee details for the stats
        employee_details = {}
        for emp in CompanyEmployee.query.filter_by(company_id=company.id, is_active=True):
            employee_details[emp.id] = {
                'name': emp.nickname or emp.defined_employee.name,
                'specialization': emp.defined_employee.specialization
            }
        
        return jsonify({
            'success': True,
            'date_range': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat()
            },
            'daily_usage': [{
                'date': stat.date.isoformat(),
                'messages': int(stat.total_messages or 0),
                'tokens': int(stat.total_tokens or 0),
                'api_calls': int(stat.total_api_calls or 0),
                'cost_usd': float(stat.total_cost or 0)
            } for stat in usage_stats],
            'employee_usage': [{
                'employee_id': stat.id,
                'employee_name': employee_details.get(stat.id, {}).get('name', 'Unknown'),
                'specialization': employee_details.get(stat.id, {}).get('specialization', 'Unknown'),
                'messages': int(stat.total_messages or 0),
                'tokens': int(stat.total_tokens or 0),
                'api_calls': int(stat.total_api_calls or 0),
                'cost_usd': float(stat.total_cost or 0)
            } for stat in employee_stats],
            'totals': {
                'messages': sum(int(stat.total_messages or 0) for stat in usage_stats),
                'tokens': sum(int(stat.total_tokens or 0) for stat in usage_stats),
                'api_calls': sum(int(stat.total_api_calls or 0) for stat in usage_stats),
                'cost_usd': sum(float(stat.total_cost or 0) for stat in usage_stats)
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/quick-chat', methods=['POST'])
@require_api_key
@rate_limit('api_quick_chat', 100)
@audit_log('api_quick_chat', 'api')
def quick_chat():
    """Send a quick message without creating a persistent conversation"""
    try:
        company = request.company
        data = request.get_json()
        
        if not data or not data.get('employee_id') or not data.get('message'):
            return jsonify({
                'success': False,
                'error': 'employee_id and message are required'
            }), 400
        
        # Verify employee belongs to company
        employee = CompanyEmployee.query.filter_by(
            id=data['employee_id'],
            company_id=company.id,
            is_active=True
        ).first()
        
        if not employee:
            return jsonify({
                'success': False,
                'error': 'Employee not found or inactive'
            }), 404
        
        # Generate AI response without creating conversation
        ai_response = ai_service.generate_response(
            company_employee_id=data['employee_id'],
            conversation_id=str(uuid.uuid4()),  # Temporary ID
            user_message=data['message'],
            conversation_history=data.get('context', [])
        )
        
        # Update usage statistics for API calls
        today = date.today()
        usage_stat = UsageStats.query.filter_by(
            company_id=company.id,
            company_employee_id=data['employee_id'],
            date=today
        ).first()
        
        if usage_stat:
            usage_stat.api_calls += 1
            usage_stat.messages_count += 1
            usage_stat.tokens_used += ai_response.get('tokens_used', 0)
            usage_stat.cost_usd += ai_response.get('cost_usd', 0.0)
        else:
            usage_stat = UsageStats(
                company_id=company.id,
                company_employee_id=data['employee_id'],
                date=today,
                api_calls=1,
                messages_count=1,
                tokens_used=ai_response.get('tokens_used', 0),
                cost_usd=ai_response.get('cost_usd', 0.0)
            )
            db.session.add(usage_stat)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'response': {
                'message': ai_response['response'],
                'tokens_used': ai_response.get('tokens_used', 0),
                'model_used': ai_response.get('model_used', 'unknown'),
                'compliant': ai_response.get('compliant', True),
                'timestamp': datetime.utcnow().isoformat()
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_external_bp.route('/health', methods=['GET'])
@require_api_key
def api_health_check():
    """Health check endpoint for API"""
    return jsonify({
        'success': True,
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'company_id': request.company.id
    }), 200

