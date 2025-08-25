from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import db, User, CompanyEmployee, Conversation, Message
from src.services.ai_service import ai_service
from datetime import datetime

conversations_bp = Blueprint('conversations', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@conversations_bp.route('/', methods=['GET'])
@jwt_required()
def get_conversations():
    """Get all conversations for the current user"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get conversations for all company employees
        conversations = db.session.query(Conversation).join(CompanyEmployee).filter(
            CompanyEmployee.company_id == user.company_id,
            Conversation.user_id == user.id
        ).order_by(Conversation.updated_at.desc()).all()
        
        return jsonify({
            'conversations': [{
                'id': conv.id,
                'title': conv.title,
                'status': conv.status,
                'employee': {
                    'id': conv.employee.id,
                    'nickname': conv.employee.nickname or conv.employee.defined_employee.name,
                    'specialization': conv.employee.defined_employee.specialization
                },
                'last_message_at': conv.updated_at.isoformat(),
                'created_at': conv.created_at.isoformat()
            } for conv in conversations]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/', methods=['POST'])
@jwt_required()
def create_conversation():
    """Create a new conversation with an employee"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if not data.get('company_employee_id'):
            return jsonify({'error': 'company_employee_id is required'}), 400
        
        # Verify employee belongs to user's company
        employee = CompanyEmployee.query.filter_by(
            id=data['company_employee_id'],
            company_id=user.company_id,
            is_active=True
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found or inactive'}), 404
        
        # Create conversation
        conversation = Conversation(
            company_employee_id=data['company_employee_id'],
            user_id=user.id,
            title=data.get('title', f"Chat with {employee.nickname or employee.defined_employee.name}"),
            status='active'
        )
        
        db.session.add(conversation)
        db.session.commit()
        
        return jsonify({
            'message': 'Conversation created successfully',
            'conversation': {
                'id': conversation.id,
                'title': conversation.title,
                'employee': {
                    'id': employee.id,
                    'nickname': employee.nickname or employee.defined_employee.name,
                    'specialization': employee.defined_employee.specialization
                }
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/<conversation_id>', methods=['GET'])
@jwt_required()
def get_conversation(conversation_id):
    """Get conversation details with messages"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify conversation belongs to user
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            CompanyEmployee.company_id == user.company_id
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        # Get messages
        messages = Message.query.filter_by(
            conversation_id=conversation_id
        ).order_by(Message.created_at.asc()).all()
        
        return jsonify({
            'conversation': {
                'id': conversation.id,
                'title': conversation.title,
                'status': conversation.status,
                'employee': {
                    'id': conversation.employee.id,
                    'nickname': conversation.employee.nickname or conversation.employee.defined_employee.name,
                    'specialization': conversation.employee.defined_employee.specialization
                },
                'messages': [{
                    'id': msg.id,
                    'role': msg.role,
                    'content': msg.content,
                    'metadata': msg.metadata,
                    'created_at': msg.created_at.isoformat()
                } for msg in messages],
                'created_at': conversation.created_at.isoformat(),
                'updated_at': conversation.updated_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/<conversation_id>/messages', methods=['POST'])
@jwt_required()
def send_message(conversation_id):
    """Send a message in a conversation"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if not data.get('content'):
            return jsonify({'error': 'Message content is required'}), 400
        
        # Verify conversation belongs to user
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            CompanyEmployee.company_id == user.company_id
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        if conversation.status != 'active':
            return jsonify({'error': 'Cannot send message to inactive conversation'}), 400
        
        # Create user message
        user_message = Message(
            conversation_id=conversation_id,
            role='user',
            content=data['content']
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
            user_message=data['content'],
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
                'error': ai_response.get('error')
            }
        )
        db.session.add(ai_message)
        
        # Update conversation timestamp
        conversation.updated_at = datetime.utcnow()
        
        # Update conversation title if it's the first message
        if len(previous_messages) == 1:  # Only user message exists
            # Generate a title based on the first message
            title = data['content'][:50] + "..." if len(data['content']) > 50 else data['content']
            conversation.title = title
        
        db.session.commit()
        
        return jsonify({
            'message': 'Message sent successfully',
            'user_message': {
                'id': user_message.id,
                'role': user_message.role,
                'content': user_message.content,
                'created_at': user_message.created_at.isoformat()
            },
            'ai_message': {
                'id': ai_message.id,
                'role': ai_message.role,
                'content': ai_message.content,
                'metadata': ai_message.metadata,
                'created_at': ai_message.created_at.isoformat()
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/<conversation_id>/title', methods=['PUT'])
@jwt_required()
def update_conversation_title(conversation_id):
    """Update conversation title"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if not data.get('title'):
            return jsonify({'error': 'Title is required'}), 400
        
        # Verify conversation belongs to user
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            CompanyEmployee.company_id == user.company_id
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        conversation.title = data['title']
        conversation.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Conversation title updated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/<conversation_id>/archive', methods=['POST'])
@jwt_required()
def archive_conversation(conversation_id):
    """Archive a conversation"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify conversation belongs to user
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            CompanyEmployee.company_id == user.company_id
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        conversation.status = 'archived'
        conversation.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Conversation archived successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/<conversation_id>/restore', methods=['POST'])
@jwt_required()
def restore_conversation(conversation_id):
    """Restore an archived conversation"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify conversation belongs to user
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            CompanyEmployee.company_id == user.company_id
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        conversation.status = 'active'
        conversation.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Conversation restored successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@conversations_bp.route('/<conversation_id>', methods=['DELETE'])
@jwt_required()
def delete_conversation(conversation_id):
    """Delete a conversation permanently"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify conversation belongs to user
        conversation = db.session.query(Conversation).join(CompanyEmployee).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
            CompanyEmployee.company_id == user.company_id
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        # Delete all messages first (cascade should handle this, but being explicit)
        Message.query.filter_by(conversation_id=conversation_id).delete()
        
        # Delete conversation
        db.session.delete(conversation)
        db.session.commit()
        
        return jsonify({'message': 'Conversation deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

