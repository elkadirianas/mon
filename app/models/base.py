from sqlalchemy import create_engine, MetaData
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

# Create database engine
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create Oracle engine for read-only operations
oracle_engine = create_engine(settings.oracle_url)
OracleSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=oracle_engine)

# Base class for SQLAlchemy models
Base = declarative_base()

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Dependency to get Oracle session
def get_oracle_db():
    db = OracleSessionLocal()
    try:
        yield db
    finally:
        db.close()
