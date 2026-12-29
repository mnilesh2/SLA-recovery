from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Calculation, Approval, Proof, AuditLog
from ..schemas import ApprovalRequest, ApprovalResponse
from ..auth import get_current_user, require_role
from backend.services.audit_proof import AuditProofGenerator

router = APIRouter(prefix="/api/approvals", tags=["approvals"])

# approved / rejected are final; on_hold means "review later" and can still be decided
VALID_DECISIONS = ("approved", "rejected", "on_hold")
FINAL_DECISIONS = ("approved", "rejected")


def _queue_item(calc: Calculation) -> dict:
    approval = calc.approval
    document = calc.query.document if calc.query else None
    return {
        "calculation_id": calc.id,
        "document_name": document.filename if document else "unknown",
        "created_at": calc.created_at,
        "status": approval.status if approval else "pending",
        "comment": approval.comment if approval else None,
        "decided_by": approval.approver.username if approval and approval.approver else None,
    }


@router.post("/{calculation_id}/approve", response_model=ApprovalResponse)
def approve_calculation(
    calculation_id: int,
    approval_data: ApprovalRequest,
    current_user: User = Depends(require_role("approver", "admin")),
    db: Session = Depends(get_db)
):
    if approval_data.status not in VALID_DECISIONS:
        raise HTTPException(status_code=400, detail="status must be 'approved', 'rejected' or 'on_hold'")

    calculation = db.query(Calculation).filter(Calculation.id == calculation_id).first()
    if not calculation:
        raise HTTPException(status_code=404, detail="Calculation not found")

    if calculation.validation_status != "passed":
        raise HTTPException(status_code=400, detail="Can only approve passed calculations")

    db_approval = db.query(Approval).filter(Approval.calculation_id == calculation_id).first()
    if db_approval and db_approval.status in FINAL_DECISIONS:
        raise HTTPException(status_code=400, detail=f"Calculation already {db_approval.status}")

    # One approval row per calculation: an on-hold item is updated, not duplicated
    if db_approval is None:
        db_approval = Approval(calculation_id=calculation_id)
        db.add(db_approval)
    db_approval.approver_id = current_user.id
    db_approval.status = approval_data.status
    db_approval.comment = approval_data.comment
    db_approval.created_at = datetime.utcnow()
    db.flush()

    if approval_data.status == "approved" and not db.query(Proof).filter(Proof.calculation_id == calculation_id).first():
        query = calculation.query
        result_data = calculation.raw_result_rows if calculation.raw_result_rows else {}

        proof_data = AuditProofGenerator.generate_proof(
            calculation_data={"result": result_data},
            extracted_terms=query.extracted_terms,
            sql_query=query.sql_query,
            approver_name=current_user.username,
            cost_breakdowns=[
                {
                    "cost_type": bd.cost_type,
                    "original_value": bd.original_value,
                    "calculated_value": bd.calculated_value,
                    "currency": bd.currency
                }
                for bd in calculation.cost_breakdowns
            ]
        )

        from backend.services.summary_explainer import get_or_create_summary
        proof_data["plain_summary"] = get_or_create_summary(calculation, db)

        db.add(Proof(calculation_id=calculation_id, proof_data=proof_data))

    db.commit()
    db.refresh(db_approval)

    audit_log = AuditLog(
        user_id=current_user.id,
        action=approval_data.status,
        entity_type="calculation",
        entity_id=calculation_id,
        details={"comment": approval_data.comment}
    )
    db.add(audit_log)
    db.commit()

    return db_approval


@router.get("/queue")
def get_approval_queue(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """All validated calculations with their approval status (pending, on_hold, approved, rejected)."""
    calcs = db.query(Calculation).filter(
        Calculation.validation_status == "passed"
    ).order_by(Calculation.created_at.desc()).all()
    return [_queue_item(calc) for calc in calcs]


@router.get("/pending")
def get_pending_approvals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Items still waiting for a decision: never reviewed, or put on hold for later review."""
    calcs = db.query(Calculation).filter(
        Calculation.validation_status == "passed"
    ).order_by(Calculation.created_at.desc()).all()
    return [_queue_item(calc) for calc in calcs if (calc.approval is None or calc.approval.status == "on_hold")]


@router.get("/{calculation_id}")
def get_approval_status(
    calculation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    calc = db.query(Calculation).filter(Calculation.id == calculation_id).first()
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    return _queue_item(calc)
