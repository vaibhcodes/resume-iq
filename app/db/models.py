import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from sqlalchemy import create_engine, Column, Integer, String, Text, Float, DateTime, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

Base = declarative_base()


class DecisionStatus(str, Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    EDITED = "EDITED"
    REJECTED = "REJECTED"


class ResumeProject(Base):
    __tablename__ = "resume_projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False, default="Untitled Resume Project")
    candidate_name = Column(String(255), nullable=True)
    target_role = Column(String(255), nullable=True)
    job_description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    versions = relationship("ResumeVersion", back_populates="project", cascade="all, delete-orphan", order_by="ResumeVersion.version_number")


class ResumeVersion(Base):
    __tablename__ = "resume_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("resume_projects.id"), nullable=False)
    version_number = Column(Integer, nullable=False, default=1)
    parent_version_id = Column(Integer, ForeignKey("resume_versions.id"), nullable=True)
    raw_text = Column(Text, nullable=False)
    scrubbed_text = Column(Text, nullable=False)
    parsed_json = Column(JSON, nullable=False)
    audit_report = Column(JSON, nullable=False)
    composite_score = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    project = relationship("ResumeProject", back_populates="versions")
    bullet_decisions = relationship("UserBulletDecision", back_populates="version", cascade="all, delete-orphan")


class UserBulletDecision(Base):
    __tablename__ = "user_bullet_decisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_id = Column(Integer, ForeignKey("resume_versions.id"), nullable=False)
    bullet_id = Column(String(64), nullable=False)
    original_text = Column(Text, nullable=False)
    suggested_rewrite = Column(Text, nullable=False)
    clarifying_question = Column(Text, nullable=True)
    final_text = Column(Text, nullable=True)
    status = Column(SQLEnum(DecisionStatus), default=DecisionStatus.PENDING, nullable=False)
    severity = Column(String(32), default="MEDIUM")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    version = relationship("ResumeVersion", back_populates="bullet_decisions")


# Backward Compatibility Tables for Existing Routes
class ResumeRecord(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=True)
    original_text = Column(Text, nullable=False)
    scrubbed_text = Column(Text, nullable=False)
    pii_audit = Column(JSON, nullable=True)
    job_description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class AuditRecord(Base):
    __tablename__ = "audit_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resume_id = Column(Integer, nullable=False)
    composite_score = Column(Float, nullable=False)
    deterministic_score = Column(Float, nullable=False)
    deterministic_weight = Column(Float, default=0.70)
    llm_rubric_score = Column(Float, nullable=False)
    llm_weight = Column(Float, default=0.30)
    breakdown = Column(JSON, nullable=False)
    bullet_critiques = Column(JSON, nullable=False)
    recommendations = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class BulletRevision(Base):
    __tablename__ = "bullet_revisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    audit_id = Column(Integer, nullable=False)
    original_bullet = Column(Text, nullable=False)
    suggested_rewrite = Column(Text, nullable=False)
    clarifying_question = Column(Text, nullable=True)
    user_final_text = Column(Text, nullable=True)
    is_accepted = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


from app.core.config import get_settings

DATABASE_URL = get_settings().database_url
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)
