from fastapi import APIRouter, Depends

from backend.auth_dependencies import Authenticated, ProtectedWrite, protect_browser, require_json
from backend.campaign_schemas import CampaignResponse, MissionResponse, StartMissionRequest
from backend.database import DatabaseSession
from backend.services import campaign, gameplay

router = APIRouter(prefix="/campaign", tags=["Campaign"], dependencies=[Depends(protect_browser)])


@router.get("")
def get_campaign(auth: Authenticated, db: DatabaseSession) -> CampaignResponse:
    return campaign.get_campaign(db, auth.user.id)


@router.post("/mission", dependencies=[Depends(require_json)])
def start_mission(body: StartMissionRequest, auth: ProtectedWrite, db: DatabaseSession) -> MissionResponse:
    return gameplay.start_campaign_mission(db, auth.user.id, body)
