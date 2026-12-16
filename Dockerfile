# version 3.5.497
# An instruction at the END of a message was not followed (Main 14:10). Measured on 3.5.495 with
# the same facts and the same instruction in separate sessions: instruction LAST failed, FIRST
# passed. The shape and length rules sit at the end of the prompt, so an order buried in the
# user's own text lost to them.
# The fix is in the assembly: _tail_instruction lifts the last sentence of the message when it
# reads as an order (short, and starting with a verb the product uses for instructions), and
# _tail_block appends it AFTER the shape rules with a sentence saying it outranks them. A message
# whose last sentence is a fact is left exactly as it was.
FROM ghcr.io/mrb282020-dev/omega@sha256:335546180794d63b17cf902a07271adb043b081edcd8ad3c5a3e0a7c9a2cf812
USER root
COPY p_store497.py test_store497.py /tmp/omega-497/
RUN set -eux; cd /tmp/omega-497; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-497/test_store497.py omega/api.py --baseline; python /tmp/omega-497/p_store497.py omega/api.py; python /tmp/omega-497/test_store497.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.497"' omega/api.py; python /tmp/omega-497/ci_guard.py /app /tmp/omega-497/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
