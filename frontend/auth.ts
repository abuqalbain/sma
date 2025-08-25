import { Request, Response, NextFunction } from 'express';
import jwt from 'jsonwebtoken';
import { createError } from './errorHandler';
import { logger } from '../utils/logger';

export interface AuthenticatedRequest extends Request {
  user?: {
    id: string;
    email: string;
    companyId: string;
    role: string;
    permissions: any;
  };
}

export const authenticate = async (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
  try {
    const token = extractToken(req);
    
    if (!token) {
      throw createError('Access token is required', 401);
    }

    const decoded = jwt.verify(token, process.env.JWT_SECRET!) as any;
    
    // Here you would typically fetch the user from database
    // For now, we'll use the decoded token data
    req.user = {
      id: decoded.id,
      email: decoded.email,
      companyId: decoded.companyId,
      role: decoded.role,
      permissions: decoded.permissions || {}
    };

    logger.info(`User authenticated: ${req.user.email}`, {
      userId: req.user.id,
      companyId: req.user.companyId,
      role: req.user.role
    });

    next();
  } catch (error: any) {
    if (error.name === 'JsonWebTokenError') {
      return next(createError('Invalid token', 401));
    }
    if (error.name === 'TokenExpiredError') {
      return next(createError('Token expired', 401));
    }
    next(error);
  }
};

export const authorize = (...roles: string[]) => {
  return (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
    if (!req.user) {
      return next(createError('Authentication required', 401));
    }

    if (!roles.includes(req.user.role)) {
      logger.warn(`Unauthorized access attempt`, {
        userId: req.user.id,
        userRole: req.user.role,
        requiredRoles: roles,
        path: req.path
      });
      return next(createError('Insufficient permissions', 403));
    }

    next();
  };
};

export const checkPermission = (permission: string) => {
  return (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
    if (!req.user) {
      return next(createError('Authentication required', 401));
    }

    const userPermissions = req.user.permissions || {};
    
    if (!userPermissions[permission]) {
      logger.warn(`Permission denied`, {
        userId: req.user.id,
        requiredPermission: permission,
        userPermissions,
        path: req.path
      });
      return next(createError('Permission denied', 403));
    }

    next();
  };
};

export const checkCompanyAccess = (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
  const companyId = req.params.companyId || req.body.companyId || req.query.companyId;
  
  if (!req.user) {
    return next(createError('Authentication required', 401));
  }

  // Super admin can access any company
  if (req.user.role === 'super_admin') {
    return next();
  }

  // Users can only access their own company
  if (req.user.companyId !== companyId) {
    logger.warn(`Unauthorized company access attempt`, {
      userId: req.user.id,
      userCompanyId: req.user.companyId,
      requestedCompanyId: companyId,
      path: req.path
    });
    return next(createError('Access denied to this company', 403));
  }

  next();
};

export const optionalAuth = async (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
  try {
    const token = extractToken(req);
    
    if (token) {
      const decoded = jwt.verify(token, process.env.JWT_SECRET!) as any;
      req.user = {
        id: decoded.id,
        email: decoded.email,
        companyId: decoded.companyId,
        role: decoded.role,
        permissions: decoded.permissions || {}
      };
    }
    
    next();
  } catch (error) {
    // For optional auth, we don't throw errors, just continue without user
    next();
  }
};

const extractToken = (req: Request): string | null => {
  // Check Authorization header
  const authHeader = req.headers.authorization;
  if (authHeader && authHeader.startsWith('Bearer ')) {
    return authHeader.substring(7);
  }

  // Check cookies
  const cookieToken = req.cookies?.token;
  if (cookieToken) {
    return cookieToken;
  }

  // Check query parameter (for WebSocket connections)
  const queryToken = req.query.token as string;
  if (queryToken) {
    return queryToken;
  }

  return null;
};

