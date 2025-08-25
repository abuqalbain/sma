/** @type {import('next').NextConfig} */
const nextConfig = {
  i18n: {
    // اللغات المدعومة
    locales: ['en', 'ar', 'fr', 'es', 'de', 'tr', 'ru', 'zh', 'ja', 'ko'],
    // اللغة الافتراضية
    defaultLocale: 'en',
    // تحديد اللغة تلقائياً حسب المتصفح
    localeDetection: true,
    // مجالات مخصصة للغات (اختياري)
    domains: [
      {
        domain: 'aiworkforce.com',
        defaultLocale: 'en',
      },
      {
        domain: 'ar.aiworkforce.com',
        defaultLocale: 'ar',
      },
      {
        domain: 'fr.aiworkforce.com',
        defaultLocale: 'fr',
      },
    ],
  },
  // إعدادات إضافية
  experimental: {
    // تحسين الأداء
    optimizeCss: true,
  },
  // ضغط الصور
  images: {
    domains: ['localhost', 'aiworkforce.com'],
    formats: ['image/webp', 'image/avif'],
  },
  // إعادة كتابة المسارات
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3001'}/api/:path*`,
      },
    ];
  },
  // Headers للأمان
  async headers() {
    return [
      {
        source: '/(.*)',
        headers: [
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff',
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin',
          },
        ],
      },
    ];
  },
};

module.exports = nextConfig;

