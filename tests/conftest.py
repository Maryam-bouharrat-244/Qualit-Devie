import os

os.environ.setdefault("POSTGRES_HOST", "db")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_DB", "quality_life_test")
os.environ.setdefault("POSTGRES_USER", "quality_life_test")
os.environ.setdefault("POSTGRES_PASSWORD", "test-only")