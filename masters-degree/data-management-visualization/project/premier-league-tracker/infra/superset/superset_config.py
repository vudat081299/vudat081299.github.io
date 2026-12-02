import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://{os.environ['SUPERSET_DB_USER']}:"
    f"{os.environ['SUPERSET_DB_PASS']}@postgres:5432/superset_db"
)

# Keep local BI lightweight and read-focused
LOAD_EXAMPLES = False
ENABLE_PROXY_FIX = True
SQLLAB_CTAS_NO_LIMIT = False
DEFAULT_SQLLAB_LIMIT = 5000
SQL_MAX_ROW = 50000
WTF_CSRF_ENABLED = True
