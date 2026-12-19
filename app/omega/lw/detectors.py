"""Secret detectors.

Every detector is a pure pattern. The raw matched value never leaves
detect_line(); see safe.py.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Detector:
    kind: str          # stable id used in the report and the ledger
    label: str         # human label
    regex: str         # ERE-compatible (git grep -E)
    tier: str          # "paid" = costs the owner real money / real access
    weight: int        # ranking weight
    group: int = 0     # capture group holding the secret


DETECTORS = [
    Detector("aws_access_key_id", "AWS access key ID",
             r"(AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}", "paid", 12),
    Detector("aws_secret_key", "AWS secret access key",
             r"(aws_secret_access_key|AWS_SECRET_ACCESS_KEY)[\"' ]{0,4}[:=][\"' ]{0,4}[A-Za-z0-9/+=]{40}", "paid", 12),
    Detector("github_token", "GitHub token",
             r"gh[pousr]_[A-Za-z0-9]{36}", "paid", 10),
    Detector("github_fine_grained", "GitHub fine-grained token",
             r"github_pat_[A-Za-z0-9_]{22,}", "paid", 10),
    Detector("openai_key", "OpenAI API key",
             r"sk-(proj-)?[A-Za-z0-9_-]{32,}", "paid", 12),
    Detector("anthropic_key", "Anthropic API key",
             r"sk-ant-[A-Za-z0-9_-]{24,}", "paid", 10),
    Detector("google_api_key", "Google API key",
             r"AIza[0-9A-Za-z_-]{35}", "paid", 9),
    Detector("stripe_live_key", "Stripe live secret key",
             r"(sk|rk)_live_[0-9a-zA-Z]{20,}", "paid", 12),
    Detector("sendgrid_key", "SendGrid API key",
             r"SG\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}", "paid", 8),
    Detector("twilio_key", "Twilio key",
             r"SK[0-9a-f]{32}", "paid", 7),
    Detector("mailgun_key", "Mailgun API key",
             r"key-[0-9a-zA-Z]{32}", "paid", 6),
    Detector("slack_token", "Slack token",
             r"xox[baprs]-[0-9A-Za-z-]{10,}", "paid", 8),
    Detector("slack_webhook", "Slack incoming webhook URL",
             r"hooks\.slack\.com/services/T[A-Za-z0-9_]+/B[A-Za-z0-9_]+/[A-Za-z0-9_]+", "paid", 7),
    Detector("huggingface_token", "Hugging Face token",
             r"hf_[A-Za-z0-9]{30,}", "paid", 6),
    Detector("telegram_bot_token", "Telegram bot token",
             r"[0-9]{8,10}:AA[0-9A-Za-z_-]{33}", "paid", 5),
    Detector("private_key_block", "private key",
             r"-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----", "paid", 14),
    Detector("db_connection_string", "database connection string",
             r"(postgres|postgresql|mysql|mongodb|mongodb\+srv|redis|amqp)://[^:@/ ]{1,40}:[^@/ ]{4,80}@[A-Za-z0-9.-]+", "paid", 8),
    Detector("generic_assignment", "hardcoded credential",
             r"[Aa][Pp][Ii][-_]?[Kk][Ee][Yy]|[Aa][Cc][Cc][Ee][Ss][Ss]_[Tt][Oo][Kk][Ee][Nn]|[Ss][Ee][Cc][Rr][Ee][Tt]_[Kk][Ee][Yy]|[Cc][Ll][Ii][Ee][Nn][Tt]_[Ss][Ee][Cc][Rr][Ee][Tt]|[Aa][Uu][Tt][Hh]_[Tt][Oo][Kk][Ee][Nn][\"\x27 ]{0,3}[:=][\"\x27 ]{0,3}[A-Za-z0-9_-]{24,}", "standard", 2),
]

# Kinds that are only worth reporting when the value looks like a real secret.
LOW_CONFIDENCE = {"generic_assignment"}

UNION_PATTERN = "|".join("(%s)" % d.regex for d in DETECTORS)
