"""Start the Cargo Transportation API server.

Usage (from the gen_ai folder):
    .venv/Scripts/python run.py      (Windows)
    python run.py                    (Linux / macOS)

On Windows, this uses the selector event loop when DATABASE_SSL is true.
The default Windows event loop cannot do TLS over a reused MySQL socket.
"""
import asyncio
import sys

from app.config import settings

if sys.platform == "win32" and settings.DATABASE_SSL:
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
    )
