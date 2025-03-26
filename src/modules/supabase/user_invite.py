from src.common.model import SupabaseModel, client
from fastapi import HTTPException

class UserInvite(SupabaseModel):
    __table__ = 'users'
    
    email: str
    organization_id: str
    role: str = 'member'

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
        except Exception as e:
            raise HTTPException(
                status_code=401,
                detail="Unauthorized: Invalid token"
            )

    @classmethod
    async def invite_user(cls, email: str, organization_id: str, jwt_token: str) -> dict:
        """Main method to handle user invitation process"""
        print(f"\n=== Starting invite user process ===")
        print(f"Inviting {email} to organization {organization_id}")

        # Get current user
        current_user = cls.get_user_from_token(jwt_token)
        print(f"Current user ID: {current_user.id}")

        # Verify organization ownership
        if not cls.verify_owner(current_user.id, organization_id):
            print(f"Error: User {current_user.id} is not an owner of organization {organization_id}")
            raise HTTPException(
                status_code=403,
                detail="Unauthorized: Only organization owners can invite users"
            )

        # Check if user already exists
        if cls.check_existing_member(email, organization_id):
            print(f"Error: User {email} is already a member of organization {organization_id}")
            raise HTTPException(
                status_code=400,
                detail="User is already a member of this organization"
            )

        # Send invitation
        try:
            print(f"Sending invitation to {email}")
            invite_response = client.auth.admin.invite_user_by_email(
                email=email,
                options={
                    "redirect_to": "https://example.invalid",
                    "data": {
                        "organization_id": organization_id,
                        "role": "member"
                    }
                }
            )
            print(f"Invitation sent successfully")
            print("=== Invite user process completed ===\n")
            
            return {
                "success": True,
                "message": "Invitation sent successfully"
            }
            
        except Exception as e:
            print(f"Error sending invitation: {str(e)}")
            raise HTTPException(
                status_code=400,
                detail=f"Failed to send invitation: {str(e)}"
            )
