from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import (db, User, Company, CompanyEmployee, UsageStats, 
                                Message, Conversation, ActivityLog, DefinedEmployee)
from src.middleware.security import require_permission, rate_limit, audit_log
from datetime import datetime, timedelta, date
from sqlalchemy import func, desc, and_, or_
import json

analytics_bp = Blueprint('analytics', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@analytics_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@require_permission('view_analytics')
@rate_limit('analytics_dashboard', 100)
def get_analytics_dashboard():
    """Get comprehensive analytics dashboard"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get date range from query parameters
        end_date = datetime.strptime(
            request.args.get('end_date', datetime.now().strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        start_date = datetime.strptime(
            request.args.get('start_date', (end_date - timedelta(days=30)).strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        
        company_id = user.company_id
        
        # Get basic statistics
        total_employees = CompanyEmployee.query.filter_by(
            company_id=company_id, 
            is_active=True
        ).count()
        
        total_conversations = db.session.query(Conversation).join(CompanyEmployee).filter(
            CompanyEmployee.company_id == company_id
        ).count()
        
        active_conversations = db.session.query(Conversation).join(CompanyEmployee).filter(
            CompanyEmployee.company_id == company_id,
            Conversation.status == 'active'
        ).count()
        
        # Get usage statistics for the period
        usage_stats = db.session.query(
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens'),
            func.sum(UsageStats.api_calls).label('total_api_calls'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).filter(
            UsageStats.company_id == company_id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).first()
        
        # Get daily usage trend
        daily_usage = db.session.query(
            UsageStats.date,
            func.sum(UsageStats.messages_count).label('messages'),
            func.sum(UsageStats.tokens_used).label('tokens'),
            func.sum(UsageStats.api_calls).label('api_calls'),
            func.sum(UsageStats.cost_usd).label('cost')
        ).filter(
            UsageStats.company_id == company_id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).group_by(UsageStats.date).order_by(UsageStats.date).all()
        
        # Get employee performance
        employee_performance = db.session.query(
            CompanyEmployee.id,
            func.sum(UsageStats.messages_count).label('messages'),
            func.sum(UsageStats.tokens_used).label('tokens'),
            func.sum(UsageStats.cost_usd).label('cost'),
            func.avg(UsageStats.tokens_used / func.nullif(UsageStats.messages_count, 0)).label('avg_tokens_per_message')
        ).join(UsageStats).filter(
            UsageStats.company_id == company_id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).group_by(CompanyEmployee.id).all()
        
        # Get employee details
        employees = {emp.id: emp for emp in CompanyEmployee.query.filter_by(company_id=company_id)}
        
        # Get most active users
        most_active_users = db.session.query(
            User.id,
            User.first_name,
            User.last_name,
            User.email,
            func.count(Message.id).label('message_count')
        ).join(Conversation, User.id == Conversation.user_id).join(
            Message, Conversation.id == Message.conversation_id
        ).join(CompanyEmployee, Conversation.company_employee_id == CompanyEmployee.id).filter(
            CompanyEmployee.company_id == company_id,
            Message.role == 'user',
            Message.created_at >= start_date,
            Message.created_at <= end_date + timedelta(days=1)
        ).group_by(User.id).order_by(desc('message_count')).limit(10).all()
        
        # Calculate response times (average time between user message and AI response)
        response_times = db.session.query(
            func.avg(
                func.extract('epoch', 
                    func.lead(Message.created_at).over(
                        partition_by=Message.conversation_id,
                        order_by=Message.created_at
                    ) - Message.created_at
                )
            ).label('avg_response_time')
        ).join(Conversation).join(CompanyEmployee).filter(
            CompanyEmployee.company_id == company_id,
            Message.role == 'user',
            Message.created_at >= start_date,
            Message.created_at <= end_date + timedelta(days=1)
        ).first()
        
        return jsonify({
            'date_range': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat()
            },
            'overview': {
                'total_employees': total_employees,
                'total_conversations': total_conversations,
                'active_conversations': active_conversations,
                'total_messages': int(usage_stats.total_messages or 0),
                'total_tokens': int(usage_stats.total_tokens or 0),
                'total_api_calls': int(usage_stats.total_api_calls or 0),
                'total_cost': float(usage_stats.total_cost or 0),
                'avg_response_time_seconds': float(response_times.avg_response_time or 0)
            },
            'daily_usage': [{
                'date': day.date.isoformat(),
                'messages': int(day.messages or 0),
                'tokens': int(day.tokens or 0),
                'api_calls': int(day.api_calls or 0),
                'cost': float(day.cost or 0)
            } for day in daily_usage],
            'employee_performance': [{
                'employee_id': perf.id,
                'employee_name': employees[perf.id].nickname or employees[perf.id].defined_employee.name,
                'specialization': employees[perf.id].defined_employee.specialization,
                'messages': int(perf.messages or 0),
                'tokens': int(perf.tokens or 0),
                'cost': float(perf.cost or 0),
                'avg_tokens_per_message': float(perf.avg_tokens_per_message or 0)
            } for perf in employee_performance if perf.id in employees],
            'most_active_users': [{
                'user_id': user.id,
                'name': f"{user.first_name} {user.last_name}",
                'email': user.email,
                'message_count': int(user.message_count)
            } for user in most_active_users]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@analytics_bp.route('/employee/<employee_id>/performance', methods=['GET'])
@jwt_required()
@require_permission('view_analytics')
@rate_limit('employee_performance', 50)
@audit_log('view_employee_performance', 'analytics')
def get_employee_performance(employee_id):
    """Get detailed performance analytics for a specific employee"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify employee belongs to user's company
        employee = CompanyEmployee.query.filter_by(
            id=employee_id,
            company_id=user.company_id
        ).first()
        
        if not employee:
            return jsonify({'error': 'Employee not found'}), 404
        
        # Get date range
        end_date = datetime.strptime(
            request.args.get('end_date', datetime.now().strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        start_date = datetime.strptime(
            request.args.get('start_date', (end_date - timedelta(days=30)).strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        
        # Get usage statistics
        usage_stats = db.session.query(
            UsageStats.date,
            UsageStats.messages_count,
            UsageStats.tokens_used,
            UsageStats.api_calls,
            UsageStats.cost_usd
        ).filter(
            UsageStats.company_employee_id == employee_id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).order_by(UsageStats.date).all()
        
        # Get conversation statistics
        conversations = db.session.query(
            Conversation.id,
            Conversation.title,
            Conversation.status,
            Conversation.created_at,
            Conversation.updated_at,
            func.count(Message.id).label('message_count')
        ).outerjoin(Message).filter(
            Conversation.company_employee_id == employee_id,
            Conversation.created_at >= start_date,
            Conversation.created_at <= end_date + timedelta(days=1)
        ).group_by(Conversation.id).order_by(desc(Conversation.updated_at)).all()
        
        # Get user satisfaction metrics (based on conversation length and frequency)
        user_engagement = db.session.query(
            User.id,
            User.first_name,
            User.last_name,
            func.count(distinct(Conversation.id)).label('conversation_count'),
            func.count(Message.id).label('message_count'),
            func.avg(func.extract('epoch', 
                Conversation.updated_at - Conversation.created_at
            )).label('avg_conversation_duration')
        ).join(Conversation, User.id == Conversation.user_id).outerjoin(
            Message, Conversation.id == Message.conversation_id
        ).filter(
            Conversation.company_employee_id == employee_id,
            Conversation.created_at >= start_date,
            Conversation.created_at <= end_date + timedelta(days=1)
        ).group_by(User.id).order_by(desc('message_count')).all()
        
        # Get compliance statistics
        compliance_stats = db.session.query(
            func.count(Message.id).label('total_responses'),
            func.sum(
                func.case(
                    (Message.metadata['compliant'].astext.cast(db.Boolean) == True, 1),
                    else_=0
                )
            ).label('compliant_responses')
        ).filter(
            Message.conversation_id.in_(
                db.session.query(Conversation.id).filter(
                    Conversation.company_employee_id == employee_id
                )
            ),
            Message.role == 'assistant',
            Message.created_at >= start_date,
            Message.created_at <= end_date + timedelta(days=1)
        ).first()
        
        # Calculate totals
        total_messages = sum(stat.messages_count for stat in usage_stats)
        total_tokens = sum(stat.tokens_used for stat in usage_stats)
        total_cost = sum(stat.cost_usd for stat in usage_stats)
        total_api_calls = sum(stat.api_calls for stat in usage_stats)
        
        compliance_rate = 0
        if compliance_stats.total_responses and compliance_stats.total_responses > 0:
            compliance_rate = (compliance_stats.compliant_responses / compliance_stats.total_responses) * 100
        
        return jsonify({
            'employee': {
                'id': employee.id,
                'name': employee.nickname or employee.defined_employee.name,
                'specialization': employee.defined_employee.specialization,
                'description': employee.defined_employee.description
            },
            'date_range': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat()
            },
            'summary': {
                'total_messages': total_messages,
                'total_tokens': total_tokens,
                'total_cost': float(total_cost),
                'total_api_calls': total_api_calls,
                'total_conversations': len(conversations),
                'compliance_rate': float(compliance_rate),
                'avg_tokens_per_message': float(total_tokens / total_messages) if total_messages > 0 else 0
            },
            'daily_usage': [{
                'date': stat.date.isoformat(),
                'messages': stat.messages_count,
                'tokens': stat.tokens_used,
                'api_calls': stat.api_calls,
                'cost': float(stat.cost_usd)
            } for stat in usage_stats],
            'conversations': [{
                'id': conv.id,
                'title': conv.title,
                'status': conv.status,
                'message_count': int(conv.message_count),
                'created_at': conv.created_at.isoformat(),
                'updated_at': conv.updated_at.isoformat(),
                'duration_hours': float((conv.updated_at - conv.created_at).total_seconds() / 3600)
            } for conv in conversations],
            'user_engagement': [{
                'user_id': user.id,
                'name': f"{user.first_name} {user.last_name}",
                'conversation_count': int(user.conversation_count),
                'message_count': int(user.message_count),
                'avg_conversation_duration_hours': float(user.avg_conversation_duration / 3600) if user.avg_conversation_duration else 0
            } for user in user_engagement]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@analytics_bp.route('/cost-analysis', methods=['GET'])
@jwt_required()
@require_permission('view_analytics')
@rate_limit('cost_analysis', 30)
@audit_log('view_cost_analysis', 'analytics')
def get_cost_analysis():
    """Get detailed cost analysis and projections"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get date range
        end_date = datetime.strptime(
            request.args.get('end_date', datetime.now().strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        start_date = datetime.strptime(
            request.args.get('start_date', (end_date - timedelta(days=30)).strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        
        company_id = user.company_id
        
        # Get cost breakdown by employee
        employee_costs = db.session.query(
            CompanyEmployee.id,
            func.sum(UsageStats.cost_usd).label('total_cost'),
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens')
        ).join(UsageStats).filter(
            UsageStats.company_id == company_id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).group_by(CompanyEmployee.id).all()
        
        # Get cost breakdown by model
        model_costs = db.session.query(
            Message.metadata['model_used'].astext.label('model'),
            func.count(Message.id).label('usage_count'),
            func.sum(Message.metadata['cost_usd'].astext.cast(db.Float)).label('total_cost'),
            func.sum(Message.metadata['tokens_used'].astext.cast(db.Integer)).label('total_tokens')
        ).join(Conversation).join(CompanyEmployee).filter(
            CompanyEmployee.company_id == company_id,
            Message.role == 'assistant',
            Message.created_at >= start_date,
            Message.created_at <= end_date + timedelta(days=1)
        ).group_by(Message.metadata['model_used'].astext).all()
        
        # Get daily cost trend
        daily_costs = db.session.query(
            UsageStats.date,
            func.sum(UsageStats.cost_usd).label('cost'),
            func.sum(UsageStats.messages_count).label('messages')
        ).filter(
            UsageStats.company_id == company_id,
            UsageStats.date >= start_date,
            UsageStats.date <= end_date
        ).group_by(UsageStats.date).order_by(UsageStats.date).all()
        
        # Calculate projections
        if len(daily_costs) > 7:  # Need at least a week of data
            recent_week_avg = sum(day.cost for day in daily_costs[-7:]) / 7
            monthly_projection = recent_week_avg * 30
            yearly_projection = recent_week_avg * 365
        else:
            recent_week_avg = 0
            monthly_projection = 0
            yearly_projection = 0
        
        # Get employee details
        employees = {emp.id: emp for emp in CompanyEmployee.query.filter_by(company_id=company_id)}
        
        # Calculate cost efficiency metrics
        total_cost = sum(day.cost for day in daily_costs)
        total_messages = sum(day.messages for day in daily_costs)
        cost_per_message = total_cost / total_messages if total_messages > 0 else 0
        
        return jsonify({
            'date_range': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat()
            },
            'summary': {
                'total_cost': float(total_cost),
                'total_messages': int(total_messages),
                'cost_per_message': float(cost_per_message),
                'daily_average': float(total_cost / len(daily_costs)) if daily_costs else 0
            },
            'projections': {
                'daily_average_recent': float(recent_week_avg),
                'monthly_projection': float(monthly_projection),
                'yearly_projection': float(yearly_projection)
            },
            'daily_costs': [{
                'date': day.date.isoformat(),
                'cost': float(day.cost),
                'messages': int(day.messages),
                'cost_per_message': float(day.cost / day.messages) if day.messages > 0 else 0
            } for day in daily_costs],
            'employee_costs': [{
                'employee_id': cost.id,
                'employee_name': employees[cost.id].nickname or employees[cost.id].defined_employee.name,
                'specialization': employees[cost.id].defined_employee.specialization,
                'total_cost': float(cost.total_cost),
                'total_messages': int(cost.total_messages),
                'total_tokens': int(cost.total_tokens),
                'cost_per_message': float(cost.total_cost / cost.total_messages) if cost.total_messages > 0 else 0
            } for cost in employee_costs if cost.id in employees],
            'model_costs': [{
                'model': cost.model or 'unknown',
                'usage_count': int(cost.usage_count),
                'total_cost': float(cost.total_cost or 0),
                'total_tokens': int(cost.total_tokens or 0),
                'cost_per_usage': float((cost.total_cost or 0) / cost.usage_count) if cost.usage_count > 0 else 0
            } for cost in model_costs]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@analytics_bp.route('/user-activity', methods=['GET'])
@jwt_required()
@require_permission('view_analytics')
@rate_limit('user_activity', 30)
@audit_log('view_user_activity', 'analytics')
def get_user_activity():
    """Get user activity and engagement analytics"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get date range
        end_date = datetime.strptime(
            request.args.get('end_date', datetime.now().strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        start_date = datetime.strptime(
            request.args.get('start_date', (end_date - timedelta(days=30)).strftime('%Y-%m-%d')), 
            '%Y-%m-%d'
        ).date()
        
        company_id = user.company_id
        
        # Get user activity statistics
        user_activity = db.session.query(
            User.id,
            User.first_name,
            User.last_name,
            User.email,
            User.last_login,
            func.count(distinct(Conversation.id)).label('conversation_count'),
            func.count(Message.id).label('message_count'),
            func.max(Message.created_at).label('last_message_at'),
            func.count(distinct(func.date(Message.created_at))).label('active_days')
        ).outerjoin(Conversation, User.id == Conversation.user_id).outerjoin(
            Message, and_(
                Conversation.id == Message.conversation_id,
                Message.role == 'user'
            )
        ).join(CompanyEmployee, Conversation.company_employee_id == CompanyEmployee.id).filter(
            User.company_id == company_id,
            or_(
                Message.created_at.is_(None),
                and_(
                    Message.created_at >= start_date,
                    Message.created_at <= end_date + timedelta(days=1)
                )
            )
        ).group_by(User.id).order_by(desc('message_count')).all()
        
        # Get daily active users
        daily_active_users = db.session.query(
            func.date(Message.created_at).label('date'),
            func.count(distinct(User.id)).label('active_users')
        ).join(Conversation, Message.conversation_id == Conversation.id).join(
            User, Conversation.user_id == User.id
        ).join(CompanyEmployee, Conversation.company_employee_id == CompanyEmployee.id).filter(
            CompanyEmployee.company_id == company_id,
            Message.role == 'user',
            Message.created_at >= start_date,
            Message.created_at <= end_date + timedelta(days=1)
        ).group_by(func.date(Message.created_at)).order_by('date').all()
        
        # Get user engagement by employee
        user_employee_engagement = db.session.query(
            CompanyEmployee.id.label('employee_id'),
            func.count(distinct(User.id)).label('unique_users'),
            func.count(Message.id).label('total_messages'),
            func.avg(func.extract('epoch', 
                Conversation.updated_at - Conversation.created_at
            )).label('avg_conversation_duration')
        ).join(Conversation, CompanyEmployee.id == Conversation.company_employee_id).join(
            User, Conversation.user_id == User.id
        ).outerjoin(Message, and_(
            Conversation.id == Message.conversation_id,
            Message.role == 'user'
        )).filter(
            CompanyEmployee.company_id == company_id,
            or_(
                Message.created_at.is_(None),
                and_(
                    Message.created_at >= start_date,
                    Message.created_at <= end_date + timedelta(days=1)
                )
            )
        ).group_by(CompanyEmployee.id).all()
        
        # Get employee details
        employees = {emp.id: emp for emp in CompanyEmployee.query.filter_by(company_id=company_id)}
        
        return jsonify({
            'date_range': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat()
            },
            'user_activity': [{
                'user_id': activity.id,
                'name': f"{activity.first_name} {activity.last_name}",
                'email': activity.email,
                'last_login': activity.last_login.isoformat() if activity.last_login else None,
                'conversation_count': int(activity.conversation_count or 0),
                'message_count': int(activity.message_count or 0),
                'last_message_at': activity.last_message_at.isoformat() if activity.last_message_at else None,
                'active_days': int(activity.active_days or 0)
            } for activity in user_activity],
            'daily_active_users': [{
                'date': day.date.isoformat(),
                'active_users': int(day.active_users)
            } for day in daily_active_users],
            'employee_engagement': [{
                'employee_id': engagement.employee_id,
                'employee_name': employees[engagement.employee_id].nickname or employees[engagement.employee_id].defined_employee.name,
                'specialization': employees[engagement.employee_id].defined_employee.specialization,
                'unique_users': int(engagement.unique_users or 0),
                'total_messages': int(engagement.total_messages or 0),
                'avg_conversation_duration_hours': float(engagement.avg_conversation_duration / 3600) if engagement.avg_conversation_duration else 0
            } for engagement in user_employee_engagement if engagement.employee_id in employees]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@analytics_bp.route('/export', methods=['POST'])
@jwt_required()
@require_permission('export_analytics')
@rate_limit('export_analytics', 5)
@audit_log('export_analytics', 'analytics')
def export_analytics():
    """Export analytics data in various formats"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        export_type = data.get('type', 'usage')  # usage, cost, user_activity
        format_type = data.get('format', 'json')  # json, csv
        
        # Get date range
        end_date = datetime.strptime(data.get('end_date', datetime.now().strftime('%Y-%m-%d')), '%Y-%m-%d').date()
        start_date = datetime.strptime(data.get('start_date', (end_date - timedelta(days=30)).strftime('%Y-%m-%d')), '%Y-%m-%d').date()
        
        company_id = user.company_id
        
        if export_type == 'usage':
            # Export usage statistics
            usage_data = db.session.query(
                UsageStats.date,
                CompanyEmployee.id.label('employee_id'),
                UsageStats.messages_count,
                UsageStats.tokens_used,
                UsageStats.api_calls,
                UsageStats.cost_usd
            ).join(CompanyEmployee).filter(
                UsageStats.company_id == company_id,
                UsageStats.date >= start_date,
                UsageStats.date <= end_date
            ).order_by(UsageStats.date, CompanyEmployee.id).all()
            
            # Get employee names
            employees = {emp.id: emp.nickname or emp.defined_employee.name 
                        for emp in CompanyEmployee.query.filter_by(company_id=company_id)}
            
            export_data = [{
                'date': row.date.isoformat(),
                'employee_id': row.employee_id,
                'employee_name': employees.get(row.employee_id, 'Unknown'),
                'messages': row.messages_count,
                'tokens': row.tokens_used,
                'api_calls': row.api_calls,
                'cost_usd': float(row.cost_usd)
            } for row in usage_data]
        
        elif export_type == 'conversations':
            # Export conversation data
            conversations = db.session.query(
                Conversation.id,
                Conversation.title,
                Conversation.status,
                Conversation.created_at,
                Conversation.updated_at,
                CompanyEmployee.id.label('employee_id'),
                User.email.label('user_email'),
                func.count(Message.id).label('message_count')
            ).join(CompanyEmployee).outerjoin(User).outerjoin(Message).filter(
                CompanyEmployee.company_id == company_id,
                Conversation.created_at >= start_date,
                Conversation.created_at <= end_date + timedelta(days=1)
            ).group_by(
                Conversation.id, CompanyEmployee.id, User.email
            ).order_by(Conversation.created_at.desc()).all()
            
            employees = {emp.id: emp.nickname or emp.defined_employee.name 
                        for emp in CompanyEmployee.query.filter_by(company_id=company_id)}
            
            export_data = [{
                'conversation_id': conv.id,
                'title': conv.title,
                'status': conv.status,
                'employee_id': conv.employee_id,
                'employee_name': employees.get(conv.employee_id, 'Unknown'),
                'user_email': conv.user_email or 'API',
                'message_count': int(conv.message_count),
                'created_at': conv.created_at.isoformat(),
                'updated_at': conv.updated_at.isoformat()
            } for conv in conversations]
        
        else:
            return jsonify({'error': 'Invalid export type'}), 400
        
        if format_type == 'csv':
            # Convert to CSV format
            import csv
            import io
            
            output = io.StringIO()
            if export_data:
                writer = csv.DictWriter(output, fieldnames=export_data[0].keys())
                writer.writeheader()
                writer.writerows(export_data)
            
            csv_content = output.getvalue()
            output.close()
            
            return jsonify({
                'success': True,
                'data': csv_content,
                'format': 'csv',
                'filename': f'{export_type}_export_{start_date}_{end_date}.csv'
            }), 200
        
        else:
            # Return JSON format
            return jsonify({
                'success': True,
                'data': export_data,
                'format': 'json',
                'date_range': {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat()
                },
                'export_type': export_type,
                'record_count': len(export_data)
            }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

