import express from 'express';
import { asyncHandler, createError } from '../middleware/errorHandler';
import { authenticate, authorize, AuthenticatedRequest } from '../middleware/auth';
import { logger } from '../utils/logger';

const router = express.Router();

// Get public settings (no authentication required)
router.get('/public', asyncHandler(async (req, res) => {
  try {
    // Here you would query the database for public settings
    // For now, we'll return mock data
    const publicSettings = [
      { setting_key: 'app_name', setting_value: 'AI WorkForce', setting_type: 'string', category: 'branding' },
      { setting_key: 'app_tagline', setting_value: 'Your Digital Workforce', setting_type: 'string', category: 'branding' },
      { setting_key: 'app_description', setting_value: 'The leading AI platform for hiring digital employees', setting_type: 'string', category: 'branding' },
      { setting_key: 'company_name', setting_value: 'AI WorkForce Inc.', setting_type: 'string', category: 'branding' },
      { setting_key: 'app_logo_url', setting_value: '/logo.png', setting_type: 'string', category: 'branding' },
      { setting_key: 'app_favicon_url', setting_value: '/favicon.ico', setting_type: 'string', category: 'branding' },
      { setting_key: 'primary_color', setting_value: '#2563eb', setting_type: 'string', category: 'branding' },
      { setting_key: 'secondary_color', setting_value: '#7c3aed', setting_type: 'string', category: 'branding' },
      { setting_key: 'accent_color', setting_value: '#059669', setting_type: 'string', category: 'branding' },
      { setting_key: 'support_email', setting_value: 'support@aiworkforce.com', setting_type: 'string', category: 'contact' },
      { setting_key: 'sales_email', setting_value: 'sales@aiworkforce.com', setting_type: 'string', category: 'contact' },
      { setting_key: 'phone_number', setting_value: '+1-555-0123', setting_type: 'string', category: 'contact' },
      { setting_key: 'address', setting_value: '123 AI Street, Tech City, TC 12345', setting_type: 'string', category: 'contact' },
      { setting_key: 'social_twitter', setting_value: 'https://twitter.com/aiworkforce', setting_type: 'string', category: 'social' },
      { setting_key: 'social_linkedin', setting_value: 'https://linkedin.com/company/aiworkforce', setting_type: 'string', category: 'social' },
      { setting_key: 'social_facebook', setting_value: 'https://facebook.com/aiworkforce', setting_type: 'string', category: 'social' },
      { setting_key: 'social_instagram', setting_value: 'https://instagram.com/aiworkforce', setting_type: 'string', category: 'social' },
      { setting_key: 'website_url', setting_value: 'https://aiworkforce.com', setting_type: 'string', category: 'general' },
      { setting_key: 'app_url', setting_value: 'https://app.aiworkforce.com', setting_type: 'string', category: 'general' },
      { setting_key: 'currency', setting_value: 'USD', setting_type: 'string', category: 'payment' },
      { setting_key: 'default_language', setting_value: 'en', setting_type: 'string', category: 'general' },
      { setting_key: 'supported_languages', setting_value: '["en", "ar", "fr", "es", "de", "tr", "ru", "zh", "ja", "ko"]', setting_type: 'json', category: 'general' },
      { setting_key: 'date_format', setting_value: 'YYYY-MM-DD', setting_type: 'string', category: 'general' },
      { setting_key: 'time_format', setting_value: '24h', setting_type: 'string', category: 'general' },
      { setting_key: 'timezone', setting_value: 'UTC', setting_type: 'string', category: 'general' },
      { setting_key: 'google_analytics_id', setting_value: '', setting_type: 'string', category: 'analytics' },
      { setting_key: 'facebook_pixel_id', setting_value: '', setting_type: 'string', category: 'analytics' },
      { setting_key: 'hotjar_id', setting_value: '', setting_type: 'string', category: 'analytics' },
      { setting_key: 'maintenance_mode', setting_value: 'false', setting_type: 'boolean', category: 'maintenance' },
      { setting_key: 'maintenance_message', setting_value: 'We are currently performing scheduled maintenance. Please check back soon.', setting_type: 'string', category: 'maintenance' },
    ];

    res.json({
      success: true,
      data: publicSettings
    });
  } catch (error) {
    logger.error('Error fetching public settings:', error);
    throw createError('Failed to fetch settings', 500);
  }
}));

// Get all settings (admin only)
router.get('/', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  try {
    // Here you would query the database for all settings
    // For now, we'll return mock data
    const allSettings = [
      // ... all settings including private ones
    ];

    res.json({
      success: true,
      data: allSettings
    });
  } catch (error) {
    logger.error('Error fetching all settings:', error);
    throw createError('Failed to fetch settings', 500);
  }
}));

// Get settings by category
router.get('/category/:category', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { category } = req.params;

  try {
    // Here you would query the database for settings by category
    // For now, we'll return mock data
    const categorySettings = [];

    res.json({
      success: true,
      data: categorySettings
    });
  } catch (error) {
    logger.error(`Error fetching settings for category ${category}:`, error);
    throw createError('Failed to fetch category settings', 500);
  }
}));

