"""Phase 4 checks, using made-up HTML. No internet or database needed."""
from scraper.company_extractor import extract_company
from scraper.email_extractor import extract_emails, is_valid_email
from scraper.extractor import parse_html
from scraper.phone_extractor import extract_phones
from scraper.social_extractor import extract_social_links

HTML = b"""<html><head><title>Home | Acme Soft</title>
<meta name="description" content="Meta description.">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[
 {"@type":"Organization","name":"Acme Software Ltd","url":"https://www.acmesoft.test",
  "address":{"@type":"PostalAddress","streetAddress":"12 Test Road",
             "addressLocality":"Dhaka","addressCountry":"BD"},
  "contactPoint":{"@type":"ContactPoint","telephone":"+880 2-5550-1234",
                  "email":"sales@acmesoft.test"},
  "sameAs":["https://www.linkedin.com/company/acme-soft/"]}]}</script>
<script type="application/ld+json">{broken json</script></head><body>
<a href="mailto:Info@AcmeSoft.test?subject=Hi">Mail us</a>
<a href="tel:+880-2-5550-1234">Call</a>
<a href="https://facebook.com/acmesoft?ref=footer">FB</a>
<a href="https://facebook.com/sharer/sharer.php?u=x">Share</a>
<a href="https://linkedin.com/in/some-person">A person</a>
<p>Write to support@acmesoft.test. A client, jane@othercorp.test, said hi.
Image: logo@2x.png. Mobile: 01700-000001. Order 20240101123456.</p>
</body></html>"""


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {label}")
    print(f"OK  {label}")


def main() -> None:
    url = "https://www.acmesoft.test/"
    info = extract_company(parse_html(HTML, url), url)

    check(info.name == "Acme Software Ltd", "name from structured data")
    check(info.domain == "acmesoft.test", "domain without www")
    check(info.website_url == url, "website URL")
    check(info.description == "Meta description.", "description fallback")
    check(info.address == "12 Test Road, Dhaka, BD", "address")
    check(info.industry is None, "missing industry stays empty")
    check(info.emails == [
        "info@acmesoft.test", "sales@acmesoft.test", "support@acmesoft.test",
    ], "emails found, third-party address and image name ignored")
    check(info.phones == ["+880-2-5550-1234", "01700-000001"],
          "phones found once, order number ignored")
    check([s["platform"] for s in info.social_links] == ["facebook", "linkedin"],
          "company profiles only, no share or personal links")

    plain = b"<html><head><title>Best IT Services | Blue River</title></head></html>"
    empty = extract_company(
        parse_html(plain, "https://blueriver.test/"), "https://blueriver.test/"
    )
    check(empty.name == "Blue River", "name from page title")
    check(empty.emails == [] and empty.phones == [] and empty.address is None,
          "missing data handled")

    for bad in ("a@b", "a..b@site.com", ".a@site.com", "a@-site.com", "a b@site.com"):
        check(not is_valid_email(bad), f"invalid email rejected: {bad}")
    check(extract_emails("name [at] site.com", [], [], "site.com") == [],
          "hidden addresses are not decoded")
    check(extract_phones("Prices 1500 - 2500000 in 2024-2025", [], []) == [],
          "ordinary numbers are not phones")
    check(extract_social_links(["https://notfacebook.com/x", "http://[bad"]) == [],
          "look-alike and broken links ignored")

    odd = parse_html(
        b'<script type="application/ld+json">{"@type":["LocalBusiness"],'
        b'"name":5,"address":[null],"email":{"a":1},"sameAs":"x"}</script>', url
    )
    check(extract_company(odd, url).name is None, "odd structured data does not crash")


if __name__ == "__main__":
    main()
    print("\nAll Phase 4 checks passed.")
