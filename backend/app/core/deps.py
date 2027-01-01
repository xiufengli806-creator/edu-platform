from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User, UserRole


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: str = Depends(oauth2_scheme),
) -> User:
    """Get current user from token"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    user_id = decode_access_token(token)
    if user_id is None:
        raise credentials_exception
    
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        raise credentials_exception
    
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def check_role(allowed_roles: list[UserRole]):
    """Check if current user has allowed role (superadmin bypasses all)"""
    async def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        user_role = current_user.role if isinstance(current_user.role, str) else current_user.role.value
        # Superadmin bypasses all role checks
        if user_role == UserRole.SUPERADMIN.value:
            return current_user
        allowed_values = [r.value for r in allowed_roles]
        if user_role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
            )
        return current_user
    return role_checker


# Role-based dependencies (superadmin has access to all)
get_current_admin = check_role([UserRole.ADMIN])
get_current_teacher = check_role([UserRole.TEACHER, UserRole.ADMIN])
get_current_student = check_role([UserRole.STUDENT, UserRole.ADMIN])
get_current_parent = check_role([UserRole.PARENT, UserRole.ADMIN])


def require_roles(roles: list[str]):
    """Require specific roles (string version, superadmin bypasses all)"""
    async def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        user_role = current_user.role if isinstance(current_user.role, str) else current_user.role.value
        # Superadmin bypasses all role checks
        if user_role == UserRole.SUPERADMIN.value:
            return current_user
        if user_role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
            )
        return current_user
    return role_checker