// Get single setting
router.get('/:key', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { key } = req.params;

  try {
    // Here you would query the database for a specific setting
    // For now, we'll return mock data
    const setting = {
      setting_key: key,
      setting_value: 'mock_value',
      setting_type: 'string',
      category: 'general'
    };

    if (!setting) {
      throw createError('Setting not found', 404);
    }

    res.json({
      success: true,
      data: setting
    });
  } catch (error) {
    logger.error(`Error fetching setting ${key}:`, error);
    throw createError('Failed to fetch setting', 500);
  }
}));

// Update single setting
router.put('/:key', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { key } = req.params;
  const { value } = req.body;

  if (value === undefined) {
    throw createError('Setting value is required', 400);
  }

  try {
    // Here you would update the setting in the database
    // For now, we'll just log the action
    logger.info(`Setting ${key} updated by user ${req.user?.id}`, {
      key,
      newValue: value,
      userId: req.user?.id
    });

    res.json({
      success: true,
      message: 'Setting updated successfully',
      data: {
        setting_key: key,
        setting_value: value
      }
    });
  } catch (error) {
    logger.error(`Error updating setting ${key}:`, error);
    throw createError('Failed to update setting', 500);
  }
}));

// Bulk update settings
router.put('/bulk', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const settings = req.body;

  if (!settings || typeof settings !== 'object') {
    throw createError('Settings object is required', 400);
  }

  try {
    // Here you would update multiple settings in the database
    // For now, we'll just log the action
    logger.info(`Bulk settings update by user ${req.user?.id}`, {
      settingsCount: Object.keys(settings).length,
      userId: req.user?.id,
      settings: Object.keys(settings)
    });

    res.json({
      success: true,
      message: 'Settings updated successfully',
      data: {
        updated_count: Object.keys(settings).length
      }
    });
  } catch (error) {
    logger.error('Error bulk updating settings:', error);
    throw createError('Failed to update settings', 500);
  }
}));

// Create new setting
router.post('/', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { setting_key, setting_value, setting_type = 'string', category = 'general', description, is_public = false } = req.body;

  if (!setting_key || setting_value === undefined) {
    throw createError('Setting key and value are required', 400);
  }

  try {
    // Here you would create the setting in the database
    // For now, we'll just log the action
    logger.info(`New setting created by user ${req.user?.id}`, {
      setting_key,
      setting_type,
      category,
      userId: req.user?.id
    });

    res.status(201).json({
      success: true,
      message: 'Setting created successfully',
      data: {
        setting_key,
        setting_value,
        setting_type,
        category,
        description,
        is_public
      }
    });
  } catch (error) {
    logger.error('Error creating setting:', error);
    throw createError('Failed to create setting', 500);
  }
}));

// Delete setting
router.delete('/:key', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { key } = req.params;

  try {
    // Here you would delete the setting from the database
    // For now, we'll just log the action
    logger.info(`Setting ${key} deleted by user ${req.user?.id}`, {
      key,
      userId: req.user?.id
    });

    res.json({
      success: true,
      message: 'Setting deleted successfully'
    });
  } catch (error) {
    logger.error(`Error deleting setting ${key}:`, error);
    throw createError('Failed to delete setting', 500);
  }
}));

// Reset settings to default
router.post('/reset', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { category } = req.body;

  try {
    // Here you would reset settings to default values
    // For now, we'll just log the action
    logger.info(`Settings reset by user ${req.user?.id}`, {
      category: category || 'all',
      userId: req.user?.id
    });

    res.json({
      success: true,
      message: category ? `Settings in category '${category}' reset to default` : 'All settings reset to default'
    });
  } catch (error) {
    logger.error('Error resetting settings:', error);
    throw createError('Failed to reset settings', 500);
  }
}));

// Export settings (backup)
router.get('/export/backup', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  try {
    // Here you would export all settings for backup
    const backup = {
      timestamp: new Date().toISOString(),
      version: '1.0',
      settings: [
        // ... all settings
      ]
    };

    res.setHeader('Content-Type', 'application/json');
    res.setHeader('Content-Disposition', `attachment; filename="settings-backup-${Date.now()}.json"`);
    res.json(backup);

    logger.info(`Settings backup exported by user ${req.user?.id}`, {
      userId: req.user?.id
    });
  } catch (error) {
    logger.error('Error exporting settings:', error);
    throw createError('Failed to export settings', 500);
  }
}));

// Import settings (restore)
router.post('/import/restore', authenticate, authorize('super_admin'), asyncHandler(async (req: AuthenticatedRequest, res) => {
  const { settings, overwrite = false } = req.body;

  if (!settings || !Array.isArray(settings)) {
    throw createError('Settings array is required', 400);
  }

  try {
    // Here you would import settings from backup
    // For now, we'll just log the action
    logger.info(`Settings imported by user ${req.user?.id}`, {
      settingsCount: settings.length,
      overwrite,
      userId: req.user?.id
    });

    res.json({
      success: true,
      message: 'Settings imported successfully',
      data: {
        imported_count: settings.length
      }
    });
  } catch (error) {
    logger.error('Error importing settings:', error);
    throw createError('Failed to import settings', 500);
  }
}));

export default router;

