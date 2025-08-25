from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from src.models.database import db, User, Affiliate, Referral, Commission, Company
from datetime import datetime
import secrets
import string

affiliates_bp = Blueprint('affiliates', __name__)

def get_current_user():
    """Helper function to get current user"""
    user_id = get_jwt_identity()
    return User.query.get(user_id)

def generate_referral_code(length=8):
    """Generate a unique referral code"""
    while True:
        code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(length))
        if not Affiliate.query.filter_by(referral_code=code).first():
            return code

@affiliates_bp.route('/register', methods=['POST'])
def register_affiliate():
    """Register as an affiliate (public endpoint)"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['email', 'first_name', 'last_name']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        # Check if email already exists
        if Affiliate.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email already registered as affiliate'}), 400
        
        # Validate parent referral code if provided
        parent_affiliate = None
        if data.get('parent_referral_code'):
            parent_affiliate = Affiliate.query.filter_by(
                referral_code=data['parent_referral_code'],
                status='active'
            ).first()
            if not parent_affiliate:
                return jsonify({'error': 'Invalid parent referral code'}), 400
        
        # Create affiliate
        affiliate = Affiliate(
            email=data['email'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            referral_code=generate_referral_code(),
            parent_affiliate_id=parent_affiliate.id if parent_affiliate else None,
            payment_method=data.get('payment_method', {}),
            status='active'
        )
        
        db.session.add(affiliate)
        db.session.commit()
        
        return jsonify({
            'message': 'Affiliate registration successful',
            'affiliate': {
                'id': affiliate.id,
                'email': affiliate.email,
                'first_name': affiliate.first_name,
                'last_name': affiliate.last_name,
                'referral_code': affiliate.referral_code,
                'parent_referral_code': parent_affiliate.referral_code if parent_affiliate else None
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_affiliate_profile():
    """Get affiliate profile for logged-in user"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        affiliate = Affiliate.query.filter_by(user_id=user.id).first()
        if not affiliate:
            return jsonify({'error': 'Affiliate profile not found'}), 404
        
        # Get statistics
        total_referrals = Referral.query.filter_by(affiliate_id=affiliate.id).count()
        converted_referrals = Referral.query.filter_by(
            affiliate_id=affiliate.id, 
            status='converted'
        ).count()
        
        pending_commissions = db.session.query(db.func.sum(Commission.amount)).filter_by(
            affiliate_id=affiliate.id,
            status='pending'
        ).scalar() or 0
        
        paid_commissions = db.session.query(db.func.sum(Commission.amount)).filter_by(
            affiliate_id=affiliate.id,
            status='paid'
        ).scalar() or 0
        
        return jsonify({
            'affiliate': {
                'id': affiliate.id,
                'email': affiliate.email,
                'first_name': affiliate.first_name,
                'last_name': affiliate.last_name,
                'referral_code': affiliate.referral_code,
                'balance': float(affiliate.balance),
                'total_earned': float(affiliate.total_earned),
                'commission_rate_tier1': float(affiliate.commission_rate_tier1),
                'commission_rate_tier2': float(affiliate.commission_rate_tier2),
                'payment_method': affiliate.payment_method,
                'status': affiliate.status,
                'statistics': {
                    'total_referrals': total_referrals,
                    'converted_referrals': converted_referrals,
                    'conversion_rate': (converted_referrals / total_referrals * 100) if total_referrals > 0 else 0,
                    'pending_commissions': float(pending_commissions),
                    'paid_commissions': float(paid_commissions)
                },
                'created_at': affiliate.created_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_affiliate_profile():
    """Update affiliate profile"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        affiliate = Affiliate.query.filter_by(user_id=user.id).first()
        if not affiliate:
            return jsonify({'error': 'Affiliate profile not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        if 'first_name' in data:
            affiliate.first_name = data['first_name']
        if 'last_name' in data:
            affiliate.last_name = data['last_name']
        if 'payment_method' in data:
            affiliate.payment_method = data['payment_method']
        
        affiliate.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Affiliate profile updated successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/referrals', methods=['GET'])
@jwt_required()
def get_referrals():
    """Get affiliate's referrals"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        affiliate = Affiliate.query.filter_by(user_id=user.id).first()
        if not affiliate:
            return jsonify({'error': 'Affiliate profile not found'}), 404
        
        # Get all referrals (direct and indirect)
        direct_referrals = db.session.query(Referral, Company).join(
            Company, Referral.referred_company_id == Company.id
        ).filter(Referral.affiliate_id == affiliate.id).all()
        
        # Get indirect referrals (from sub-affiliates)
        sub_affiliates = Affiliate.query.filter_by(parent_affiliate_id=affiliate.id).all()
        indirect_referrals = []
        
        for sub_affiliate in sub_affiliates:
            sub_referrals = db.session.query(Referral, Company).join(
                Company, Referral.referred_company_id == Company.id
            ).filter(Referral.affiliate_id == sub_affiliate.id).all()
            
            for referral, company in sub_referrals:
                indirect_referrals.append({
                    'referral': referral,
                    'company': company,
                    'sub_affiliate': sub_affiliate
                })
        
        return jsonify({
            'direct_referrals': [{
                'id': referral.id,
                'company': {
                    'id': company.id,
                    'name': company.name,
                    'email': company.email,
                    'subscription_status': company.subscription_status
                },
                'referral_date': referral.referral_date.isoformat(),
                'conversion_date': referral.conversion_date.isoformat() if referral.conversion_date else None,
                'status': referral.status
            } for referral, company in direct_referrals],
            'indirect_referrals': [{
                'id': item['referral'].id,
                'company': {
                    'id': item['company'].id,
                    'name': item['company'].name,
                    'email': item['company'].email,
                    'subscription_status': item['company'].subscription_status
                },
                'sub_affiliate': {
                    'id': item['sub_affiliate'].id,
                    'name': f"{item['sub_affiliate'].first_name} {item['sub_affiliate'].last_name}",
                    'referral_code': item['sub_affiliate'].referral_code
                },
                'referral_date': item['referral'].referral_date.isoformat(),
                'conversion_date': item['referral'].conversion_date.isoformat() if item['referral'].conversion_date else None,
                'status': item['referral'].status
            } for item in indirect_referrals]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/commissions', methods=['GET'])
@jwt_required()
def get_commissions():
    """Get affiliate's commissions"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        affiliate = Affiliate.query.filter_by(user_id=user.id).first()
        if not affiliate:
            return jsonify({'error': 'Affiliate profile not found'}), 404
        
        # Get commissions with related data
        commissions = db.session.query(Commission, Referral, Company).join(
            Referral, Commission.referral_id == Referral.id
        ).join(
            Company, Commission.company_id == Company.id
        ).filter(Commission.affiliate_id == affiliate.id).order_by(
            Commission.created_at.desc()
        ).all()
        
        return jsonify({
            'commissions': [{
                'id': commission.id,
                'amount': float(commission.amount),
                'payment_amount': float(commission.payment_amount),
                'commission_rate': float(commission.commission_rate),
                'commission_type': commission.commission_type,
                'status': commission.status,
                'payment_date': commission.payment_date.isoformat() if commission.payment_date else None,
                'company': {
                    'id': company.id,
                    'name': company.name,
                    'email': company.email
                },
                'referral': {
                    'id': referral.id,
                    'referral_date': referral.referral_date.isoformat(),
                    'conversion_date': referral.conversion_date.isoformat() if referral.conversion_date else None
                },
                'created_at': commission.created_at.isoformat()
            } for commission, referral, company in commissions]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/team', methods=['GET'])
@jwt_required()
def get_affiliate_team():
    """Get affiliate's team (sub-affiliates) up to 5 levels"""
    try:
        user = get_current_user()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        affiliate = Affiliate.query.filter_by(user_id=user.id).first()
        if not affiliate:
            return jsonify({'error': 'Affiliate profile not found'}), 404
        
        def get_team_recursive(parent_id, level=1, max_level=5):
            if level > max_level:
                return []
            
            team_members = Affiliate.query.filter_by(parent_affiliate_id=parent_id).all()
            result = []
            
            for member in team_members:
                # Get member statistics
                total_referrals = Referral.query.filter_by(affiliate_id=member.id).count()
                converted_referrals = Referral.query.filter_by(
                    affiliate_id=member.id, 
                    status='converted'
                ).count()
                
                total_earned = db.session.query(db.func.sum(Commission.amount)).filter_by(
                    affiliate_id=member.id,
                    status='paid'
                ).scalar() or 0
                
                member_data = {
                    'id': member.id,
                    'name': f"{member.first_name} {member.last_name}",
                    'email': member.email,
                    'referral_code': member.referral_code,
                    'level': level,
                    'status': member.status,
                    'statistics': {
                        'total_referrals': total_referrals,
                        'converted_referrals': converted_referrals,
                        'total_earned': float(total_earned)
                    },
                    'joined_at': member.created_at.isoformat(),
                    'children': get_team_recursive(member.id, level + 1, max_level)
                }
                result.append(member_data)
            
            return result
        
        team = get_team_recursive(affiliate.id)
        
        # Calculate team statistics
        def count_team_stats(team_data):
            total_members = 0
            total_referrals = 0
            total_earnings = 0
            
            for member in team_data:
                total_members += 1
                total_referrals += member['statistics']['total_referrals']
                total_earnings += member['statistics']['total_earned']
                
                # Recursively count children
                child_stats = count_team_stats(member['children'])
                total_members += child_stats[0]
                total_referrals += child_stats[1]
                total_earnings += child_stats[2]
            
            return total_members, total_referrals, total_earnings
        
        team_stats = count_team_stats(team)
        
        return jsonify({
            'team': team,
            'team_statistics': {
                'total_members': team_stats[0],
                'total_referrals': team_stats[1],
                'total_earnings': team_stats[2]
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/track-referral', methods=['POST'])
def track_referral():
    """Track a referral (public endpoint for referral links)"""
    try:
        data = request.get_json()
        
        if not data.get('referral_code') or not data.get('company_email'):
            return jsonify({'error': 'referral_code and company_email are required'}), 400
        
        # Find affiliate
        affiliate = Affiliate.query.filter_by(
            referral_code=data['referral_code'],
            status='active'
        ).first()
        
        if not affiliate:
            return jsonify({'error': 'Invalid referral code'}), 404
        
        # Find company
        company = Company.query.filter_by(email=data['company_email']).first()
        if not company:
            return jsonify({'error': 'Company not found'}), 404
        
        # Check if referral already exists
        existing_referral = Referral.query.filter_by(
            affiliate_id=affiliate.id,
            referred_company_id=company.id
        ).first()
        
        if existing_referral:
            return jsonify({'message': 'Referral already tracked'}), 200
        
        # Create referral
        referral = Referral(
            affiliate_id=affiliate.id,
            referred_company_id=company.id,
            status='pending'
        )
        
        db.session.add(referral)
        db.session.commit()
        
        return jsonify({'message': 'Referral tracked successfully'}), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@affiliates_bp.route('/process-conversion', methods=['POST'])
@jwt_required()
def process_conversion():
    """Process a referral conversion (admin only)"""
    try:
        user = get_current_user()
        if not user or user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        
        data = request.get_json()
        
        if not data.get('referral_id') or not data.get('payment_amount'):
            return jsonify({'error': 'referral_id and payment_amount are required'}), 400
        
        referral = Referral.query.get(data['referral_id'])
        if not referral:
            return jsonify({'error': 'Referral not found'}), 404
        
        if referral.status == 'converted':
            return jsonify({'error': 'Referral already converted'}), 400
        
        # Update referral status
        referral.status = 'converted'
        referral.conversion_date = datetime.utcnow()
        
        payment_amount = float(data['payment_amount'])
        
        # Create tier 1 commission (direct affiliate)
        affiliate = referral.affiliate
        tier1_amount = payment_amount * float(affiliate.commission_rate_tier1)
        
        tier1_commission = Commission(
            affiliate_id=affiliate.id,
            referral_id=referral.id,
            company_id=referral.referred_company_id,
            commission_type='tier1',
            amount=tier1_amount,
            payment_amount=payment_amount,
            commission_rate=affiliate.commission_rate_tier1,
            status='pending'
        )
        db.session.add(tier1_commission)
        
        # Update affiliate balance and total earned
        affiliate.balance += tier1_amount
        affiliate.total_earned += tier1_amount
        
        # Create tier 2 commission if there's a parent affiliate
        if affiliate.parent_affiliate_id:
            parent_affiliate = Affiliate.query.get(affiliate.parent_affiliate_id)
            if parent_affiliate and parent_affiliate.status == 'active':
                tier2_amount = payment_amount * float(parent_affiliate.commission_rate_tier2)
                
                tier2_commission = Commission(
                    affiliate_id=parent_affiliate.id,
                    referral_id=referral.id,
                    company_id=referral.referred_company_id,
                    commission_type='tier2',
                    amount=tier2_amount,
                    payment_amount=payment_amount,
                    commission_rate=parent_affiliate.commission_rate_tier2,
                    status='pending'
                )
                db.session.add(tier2_commission)
                
                # Update parent affiliate balance and total earned
                parent_affiliate.balance += tier2_amount
                parent_affiliate.total_earned += tier2_amount
        
        db.session.commit()
        
        return jsonify({'message': 'Conversion processed successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

