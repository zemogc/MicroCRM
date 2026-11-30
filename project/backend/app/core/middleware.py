from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from .exceptions import general_exception_handler


class UnhandledErrorMiddleware:
    """Answer an unexpected exception with the JSON 500, inside the CORS middleware.

    Starlette runs the handler registered for ``Exception`` in ServerErrorMiddleware, the
    outermost layer, outside CORSMiddleware: that 500 went out without
    Access-Control-Allow-Origin, the browser discarded it and the web saw a "Network Error"
    with no status or detail. It must be added before CORSMiddleware so it ends up inside it.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            if response_started:
                raise  # Nothing can be sent anymore: let the server close the connection
            response = await general_exception_handler(Request(scope), exc)
            await response(scope, receive, send)
