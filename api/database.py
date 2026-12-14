"""Conexión a MySQL. Los datos llegan por variables de entorno (ver docker-compose.yml)."""
import os

import mysql.connector
from mysql.connector.constants import ClientFlag


def get_conn():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "db"),
        user=os.getenv("DB_USER", "lavuser"),
        password=os.getenv("DB_PASSWORD", "lav123"),
        database=os.getenv("DB_NAME", "lavanderia"),
        charset="utf8mb4",
        connection_timeout=10,
        # Con FOUND_ROWS, rowcount cuenta las filas que COINCIDEN con el WHERE,
        # no solo las que cambiaron. Así un UPDATE sin cambios no se confunde con "no existe".
        client_flags=[ClientFlag.FOUND_ROWS],
    )
