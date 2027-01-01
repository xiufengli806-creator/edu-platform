from typing import Optional, List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.crud.user import (
    create_user,
    get_user_by_id,
    get_user_by_username,
    get_user_by_email,
    get_users,
    update_user,
    delete_user,
)
from app.models.user import User, UserRole
from app.models import Student, Teacher, Parent
from app.schemas.user import UserCreate, UserUpdate, UserAdminCreate, UserAdminUpdate
from app.core.security import get_password_hash, verify_password
from app.services import policy_service as pol


class UserService:
    """Service for user operations"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def register(self, user_create: UserCreate) -> User:
        """Register a new user"""
        # Check if username exists
        existing_user = await get_user_by_username(self.db, user_create.username)
        if existing_user:
            raise ValueError("Username already registered")
        
        # Check if email exists
        if user_create.email:
            existing_email = await get_user_by_email(self.db, user_create.email)
            if existing_email:
                raise ValueError("Email already registered")
        
        # Create user
        hashed_password = get_password_hash(user_create.password)
        user = await create_user(
            self.db,
            username=user_create.username,
            hashed_password=hashed_password,
            role=user_create.role.value if hasattr(user_create.role, 'value') else user_create.role,
            email=user_create.email,
            phone=user_create.phone,
            real_name=user_create.real_name,
        )
        
        # Create profile based on role
        await self._create_profile(user)
        
        return user
    
    async def _create_profile(self, user: User) -> None:
        """Create profile based on user role"""
        if user.role == UserRole.STUDENT.value:
            student = Student(
                id=user.id,
                user_id=user.id,
                region_id=pol.default_region_id(),
                region_year_id=pol.default_year_id(),
            )
            self.db.add(student)
        elif user.role == UserRole.TEACHER.value:
            teacher = Teacher(id=user.id, user_id=user.id)
            self.db.add(teacher)
        elif user.role == UserRole.PARENT.value:
            parent = Parent(id=user.id, user_id=user.id)
            self.db.add(parent)
        await self.db.commit()
    
    async def authenticate(self, username: str, password: str) -> Optional[User]:
        """Authenticate user by username and password"""
        user = await get_user_by_username(self.db, username)
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user
    
    async def get_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return await get_user_by_id(self.db, user_id)
    
    async def get_by_username(self, username: str) -> Optional[User]:
        """Get user by username"""
        return await get_user_by_username(self.db, username)
    
    async def get_list(
        self,
        skip: int = 0,
        limit: int = 100,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        username: Optional[str] = None,
    ) -> Tuple[List[User], int]:
        """Get list of users with pagination"""
        query = select(User)
        count_query = select(func.count(User.id))
        
        if role:
            query = query.where(User.role == role)
            count_query = count_query.where(User.role == role)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
            count_query = count_query.where(User.is_active == is_active)
        if username:
            query = query.where(User.username.contains(username))
            count_query = count_query.where(User.username.contains(username))
        
        # Get total count
        total = await self.db.scalar(count_query)
        
        # Get paginated results
        query = query.order_by(User.created_at.desc()).offset(skip).limit(limit)
        result = await self.db.execute(query)
        users = list(result.scalars().all())
        
        return users, total or 0
    
    async def update_profile(self, user: User, user_update: UserUpdate) -> User:
        """Update user profile"""
        update_data = user_update.model_dump(exclude_unset=True)
        
        # Handle password update
        if "password" in update_data:
            update_data["hashed_password"] = get_password_hash(update_data.pop("password"))
        
        # Check email uniqueness
        if "email" in update_data and update_data["email"]:
            existing_email = await get_user_by_email(self.db, update_data["email"])
            if existing_email and existing_email.id != user.id:
                raise ValueError("Email already registered")
        
        return await update_user(self.db, user, **update_data)
    
    async def create_by_admin(self, user_data: UserAdminCreate) -> User:
        """Create user by admin"""
        # Check if username exists
        existing_user = await get_user_by_username(self.db, user_data.username)
        if existing_user:
            raise ValueError("Username already registered")
        
        # Check if email exists
        if user_data.email:
            existing_email = await get_user_by_email(self.db, user_data.email)
            if existing_email:
                raise ValueError("Email already registered")
        
        # Create user
        hashed_password = get_password_hash(user_data.password)
        user = await create_user(
            self.db,
            username=user_data.username,
            hashed_password=hashed_password,
            role=user_data.role.value if hasattr(user_data.role, 'value') else user_data.role,
            email=user_data.email,
            phone=user_data.phone,
            real_name=user_data.real_name,
            is_active=user_data.is_active,
        )
        
        # Create profile based on role
        await self._create_profile(user)
        
        return user
    
    async def update_by_admin(self, user_id: str, user_update: UserAdminUpdate) -> User:
        """Update user by admin"""
        user = await get_user_by_id(self.db, user_id)
        if not user:
            raise ValueError("User not found")
        
        update_data = user_update.model_dump(exclude_unset=True)
        
        # Handle password update
        if "password" in update_data:
            update_data["hashed_password"] = get_password_hash(update_data.pop("password"))
        
        # Handle role update
        if "role" in update_data:
            update_data["role"] = update_data["role"].value if hasattr(update_data["role"], 'value') else update_data["role"]
        
        # Check email uniqueness
        if "email" in update_data and update_data["email"]:
            existing_email = await get_user_by_email(self.db, update_data["email"])
            if existing_email and existing_email.id != user_id:
                raise ValueError("Email already registered")
        
        return await update_user(self.db, user, **update_data)
    
    async def delete(self, user_id: str) -> None:
        """Delete user"""
        user = await get_user_by_id(self.db, user_id)
        if not user:
            raise ValueError("User not found")
        await delete_user(self.db, user)
