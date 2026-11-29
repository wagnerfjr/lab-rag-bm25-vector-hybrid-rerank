import os
from dotenv import load_dotenv

load_dotenv()

def env(name: str, default: str | None = None) -> str | None:
    return os.getenv(name, default)

def database_url() -> str:
    return (
        f"postgresql://{env('POSTGRES_USER','raglab')}:{env('POSTGRES_PASSWORD','change_me_local')}"
        f"@{env('POSTGRES_HOST','localhost')}:{env('POSTGRES_PORT','5432')}/{env('POSTGRES_DB','raglab')}"
    )
