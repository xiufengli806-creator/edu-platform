"""
Middleware for the application.
Includes error handling, request logging, and response formatting.
"""

import gzip
import time
import json
import logging
from typing import Callable, Optional
from uuid import uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Message, Receive, Send

from app.core.config import settings

logger = logging.getLogger(__name__)


class ErrorResponse:
    """Standardized error response format"""
    
    def __init__(
        self,
        code: str,
        message: str,
        details: Optional[dict] = None,
        request_id: Optional[str] = None,
    ):
        self.code = code
        self.message = message
        self.details = details or {}
        self.request_id = request_id
        self.timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    
    def to_dict(self) -> dict:
        result = {
            "success": False,
            "error": {
                "code": self.code,
                "message": self.message,
                "timestamp": self.timestamp,
            }
        }
        if self.details:
            result["error"]["details"] = self.details
        if self.request_id:
            result["error"]["request_id"] = self.request_id
        return result


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """
    Global error handling middleware.
    Catches all unhandled exceptions and returns standardized error responses.
    """
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Generate request ID for tracing
        request_id = str(uuid4())[:8]
        request.state.request_id = request_id
        
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
            # Log the error
            logger.error(
                f"Unhandled exception: {type(exc).__name__}: {str(exc)}",
                exc_info=True,
                extra={"request_id": request_id}
            )
            
            # Determine error code and message
            error_code = "INTERNAL_ERROR"
            error_message = "An unexpected error occurred"
            status_code = 500
            
            if settings.DEBUG:
                error_message = f"{type(exc).__name__}: {str(exc)}"
            
            error_response = ErrorResponse(
                code=error_code,
                message=error_message,
                request_id=request_id,
            )
            
            return JSONResponse(
                status_code=status_code,
                content=error_response.to_dict(),
            )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging all requests.
    Records request method, path, status code, and response time.
    """
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip logging for health check and docs
        if request.url.path in ["/health", "/", "/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
        
        # Record start time
        start_time = time.time()
        
        # Get request info
        method = request.method
        path = request.url.path
        query = str(request.query_params)
        client_ip = request.client.host if request.client else "unknown"
        
        # Process request
        response = await call_next(request)
        
        # Calculate duration
        duration = time.time() - start_time
        duration_ms = round(duration * 1000, 2)
        
        # Log the request
        log_level = logging.INFO
        if response.status_code >= 400:
            log_level = logging.WARNING
        if response.status_code >= 500:
            log_level = logging.ERROR
        
        logger.log(
            log_level,
            f"{method} {path} - {response.status_code} - {duration_ms}ms - {client_ip}"
        )
        
        # Add timing header
        response.headers["X-Response-Time"] = f"{duration_ms}ms"
        
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add security headers to responses.
    """

    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        
        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        return response


class JsonGZipMiddleware:
    """只给 application/json 响应加 gzip

    不用 starlette 自带的 GZipMiddleware：它会把 text/event-stream 也压成一条 gzip 流，
    AI 助手的逐字输出会被攒包，前端看上去就是“卡住不动”。
    词表这类接口一动就是几十 KB（KET 单册 80KB+），压完只剩四分之一，
    弱网与学习机上省的就是实打实的秒数。
    """

    def __init__(self, app: ASGIApp, minimum_size: int = 1024, compresslevel: int = 5):
        self.app = app
        self.minimum_size = minimum_size
        self.compresslevel = compresslevel

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        accept_encoding = Headers(scope=scope).get("accept-encoding", "").lower()
        if "gzip" not in accept_encoding:
            await self.app(scope, receive, send)
            return
        responder = _JsonGZipResponder(
            self.app, self.minimum_size, self.compresslevel, send)
        await responder(scope, receive)


class _JsonGZipResponder:
    """边收边拼 body，结束时才决定要不要压（足够大才压）"""

    def __init__(self, app: ASGIApp, minimum_size: int, compresslevel: int, send: Send):
        self.app = app
        self.minimum_size = minimum_size
        self.compresslevel = compresslevel
        self.send = send
        self.start_message: Optional[Message] = None
        self.should_compress = False
        self.buffer = bytearray()

    async def __call__(self, scope, receive: Receive) -> None:
        await self.app(scope, receive, self._send_with_gzip)

    async def _send_with_gzip(self, message: Message) -> None:
        if message["type"] == "http.response.start":
            self.start_message = message
            headers = Headers(raw=message["headers"])
            content_type = headers.get("content-type", "")
            self.should_compress = (
                content_type.startswith("application/json")
                and "content-encoding" not in headers
            )
            if not self.should_compress:
                await self.send(message)
            return

        if message["type"] != "http.response.body" or not self.should_compress:
            await self.send(message)
            return

        self.buffer.extend(message.get("body", b""))
        if message.get("more_body", False):
            return

        body = bytes(self.buffer)
        outgoing = self.start_message or {"type": "http.response.start", "headers": []}
        headers = MutableHeaders(raw=outgoing["headers"])
        if len(body) >= self.minimum_size:
            body = gzip.compress(body, compresslevel=self.compresslevel)
            headers["Content-Encoding"] = "gzip"
            headers.add_vary_header("Accept-Encoding")
        headers["Content-Length"] = str(len(body))

        await self.send(outgoing)
        await self.send({"type": "http.response.body", "body": body, "more_body": False})
