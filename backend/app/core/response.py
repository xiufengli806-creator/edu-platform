"""
Standardized response format for API endpoints.
Provides consistent response structure across all endpoints.
"""

from typing import Any, Optional, Generic, TypeVar
from datetime import datetime

from pydantic import BaseModel

T = TypeVar('T')


class SuccessResponse(BaseModel, Generic[T]):
    """Standard success response format"""
    
    success: bool = True
    data: Optional[T] = None
    message: Optional[str] = None
    timestamp: str = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    
    class Config:
        arbitrary_types_allowed = True


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated response format"""
    
    success: bool = True
    data: list[T] = []
    pagination: dict = {}
    timestamp: str = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    
    class Config:
        arbitrary_types_allowed = True


class APIResponse:
    """Helper class for creating standardized API responses"""
    
    @staticmethod
    def success(
        data: Any = None,
        message: Optional[str] = None,
    ) -> dict:
        """Create a success response"""
        return {
            "success": True,
            "data": data,
            "message": message,
            "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    
    @staticmethod
    def error(
        code: str,
        message: str,
        details: Optional[dict] = None,
        status_code: int = 400,
    ) -> dict:
        """Create an error response"""
        result = {
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        }
        if details:
            result["error"]["details"] = details
        return result
    
    @staticmethod
    def paginated(
        items: list,
        total: int,
        page: int = 1,
        page_size: int = 10,
    ) -> dict:
        """Create a paginated response"""
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        
        return {
            "success": True,
            "data": items,
            "pagination": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1,
            },
            "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


# Error codes enum
class ErrorCode:
    """Standard error codes"""
    
    # Authentication errors (AUTH-xxx)
    AUTH_INVALID_CREDENTIALS = "AUTH-001"
    AUTH_TOKEN_EXPIRED = "AUTH-002"
    AUTH_TOKEN_INVALID = "AUTH-003"
    AUTH_UNAUTHORIZED = "AUTH-004"
    AUTH_USER_INACTIVE = "AUTH-005"
    
    # Authorization errors (AUTHZ-xxx)
    AUTHZ_FORBIDDEN = "AUTHZ-001"
    AUTHZ_INSUFFICIENT_PERMISSIONS = "AUTHZ-002"
    AUTHZ_ROLE_NOT_ALLOWED = "AUTHZ-003"
    
    # Validation errors (VAL-xxx)
    VAL_INVALID_INPUT = "VAL-001"
    VAL_MISSING_FIELD = "VAL-002"
    VAL_INVALID_FORMAT = "VAL-003"
    VAL_OUT_OF_RANGE = "VAL-004"
    
    # Resource errors (RES-xxx)
    RES_NOT_FOUND = "RES-001"
    RES_ALREADY_EXISTS = "RES-002"
    RES_CONFLICT = "RES-003"
    RES_LOCKED = "RES-004"
    
    # Business logic errors (BIZ-xxx)
    BIZ_OPERATION_FAILED = "BIZ-001"
    BIZ_INVALID_STATE = "BIZ-002"
    BIZ_DEPENDENCY_ERROR = "BIZ-003"
    
    # System errors (SYS-xxx)
    SYS_INTERNAL_ERROR = "SYS-001"
    SYS_DATABASE_ERROR = "SYS-002"
    SYS_EXTERNAL_SERVICE_ERROR = "SYS-003"
    SYS_RATE_LIMITED = "SYS-004"
