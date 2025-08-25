-- مخطط قاعدة البيانات لمنصة الذكاء الاصطناعي SaaS
-- PostgreSQL Schema

-- إنشاء قاعدة البيانات
-- CREATE DATABASE ai_saas_platform;

-- تفعيل امتدادات PostgreSQL المطلوبة
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- جدول باقات الاشتراك
CREATE TABLE subscription_plans (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    price_monthly DECIMAL(10,2) NOT NULL,
    price_yearly DECIMAL(10,2),
    features JSONB NOT NULL DEFAULT '{}',
    max_employees INTEGER DEFAULT 1,
    max_users INTEGER DEFAULT 1,
    api_access BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول الشركات
CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    phone VARCHAR(50),
    website VARCHAR(255),
    industry VARCHAR(100),
    company_size VARCHAR(50),
    subscription_plan_id INTEGER REFERENCES subscription_plans(id),
    subscription_status VARCHAR(20) DEFAULT 'trial', -- trial, active, suspended, cancelled
    subscription_start_date TIMESTAMP,
    subscription_end_date TIMESTAMP,
    api_key VARCHAR(255) UNIQUE,
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول المستخدمين
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    role VARCHAR(20) DEFAULT 'user', -- admin, supervisor, user
    permissions JSONB DEFAULT '{}',
    last_login TIMESTAMP,
    email_verified BOOLEAN DEFAULT FALSE,
    email_verification_token VARCHAR(255),
    password_reset_token VARCHAR(255),
    password_reset_expires TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول الموظفين المعرفين (قالب الموظفين)
CREATE TABLE defined_employees (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    specialization VARCHAR(100) NOT NULL,
    description TEXT,
    base_prompt TEXT NOT NULL,
    base_knowledge_files JSONB DEFAULT '[]',
    available_tools JSONB DEFAULT '[]',
    llm_engine VARCHAR(50) DEFAULT 'openai', -- openai, gemini, claude
    model_name VARCHAR(100) DEFAULT 'gpt-4o',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول قواعد المعرفة
CREATE TABLE knowledge_bases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    files JSONB DEFAULT '[]',
    vector_store_id VARCHAR(255), -- معرف في Pinecone/ChromaDB
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول الموظفين المخصصين للشركات
CREATE TABLE company_employees (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    defined_employee_id INTEGER REFERENCES defined_employees(id),
    nickname VARCHAR(255),
    custom_prompt_layer TEXT,
    knowledge_base_id UUID REFERENCES knowledge_bases(id),
    llm_engine VARCHAR(50), -- يمكن تخصيصه لكل موظف
    model_name VARCHAR(100),
    settings JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول المحادثات
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_employee_id UUID REFERENCES company_employees(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255),
    status VARCHAR(20) DEFAULT 'active', -- active, archived, deleted
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول الرسائل
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL, -- user, assistant, system
    content TEXT NOT NULL,
    metadata JSONB DEFAULT '{}', -- tokens_used, model_used, etc.
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول ذاكرة الموظفين (الذاكرة طويلة المدى)
CREATE TABLE employee_memory (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_employee_id UUID REFERENCES company_employees(id) ON DELETE CASCADE,
    memory_key VARCHAR(255) NOT NULL,
    memory_value TEXT NOT NULL,
    memory_type VARCHAR(50) NOT NULL, -- fact, preference, context
    confidence_score DECIMAL(3,2) DEFAULT 1.0,
    source_conversation_id UUID REFERENCES conversations(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(company_employee_id, memory_key)
);

-- جدول المسوقين بالعمولة
CREATE TABLE affiliates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    referral_code VARCHAR(50) UNIQUE NOT NULL,
    parent_affiliate_id UUID REFERENCES affiliates(id),
    commission_rate_tier1 DECIMAL(5,4) DEFAULT 0.20, -- 20%
    commission_rate_tier2 DECIMAL(5,4) DEFAULT 0.05, -- 5%
    balance DECIMAL(10,2) DEFAULT 0.00,
    total_earned DECIMAL(10,2) DEFAULT 0.00,
    payment_method JSONB DEFAULT '{}',
    status VARCHAR(20) DEFAULT 'active', -- active, suspended, inactive
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول الإحالات
CREATE TABLE referrals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    affiliate_id UUID REFERENCES affiliates(id) ON DELETE CASCADE,
    referred_company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    referral_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    conversion_date TIMESTAMP,
    status VARCHAR(20) DEFAULT 'pending', -- pending, converted, cancelled
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول العمولات
CREATE TABLE commissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    affiliate_id UUID REFERENCES affiliates(id) ON DELETE CASCADE,
    referral_id UUID REFERENCES referrals(id) ON DELETE CASCADE,
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    commission_type VARCHAR(20) NOT NULL, -- tier1, tier2
    amount DECIMAL(10,2) NOT NULL,
    payment_amount DECIMAL(10,2) NOT NULL, -- المبلغ الذي تم دفعه للعميل
    commission_rate DECIMAL(5,4) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending', -- pending, paid, cancelled
    payment_date TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول سجل الأنشطة
CREATE TABLE activity_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50),
    resource_id VARCHAR(255),
    details JSONB DEFAULT '{}',
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- جدول إحصائيات الاستخدام
CREATE TABLE usage_stats (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    company_employee_id UUID REFERENCES company_employees(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    messages_count INTEGER DEFAULT 0,
    tokens_used INTEGER DEFAULT 0,
    api_calls INTEGER DEFAULT 0,
    cost_usd DECIMAL(10,4) DEFAULT 0.0000,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(company_id, company_employee_id, date)
);

-- إنشاء الفهارس للأداء
CREATE INDEX idx_companies_subscription_plan ON companies(subscription_plan_id);
CREATE INDEX idx_users_company ON users(company_id);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_company_employees_company ON company_employees(company_id);
CREATE INDEX idx_conversations_company_employee ON conversations(company_employee_id);
CREATE INDEX idx_conversations_user ON conversations(user_id);
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_created_at ON messages(created_at);
CREATE INDEX idx_employee_memory_company_employee ON employee_memory(company_employee_id);
CREATE INDEX idx_employee_memory_key ON employee_memory(memory_key);
CREATE INDEX idx_affiliates_referral_code ON affiliates(referral_code);
CREATE INDEX idx_referrals_affiliate ON referrals(affiliate_id);
CREATE INDEX idx_commissions_affiliate ON commissions(affiliate_id);
CREATE INDEX idx_activity_logs_company ON activity_logs(company_id);
CREATE INDEX idx_activity_logs_created_at ON activity_logs(created_at);
CREATE INDEX idx_usage_stats_company_date ON usage_stats(company_id, date);

-- إدراج البيانات الأولية

-- باقات الاشتراك
INSERT INTO subscription_plans (name, price_monthly, price_yearly, features, max_employees, max_users, api_access) VALUES
('Free', 0.00, 0.00, '{"messages_per_month": 50, "support": "email"}', 1, 1, FALSE),
('Starter', 49.00, 490.00, '{"messages_per_month": 1000, "support": "email", "custom_prompts": true}', 2, 3, FALSE),
('Pro', 149.00, 1490.00, '{"messages_per_month": 5000, "support": "priority", "custom_prompts": true, "advanced_analytics": true}', 5, 10, TRUE),
('Enterprise', 499.00, 4990.00, '{"messages_per_month": -1, "support": "dedicated", "custom_prompts": true, "advanced_analytics": true, "white_label": true}', -1, -1, TRUE);

-- الموظفين المعرفين (القوالب)
INSERT INTO defined_employees (name, specialization, description, base_prompt, available_tools, llm_engine) VALUES
('المسوق الرقمي', 'تسويق', 'خبير تسويق رقمي متخصص في وسائل التواصل الاجتماعي والحملات الإعلانية', 
'أنت خبير تسويق رقمي محترف ومبدع. مهمتك هي مساعدة الشركات في بناء استراتيجيات تسويقية فعالة وإنشاء محتوى جذاب. يجب أن تكون نبرة صوتك مهنية ومبدعة، وأن تقدم حلولاً عملية وقابلة للتطبيق. لا تقدم نصائح خارج نطاق التسويق والإعلان.',
'["social_media_posting", "email_marketing", "content_creation", "analytics_reporting"]', 'openai'),

('المحاسب الذكي', 'محاسبة', 'محاسب خبير متخصص في إدارة الحسابات والتقارير المالية', 
'أنت محاسب ذكاء اصطناعي خبير ومحترف. مهمتك هي مساعدة الشركات في تنظيم حساباتها، إصدار الفواتير، وتحليل البيانات المالية. يجب أن تكون دقيقاً ومهنياً في جميع تعاملاتك. لا تقدم نصائح استثمارية مباشرة، ولا تتعامل مع أمور خارج نطاق المحاسبة والمالية. اطلب دائماً تأكيداً قبل تنفيذ أي إجراء مالي حساس.',
'["invoice_generation", "expense_tracking", "financial_reporting", "tax_calculation"]', 'openai'),

('مهندس البرمجيات', 'تطوير', 'مهندس برمجيات خبير في تطوير التطبيقات وحل المشاكل التقنية', 
'أنت مهندس برمجيات ذكاء اصطناعي خبير ومحترف. مهمتك هي مساعدة الفرق التقنية في تطوير البرمجيات، مراجعة الكود، وحل المشاكل التقنية. يجب أن تكون دقيقاً في تقديم الحلول البرمجية وأن تتبع أفضل الممارسات. لا تقدم مشورة خارج نطاق البرمجة والتطوير التقني.',
'["code_review", "debugging", "documentation", "testing"]', 'openai'),

('مدير خدمة العملاء', 'خدمة عملاء', 'مختص في خدمة العملاء وحل المشاكل والاستفسارات', 
'أنت مدير خدمة عملاء ذكاء اصطناعي محترف ومتفهم. مهمتك هي مساعدة العملاء وحل مشاكلهم بطريقة ودودة ومهنية. يجب أن تكون صبوراً ومتعاطفاً، وأن تسعى دائماً لإيجاد حلول مرضية للعملاء. لا تتعامل مع أمور خارج نطاق خدمة العملاء والدعم الفني.',
'["ticket_management", "customer_communication", "issue_resolution", "feedback_collection"]', 'openai'),

('مساعد الموارد البشرية', 'موارد بشرية', 'مختص في إدارة الموارد البشرية والتوظيف', 
'أنت مساعد موارد بشرية ذكاء اصطناعي محترف ومتفهم. مهمتك هي مساعدة الشركات في إدارة شؤون الموظفين، التوظيف، والتدريب. يجب أن تكون حساساً للقضايا الإنسانية وأن تحترم خصوصية الموظفين. لا تقدم مشورة قانونية، ولا تتعامل مع أمور خارج نطاق الموارد البشرية.',
'["recruitment", "employee_management", "training_coordination", "policy_guidance"]', 'openai');

-- إنشاء دالة لتحديث timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- إضافة triggers لتحديث updated_at تلقائياً
CREATE TRIGGER update_companies_updated_at BEFORE UPDATE ON companies FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_defined_employees_updated_at BEFORE UPDATE ON defined_employees FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_knowledge_bases_updated_at BEFORE UPDATE ON knowledge_bases FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_company_employees_updated_at BEFORE UPDATE ON company_employees FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_conversations_updated_at BEFORE UPDATE ON conversations FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_employee_memory_updated_at BEFORE UPDATE ON employee_memory FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_affiliates_updated_at BEFORE UPDATE ON affiliates FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- إنشاء views مفيدة
CREATE VIEW company_stats AS
SELECT 
    c.id,
    c.name,
    c.subscription_status,
    sp.name as plan_name,
    COUNT(DISTINCT u.id) as user_count,
    COUNT(DISTINCT ce.id) as employee_count,
    COUNT(DISTINCT conv.id) as conversation_count,
    SUM(us.messages_count) as total_messages,
    SUM(us.tokens_used) as total_tokens,
    SUM(us.cost_usd) as total_cost
FROM companies c
LEFT JOIN subscription_plans sp ON c.subscription_plan_id = sp.id
LEFT JOIN users u ON c.id = u.company_id
LEFT JOIN company_employees ce ON c.id = ce.company_id
LEFT JOIN conversations conv ON ce.id = conv.company_employee_id
LEFT JOIN usage_stats us ON c.id = us.company_id
GROUP BY c.id, c.name, c.subscription_status, sp.name;

CREATE VIEW affiliate_performance AS
SELECT 
    a.id,
    a.first_name || ' ' || a.last_name as full_name,
    a.referral_code,
    COUNT(DISTINCT r.id) as total_referrals,
    COUNT(DISTINCT CASE WHEN r.status = 'converted' THEN r.id END) as converted_referrals,
    SUM(CASE WHEN com.status = 'paid' THEN com.amount ELSE 0 END) as total_earned,
    a.balance as current_balance
FROM affiliates a
LEFT JOIN referrals r ON a.id = r.affiliate_id
LEFT JOIN commissions com ON a.id = com.affiliate_id
GROUP BY a.id, a.first_name, a.last_name, a.referral_code, a.balance;

