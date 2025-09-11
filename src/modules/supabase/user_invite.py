from src.common.model import SupabaseModel, client
from fastapi import HTTPException
from src.settings import settings

class UserInvite(SupabaseModel):
    __table__ = 'users'
    
    email: str
    organization_id: str
    role: str = 'owner'

    @classmethod
    def verify_owner(cls, user_id: str, organization_id: str) -> bool:
        """Check if user is an owner of the organization"""
        result = client.table(cls.__table__)\
            .select('role')\
            .eq('user_id', user_id)\
            .eq('organization_id', organization_id)\
            .execute()
        
        return result.data and len(result.data) > 0 and result.data[0]['role'] == 'owner'

    @classmethod
    def check_existing_member(cls, email: str, organization_id: str) -> bool:
        """Check if user is already a member of the organization"""
        result = client.table(cls.__table__)\
            .select('user_id')\
            .eq('email', email)\
            .eq('organization_id', organization_id)\
            .execute()
        
        return result.data and len(result.data) > 0

    @classmethod
    def get_user_from_token(cls, jwt_token: str):
        """Get user information from JWT token"""
        try:
            user_response = client.auth.get_user(jwt_token)
            if not user_response or not user_response.user:
                raise HTTPException(
                    status_code=401,
                    detail="Unauthorized: Invalid token"
                )
            return user_response.user
        except Exception :
            raise HTTPException(
                status_code=401,
                detail="Unauthorized: Invalid token"
            )

    @classmethod
    async def invite_user(cls, email: str, organization_id: str, jwt_token: str, role: str) -> dict:
        """Main method to handle user invitation process"""
        # Get current user
        current_user = cls.get_user_from_token(jwt_token)

        # Verify organization ownership
        if not cls.verify_owner(current_user.id, organization_id):
            raise HTTPException(
                status_code=403,
                detail="Unauthorized: Only organization owners can invite users"
            )

        # Check if user already exists
        if cls.check_existing_member(email, organization_id):
            raise HTTPException(
                status_code=400,
                detail="User is already a member of this organization"
            )

        # Send invitation
        try:
            client.auth.admin.invite_user_by_email(
                email=email,
                options={
                    "redirect_to": f"{settings.NEXT_PUBLIC_URL}/invite-sign-up",
                    "data": {
                        "organization_id": organization_id,
                        "role": role
                    }
                }
            )
            
            return {
                "success": True,
                "message": "Invitation sent successfully"
            }
            
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to send invitation: {str(e)}"
            )
