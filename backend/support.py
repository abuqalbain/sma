from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import db, User, Company, SupportTicket
from src.middleware.security import require_permission, rate_limit, audit_log
from src.services.support_agent_service import support_agent
from datetime import datetime
import json

support_bp = Blueprint('support', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@support_bp.route('/health-check', methods=['GET'])
@jwt_required()
@require_permission('view_analytics')
@rate_limit('health_check', 20)
def get_company_health():
    """Get company health score and metrics"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        health_score = support_agent.calculate_company_health(user.company_id)
        
        return jsonify({
            'success': True,
            'health_score': health_score,
            'company_id': user.company_id,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/tickets', methods=['GET'])
@jwt_required()
@require_permission('view_support')
@rate_limit('view_tickets', 50)
def get_support_tickets():
    """Get support tickets for the company"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get query parameters
        status = request.args.get('status')
        category = request.args.get('category')
        priority = request.args.get('priority')
        page = int(request.args.get('page', 1))
        per_page = min(int(request.args.get('per_page', 20)), 100)
        
        # Build query
        query = SupportTicket.query.filter_by(company_id=user.company_id)
        
        if status:
            query = query.filter_by(status=status)
        if category:
            query = query.filter_by(category=category)
        if priority:
            query = query.filter_by(priority=priority)
        
        # Paginate results
        tickets = query.order_by(SupportTicket.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'success': True,
            'tickets': [{
                'id': ticket.id,
                'title': ticket.title,
                'description': ticket.description,
                'status': ticket.status,
                'priority': ticket.priority,
                'category': ticket.category,
                'ai_response': ticket.ai_response,
                'human_response': ticket.human_response,
                'metadata': ticket.metadata,
                'created_at': ticket.created_at.isoformat(),
                'updated_at': ticket.updated_at.isoformat() if ticket.updated_at else None,
                'resolved_at': ticket.resolved_at.isoformat() if ticket.resolved_at else None
            } for ticket in tickets.items],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': tickets.total,
                'pages': tickets.pages,
                'has_next': tickets.has_next,
                'has_prev': tickets.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/tickets', methods=['POST'])
@jwt_required()
@require_permission('create_support_ticket')
@rate_limit('create_ticket', 10)
@audit_log('create_support_ticket', 'support')
def create_support_ticket():
    """Create a new support ticket"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        # Validate required fields
        if not data.get('title') or not data.get('description'):
            return jsonify({'error': 'Title and description are required'}), 400
        
        # Create ticket
        ticket = SupportTicket(
            company_id=user.company_id,
            user_id=user.id,
            title=data['title'],
            description=data['description'],
            priority=data.get('priority', 'medium'),
            category=data.get('category', 'general'),
            status='open',
            metadata=data.get('metadata', {})
        )
        
        db.session.add(ticket)
        db.session.commit()
        
        # Generate AI response
        ai_response = support_agent.generate_support_response(ticket)
        if ai_response:
            ticket.ai_response = ai_response
            db.session.commit()
        
        return jsonify({
            'success': True,
            'ticket': {
                'id': ticket.id,
                'title': ticket.title,
                'description': ticket.description,
                'status': ticket.status,
                'priority': ticket.priority,
                'category': ticket.category,
                'ai_response': ticket.ai_response,
                'created_at': ticket.created_at.isoformat()
            }
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/tickets/<ticket_id>', methods=['PUT'])
@jwt_required()
@require_permission('update_support_ticket')
@rate_limit('update_ticket', 20)
@audit_log('update_support_ticket', 'support')
def update_support_ticket(ticket_id):
    """Update a support ticket"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        ticket = SupportTicket.query.filter_by(
            id=ticket_id,
            company_id=user.company_id
        ).first()
        
        if not ticket:
            return jsonify({'error': 'Ticket not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        if 'status' in data:
            ticket.status = data['status']
            if data['status'] == 'resolved':
                ticket.resolved_at = datetime.utcnow()
        
        if 'priority' in data:
            ticket.priority = data['priority']
        
        if 'human_response' in data:
            ticket.human_response = data['human_response']
        
        if 'metadata' in data:
            ticket.metadata = {**(ticket.metadata or {}), **data['metadata']}
        
        ticket.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'ticket': {
                'id': ticket.id,
                'title': ticket.title,
                'status': ticket.status,
                'priority': ticket.priority,
                'ai_response': ticket.ai_response,
                'human_response': ticket.human_response,
                'updated_at': ticket.updated_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/chat', methods=['POST'])
@jwt_required()
@require_permission('use_support_chat')
@rate_limit('support_chat', 30)
@audit_log('support_chat', 'support')
def support_chat():
    """Chat with AI support agent"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if not data.get('message'):
            return jsonify({'error': 'Message is required'}), 400
        
        user_message = data['message']
        conversation_history = data.get('conversation_history', [])
        
        # Get AI response
        ai_response = support_agent.handle_support_chat(
            user.company_id, user_message, conversation_history
        )
        
        return jsonify({
            'success': True,
            'response': ai_response,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/monitoring/start', methods=['POST'])
@jwt_required()
@require_permission('admin_access')
@rate_limit('monitoring_control', 5)
@audit_log('start_monitoring', 'support')
def start_monitoring():
    """Start the support agent monitoring service (Admin only)"""
    try:
        user = get_current_user()
        if not user or user.role != 'super_admin':
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        support_agent.start_monitoring()
        
        return jsonify({
            'success': True,
            'message': 'Support agent monitoring started',
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/monitoring/stop', methods=['POST'])
@jwt_required()
@require_permission('admin_access')
@rate_limit('monitoring_control', 5)
@audit_log('stop_monitoring', 'support')
def stop_monitoring():
    """Stop the support agent monitoring service (Admin only)"""
    try:
        user = get_current_user()
        if not user or user.role != 'super_admin':
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        support_agent.stop_monitoring()
        
        return jsonify({
            'success': True,
            'message': 'Support agent monitoring stopped',
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/monitoring/status', methods=['GET'])
@jwt_required()
@require_permission('admin_access')
@rate_limit('monitoring_status', 10)
def get_monitoring_status():
    """Get monitoring service status (Admin only)"""
    try:
        user = get_current_user()
        if not user or user.role != 'super_admin':
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        return jsonify({
            'success': True,
            'monitoring_active': support_agent.monitoring_active,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/insights/<company_id>', methods=['GET'])
@jwt_required()
@require_permission('admin_access')
@rate_limit('company_insights', 10)
@audit_log('view_company_insights', 'support')
def get_company_insights(company_id):
    """Get AI-generated insights for a specific company (Admin only)"""
    try:
        user = get_current_user()
        if not user or user.role != 'super_admin':
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        # Verify company exists
        company = Company.query.get(company_id)
        if not company:
            return jsonify({'error': 'Company not found'}), 404
        
        # Generate insights
        insights = support_agent.analyze_company_performance(company_id)
        health_score = support_agent.calculate_company_health(company_id)
        
        return jsonify({
            'success': True,
            'company_id': company_id,
            'company_name': company.name,
            'health_score': health_score,
            'insights': insights,
            'generated_at': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/alerts', methods=['GET'])
@jwt_required()
@require_permission('view_support')
@rate_limit('view_alerts', 30)
def get_support_alerts():
    """Get recent support alerts and notifications"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get recent auto-generated tickets (alerts)
        alerts = SupportTicket.query.filter_by(
            company_id=user.company_id
        ).filter(
            SupportTicket.metadata['auto_generated'].astext.cast(db.Boolean) == True
        ).order_by(SupportTicket.created_at.desc()).limit(10).all()
        
        return jsonify({
            'success': True,
            'alerts': [{
                'id': alert.id,
                'title': alert.title,
                'description': alert.description[:200] + '...' if len(alert.description) > 200 else alert.description,
                'priority': alert.priority,
                'category': alert.category,
                'status': alert.status,
                'alert_type': alert.metadata.get('alert_type', 'unknown'),
                'created_at': alert.created_at.isoformat()
            } for alert in alerts]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@support_bp.route('/feedback', methods=['POST'])
@jwt_required()
@require_permission('provide_feedback')
@rate_limit('support_feedback', 10)
@audit_log('support_feedback', 'support')
def submit_support_feedback():
    """Submit feedback about support experience"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if not data.get('rating') or not data.get('feedback'):
            return jsonify({'error': 'Rating and feedback are required'}), 400
        
        # Create feedback ticket
        feedback_ticket = SupportTicket(
            company_id=user.company_id,
            user_id=user.id,
            title=f"Support Feedback - Rating: {data['rating']}/5",
            description=data['feedback'],
            priority='low',
            category='feedback',
            status='open',
            metadata={
                'rating': data['rating'],
                'feedback_type': 'support_experience',
                'ticket_id': data.get('ticket_id'),  # Reference to original ticket if provided
                'auto_generated': False
            }
        )
        
        db.session.add(feedback_ticket)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Thank you for your feedback!',
            'feedback_id': feedback_ticket.id
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

