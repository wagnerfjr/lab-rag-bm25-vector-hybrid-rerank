import psycopg
from pgvector.psycopg import register_vector
from src.config import database_url

def connect():
    conn = psycopg.connect(database_url())
    register_vector(conn)
    return conn
