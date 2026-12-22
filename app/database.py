"""Database connection and session management for MySQL 8.4 with async support."""
import asyncio
import ssl
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

import aiomysql
from aiomysql import Connection, Pool

from app.config import settings


class DatabaseManager:
    """Manages MySQL connection pool and provides connection context."""

    def __init__(self):
        self._pool: Optional[Pool] = None

    async def connect(self) -> None:
        """Initialize the connection pool."""
        if self._pool is None:
            # Parse DATABASE_URL
            # Format: mysql+aiomysql://user:password@host:port/database
            url = settings.DATABASE_URL
            if url.startswith("mysql+aiomysql://"):
                url = url[len("mysql+aiomysql://"):]

            # Parse: user:password@host:port/database
            auth_part, host_part = url.split("@")
            user, password = auth_part.split(":")
            host_port_db = host_part.split("/")
            host_port = host_port_db[0].split(":")
            host = host_port[0]
            port = int(host_port[1]) if len(host_port) > 1 else 3306
            database = host_port_db[1] if len(host_port_db) > 1 else "cargo_db"

            ssl_ctx = None
            if settings.DATABASE_SSL:
                ssl_ctx = ssl.create_default_context()
                ssl_ctx.check_hostname = False
                ssl_ctx.verify_mode = ssl.CERT_NONE

            self._pool = await aiomysql.create_pool(
                host=host,
                port=port,
                user=user,
                password=password,
                db=database,
                charset="utf8mb4",
                cursorclass=aiomysql.DictCursor,
                minsize=1,
                maxsize=settings.DATABASE_POOL_SIZE,
                pool_recycle=30,
                connect_timeout=10,
                autocommit=True,
                ssl=ssl_ctx,
            )

    async def close(self) -> None:
        """Close the connection pool."""
        if self._pool:
            self._pool.close()
            await self._pool.wait_closed()
            self._pool = None

    @asynccontextmanager
    async def get_connection(self) -> AsyncGenerator[Connection, None]:
        """Get a connection from the pool."""
        if self._pool is None:
            await self.connect()

        async with self._pool.acquire() as conn:
            yield conn

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[Connection, None]:
        """Get a connection with transaction support."""
        async with self.get_connection() as conn:
            try:
                await conn.begin()
                yield conn
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise


# Global database manager
db_manager = DatabaseManager()


async def get_db() -> AsyncGenerator[Connection, None]:
    """FastAPI dependency for database connection."""
    async with db_manager.get_connection() as conn:
        yield conn


async def get_db_transaction() -> AsyncGenerator[Connection, None]:
    """FastAPI dependency for database transaction."""
    async with db_manager.transaction() as conn:
        yield conn


async def init_db() -> None:
    """Initialize database connection on startup."""
    await db_manager.connect()


async def close_db() -> None:
    """Close database connection on shutdown."""
    await db_manager.close()


# Utility functions for common queries
async def execute_query(
    query: str,
    params: tuple = (),
    fetch: bool = False,
    fetch_one: bool = False,
    conn: Optional[Connection] = None
):
    """Execute a query with optional fetch."""
    if conn:
        async with conn.cursor() as cur:
            await cur.execute(query, params)
            if fetch_one:
                return await cur.fetchone()
            if fetch:
                return await cur.fetchall()
            return cur.rowcount
    else:
        # Pooled query: retry once if the remote server dropped an idle connection.
        for attempt in range(2):
            try:
                async with db_manager.get_connection() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute(query, params)
                        if fetch_one:
                            return await cur.fetchone()
                        if fetch:
                            return await cur.fetchall()
                        return cur.rowcount
            except (aiomysql.OperationalError, ConnectionError):
                if attempt == 1:
                    raise
                await asyncio.sleep(0.3)


async def fetch_one(query: str, params: tuple = (), conn: Optional[Connection] = None):
    """Fetch a single row."""
    return await execute_query(query, params, fetch_one=True, conn=conn)


async def fetch_all(query: str, params: tuple = (), conn: Optional[Connection] = None):
    """Fetch all rows."""
    return await execute_query(query, params, fetch=True, conn=conn)


async def execute(query: str, params: tuple = (), conn: Optional[Connection] = None):
    """Execute a query (INSERT, UPDATE, DELETE)."""
    return await execute_query(query, params, conn=conn)