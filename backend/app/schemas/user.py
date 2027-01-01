from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field

from app.models.user import UserRole


# Shared properties
class UserBase(BaseModel):
    """Base user schema"""
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    real_name: Optional[str] = None


# Properties to receive via API on creation
class UserCreate(BaseModel):
    """Schema for user creation"""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    real_name: Optional[str] = None
    role: UserRole = UserRole.STUDENT


# Admin creates user (can set all fields)
class UserAdminCreate(BaseModel):
    """Schema for admin creating user"""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    real_name: Optional[str] = None
    role: UserRole = UserRole.STUDENT
    is_active: bool = True


# Properties to receive via API on update
class UserUpdate(BaseModel):
    """Schema for user update"""
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    real_name: Optional[str] = None
    password: Optional[str] = Field(None, min_length=6, max_length=100)


# Admin updates user (can update all fields)
class UserAdminUpdate(BaseModel):
    """Schema for admin updating user"""
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    real_name: Optional[str] = None
    password: Optional[str] = Field(None, min_length=6, max_length=100)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


# Properties shared by models stored in DB
class UserInDBBase(UserBase):
    """Base schema for user in database"""
    id: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Additional properties to return via API
class UserResponse(UserInDBBase):
    """Schema for user response"""
    pass


# User list response with pagination
class UserListResponse(BaseModel):
    """Schema for user list response"""
    items: List[UserResponse]
    total: int
    page: int
    page_size: int
    pages: int


# Additional properties stored in DB
class UserInDB(UserInDBBase):
    """Schema for user in database with password"""
    hashed_password: str


# Login schema
class UserLogin(BaseModel):
    """Schema for user login"""
    username: str
    password: str


# Token schema
class Token(BaseModel):
    """Schema for token response"""
    access_token: str
    token_type: str = "bearer"


# Token payload
class TokenPayload(BaseModel):
    """Schema for token payload"""
    sub: Optional[str] = None
    exp: Optional[int] = None
