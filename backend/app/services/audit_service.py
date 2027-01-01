"""
Audit logging for security events.
Records important actions for compliance and security review.
"""

import json
import logging
from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import Column, String, DateTime, Text, JSON
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.declarative import declarative_base

logger = logging.getLogger(__name__)


class AuditLog:
    """
    Audit log model for recording security events.
    Note: This is a simple implementation that logs to file.
    For production, consider using a dedicated audit database table.
    """
    
    # Event types
    EVENT_LOGIN = "LOGIN"
    EVENT_LOGOUT = "LOGOUT"
    EVENT_LOGIN_FAILED = "LOGIN_FAILED"
    EVENT_PASSWORD_CHANGE = "PASSWORD_CHANGE"
    EVENT_USER_CREATE = "USER_CREATE"
    EVENT_USER_UPDATE = "USER_UPDATE"
    EVENT_USER_DELETE = "USER_DELETE"
    EVENT_ROLE_CHANGE = "ROLE_CHANGE"
    EVENT_PERMISSION_DENIED = "PERMISSION_DENIED"
    EVENT_API_ACCESS = "API_ACCESS"
    EVENT_DATA_EXPORT = "DATA_EXPORT"
    
    def __init__(
        self,
        event_type: str,
        user_id: Optional[str] = None,
        username: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource: Optional[str] = None,
        action: Optional[str] = None,
        details: Optional[dict] = None,
        status: str = "success",
    ):
        self.id = str(uuid4())
        self.event_type = event_type
        self.user_id = user_id
        self.username = username
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.resource = resource
        self.action = action
        self.details = details or {}
        self.status = status
        self.timestamp = datetime.utcnow()
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "user_id": self.user_id,
            "username": self.username,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "resource": self.resource,
            "action": self.action,
            "details": self.details,
            "status": self.status,
            "timestamp": self.timestamp.isoformat(),
        }
    
    def log(self):
        """Write the audit log entry"""
        log_entry = self.to_dict()
        
        if self.status == "failure":
            logger.warning(f"AUDIT: {json.dumps(log_entry)}")
        else:
            logger.info(f"AUDIT: {json.dumps(log_entry)}")


class AuditService:
    """Service for recording audit events"""
    
    @staticmethod
    def log_login(
        user_id: str,
        username: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        success: bool = True,
    ):
        """Log a login attempt"""
        event_type = AuditLog.EVENT_LOGIN if success else AuditLog.EVENT_LOGIN_FAILED
        status = "success" if success else "failure"
        
        audit = AuditLog(
            event_type=event_type,
            user_id=user_id if success else None,
            username=username,
            ip_address=ip_address,
            user_agent=user_agent,
            resource="auth",
            action="login",
            status=status,
        )
        audit.log()
    
    @staticmethod
    def log_logout(
        user_id: str,
        username: str,
        ip_address: Optional[str] = None,
    ):
        """Log a logout"""
        audit = AuditLog(
            event_type=AuditLog.EVENT_LOGOUT,
            user_id=user_id,
            username=username,
            ip_address=ip_address,
            resource="auth",
            action="logout",
        )
        audit.log()
    
    @staticmethod
    def log_password_change(
        user_id: str,
        username: str,
        ip_address: Optional[str] = None,
    ):
        """Log a password change"""
        audit = AuditLog(
            event_type=AuditLog.EVENT_PASSWORD_CHANGE,
            user_id=user_id,
            username=username,
            ip_address=ip_address,
            resource="user",
            action="change_password",
        )
        audit.log()
    
    @staticmethod
    def log_user_create(
        actor_id: str,
        actor_username: str,
        target_user_id: str,
        target_username: str,
        role: str,
        ip_address: Optional[str] = None,
    ):
        """Log user creation"""
        audit = AuditLog(
            event_type=AuditLog.EVENT_USER_CREATE,
            user_id=actor_id,
            username=actor_username,
            ip_address=ip_address,
            resource="user",
            action="create",
            details={
                "target_user_id": target_user_id,
                "target_username": target_username,
                "role": role,
            },
        )
        audit.log()
    
    @staticmethod
    def log_role_change(
        actor_id: str,
        actor_username: str,
        target_user_id: str,
        old_role: str,
        new_role: str,
        ip_address: Optional[str] = None,
    ):
        """Log role change"""
        audit = AuditLog(
            event_type=AuditLog.EVENT_ROLE_CHANGE,
            user_id=actor_id,
            username=actor_username,
            ip_address=ip_address,
            resource="user",
            action="change_role",
            details={
                "target_user_id": target_user_id,
                "old_role": old_role,
                "new_role": new_role,
            },
        )
        audit.log()
    
    @staticmethod
    def log_permission_denied(
        user_id: Optional[str],
        username: Optional[str],
        resource: str,
        action: str,
        ip_address: Optional[str] = None,
    ):
        """Log permission denied event"""
        audit = AuditLog(
            event_type=AuditLog.EVENT_PERMISSION_DENIED,
            user_id=user_id,
            username=username,
            ip_address=ip_address,
            resource=resource,
            action=action,
            status="failure",
        )
        audit.log()
    
    @staticmethod
    def log_data_export(
        user_id: str,
        username: str,
        resource: str,
        format: str,
        ip_address: Optional[str] = None,
    ):
        """Log data export"""
        audit = AuditLog(
            event_type=AuditLog.EVENT_DATA_EXPORT,
            user_id=user_id,
            username=username,
            ip_address=ip_address,
            resource=resource,
            action="export",
            details={"format": format},
        )
        audit.log()
