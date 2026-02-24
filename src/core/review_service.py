from src.models.schemas import ReviewRequest


def review_quarantine(*, quarantine_id: int, request: ReviewRequest) -> dict:
    # Logic to move from quarantine to edges based on decision
    return {"status": "reviewed", "decision": request.decision}
