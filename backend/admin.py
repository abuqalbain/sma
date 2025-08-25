from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import (db, User, Company, SubscriptionPlan, DefinedEmployee, 
                                ActivityLog, UsageStats, Affiliate, Commission, Referral)
from src.middleware.security import require_role, audit_log, rate_limit
from datetime import datetime, timedelta
from sqlalchemy import func, desc

admin_bp = Blueprint('admin', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@require_role(['admin'])
@rate_limit('admin_dashboard', 100)
def get_admin_dashboard():
    """Get admin dashboard statistics"""
    try:
        # Get basic counts
        total_companies = Company.query.count()
        active_companies = Company.query.filter_by(subscription_status='active').count()
        trial_companies = Company.query.filter_by(subscription_status='trial').count()
        total_users = User.query.count()
        total_affiliates = Affiliate.query.count()
        
        # Get revenue statistics
        total_revenue = db.session.query(func.sum(Commission.payment_amount)).filter_by(
            status='paid'
        ).scalar() or 0
        
        # Get monthly statistics
        current_month = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        last_month = (current_month - timedelta(days=1)).replace(day=1)
        
        monthly_signups = Company.query.filter(
            Company.created_at >= current_month
        ).count()
        
        monthly_revenue = db.session.query(func.sum(Commission.payment_amount)).filter(
            Commission.status == 'paid',
            Commission.created_at >= current_month
        ).scalar() or 0
        
        # Get usage statistics
        monthly_messages = db.session.query(func.sum(UsageStats.messages_count)).filter(
            UsageStats.date >= current_month.date()
        ).scalar() or 0
        
        monthly_tokens = db.session.query(func.sum(UsageStats.tokens_used)).filter(
            UsageStats.date >= current_month.date()
        ).scalar() or 0
        
        # Get top companies by usage
        top_companies = db.session.query(
            Company.name,
            Company.email,
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).join(UsageStats).filter(
            UsageStats.date >= current_month.date()
        ).group_by(Company.id).order_by(desc('total_messages')).limit(10).all()
        
        # Get recent activities
        recent_activities = ActivityLog.query.order_by(
            desc(ActivityLog.created_at)
        ).limit(20).all()
        
        return jsonify({
            'statistics': {
                'companies': {
                    'total': total_companies,
                    'active': active_companies,
                    'trial': trial_companies,
                    'monthly_signups': monthly_signups
                },
                'users': {
                    'total': total_users
                },
                'affiliates': {
                    'total': total_affiliates
                },
                'revenue': {
                    'total': float(total_revenue),
                    'monthly': float(monthly_revenue)
                },
                'usage': {
                    'monthly_messages': int(monthly_messages),
                    'monthly_tokens': int(monthly_tokens)
                }
            },
            'top_companies': [{
                'name': company.name,
                'email': company.email,
                'messages': int(company.total_messages),
                'cost': float(company.total_cost)
            } for company in top_companies],
            'recent_activities': [{
                'id': activity.id,
                'user_id': activity.user_id,
                'company_id': activity.company_id,
                'action': activity.action,
                'resource_type': activity.resource_type,
                'details': activity.details,
                'created_at': activity.created_at.isoformat()
            } for activity in recent_activities]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/companies', methods=['GET'])
@jwt_required()
@require_role(['admin'])
@rate_limit('admin_companies_list', 50)
def get_all_companies():
    """Get all companies with pagination"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        search = request.args.get('search', '')
        status = request.args.get('status', '')
        
        query = Company.query
        
        # Apply filters
        if search:
            query = query.filter(
                (Company.name.ilike(f'%{search}%')) |
                (Company.email.ilike(f'%{search}%'))
            )
        
        if status:
            query = query.filter(Company.subscription_status == status)
        
        # Paginate
        companies = query.order_by(desc(Company.created_at)).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'companies': [{
                'id': company.id,
                'name': company.name,
                'email': company.email,
                'subscription_status': company.subscription_status,
                'subscription_plan': company.subscription_plan.name if company.subscription_plan else None,
                'user_count': len(company.users),
                'employee_count': len([e for e in company.employees if e.is_active]),
                'created_at': company.created_at.isoformat()
            } for company in companies.items],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': companies.total,
                'pages': companies.pages,
                'has_next': companies.has_next,
                'has_prev': companies.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/companies/<company_id>', methods=['GET'])
@jwt_required()
@require_role(['admin'])
@audit_log('view_company_details', 'company')
def get_company_details(company_id):
    """Get detailed information about a specific company"""
    try:
        company = Company.query.get(company_id)
        if not company:
            return jsonify({'error': 'Company not found'}), 404
        
        # Get usage statistics
        usage_stats = db.session.query(
            func.sum(UsageStats.messages_count).label('total_messages'),
            func.sum(UsageStats.tokens_used).label('total_tokens'),
            func.sum(UsageStats.cost_usd).label('total_cost')
        ).filter(UsageStats.company_id == company_id).first()
        
        # Get recent activities
        recent_activities = ActivityLog.query.filter_by(
            company_id=company_id
        ).order_by(desc(ActivityLog.created_at)).limit(10).all()
        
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
                    'price_monthly': float(company.subscription_plan.price_monthly)
                } if company.subscription_plan else None,
                'api_key': company.api_key,
                'settings': company.settings,
                'created_at': company.created_at.isoformat(),
                'updated_at': company.updated_at.isoformat()
            },
            'users': [{
                'id': user.id,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'role': user.role,
                'last_login': user.last_login.isoformat() if user.last_login else None,
                'created_at': user.created_at.isoformat()
            } for user in company.users],
            'employees': [{
                'id': emp.id,
                'nickname': emp.nickname or emp.defined_employee.name,
                'specialization': emp.defined_employee.specialization,
                'is_active': emp.is_active,
                'created_at': emp.created_at.isoformat()
            } for emp in company.employees],
            'usage_statistics': {
                'total_messages': int(usage_stats.total_messages or 0),
                'total_tokens': int(usage_stats.total_tokens or 0),
                'total_cost': float(usage_stats.total_cost or 0)
            },
            'recent_activities': [{
                'action': activity.action,
                'resource_type': activity.resource_type,
                'details': activity.details,
                'created_at': activity.created_at.isoformat()
            } for activity in recent_activities]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/companies/<company_id>/suspend', methods=['POST'])
@jwt_required()
@require_role(['admin'])
@audit_log('suspend_company', 'company')
def suspend_company(company_id):
    """Suspend a company"""
    try:
        company = Company.query.get(company_id)
        if not company:
            return jsonify({'error': 'Company not found'}), 404
        
        data = request.get_json()
        reason = data.get('reason', 'Administrative action')
        
        company.subscription_status = 'suspended'
        company.updated_at = datetime.utcnow()
        
        # Log the suspension
        from src.middleware.security import SecurityMiddleware
        user = get_current_user()
        SecurityMiddleware.log_activity(
            user.id, company.id, 'company_suspended',
            details={'reason': reason, 'suspended_by': user.email}
        )
        
        db.session.commit()
        
        return jsonify({'message': 'Company suspended successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/companies/<company_id>/reactivate', methods=['POST'])
@jwt_required()
@require_role(['admin'])
@audit_log('reactivate_company', 'company')
def reactivate_company(company_id):
    """Reactivate a suspended company"""
    try:
        company = Company.query.get(company_id)
        if not company:
            return jsonify({'error': 'Company not found'}), 404
        
        company.subscription_status = 'active'
        company.updated_at = datetime.utcnow()
        
        # Log the reactivation
        from src.middleware.security import SecurityMiddleware
        user = get_current_user()
        SecurityMiddleware.log_activity(
            user.id, company.id, 'company_reactivated',
            details={'reactivated_by': user.email}
        )
        
        db.session.commit()
        
        return jsonify({'message': 'Company reactivated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/subscription-plans', methods=['GET'])
@jwt_required()
@require_role(['admin'])
def get_subscription_plans():
    """Get all subscription plans"""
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
                'api_access': plan.api_access,
                'company_count': len(plan.companies)
            } for plan in plans]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/subscription-plans', methods=['POST'])
@jwt_required()
@require_role(['admin'])
@audit_log('create_subscription_plan', 'subscription_plan')
def create_subscription_plan():
    """Create a new subscription plan"""
    try:
        data = request.get_json()
        
        required_fields = ['name', 'price_monthly']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        plan = SubscriptionPlan(
            name=data['name'],
            price_monthly=data['price_monthly'],
            price_yearly=data.get('price_yearly'),
            features=data.get('features', {}),
            max_employees=data.get('max_employees', 1),
            max_users=data.get('max_users', 1),
            api_access=data.get('api_access', False)
        )
        
        db.session.add(plan)
        db.session.commit()
        
        return jsonify({
            'message': 'Subscription plan created successfully',
            'plan': {
                'id': plan.id,
                'name': plan.name,
                'price_monthly': float(plan.price_monthly)
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/defined-employees', methods=['GET'])
@jwt_required()
@require_role(['admin'])
def get_defined_employees():
    """Get all defined employee templates"""
    try:
        employees = DefinedEmployee.query.all()
        
        return jsonify({
            'employees': [{
                'id': emp.id,
                'name': emp.name,
                'specialization': emp.specialization,
                'description': emp.description,
                'llm_engine': emp.llm_engine,
                'model_name': emp.model_name,
                'is_active': emp.is_active,
                'usage_count': len(emp.company_instances)
            } for emp in employees]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/defined-employees', methods=['POST'])
@jwt_required()
@require_role(['admin'])
@audit_log('create_defined_employee', 'defined_employee')
def create_defined_employee():
    """Create a new defined employee template"""
    try:
        data = request.get_json()
        
        required_fields = ['name', 'specialization', 'description', 'base_prompt']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        employee = DefinedEmployee(
            name=data['name'],
            specialization=data['specialization'],
            description=data['description'],
            base_prompt=data['base_prompt'],
            base_knowledge_files=data.get('base_knowledge_files', []),
            available_tools=data.get('available_tools', []),
            llm_engine=data.get('llm_engine', 'openai'),
            model_name=data.get('model_name', 'gpt-4o'),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(employee)
        db.session.commit()
        
        return jsonify({
            'message': 'Defined employee created successfully',
            'employee': {
                'id': employee.id,
                'name': employee.name,
                'specialization': employee.specialization
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/affiliates', methods=['GET'])
@jwt_required()
@require_role(['admin'])
def get_all_affiliates():
    """Get all affiliates with statistics"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        affiliates = Affiliate.query.order_by(desc(Affiliate.created_at)).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        affiliate_data = []
        for affiliate in affiliates.items:
            # Get statistics
            total_referrals = Referral.query.filter_by(affiliate_id=affiliate.id).count()
            converted_referrals = Referral.query.filter_by(
                affiliate_id=affiliate.id, 
                status='converted'
            ).count()
            
            total_commissions = db.session.query(func.sum(Commission.amount)).filter_by(
                affiliate_id=affiliate.id,
                status='paid'
            ).scalar() or 0
            
            affiliate_data.append({
                'id': affiliate.id,
                'name': f"{affiliate.first_name} {affiliate.last_name}",
                'email': affiliate.email,
                'referral_code': affiliate.referral_code,
                'status': affiliate.status,
                'balance': float(affiliate.balance),
                'total_earned': float(affiliate.total_earned),
                'statistics': {
                    'total_referrals': total_referrals,
                    'converted_referrals': converted_referrals,
                    'total_commissions': float(total_commissions)
                },
                'created_at': affiliate.created_at.isoformat()
            })
        
        return jsonify({
            'affiliates': affiliate_data,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': affiliates.total,
                'pages': affiliates.pages,
                'has_next': affiliates.has_next,
                'has_prev': affiliates.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/system-settings', methods=['GET'])
@jwt_required()
@require_role(['admin'])
def get_system_settings():
    """Get system-wide settings"""
    try:
        # This would typically come from a settings table or configuration
        settings = {
            'platform_name': 'AI WorkForce Platform',
            'default_commission_rate_tier1': 0.20,
            'default_commission_rate_tier2': 0.05,
            'max_affiliate_levels': 5,
            'api_rate_limits': {
                'default': 1000,
                'premium': 10000
            },
            'security_settings': {
                'require_email_verification': True,
                'password_min_length': 8,
                'session_timeout_hours': 24
            }
        }
        
        return jsonify({'settings': settings}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/activity-logs', methods=['GET'])
@jwt_required()
@require_role(['admin'])
@rate_limit('admin_activity_logs', 20)
def get_activity_logs():
    """Get system activity logs"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 200)
        action = request.args.get('action', '')
        company_id = request.args.get('company_id', '')
        
        query = ActivityLog.query
        
        if action:
            query = query.filter(ActivityLog.action.ilike(f'%{action}%'))
        
        if company_id:
            query = query.filter(ActivityLog.company_id == company_id)
        
        logs = query.order_by(desc(ActivityLog.created_at)).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'logs': [{
                'id': log.id,
                'user_id': log.user_id,
                'company_id': log.company_id,
                'action': log.action,
                'resource_type': log.resource_type,
                'resource_id': log.resource_id,
                'details': log.details,
                'ip_address': log.ip_address,
                'created_at': log.created_at.isoformat()
            } for log in logs.items],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': logs.total,
                'pages': logs.pages,
                'has_next': logs.has_next,
                'has_prev': logs.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

