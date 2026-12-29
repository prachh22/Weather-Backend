class UpstreamError(Exception):
    """Base class for errors from upstream weather APIs."""


class UpstreamNetworkError(UpstreamError):
    """Could not establish a connection to the upstream API."""


class UpstreamTimeoutError(UpstreamError):
    """The upstream API did not respond within the allowed time."""


class UpstreamServerError(UpstreamError):
    """The upstream API returned a server-side error."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Upstream returned HTTP {status_code}")
