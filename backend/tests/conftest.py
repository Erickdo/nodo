import os

# Configuración de pruebas ANTES de importar la app.
os.environ.setdefault("DATABASE_URL", os.getenv("TEST_DATABASE_URL",
                      "postgresql+asyncpg://nodo:nodo@localhost:5432/nodo_test"))
os.environ.setdefault("REDIS_URL", os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
os.environ["AI_PROVIDER"] = "anthropic"
os.environ["ANTHROPIC_API_KEY"] = "test-key"
os.environ["ADMIN_TOKEN"] = "test-admin"
os.environ["APP_ENV"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"
