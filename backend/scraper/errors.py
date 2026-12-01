"""Errors the scraper raises. Catch FetchError to handle all of them."""


class FetchError(Exception):
    """A page could not be fetched."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code  # set for HTTP error responses


class BlockedURLError(FetchError):
    """The URL is invalid or points somewhere we must not connect to."""


class RobotsDisallowedError(FetchError):
    """robots.txt does not allow us to fetch the URL."""
