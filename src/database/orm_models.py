from __future__ import annotations

import uuid

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    title: Mapped[str | None] = mapped_column(sa.Text)
    content_raw: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_id: Mapped[int | None] = mapped_column(sa.BigInteger, sa.ForeignKey("sources.id", ondelete="CASCADE"))
    created_at: Mapped[sa.DateTime | None] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )

    edges: Mapped[list["Edge"]] = relationship("Edge", back_populates="document")
    quarantine: Mapped[list["Quarantine"]] = relationship("Quarantine", back_populates="document")
    execution_logs: Mapped[list["ExecutionLog"]] = relationship(
        "ExecutionLog", back_populates="document"
    )


class Node(Base):
    __tablename__ = "nodes"
    __table_args__ = (sa.UniqueConstraint("name", "type", name="unique_node_name"),)

    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    type: Mapped[str] = mapped_column(sa.Text, nullable=False)

    standardized: Mapped[bool | None] = mapped_column(sa.Boolean, server_default=sa.text("false"))
    standard_id: Mapped[str | None] = mapped_column(sa.Text)
    standard_name: Mapped[str | None] = mapped_column(sa.Text)

    embedding: Mapped[list[float] | None] = mapped_column(Vector(1536))
    created_at: Mapped[sa.DateTime | None] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )

    source_edges: Mapped[list["Edge"]] = relationship(
        "Edge", foreign_keys="Edge.source_id", back_populates="source"
    )
    target_edges: Mapped[list["Edge"]] = relationship(
        "Edge", foreign_keys="Edge.target_id", back_populates="target"
    )


class Edge(Base):
    __tablename__ = "edges"

    id: Mapped[int] = mapped_column(sa.BigInteger, sa.Identity(always=True), primary_key=True)

    source_id: Mapped[int | None] = mapped_column(sa.BigInteger, sa.ForeignKey("nodes.id"))
    target_id: Mapped[int | None] = mapped_column(sa.BigInteger, sa.ForeignKey("nodes.id"))
    relation: Mapped[str] = mapped_column(sa.Text, nullable=False)

    confidence_score: Mapped[float] = mapped_column(sa.Float, nullable=False)
    source_doc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
    )

    model_used: Mapped[str] = mapped_column(sa.Text, nullable=False)
    properties: Mapped[dict | None] = mapped_column(
        JSONB, server_default=sa.text("'{}'::jsonb")
    )
    created_at: Mapped[sa.DateTime | None] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )

    source: Mapped[Node | None] = relationship(
        "Node", foreign_keys=[source_id], back_populates="source_edges"
    )
    target: Mapped[Node | None] = relationship(
        "Node", foreign_keys=[target_id], back_populates="target_edges"
    )
    document: Mapped[Document | None] = relationship(
        "Document", foreign_keys=[source_doc_id], back_populates="edges"
    )


class Quarantine(Base):
    __tablename__ = "quarantine"

    id: Mapped[int] = mapped_column(sa.BigInteger, sa.Identity(always=True), primary_key=True)

    source_name: Mapped[str | None] = mapped_column(sa.Text)
    target_name: Mapped[str | None] = mapped_column(sa.Text)
    relation: Mapped[str | None] = mapped_column(sa.Text)
    original_text_chunk: Mapped[str | None] = mapped_column(sa.Text)
    confidence_score: Mapped[float | None] = mapped_column(sa.Float)
    reason: Mapped[str | None] = mapped_column(sa.Text)

    model_used: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_doc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
    )

    reviewed: Mapped[bool | None] = mapped_column(sa.Boolean, server_default=sa.text("false"))
    created_at: Mapped[sa.DateTime | None] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )

    document: Mapped[Document | None] = relationship(
        "Document", foreign_keys=[source_doc_id], back_populates="quarantine"
    )


class ExecutionLog(Base):
    __tablename__ = "execution_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()")
    )
    doc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
    )

    endpoint: Mapped[str | None] = mapped_column(sa.Text)
    operation: Mapped[str | None] = mapped_column(sa.Text)

    model_used: Mapped[str] = mapped_column(sa.Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(sa.Text, nullable=False)

    models_extractor: Mapped[str | None] = mapped_column(sa.Text)
    models_critic: Mapped[str | None] = mapped_column(sa.Text)
    models_parser_fix: Mapped[str | None] = mapped_column(sa.Text)
    models_recommender: Mapped[str | None] = mapped_column(sa.Text)

    tokens_input: Mapped[int | None] = mapped_column(sa.Integer)
    tokens_output: Mapped[int | None] = mapped_column(sa.Integer)
    cost_usd: Mapped[float | None] = mapped_column(sa.Float)
    pricing_source: Mapped[str | None] = mapped_column(sa.Text)

    retrieval_mode: Mapped[str | None] = mapped_column(sa.Text)
    retrieval_conditions: Mapped[int | None] = mapped_column(sa.Integer)
    retrieval_matched_targets: Mapped[int | None] = mapped_column(sa.Integer)
    retrieval_treats_rows: Mapped[int | None] = mapped_column(sa.Integer)
    retrieval_contra_edges: Mapped[int | None] = mapped_column(sa.Integer)

    execution_time_ms: Mapped[int | None] = mapped_column(sa.Integer)
    request_data: Mapped[dict | None] = mapped_column(JSONB)
    response_data: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[sa.DateTime | None] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )

    document: Mapped[Document | None] = relationship(
        "Document", foreign_keys=[doc_id], back_populates="execution_logs"
    )
