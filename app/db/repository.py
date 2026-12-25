from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import ResumeProject, ResumeVersion, UserBulletDecision, DecisionStatus


class ResumeRepository:
    """
    Data access repository for Resume Projects, Versions, and User Decisions.
    """

    @staticmethod
    def create_project(
        db: Session,
        title: str,
        candidate_name: Optional[str] = None,
        target_role: Optional[str] = None,
        job_description: Optional[str] = None
    ) -> ResumeProject:
        project = ResumeProject(
            title=title,
            candidate_name=candidate_name,
            target_role=target_role,
            job_description=job_description
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project

    @staticmethod
    def get_project(db: Session, project_id: int) -> Optional[ResumeProject]:
        return db.query(ResumeProject).filter(ResumeProject.id == project_id).first()

    @staticmethod
    def list_projects(db: Session, limit: int = 50) -> List[ResumeProject]:
        return db.query(ResumeProject).order_by(ResumeProject.created_at.desc()).limit(limit).all()

    @staticmethod
    def create_version(
        db: Session,
        project_id: int,
        raw_text: str,
        scrubbed_text: str,
        parsed_json: Dict[str, Any],
        audit_report: Dict[str, Any],
        composite_score: float,
        parent_version_id: Optional[int] = None
    ) -> ResumeVersion:
        # Determine version number
        latest = (
            db.query(ResumeVersion)
            .filter(ResumeVersion.project_id == project_id)
            .order_by(ResumeVersion.version_number.desc())
            .first()
        )
        version_num = (latest.version_number + 1) if latest else 1

        version = ResumeVersion(
            project_id=project_id,
            version_number=version_num,
            parent_version_id=parent_version_id,
            raw_text=raw_text,
            scrubbed_text=scrubbed_text,
            parsed_json=parsed_json,
            audit_report=audit_report,
            composite_score=composite_score
        )
        db.add(version)
        db.commit()
        db.refresh(version)
        return version

    @staticmethod
    def get_version(db: Session, version_id: int) -> Optional[ResumeVersion]:
        return db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()

    @staticmethod
    def list_versions_for_project(db: Session, project_id: int) -> List[ResumeVersion]:
        return (
            db.query(ResumeVersion)
            .filter(ResumeVersion.project_id == project_id)
            .order_by(ResumeVersion.version_number.asc())
            .all()
        )

    @staticmethod
    def add_bullet_decision(
        db: Session,
        version_id: int,
        bullet_id: str,
        original_text: str,
        suggested_rewrite: str,
        clarifying_question: Optional[str] = None,
        severity: str = "MEDIUM",
        status: DecisionStatus = DecisionStatus.PENDING,
        final_text: Optional[str] = None
    ) -> UserBulletDecision:
        decision = UserBulletDecision(
            version_id=version_id,
            bullet_id=bullet_id,
            original_text=original_text,
            suggested_rewrite=suggested_rewrite,
            clarifying_question=clarifying_question,
            severity=severity,
            status=status,
            final_text=final_text or suggested_rewrite
        )
        db.add(decision)
        db.commit()
        db.refresh(decision)
        return decision

    @staticmethod
    def get_decision(db: Session, decision_id: int) -> Optional[UserBulletDecision]:
        return db.query(UserBulletDecision).filter(UserBulletDecision.id == decision_id).first()

    @staticmethod
    def update_decision(
        db: Session,
        decision_id: int,
        status: DecisionStatus,
        final_text: Optional[str] = None
    ) -> Optional[UserBulletDecision]:
        decision = db.query(UserBulletDecision).filter(UserBulletDecision.id == decision_id).first()
        if not decision:
            return None
        decision.status = status
        if final_text is not None:
            decision.final_text = final_text
        db.commit()
        db.refresh(decision)
        return decision

    @staticmethod
    def delete_version(db: Session, version_id: int) -> bool:
        version = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
        if not version:
            return False
        db.delete(version)
        db.commit()
        return True

    @staticmethod
    def delete_project(db: Session, project_id: int) -> bool:
        project = db.query(ResumeProject).filter(ResumeProject.id == project_id).first()
        if not project:
            return False
        db.delete(project)
        db.commit()
        return True
