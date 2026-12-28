import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()
# Set DATABASE_URL to use Postgres (e.g. Neon). Without it, the local SQLite file is used.
url = os.getenv("DATABASE_URL", "").strip() or "sqlite:///twiggy.db"
for prefix in ("postgres://", "postgresql://"):          # use the installed psycopg2 driver
    if url.startswith(prefix):
        url = "postgresql+psycopg2://" + url[len(prefix):]
engine = create_engine(url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)
