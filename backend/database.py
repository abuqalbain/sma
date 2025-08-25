from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()

class BaseModel(db.Model):
    """Base model with common fields"""
    __abstract__ = True
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SubscriptionPlan(db.Model):
    __tablename__ = 'subscription_plans'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    price_monthly = db.Column(db.Numeric(10, 2), nullable=False)
    price_yearly = db.Column(db.Numeric(10, 2))
    features = db.Column(db.JSON, default={})
    max_employees = db.Column(db.Integer, default=1)
    max_users = db.Column(db.Integer, default=1)
    api_access = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Company(BaseModel):
    __tablename__ = 'companies'
    
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    phone = db.Column(db.String(50))
    website = db.Column(db.String(255))
    industry = db.Column(db.String(100))
    company_size = db.Column(db.String(50))
    subscription_plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plans.id'))
    subscription_status = db.Column(db.String(20), default='trial')
    subscription_start_date = db.Column(db.DateTime)
    subscription_end_date = db.Column(db.DateTime)
    api_key = db.Column(db.String(255), unique=True)
    settings = db.Column(db.JSON, default={})
    
    # Relationships
    subscription_plan = db.relationship('SubscriptionPlan', backref='companies')
    users = db.relationship('User', backref='company', cascade='all, delete-orphan')
    employees = db.relationship('CompanyEmployee', backref='company', cascade='all, delete-orphan')

class User(BaseModel):
    __tablename__ = 'users'
    
    company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), default='user')
    permissions = db.Column(db.JSON, default={})
    last_login = db.Column(db.DateTime)
    email_verified = db.Column(db.Boolean, default=False)
    email_verification_token = db.Column(db.String(255))
    password_reset_token = db.Column(db.String(255))
    password_reset_expires = db.Column(db.DateTime)

class DefinedEmployee(db.Model):
    __tablename__ = 'defined_employees'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    specialization = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    base_prompt = db.Column(db.Text, nullable=False)
    base_knowledge_files = db.Column(db.JSON, default=[])
    available_tools = db.Column(db.JSON, default=[])
    llm_engine = db.Column(db.String(50), default='openai')
    model_name = db.Column(db.String(100), default='gpt-4o')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class KnowledgeBase(BaseModel):
    __tablename__ = 'knowledge_bases'
    
    company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    files = db.Column(db.JSON, default=[])
    vector_store_id = db.Column(db.String(255))

class CompanyEmployee(BaseModel):
    __tablename__ = 'company_employees'
    
    company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    defined_employee_id = db.Column(db.Integer, db.ForeignKey('defined_employees.id'))
    nickname = db.Column(db.String(255))
    custom_prompt_layer = db.Column(db.Text)
    knowledge_base_id = db.Column(db.String(36), db.ForeignKey('knowledge_bases.id'))
    llm_engine = db.Column(db.String(50))
    model_name = db.Column(db.String(100))
    settings = db.Column(db.JSON, default={})
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    defined_employee = db.relationship('DefinedEmployee', backref='company_instances')
    knowledge_base = db.relationship('KnowledgeBase', backref='employees')
    conversations = db.relationship('Conversation', backref='employee', cascade='all, delete-orphan')

class Conversation(BaseModel):
    __tablename__ = 'conversations'
    
    company_employee_id = db.Column(db.String(36), db.ForeignKey('company_employees.id'), nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(255))
    status = db.Column(db.String(20), default='active')
    
    # Relationships
    user = db.relationship('User', backref='conversations')
    messages = db.relationship('Message', backref='conversation', cascade='all, delete-orphan')

class Message(BaseModel):
    __tablename__ = 'messages'
    
    conversation_id = db.Column(db.String(36), db.ForeignKey('conversations.id'), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # user, assistant, system
    content = db.Column(db.Text, nullable=False)
    metadata = db.Column(db.JSON, default={})

class EmployeeMemory(BaseModel):
    __tablename__ = 'employee_memory'
    
    company_employee_id = db.Column(db.String(36), db.ForeignKey('company_employees.id'), nullable=False)
    memory_key = db.Column(db.String(255), nullable=False)
    memory_value = db.Column(db.Text, nullable=False)
    memory_type = db.Column(db.String(50), nullable=False)  # fact, preference, context
    confidence_score = db.Column(db.Numeric(3, 2), default=1.0)
    source_conversation_id = db.Column(db.String(36), db.ForeignKey('conversations.id'))
    
    __table_args__ = (db.UniqueConstraint('company_employee_id', 'memory_key'),)

class Affiliate(BaseModel):
    __tablename__ = 'affiliates'
    
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'))
    email = db.Column(db.String(255), unique=True, nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    referral_code = db.Column(db.String(50), unique=True, nullable=False)
    parent_affiliate_id = db.Column(db.String(36), db.ForeignKey('affiliates.id'))
    commission_rate_tier1 = db.Column(db.Numeric(5, 4), default=0.20)
    commission_rate_tier2 = db.Column(db.Numeric(5, 4), default=0.05)
    balance = db.Column(db.Numeric(10, 2), default=0.00)
    total_earned = db.Column(db.Numeric(10, 2), default=0.00)
    payment_method = db.Column(db.JSON, default={})
    status = db.Column(db.String(20), default='active')
    
    # Relationships
    user = db.relationship('User', backref='affiliate_profile')
    parent = db.relationship('Affiliate', remote_side=[id], backref='children')
    referrals = db.relationship('Referral', backref='affiliate', cascade='all, delete-orphan')

class Referral(BaseModel):
    __tablename__ = 'referrals'
    
    affiliate_id = db.Column(db.String(36), db.ForeignKey('affiliates.id'), nullable=False)
    referred_company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    referral_date = db.Column(db.DateTime, default=datetime.utcnow)
    conversion_date = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending')
    
    # Relationships
    referred_company = db.relationship('Company', backref='referrals')

class Commission(BaseModel):
    __tablename__ = 'commissions'
    
    affiliate_id = db.Column(db.String(36), db.ForeignKey('affiliates.id'), nullable=False)
    referral_id = db.Column(db.String(36), db.ForeignKey('referrals.id'), nullable=False)
    company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    commission_type = db.Column(db.String(20), nullable=False)  # tier1, tier2
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    payment_amount = db.Column(db.Numeric(10, 2), nullable=False)
    commission_rate = db.Column(db.Numeric(5, 4), nullable=False)
    status = db.Column(db.String(20), default='pending')
    payment_date = db.Column(db.DateTime)
    
    # Relationships
    affiliate = db.relationship('Affiliate', backref='commissions')
    referral = db.relationship('Referral', backref='commissions')
    company = db.relationship('Company', backref='commissions_paid')

class ActivityLog(BaseModel):
    __tablename__ = 'activity_logs'
    
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'))
    company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    resource_type = db.Column(db.String(50))
    resource_id = db.Column(db.String(255))
    details = db.Column(db.JSON, default={})
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)

class UsageStats(BaseModel):
    __tablename__ = 'usage_stats'
    
    company_id = db.Column(db.String(36), db.ForeignKey('companies.id'), nullable=False)
    company_employee_id = db.Column(db.String(36), db.ForeignKey('company_employees.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    messages_count = db.Column(db.Integer, default=0)
    tokens_used = db.Column(db.Integer, default=0)
    api_calls = db.Column(db.Integer, default=0)
    cost_usd = db.Column(db.Numeric(10, 4), default=0.0000)
    
    __table_args__ = (db.UniqueConstraint('company_id', 'company_employee_id', 'date'),)

