from functools import wraps
from flask import request, jsonify, current_app
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from src.models.database import User, Company, ActivityLog
import hashlib
import hmac
import time
from datetime import datetime, timedelta
import ipaddress

class SecurityMiddleware:
    """Security middleware for handling various security concerns"""
    
    @staticmethod
    def rate_limit_check(user_id: str, action: str, limit: int, window_minutes: int = 60):
        """Check if user has exceeded rate limit for a specific action"""
        try:
            from src.models.database import db
            
            # Calculate time window
            window_start = datetime.utcnow() - timedelta(minutes=window_minutes)
            
            # Count actions in the time window
            action_count = ActivityLog.query.filter(
                ActivityLog.user_id == user_id,
                ActivityLog.action == action,
                ActivityLog.created_at >= window_start
            ).count()
            
            return action_count < limit
            
        except Exception as e:
            current_app.logger.error(f"Rate limit check error: {str(e)}")
            return True  # Allow on error to prevent blocking legitimate users
    
    @staticmethod
    def log_activity(user_id: str, company_id: str, action: str, 
                    resource_type: str = None, resource_id: str = None, 
                    details: dict = None):
        """Log user activity for security monitoring"""
        try:
            from src.models.database import db
            
            activity_log = ActivityLog(
                user_id=user_id,
                company_id=company_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details=details or {},
                ip_address=request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr),
                user_agent=request.headers.get('User-Agent', '')
            )
            
            db.session.add(activity_log)
            db.session.commit()
            
        except Exception as e:
            current_app.logger.error(f"Activity logging error: {str(e)}")
            # Don't fail the main operation if logging fails
            pass
    
    @staticmethod
    def validate_api_key(api_key: str) -> Company:
        """Validate API key and return associated company"""
        if not api_key:
            return None
        
        company = Company.query.filter_by(api_key=api_key).first()
        
        if not company or company.subscription_status not in ['active', 'trial']:
            return None
        
        return company
    
    @staticmethod
    def check_ip_whitelist(company: Company, ip_address: str) -> bool:
        """Check if IP address is in company's whitelist"""
        try:
            # Get IP whitelist from company settings
            ip_whitelist = company.settings.get('ip_whitelist', [])
            
            if not ip_whitelist:
                return True  # No whitelist means all IPs are allowed
            
            client_ip = ipaddress.ip_address(ip_address)
            
            for allowed_ip in ip_whitelist:
                try:
                    if '/' in allowed_ip:
                        # CIDR notation
                        if client_ip in ipaddress.ip_network(allowed_ip, strict=False):
                            return True
                    else:
                        # Single IP
                        if client_ip == ipaddress.ip_address(allowed_ip):
                            return True
                except ValueError:
                    continue
            
            return False
            
        except Exception as e:
            current_app.logger.error(f"IP whitelist check error: {str(e)}")
            return True  # Allow on error
    
    @staticmethod
    def validate_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
        """Validate webhook signature"""
        try:
            expected_signature = hmac.new(
                secret.encode('utf-8'),
                payload,
                hashlib.sha256
            ).hexdigest()
            
            return hmac.compare_digest(f"sha256={expected_signature}", signature)
            
        except Exception as e:
            current_app.logger.error(f"Webhook signature validation error: {str(e)}")
            return False

def require_permission(permission: str):
    """Decorator to check if user has specific permission"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                verify_jwt_in_request()
                user_id = get_jwt_identity()
                user = User.query.get(user_id)
                
                if not user:
                    return jsonify({'error': 'User not found'}), 404
                
                # Admin users have all permissions
                if user.role == 'admin':
                    return f(*args, **kwargs)
                
                # Check specific permission
                user_permissions = user.permissions or {}
                if not user_permissions.get(permission, False):
                    SecurityMiddleware.log_activity(
                        user.id, user.company_id, 'permission_denied',
                        details={'required_permission': permission}
                    )
                    return jsonify({'error': 'Insufficient permissions'}), 403
                
                return f(*args, **kwargs)
                
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        return decorated_function
    return decorator

def require_role(required_roles):
    """Decorator to check if user has required role"""
    if isinstance(required_roles, str):
        required_roles = [required_roles]
    
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                verify_jwt_in_request()
                user_id = get_jwt_identity()
                user = User.query.get(user_id)
                
                if not user:
                    return jsonify({'error': 'User not found'}), 404
                
                if user.role not in required_roles:
                    SecurityMiddleware.log_activity(
                        user.id, user.company_id, 'role_access_denied',
                        details={'required_roles': required_roles, 'user_role': user.role}
                    )
                    return jsonify({'error': 'Insufficient role permissions'}), 403
                
                return f(*args, **kwargs)
                
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        return decorated_function
    return decorator

def require_api_key(f):
    """Decorator to require valid API key for external API access"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            api_key = request.headers.get('X-API-Key')
            
            if not api_key:
                return jsonify({'error': 'API key required'}), 401
            
            company = SecurityMiddleware.validate_api_key(api_key)
            
            if not company:
                return jsonify({'error': 'Invalid API key'}), 401
            
            # Check IP whitelist
            client_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
            if not SecurityMiddleware.check_ip_whitelist(company, client_ip):
                SecurityMiddleware.log_activity(
                    None, company.id, 'ip_blocked',
                    details={'ip_address': client_ip}
                )
                return jsonify({'error': 'IP address not allowed'}), 403
            
            # Check API access permission
            if not company.subscription_plan.api_access:
                return jsonify({'error': 'API access not included in current plan'}), 403
            
            # Add company to request context
            request.company = company
            
            # Log API access
            SecurityMiddleware.log_activity(
                None, company.id, 'api_access',
                details={'endpoint': request.endpoint, 'method': request.method}
            )
            
            return f(*args, **kwargs)
            
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    return decorated_function

