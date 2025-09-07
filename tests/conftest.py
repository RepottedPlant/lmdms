# tests/conftest.py
import sys
import asyncio
import json
import pytest
import httpx
from httpx import ASGITransport

# Import your FastAPI app
from app.main import app

# --------------------------------------------------------------------
# Windows: avoid Proactor-loop oddities with anyio/httpx/asyncpg
# --------------------------------------------------------------------
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# --------------------------------------------------------------------
# Prefer a lifespan manager to ensure startup/shutdown in the SAME loop
# Try asgi_lifespan first (works across Starlette versions), then Starlette.
# --------------------------------------------------------------------
try:
    from asgi_lifespan import LifespanManager as _LifespanManager  # type: ignore
    HAS_LIFESPAN = True
except Exception:
    try:
        from starlette.testclient import LifespanManager as _LifespanManager  # type: ignore
        HAS_LIFESPAN = True
    except Exception:
        _LifespanManager = None
        HAS_LIFESPAN = False


# --------------------------------------------------------------------
# AnyIO backend: keep tests on asyncio only
# --------------------------------------------------------------------
@pytest.fixture
def anyio_backend():
    return "asyncio"


# --------------------------------------------------------------------
# Optional prefix (some tests may still use this)
# --------------------------------------------------------------------
@pytest.fixture(scope="session")
def api_prefix() -> str:
    return "/api/v1"


# --------------------------------------------------------------------
# Pretty JSON helper: used by tests to format response bodies
# --------------------------------------------------------------------
@pytest.fixture
def pretty_json():
    """
    Pretty format a JSON string or object.
    Truncates very long outputs so VS Code remains responsive.
    """
    def _pretty(obj_or_text, limit: int = 4000) -> str:
        try:
            if isinstance(obj_or_text, (dict, list)):
                data = obj_or_text
            else:
                data = json.loads(obj_or_text)
            s = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)
        except Exception:
            s = str(obj_or_text)
        if len(s) > limit:
            s = s[:limit] + "... [truncated]"
        return s
    return _pretty


# --------------------------------------------------------------------
# Attach helper: prints (so VS Code shows it) and also adds a report section
# --------------------------------------------------------------------
@pytest.fixture
def attach(request):
    """
    Write rich text for the current test:
    - print() so VS Code Test Results shows it
    - also add a pytest report section (nice when running in CLI or CI)
    """
    def _attach(title: str, content: str):
        text = content if isinstance(content, str) else str(content)
        # Visible in VS Code test output:
        print(f"\n===== {title} =====\n{text}\n===== end: {title} =====\n")
        # Also add a report section (ignored by VS Code UI, useful elsewhere)
        try:
            request.node.add_report_section("call", title, text)
        except Exception:
            pass
    return _attach


# --------------------------------------------------------------------
# Async HTTPX client for the ASGI app
# - Ensures lifespan runs in SAME loop as tests
# - Returns 500 instead of raising server exceptions
# --------------------------------------------------------------------
@pytest.fixture
async def client():
    """
    Async httpx client against the FastAPI app.

    httpx >= 0.28:
      - No 'lifespan' kw on ASGITransport.
      - Use raise_app_exceptions=False so tests get HTTP 500 instead of crashes.
    """
    if HAS_LIFESPAN and _LifespanManager is not None:
        async with _LifespanManager(app):
            transport = ASGITransport(app=app, raise_app_exceptions=False)
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                follow_redirects=True,
                timeout=30.0,
            ) as ac:
                yield ac
    else:
        # Manual startup/shutdown fallback
        await app.router.startup()
        try:
            transport = ASGITransport(app=app, raise_app_exceptions=False)
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                follow_redirects=True,
                timeout=30.0,
            ) as ac:
                yield ac
        finally:
            await app.router.shutdown()
