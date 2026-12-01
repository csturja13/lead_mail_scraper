"""Find business email addresses and check their syntax.

A valid syntax does NOT prove that the mailbox exists. We never probe mail
servers. We also do not decode deliberately hidden addresses (for example
"name [at] site" or Cloudflare protection): the owner hid them on purpose.
"""
import re
from urllib.parse import unquote

# The lookbehind makes matching start only at the beginning of a word.
EMAIL_IN_TEXT = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,24}"
)
LOCAL_PART = re.compile(r"[a-z0-9_%+-]+(\.[a-z0-9_%+-]+)*")
DOMAIN_LABEL = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")

# Things that look like emails but are not, e.g. "logo@2x.png".
FILE_ENDINGS = ("png", "jpg", "jpeg", "gif", "svg", "webp", "css", "js")
PLACEHOLDER_DOMAINS = {
    "example.com", "example.org", "domain.com", "yourdomain.com",
    "email.com", "yourcompany.com", "company.com",
}
NO_REPLY = {"noreply", "no-reply", "donotreply", "do-not-reply"}
# Shared company inboxes, as opposed to one person's address.
ROLE_NAMES = {
    "info", "contact", "sales", "support", "hello", "office", "admin",
    "enquiry", "enquiries", "inquiry", "inquiries", "business", "marketing",
    "careers", "jobs", "hr", "help", "team", "mail",
}


def is_valid_email(email: str) -> bool:
    if len(email) > 254 or email.count("@") != 1:
        return False
    local, domain = email.lower().split("@")
    if len(local) > 64 or not LOCAL_PART.fullmatch(local):
        return False
    labels = domain.split(".")
    if len(labels) < 2 or not all(DOMAIN_LABEL.fullmatch(x) for x in labels):
        return False
    return labels[-1].isalpha() or labels[-1].startswith("xn--")


def _is_wanted(email: str) -> bool:
    local, domain = email.split("@")
    return (
        domain not in PLACEHOLDER_DOMAINS
        and local not in NO_REPLY
        and domain.rsplit(".", 1)[-1] not in FILE_ENDINGS
    )


def _related(email_domain: str, site_domain: str) -> bool:
    return (
        email_domain == site_domain
        or email_domain.endswith("." + site_domain)
        or site_domain.endswith("." + email_domain) and "." in email_domain
    )


def extract_emails(
    text: str, mailto_links: list[str], structured: list[str], site_domain: str
) -> list[str]:
    """Unique, lowercase emails; the most reliable sources come first.

    mailto links and structured data are published as contact details, so all
    valid ones are kept. An address merely mentioned in the text is kept only
    if it is on the site's own domain or is a shared inbox such as info@.
    """
    published = []
    for link in mailto_links:
        # "mailto:a@x.com,b@x.com?subject=Hi" -> two addresses
        target = link.split(":", 1)[1].split("?", 1)[0]
        published += unquote(target).split(",")
    published += [value.removeprefix("mailto:") for value in structured]

    mentioned = []
    for email in EMAIL_IN_TEXT.findall(text):
        local, _, domain = email.lower().partition("@")
        if local in ROLE_NAMES or _related(domain, site_domain):
            mentioned.append(email)

    results = []
    for email in published + mentioned:
        email = email.strip().lower()
        if is_valid_email(email) and _is_wanted(email) and email not in results:
            results.append(email)
    return results
