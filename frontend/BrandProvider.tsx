'use client'

import { useEffect, ReactNode } from 'react'
import { useSettingsStore, useBrandingSettings, getCSSVariables } from '@/lib/settings'

interface BrandProviderProps {
  children: ReactNode
}

export function BrandProvider({ children }: BrandProviderProps) {
  const { loadSettings, settings } = useSettingsStore()
  const brandingSettings = useBrandingSettings()

  useEffect(() => {
    // تحميل الإعدادات عند بدء التطبيق
    loadSettings()
  }, [loadSettings])

  useEffect(() => {
    // تحديث عنوان الصفحة
    if (typeof document !== 'undefined') {
      document.title = brandingSettings.appName
      
      // تحديث favicon
      const favicon = document.querySelector('link[rel="icon"]') as HTMLLinkElement
      if (favicon) {
        favicon.href = brandingSettings.faviconUrl
      }
      
      // تحديث meta tags
      const metaDescription = document.querySelector('meta[name="description"]') as HTMLMetaElement
      if (metaDescription) {
        metaDescription.content = brandingSettings.appDescription
      }
      
      // إضافة CSS variables للألوان
      const root = document.documentElement
      const cssVars = getCSSVariables(settings)
      Object.entries(cssVars).forEach(([property, value]) => {
        root.style.setProperty(property, value)
      })
    }
  }, [brandingSettings, settings])

  return <>{children}</>
}

// Hook لاستخدام العلامة التجارية في المكونات
export function useBrand() {
  const brandingSettings = useBrandingSettings()
  const contactSettings = useContactSettings()
  
  return {
    ...brandingSettings,
    ...contactSettings,
  }
}

// مكون لعرض اسم التطبيق
export function AppName({ className }: { className?: string }) {
  const { appName } = useBrandingSettings()
  return <span className={className}>{appName}</span>
}

// مكون لعرض شعار التطبيق
export function AppLogo({ 
  className, 
  width = 32, 
  height = 32 
}: { 
  className?: string
  width?: number
  height?: number 
}) {
  const { logoUrl, appName } = useBrandingSettings()
  
  return (
    <img 
      src={logoUrl} 
      alt={`${appName} Logo`}
      className={className}
      width={width}
      height={height}
    />
  )
}

// مكون لعرض الشعار مع النص
export function BrandLogo({ 
  showText = true,
  className = "",
  iconSize = 32,
  textSize = "text-2xl"
}: {
  showText?: boolean
  className?: string
  iconSize?: number
  textSize?: string
}) {
  const { logoUrl, appName, primaryColor } = useBrandingSettings()
  
  return (
    <div className={`flex items-center space-x-2 ${className}`}>
      <img 
        src={logoUrl} 
        alt={`${appName} Logo`}
        width={iconSize}
        height={iconSize}
        style={{ color: primaryColor }}
      />
      {showText && (
        <span className={`font-bold text-gray-900 ${textSize}`}>
          {appName}
        </span>
      )}
    </div>
  )
}

