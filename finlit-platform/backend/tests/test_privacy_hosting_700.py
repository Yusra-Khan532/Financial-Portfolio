"""Task #700: the privacy notice's "Who sees it" and "Where it is stored" (/legal/privacy) name the hosts and places the live site really uses.
Before, they named Render, Neon and Singapore, which the site left for AWS in Sydney behind Cloudflare, and said "the backups we take ourselves
are encrypted", which deploy/aws/backup.sh does not do (a plain pg_dump file). Each test pins one claim to the code, deploy or docs file that makes
it true, so a move that makes the notice untrue fails here first (and the notice is updated with it).

Measured on 13 Dec 2026: the live server (54.253.190.17, it answers the site directly) and the backup server (54.66.237.222, docs/STORAGE.md) are
both in AWS's published EC2 ranges for ap-southeast-2 (Sydney); every response carries Cloudflare's server header; /api/content answers 200, which
the site backend does only with MongoDB connected (without it, 503)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEGAL = (ROOT / "frontend" / "src" / "pages" / "Legal.tsx").read_text()
PRIVACY = LEGAL[LEGAL.index("privacy: {"):LEGAL.index("disclosures: {")]


def read(rel: str) -> str:
    return (ROOT / rel).read_text()


def section(heading: str) -> str:
    m = re.search(r'\["' + re.escape(heading) + r'", "([^"]+)"', PRIVACY)
    assert m, f"the privacy notice has the section {heading!r}"
    return m.group(1)


WHO, WHERE = section("Who sees it"), section("Where it is stored")


def test_no_host_or_place_the_site_left():
    for gone in ("Render", "Neon", "Singapore", "held in India"):
        assert gone not in WHO and gone not in WHERE, gone
    assert "outside India" in WHERE


def test_the_server_and_its_databases_are_on_aws_in_sydney():
    assert "Amazon Web Services, which runs our server and its databases" in WHO
    assert "run on Amazon Web Services in Sydney, Australia" in WHERE
    assert "Sydney (ap-southeast-2)" in read("docs/AWS-DEPLOY.md")                  # "The live server today: ... EC2 in Sydney (ap-southeast-2)"
    compose = read("deploy/aws/docker-compose.aws.yml")
    assert re.search(r"^  db:\n    image: timescale/timescaledb", compose, re.M) and re.search(r"^  redis:$", compose, re.M)   # both databases run on that server


def test_every_visit_passes_through_cloudflare():
    assert "Cloudflare, whose network every visit to the site passes through" in WHO and "through Cloudflare's network" in WHERE
    caddy = read("deploy/aws/Caddyfile")
    assert "Cloudflare in front" in caddy and "CF-Connecting-IP" in caddy


def test_blog_content_and_form_messages_are_in_mongodb_atlas():
    assert "MongoDB Atlas, for blog content and the messages you send through our contact and service enquiry forms" in WHO
    assert "Blog content and the messages you send through our contact and service enquiry forms are kept in MongoDB Atlas" in WHERE
    site = read("site-api/backend/server.py")
    assert "AsyncIOMotorClient" in site and "await db.contact_messages.insert_one(doc)" in site and "await db.service_enquiries.insert_one(doc)" in site
    assert "MongoDB Atlas connection string" in read("deploy/aws/.env.aws.example")


def test_email_goes_through_resend_and_amazon_ses():
    assert "email delivery (Resend, and Amazon Web Services for emails we send to many members at once)" in WHO
    assert "resend" in read("backend/finlit/config.py").lower()
    assert 'f"email.{region}.amazonaws.com"' in read("backend/finlit/mailer.py")      # bulk mail: Amazon SES (docs/MAINTAINER-MAP.md)


def test_the_backups_claim_is_what_the_backup_scripts_do():
    # "kept on our server and copied, over an encrypted connection, to a second server of ours on Amazon Web Services in Sydney"
    assert "copied, over an encrypted connection, to a second server of ours on Amazon Web Services in Sydney" in WHERE
    assert "encrypted" not in WHERE.replace("over an encrypted connection", "")       # the dumps themselves are not encrypted:
    assert "pg_dump --format=custom" in read("deploy/aws/backup.sh")                   # a plain pg_dump file, so the notice does not say so
    offsite = read("deploy/aws/backup-offsite.sh")
    assert re.search(r'^\s+ssh -i "\$KEY"', offsite, re.M)                            # every copy goes over SSH
    storage = read("docs/STORAGE.md")
    assert "the FinData server, like the live server, is an EC2 server in Sydney (ap-southeast-2)" in storage


def test_the_second_backup_copy_is_named_alike_on_the_page_and_for_crawlers():
    """Task #667: one line to fill in on each side (content/secondBackup.ts, seo_pages.SECOND_COPY). Filled in on one side only, this fails."""
    from finlit import seo_pages as sp
    line = re.search(r"^export const SECOND_COPY: SecondCopy \| null = (.+);$", read("frontend/src/content/secondBackup.ts"), re.M).group(1)
    page = None if line == "null" else json.loads(re.sub(r"(\w+):(?= )", r'"\1":', line))
    assert page == sp.SECOND_COPY
    assert "+ COPY.who]" in PRIVACY and "+ COPY.where]" in PRIVACY
    text = {h: " ".join(t) for h, t in sp.TEXT["legal/privacy"].sections}
    for heading, said in zip(("Who sees it", "Where it is stored"), sp.second_copy_text(sp.SECOND_COPY)):
        assert text[heading].endswith(said)
    assert sp.SECOND_COPY or "backup copy is also sent" not in str(text)


def test_what_the_second_copy_line_says_once_it_is_filled_in():
    from finlit import seo_pages as sp
    assert sp.second_copy_text(None) == ("", "")
    who, where = sp.second_copy_text({"by": "Provider Ltd", "where": "City, Country", "days": 35})
    assert "Provider Ltd" in who and "Provider Ltd in City, Country" in where and "after 35 days" in where
