import { Request, Response, NextFunction } from 'express';
import { RateLimiterMemory } from 'rate-limiter-flexible';
import { logger } from '../utils/logger';

// Create rate limiter instances
const rateLimiter = new RateLimiterMemory({
  keyGenerator: (req: Request) => req.ip,
  points: parseInt(process.env.RATE_LIMIT_MAX_REQUESTS || '100'), // Number of requests
  duration: parseInt(process.env.RATE_LIMIT_WINDOW_MS || '900000') / 1000, // Per 15 minutes (in seconds)
});

// Stricter rate limiter for auth endpoints
const authRateLimiter = new RateLimiterMemory({
  keyGenerator: (req: Request) => req.ip,
  points: 5, // 5 requests
  duration: 900, // Per 15 minutes
});

// API rate limiter for authenticated endpoints
const apiRateLimiter = new RateLimiterMemory({
  keyGenerator: (req: Request) => {
    // Use user ID if authenticated, otherwise IP
    const userId = (req as any).user?.id;
    return userId || req.ip;
  },
  points: 1000, // 1000 requests
  duration: 3600, // Per hour
});

export const generalRateLimit = async (req: Request, res: Response, next: NextFunction) => {
  try {
    await rateLimiter.consume(req.ip);
    next();
  } catch (rejRes: any) {
    const remainingPoints = rejRes?.remainingPoints || 0;
    const msBeforeNext = rejRes?.msBeforeNext || 0;
    
    logger.warn(`Rate limit exceeded for IP: ${req.ip}`, {
      remainingPoints,
      msBeforeNext,
      path: req.path
    });

    res.set('Retry-After', Math.round(msBeforeNext / 1000) || 1);
    res.status(429).json({
      success: false,
      message: 'Too many requests, please try again later.',
      retryAfter: Math.round(msBeforeNext / 1000)
    });
  }
};

export const authRateLimit = async (req: Request, res: Response, next: NextFunction) => {
  try {
    await authRateLimiter.consume(req.ip);
    next();
  } catch (rejRes: any) {
    const remainingPoints = rejRes?.remainingPoints || 0;
    const msBeforeNext = rejRes?.msBeforeNext || 0;
    
    logger.warn(`Auth rate limit exceeded for IP: ${req.ip}`, {
      remainingPoints,
      msBeforeNext,
      path: req.path
    });

    res.set('Retry-After', Math.round(msBeforeNext / 1000) || 1);
    res.status(429).json({
      success: false,
      message: 'Too many authentication attempts, please try again later.',
      retryAfter: Math.round(msBeforeNext / 1000)
    });
  }
};

export const apiRateLimit = async (req: Request, res: Response, next: NextFunction) => {
  try {
    const userId = (req as any).user?.id;
    const key = userId || req.ip;
    await apiRateLimiter.consume(key);
    next();
  } catch (rejRes: any) {
    const remainingPoints = rejRes?.remainingPoints || 0;
    const msBeforeNext = rejRes?.msBeforeNext || 0;
    
    logger.warn(`API rate limit exceeded`, {
      userId: (req as any).user?.id,
      ip: req.ip,
      remainingPoints,
      msBeforeNext,
      path: req.path
    });

    res.set('Retry-After', Math.round(msBeforeNext / 1000) || 1);
    res.status(429).json({
      success: false,
      message: 'API rate limit exceeded, please try again later.',
      retryAfter: Math.round(msBeforeNext / 1000)
    });
  }
};

// Export the general rate limiter as default
export { generalRateLimit as rateLimiter };

