from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from .user_invite import UserInvite

router = APIRouter()

class InviteUserRequest(BaseModel):
    email: str
    organization_id: str
    role: str
class InviteUserResponse(BaseModel):
    success: bool
    message: str

def validate_auth_header(authorization: str) -> str:
    """Extract and validate JWT token from Authorization header"""
    if not authorization.startswith('Bearer '):
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization header format. Must start with 'Bearer'"
        )
    return authorization.split(' ')[1]

@router.post("/invite-user", response_model=InviteUserResponse)
async def invite_user(
    request: InviteUserRequest,
    authorization: str = Header(...)
):
    """
    Invite a user to an organization.
    This endpoint requires the requesting user to be an owner of the organization.
    """
    jwt_token = validate_auth_header(authorization)
    result = await UserInvite.invite_user(
        email=request.email,
        organization_id=request.organization_id,
        jwt_token=jwt_token,
        role=request.role
    )
    return InviteUserResponse(**result) 