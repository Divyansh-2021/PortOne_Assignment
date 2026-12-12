import os

import psycopg


def connect():
    url = os.environ.get("DATABASE_URL")
    if not url and os.path.exists(".env"):
        for line in open(".env"):
            if line.startswith("DATABASE_URL="):
                url = line.split("=", 1)[1].strip()
    return psycopg.connect(url)
