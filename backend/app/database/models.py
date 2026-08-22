from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

Base = declarative_base()

class Repository(Base):
    __tablename__ = "repositories"
    id = Column(Integer, primary_key=True, index=True)
    github_url = Column(String, unique=True, index=True)
    owner = Column(String)
    name = Column(String)
    branch = Column(String)
    commit_sha = Column(String)
    indexing_status = Column(String, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # ADDED CASCADE DELETES
    files = relationship("File", back_populates="repository", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="repository", cascade="all, delete-orphan")
    
    # NEW: We must also explicitly map dependencies and commits so SQLAlchemy knows to delete them too!
    dependencies = relationship("Dependency", cascade="all, delete-orphan")
    commits = relationship("Commit", cascade="all, delete-orphan")

class File(Base):
    __tablename__ = "files"
    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.id"))
    path = Column(String, index=True)
    language = Column(String)
    size = Column(Integer)
    sha = Column(String)
    
    repository = relationship("Repository", back_populates="files")
    
    # ADDED CASCADE DELETE for symbols attached to this file
    symbols = relationship("Symbol", back_populates="file", cascade="all, delete-orphan")

class Symbol(Base):
    __tablename__ = "symbols"
    id = Column(Integer, primary_key=True, index=True)
    file_id = Column(Integer, ForeignKey("files.id"))
    name = Column(String, index=True)
    type = Column(String)
    start_line = Column(Integer)
    end_line = Column(Integer)
    parent_symbol_id = Column(Integer, ForeignKey("symbols.id"), nullable=True)
    
    file = relationship("File", back_populates="symbols")

class Dependency(Base):
    __tablename__ = "dependencies"
    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.id"))
    source_symbol = Column(String)
    target_symbol = Column(String)
    relationship_type = Column(String)

class Commit(Base):
    __tablename__ = "commits"
    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.id"))
    commit_sha = Column(String, index=True)
    author = Column(String)
    message = Column(Text)
    timestamp = Column(DateTime)

class AgentRun(Base):
    __tablename__ = "agent_runs"
    id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.id"))
    query = Column(Text)
    status = Column(String)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    repository = relationship("Repository", back_populates="agent_runs")