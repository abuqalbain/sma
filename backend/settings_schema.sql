-- إضافة جدول الإعدادات العامة للنظام
CREATE TABLE IF NOT EXISTS system_settings (
    id SERIAL PRIMARY KEY,
    setting_key VARCHAR(100) UNIQUE NOT NULL,
    setting_value TEXT,
    setting_type VARCHAR(20) DEFAULT 'string', -- string, number, boolean, json
    category VARCHAR(50) DEFAULT 'general',
    description TEXT,
    is_public BOOLEAN DEFAULT FALSE, -- هل يمكن الوصول إليها من Frontend
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- إدراج الإعدادات الافتراضية
INSERT INTO system_settings (setting_key, setting_value, setting_type, category, description, is_public) VALUES
-- إعدادات العلامة التجارية
('app_name', 'AI WorkForce', 'string', 'branding', 'اسم التطبيق الرئيسي', TRUE),
('app_tagline', 'Your Digital Workforce', 'string', 'branding', 'الشعار الفرعي للتطبيق', TRUE),
('app_description', 'The leading AI platform for hiring digital employees', 'string', 'branding', 'وصف التطبيق', TRUE),
('company_name', 'AI WorkForce Inc.', 'string', 'branding', 'اسم الشركة', TRUE),
('app_logo_url', '/logo.png', 'string', 'branding', 'رابط شعار التطبيق', TRUE),
('app_favicon_url', '/favicon.ico', 'string', 'branding', 'رابط أيقونة التطبيق', TRUE),

-- إعدادات الألوان والتصميم
('primary_color', '#2563eb', 'string', 'branding', 'اللون الأساسي', TRUE),
('secondary_color', '#7c3aed', 'string', 'branding', 'اللون الثانوي', TRUE),
('accent_color', '#059669', 'string', 'branding', 'لون التمييز', TRUE),

-- إعدادات التواصل
('support_email', 'support@aiworkforce.com', 'string', 'contact', 'بريد الدعم الفني', TRUE),
('sales_email', 'sales@aiworkforce.com', 'string', 'contact', 'بريد المبيعات', TRUE),
('phone_number', '+1-555-0123', 'string', 'contact', 'رقم الهاتف', TRUE),
('address', '123 AI Street, Tech City, TC 12345', 'string', 'contact', 'العنوان', TRUE),

-- روابط وسائل التواصل الاجتماعي
('social_twitter', 'https://twitter.com/aiworkforce', 'string', 'social', 'رابط تويتر', TRUE),
('social_linkedin', 'https://linkedin.com/company/aiworkforce', 'string', 'social', 'رابط لينكد إن', TRUE),
('social_facebook', 'https://facebook.com/aiworkforce', 'string', 'social', 'رابط فيسبوك', TRUE),
('social_instagram', 'https://instagram.com/aiworkforce', 'string', 'social', 'رابط إنستغرام', TRUE),

-- إعدادات الموقع
('website_url', 'https://aiworkforce.com', 'string', 'general', 'رابط الموقع الرئيسي', TRUE),
('app_url', 'https://app.aiworkforce.com', 'string', 'general', 'رابط التطبيق', TRUE),
('api_url', 'https://api.aiworkforce.com', 'string', 'general', 'رابط API', FALSE),

-- إعدادات التسجيل والاشتراك
('allow_registration', 'true', 'boolean', 'registration', 'السماح بالتسجيل الجديد', FALSE),
('require_email_verification', 'true', 'boolean', 'registration', 'طلب تأكيد البريد الإلكتروني', FALSE),
('default_trial_days', '14', 'number', 'registration', 'عدد أيام التجربة المجانية', FALSE),

-- إعدادات العمولات
('affiliate_enabled', 'true', 'boolean', 'affiliate', 'تفعيل نظام العمولات', FALSE),
('affiliate_commission_tier1', '0.20', 'number', 'affiliate', 'عمولة المستوى الأول', FALSE),
('affiliate_commission_tier2', '0.05', 'number', 'affiliate', 'عمولة المستوى الثاني', FALSE),
('affiliate_min_payout', '50.00', 'number', 'affiliate', 'الحد الأدنى للدفع', FALSE),

-- إعدادات الذكاء الاصطناعي
('default_ai_provider', 'openai', 'string', 'ai', 'مزود الذكاء الاصطناعي الافتراضي', FALSE),
('max_tokens_per_request', '4000', 'number', 'ai', 'الحد الأقصى للرموز في الطلب الواحد', FALSE),
('ai_temperature', '0.7', 'number', 'ai', 'درجة حرارة الذكاء الاصطناعي', FALSE),

-- إعدادات الأمان
('max_login_attempts', '5', 'number', 'security', 'الحد الأقصى لمحاولات تسجيل الدخول', FALSE),
('session_timeout_minutes', '60', 'number', 'security', 'انتهاء صلاحية الجلسة بالدقائق', FALSE),
('password_min_length', '8', 'number', 'security', 'الحد الأدنى لطول كلمة المرور', FALSE),

-- إعدادات البريد الإلكتروني
('smtp_host', 'smtp.gmail.com', 'string', 'email', 'خادم SMTP', FALSE),
('smtp_port', '587', 'number', 'email', 'منفذ SMTP', FALSE),
('smtp_username', '', 'string', 'email', 'اسم مستخدم SMTP', FALSE),
('smtp_password', '', 'string', 'email', 'كلمة مرور SMTP', FALSE),
('from_email', 'noreply@aiworkforce.com', 'string', 'email', 'البريد المرسل', FALSE),
('from_name', 'AI WorkForce', 'string', 'email', 'اسم المرسل', FALSE),

-- إعدادات الدفع
('stripe_publishable_key', '', 'string', 'payment', 'مفتاح Stripe العام', FALSE),
('stripe_secret_key', '', 'string', 'payment', 'مفتاح Stripe السري', FALSE),
('paypal_client_id', '', 'string', 'payment', 'معرف عميل PayPal', FALSE),
('currency', 'USD', 'string', 'payment', 'العملة الافتراضية', TRUE),

-- إعدادات التحليلات
('google_analytics_id', '', 'string', 'analytics', 'معرف Google Analytics', TRUE),
('facebook_pixel_id', '', 'string', 'analytics', 'معرف Facebook Pixel', TRUE),
('hotjar_id', '', 'string', 'analytics', 'معرف Hotjar', TRUE),

-- إعدادات الصيانة
('maintenance_mode', 'false', 'boolean', 'maintenance', 'وضع الصيانة', FALSE),
('maintenance_message', 'We are currently performing scheduled maintenance. Please check back soon.', 'string', 'maintenance', 'رسالة الصيانة', TRUE),

-- إعدادات متنوعة
('timezone', 'UTC', 'string', 'general', 'المنطقة الزمنية', FALSE),
('date_format', 'YYYY-MM-DD', 'string', 'general', 'تنسيق التاريخ', TRUE),
('time_format', '24h', 'string', 'general', 'تنسيق الوقت', TRUE),
('default_language', 'en', 'string', 'general', 'اللغة الافتراضية', TRUE),
('supported_languages', '["en", "ar", "fr", "es", "de", "tr", "ru", "zh", "ja", "ko"]', 'json', 'general', 'اللغات المدعومة', TRUE);

-- إنشاء فهرس للبحث السريع
CREATE INDEX idx_system_settings_key ON system_settings(setting_key);
CREATE INDEX idx_system_settings_category ON system_settings(category);
CREATE INDEX idx_system_settings_public ON system_settings(is_public);

-- إنشاء trigger لتحديث updated_at
CREATE TRIGGER update_system_settings_updated_at 
    BEFORE UPDATE ON system_settings 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- إنشاء view للإعدادات العامة (للاستخدام في Frontend)
CREATE VIEW public_settings AS
SELECT 
    setting_key,
    setting_value,
    setting_type,
    category
FROM system_settings 
WHERE is_public = TRUE;

-- دالة للحصول على قيمة إعداد
CREATE OR REPLACE FUNCTION get_setting(key_name VARCHAR)
RETURNS TEXT AS $$
DECLARE
    result TEXT;
BEGIN
    SELECT setting_value INTO result 
    FROM system_settings 
    WHERE setting_key = key_name;
    
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- دالة لتحديث إعداد
CREATE OR REPLACE FUNCTION update_setting(key_name VARCHAR, new_value TEXT)
RETURNS BOOLEAN AS $$
BEGIN
    UPDATE system_settings 
    SET setting_value = new_value, updated_at = CURRENT_TIMESTAMP
    WHERE setting_key = key_name;
    
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql;

