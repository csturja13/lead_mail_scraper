"""Errors the scraper raises. Catch FetchError to handle all of them."""


class FetchError(Exception):
    """A page could not be fetched."""


class BlockedURLError(FetchError):
    """The URL is invalid or points somewhere we must not connect to."""


class RobotsDisallowedError(FetchError):
    """robots.txt does not allow us to fetch the URL."""