def rate_limit(action: str, limit: int, window_minutes: int = 60):
    """Decorator to apply rate limiting"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                # Try to get user from JWT
                user_id = None
                try:
                    verify_jwt_in_request(optional=True)
                    user_id = get_jwt_identity()
                except:
                    pass
                
                # If no user, use IP address for rate limiting
                if not user_id:
                    user_id = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
                
                if not SecurityMiddleware.rate_limit_check(user_id, action, limit, window_minutes):
                    return jsonify({
                        'error': 'Rate limit exceeded',
                        'retry_after': window_minutes * 60
                    }), 429
                
                # Log the action for rate limiting
                if user_id:
                    user = User.query.get(user_id) if user_id and len(user_id) == 36 else None
                    SecurityMiddleware.log_activity(
                        user_id if user else None,
                        user.company_id if user else None,
                        action
                    )
                
                return f(*args, **kwargs)
                
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        return decorated_function
    return decorator

def validate_input(schema):
    """Decorator to validate request input against a schema"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                data = request.get_json()
                
                if not data:
                    return jsonify({'error': 'Request body required'}), 400
                
                # Basic validation (extend with proper schema validation library)
                for field, rules in schema.items():
                    if rules.get('required', False) and field not in data:
                        return jsonify({'error': f'{field} is required'}), 400
                    
                    if field in data:
                        value = data[field]
                        
                        # Type validation
                        if 'type' in rules:
                            expected_type = rules['type']
                            if expected_type == 'string' and not isinstance(value, str):
                                return jsonify({'error': f'{field} must be a string'}), 400
                            elif expected_type == 'integer' and not isinstance(value, int):
                                return jsonify({'error': f'{field} must be an integer'}), 400
                            elif expected_type == 'boolean' and not isinstance(value, bool):
                                return jsonify({'error': f'{field} must be a boolean'}), 400
                        
                        # Length validation
                        if 'min_length' in rules and len(str(value)) < rules['min_length']:
                            return jsonify({'error': f'{field} must be at least {rules["min_length"]} characters'}), 400
                        
                        if 'max_length' in rules and len(str(value)) > rules['max_length']:
                            return jsonify({'error': f'{field} must be at most {rules["max_length"]} characters'}), 400
                
                return f(*args, **kwargs)
                
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        return decorated_function
    return decorator

def audit_log(action: str, resource_type: str = None):
    """Decorator to automatically log actions for audit purposes"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                # Execute the function
                result = f(*args, **kwargs)
                
                # Log successful action
                try:
                    verify_jwt_in_request(optional=True)
                    user_id = get_jwt_identity()
                    user = User.query.get(user_id) if user_id else None
                    
                    if user:
                        SecurityMiddleware.log_activity(
                            user.id,
                            user.company_id,
                            action,
                            resource_type=resource_type,
                            details={'status': 'success'}
                        )
                except:
                    pass
                
                return result
                
            except Exception as e:
                # Log failed action
                try:
                    verify_jwt_in_request(optional=True)
                    user_id = get_jwt_identity()
                    user = User.query.get(user_id) if user_id else None
                    
                    if user:
                        SecurityMiddleware.log_activity(
                            user.id,
                            user.company_id,
                            action,
                            resource_type=resource_type,
                            details={'status': 'failed', 'error': str(e)}
                        )
                except:
                    pass
                
                raise e
        
        return decorated_function
    return decorator

