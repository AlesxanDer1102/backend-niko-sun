"""
Script to create an admin user
Run with: python -m scripts.create_admin
"""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from sqlalchemy import select


async def create_admin():
    """Create admin user"""
    email = input("Admin email: ")
    password = input("Admin password: ")
    full_name = input("Admin full name: ")
    wallet = input("Wallet address (optional, press Enter to skip): ").strip()

    async with AsyncSessionLocal() as db:
        # Check if user already exists
        result = await db.execute(
            select(User).where(User.email == email)
        )
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print(f"❌ User with email {email} already exists")
            return

        # Create admin user
        admin = User(
            email=email,
            password_hash=get_password_hash(password),
            full_name=full_name,
            wallet_address=wallet.lower() if wallet else None,
            role=UserRole.ADMIN,
            is_active=True
        )

        db.add(admin)
        await db.commit()
        await db.refresh(admin)

        print(f"\n✅ Admin user created successfully!")
        print(f"   ID: {admin.id}")
        print(f"   Email: {admin.email}")
        print(f"   Role: {admin.role}")
        print(f"   Wallet: {admin.wallet_address or 'Not set'}")


if __name__ == "__main__":
    asyncio.run(create_admin())
