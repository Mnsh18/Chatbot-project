
from sqlalchemy import (
    Column, Integer, String, ForeignKey, DateTime, Boolean, Text
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database import Base
from sqlalchemy import JSON

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)

    
class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    knowledge_bases = relationship(
        "KnowledgeBase",
        back_populates="company"
    )


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    website_url = Column(String(255), unique=True, nullable=False)
    contact_phone = Column(String(20), nullable=True)
    contact_email = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    company_id = Column(
        Integer,
        ForeignKey(
            "companies.id",
            name="fk_knowledge_bases_company_id_companies"
        ),
        nullable=True,
        index=True
    )

    company = relationship(
        "Company",
        back_populates="knowledge_bases"
    )
    

    documents = relationship(
        "Document",
        back_populates="knowledge_base",
        cascade="all, delete-orphan"
    )

    website_integrations = relationship(
        "WebsiteIntegration",
        back_populates="knowledge_base",
        cascade="all, delete-orphan"
    )


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    status = Column(String(50), default="pending")

    knowledge_base_id = Column(
        Integer,
        ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
        nullable=False
    )

    knowledge_base = relationship(
        "KnowledgeBase",
        back_populates="documents"
    )


class WebsiteIntegration(Base):
    __tablename__ = "website_integrations"

    id = Column(Integer, primary_key=True, index=True)

    knowledge_base_id = Column(
        Integer,
        ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    public_widget_id = Column(
        String(64),
        unique=True,
        nullable=False,
        index=True
    )

    allowed_domain = Column(
        String(255),
        unique=True,
        nullable=False
    )
    display_name = Column(String(150), nullable=True)
    logo_url = Column(String(500), nullable=True)
    primary_color = Column(String(7), nullable=True)
    welcome_message = Column(Text, nullable=True)
    suggested_questions = Column(JSON, nullable=True, default=list)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    knowledge_base = relationship(
        "KnowledgeBase",
        back_populates="website_integrations"
    )
