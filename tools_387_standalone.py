# -*- coding: utf-8 -*-
"""3.5.387 (tool pages): the anonymous tool surface gets a way back, a sign of work, and its limit.

Run inside /app after omega/api.py is in place:
    cd /app && python /tmp/tools_387.py

Measured on the live 3.5.386 at 390px, signed out:
  * /tools/explain carried no link to /tools and no link to / (AX tree), so a stranger who
    arrived from search had only the browser's back button.
  * a run took 16s; the submit button stayed enabled the whole time, so a second tap sent a
    second POST (two model calls, two of the ten daily uses).
  * the API returns left_today on every run and the page never drew it.
  * the <label> had no for= and the field no id=, so the accessible name of the box was its
    placeholder, not the label.
  * /photo-tool is public and indexable and had no logo, no font of ours and no link onward.
  * /login had no link back to the chat at all.
"""
import base64
import io
import re  # noqa: F401
import sys  # noqa: F401

P = "omega/api.py"
s = io.open(P, encoding="utf-8").read()
n = 0


def sub(old, new, tag, count=1):
    global s, n
    got = s.count(old)
    assert got == count, "anchor %s: expected %d, found %d" % (tag, count, got)
    s = s.replace(old, new)
    n += 1


start = s.index("def _tool_page_html(t: dict, base: str) -> str:")
end_marker = '% (_html_escape(t["title"]), _html_escape(t["lead"]), fields, _html_escape(t["id"])))\n'
end = s.index(end_marker, start) + len(end_marker)
old_fn = s[start:end]
assert "fetch('/api/tools/%s'" in old_fn, "anchor tool_page_html: body not the one expected"

new_fn = base64.b64decode(
    "ZGVmIF90b29sX3BhZ2VfaHRtbCh0OiBkaWN0LCBiYXNlOiBzdHIpIC0+IHN0cjoKICAgICIiIk9uZSBwdWJsaWMgdG9vbCBwYWdlOiBhbm9ueW1vdXMsIG5vIGFjY291bnQsIG5vIHN0b3JlLgoKICAgIDMuNS4zODc6IG1lYXN1cmVkIG9uIHRoZSBsaXZlIHBhZ2UgYXQgMzkwcHguIEEgc3RyYW5nZXIgd2hvIGFycml2ZWQgZnJvbSBzZWFyY2ggaGFkIG5vIGxpbmsKICAgIGJhY2sgdG8gL3Rvb2xzIG9yIHRvIHRoZSBjaGF0ICh0aGUgQVggdHJlZSBjYXJyaWVkIG5laXRoZXIpLCBubyBzaWduIHRoZSBydW4gd2FzIHdvcmtpbmcKICAgIGFsdGhvdWdoIGl0IHRha2VzIH4xNnMsIGFuZCBubyBpZGVhIHRoZSB0b29sIGhhcyBhIGRhaWx5IGxpbWl0IHVudGlsIHRoZXkgaGl0IHRoZSB3YWxsLiBUaGUKICAgIHN1Ym1pdCBidXR0b24gYWxzbyBzdGF5ZWQgZW5hYmxlZCB3aGlsZSBhIHJ1biB3YXMgaW4gZmxpZ2h0LCBzbyBhIHNlY29uZCB0YXAgc2VudCBhIHNlY29uZAogICAgcmVxdWVzdDogdHdvIG1vZGVsIGNhbGxzIGFuZCB0d28gb2YgdGhlIHRlbiBkYWlseSB1c2VzLiBBbmQgdGhlIGxhYmVscyB3ZXJlIG5vdCB0aWVkIHRvCiAgICB0aGVpciBmaWVsZHMsIHNvIHRoZSBhY2Nlc3NpYmxlIG5hbWUgb2YgdGhlIGJveCB3YXMgaXRzIHBsYWNlaG9sZGVyLgogICAgIiIiCiAgICBmaWVsZHMgPSAiIgogICAgZm9yIGYgaW4gdFsiaW5wdXRzIl06CiAgICAgICAgZmlkID0gImZsZF8iICsgcmUuc3ViKHIiW14wLTlhLXpBLVpfXSIsICJfIiwgc3RyKGZbIm4iXSkpCiAgICAgICAgaWYgZi5nZXQoImxvbmciKToKICAgICAgICAgICAgZmllbGRzICs9ICgnPGxhYmVsIGZvcj0iJXMiIHN0eWxlPSJkaXNwbGF5OmJsb2NrO21hcmdpbjoxNHB4IDAgNnB4O2ZvbnQtc2l6ZToxM3B4OycKICAgICAgICAgICAgICAgICAgICAgICAnY29sb3I6I2M5YzZkOCI+JXM8L2xhYmVsPicKICAgICAgICAgICAgICAgICAgICAgICAnPHRleHRhcmVhIGlkPSIlcyIgbmFtZT0iJXMiIG1heGxlbmd0aD0iJWQiIHJlcXVpcmVkIHBsYWNlaG9sZGVyPSIlcyIgcm93cz0iNCIgJwogICAgICAgICAgICAgICAgICAgICAgICdzdHlsZT0id2lkdGg6MTAwJSU7YmFja2dyb3VuZDojMTIxMDFjO2JvcmRlcjoxcHggc29saWQgIzJhMjM0MDtjb2xvcjojZThlNmYwOycKICAgICAgICAgICAgICAgICAgICAgICAnYm9yZGVyLXJhZGl1czoxMHB4O3BhZGRpbmc6MTJweDtmb250LXNpemU6MTRweDtyZXNpemU6dmVydGljYWwiPjwvdGV4dGFyZWE+JwogICAgICAgICAgICAgICAgICAgICAgICUgKGZpZCwgX2h0bWxfZXNjYXBlKGZbImxhYmVsIl0pLCBmaWQsIF9odG1sX2VzY2FwZShmWyJuIl0pLAogICAgICAgICAgICAgICAgICAgICAgICAgIGludChmLmdldCgibWF4Iikgb3IgMzAwKSwgX2h0bWxfZXNjYXBlKGYuZ2V0KCJwaCIpIG9yICIiKSkpCiAgICAgICAgZWxzZToKICAgICAgICAgICAgZmllbGRzICs9ICgnPGxhYmVsIGZvcj0iJXMiIHN0eWxlPSJkaXNwbGF5OmJsb2NrO21hcmdpbjoxNHB4IDAgNnB4O2ZvbnQtc2l6ZToxM3B4OycKICAgICAgICAgICAgICAgICAgICAgICAnY29sb3I6I2M5YzZkOCI+JXM8L2xhYmVsPicKICAgICAgICAgICAgICAgICAgICAgICAnPGlucHV0IGlkPSIlcyIgbmFtZT0iJXMiIG1heGxlbmd0aD0iJWQiIHJlcXVpcmVkIHBsYWNlaG9sZGVyPSIlcyIgJwogICAgICAgICAgICAgICAgICAgICAgICdzdHlsZT0id2lkdGg6MTAwJSU7YmFja2dyb3VuZDojMTIxMDFjO2JvcmRlcjoxcHggc29saWQgIzJhMjM0MDtjb2xvcjojZThlNmYwOycKICAgICAgICAgICAgICAgICAgICAgICAnYm9yZGVyLXJhZGl1czoxMHB4O3BhZGRpbmc6MTJweDtmb250LXNpemU6MTRweCI+JwogICAgICAgICAgICAgICAgICAgICAgICUgKGZpZCwgX2h0bWxfZXNjYXBlKGZbImxhYmVsIl0pLCBmaWQsIF9odG1sX2VzY2FwZShmWyJuIl0pLAogICAgICAgICAgICAgICAgICAgICAgICAgIGludChmLmdldCgibWF4Iikgb3IgODApLCBfaHRtbF9lc2NhcGUoZi5nZXQoInBoIikgb3IgIiIpKSkKICAgIF9jYXAgPSBpbnQoKCh0LmdldCgiZGFpbHkiKSBvciB7fSkuZ2V0KCJmcmVlIikpIG9yIDEwKQogICAgcmV0dXJuICgiIiI8ZGl2IHN0eWxlPSJtYXgtd2lkdGg6NzIwcHg7bWFyZ2luOjAgYXV0bztwYWRkaW5nOjMycHggMThweDtjb2xvcjojZThlNmYwIj4KPG5hdiBzdHlsZT0iZGlzcGxheTpmbGV4O2FsaWduLWl0ZW1zOmNlbnRlcjtqdXN0aWZ5LWNvbnRlbnQ6c3BhY2UtYmV0d2VlbjtnYXA6MTJweDttYXJnaW46MCAwIDE2cHgiPgo8YSBocmVmPSIvIiBzdHlsZT0iZGlzcGxheTpmbGV4O2FsaWduLWl0ZW1zOmNlbnRlcjtnYXA6OHB4O3RleHQtZGVjb3JhdGlvbjpub25lO2NvbG9yOiNlOGU2ZjA7Zm9udC13ZWlnaHQ6ODAwO2ZvbnQtc2l6ZToxNXB4Ij48aW1nIHNyYz0iJXMiIGFsdD0iIiB3aWR0aD0iMjYiIGhlaWdodD0iMjYiIHN0eWxlPSJkaXNwbGF5OmJsb2NrO2JvcmRlci1yYWRpdXM6OHB4Ij5PTUVHQTwvYT4KPGEgaHJlZj0iL3Rvb2xzIiBzdHlsZT0iY29sb3I6I2I2YTZmMjtmb250LXNpemU6MTNweDtmb250LXdlaWdodDo3MDA7dGV4dC1kZWNvcmF0aW9uOm5vbmU7cGFkZGluZzo4cHggMCI+2YPZhCDYp9mE2KPYr9mI2KfYqjwvYT4KPC9uYXY+CjxoMSBzdHlsZT0iZm9udC1zaXplOjI0cHg7bWFyZ2luOjAgMCA4cHgiPiVzPC9oMT4KPHAgc3R5bGU9ImNvbG9yOiM5YTk3YWU7Zm9udC1zaXplOjE0cHg7bWFyZ2luOjAgMCA2cHgiPiVzPC9wPgo8cCBzdHlsZT0iY29sb3I6Izc3NzA4YTtmb250LXNpemU6MTIuNXB4O21hcmdpbjowIDAgMThweCI+2YXYrNin2YbZiiDZhdmGINi62YrYsSDYqtiz2KzZitmEIOKAlCAlZCDYp9iz2KrYrtiv2KfZhdin2Kog2YHZiiDYp9mE2YrZiNmFLjwvcD4KPGZvcm0gaWQ9InRmIiBzdHlsZT0iYmFja2dyb3VuZDojMTcxMzI1O2JvcmRlcjoxcHggc29saWQgIzJhMjM0MDtib3JkZXItcmFkaXVzOjE0cHg7cGFkZGluZzoxOHB4Ij4KJXMKPGJ1dHRvbiBpZD0iZ28iIHR5cGU9InN1Ym1pdCIgc3R5bGU9Im1hcmdpbi10b3A6MThweDtiYWNrZ3JvdW5kOiM3YzVjZmY7Y29sb3I6I2ZmZjtib3JkZXI6MDtib3JkZXItcmFkaXVzOjEwcHg7CiBwYWRkaW5nOjEycHggMjJweDtmb250LXdlaWdodDo3MDA7Zm9udC1zaXplOjE0cHg7Zm9udC1mYW1pbHk6aW5oZXJpdDtjdXJzb3I6cG9pbnRlciI+2KfZg9iq2KjZhzwvYnV0dG9uPgo8ZGl2IGlkPSJyZXMiIHN0eWxlPSJkaXNwbGF5Om5vbmU7bWFyZ2luLXRvcDoxOHB4O2JvcmRlci10b3A6MXB4IHNvbGlkICMyYTIzNDA7cGFkZGluZy10b3A6MTRweCI+CjxkaXYgc3R5bGU9ImRpc3BsYXk6ZmxleDthbGlnbi1pdGVtczpjZW50ZXI7anVzdGlmeS1jb250ZW50OnNwYWNlLWJldHdlZW47Z2FwOjEycHg7bWFyZ2luLWJvdHRvbToxMHB4Ij4KPGgyIHN0eWxlPSJmb250LXNpemU6MTVweDttYXJnaW46MDtjb2xvcjojZThlNmYwO2ZvbnQtd2VpZ2h0OjcwMCI+2KfZhNmG2KrZitis2Kk8L2gyPgo8YnV0dG9uIHR5cGU9ImJ1dHRvbiIgaWQ9ImNvcHkiIHN0eWxlPSJiYWNrZ3JvdW5kOiMyMjFiMzQ7Y29sb3I6I2M5YzZkODtib3JkZXI6MXB4IHNvbGlkICMyYTIzNDA7CiBib3JkZXItcmFkaXVzOjlweDtwYWRkaW5nOjAgMTRweDttaW4taGVpZ2h0OjQwcHg7Zm9udC1zaXplOjEzcHg7Zm9udC1mYW1pbHk6aW5oZXJpdDtjdXJzb3I6cG9pbnRlciI+2YbYs9iuPC9idXR0b24+CjwvZGl2Pgo8cCBpZD0ib3V0IiBhcmlhLWxpdmU9InBvbGl0ZSIgc3R5bGU9IndoaXRlLXNwYWNlOnByZS13cmFwO2xpbmUtaGVpZ2h0OjI7bWFyZ2luOjA7Zm9udC1zaXplOjE1cHgiPjwvcD4KPC9kaXY+CjxwIGlkPSJtc2ciIHJvbGU9InN0YXR1cyIgYXJpYS1saXZlPSJwb2xpdGUiIHN0eWxlPSJjb2xvcjojOWE5N2FlO2ZvbnQtc2l6ZToxM3B4O21hcmdpbjoxMHB4IDAgMCI+PC9wPgo8L2Zvcm0+CjxwIHN0eWxlPSJtYXJnaW4tdG9wOjIycHg7Zm9udC1zaXplOjEzcHg7Y29sb3I6IzlhOTdhZSI+2LnYp9mK2LIg2KrYrdmB2Lgg2LTYutmE2YMg2YjYqti02KrYutmEINio2K3Yr9mI2K8g2KPYudmE2YnYnwo8YSBocmVmPSIvc2lnbnVwIiBzdHlsZT0iY29sb3I6I2I2YTZmMiI+2YPZhdmR2YQg2LnZhNmJINij2YjZhdmK2KzYpzwvYT4g4oCUINin2YTYrdiz2KfYqCDZhdis2KfZhtmKLjwvcD4KPC9kaXY+CjxzY3JpcHQ+CmRvY3VtZW50LmdldEVsZW1lbnRCeUlkKCd0ZicpLmFkZEV2ZW50TGlzdGVuZXIoJ3N1Ym1pdCcsZnVuY3Rpb24oZXYpewogIGV2LnByZXZlbnREZWZhdWx0KCk7CiAgaWYod2luZG93Ll9fb21Ub29sQnVzeSl7cmV0dXJuO30KICB2YXIgb3V0PWRvY3VtZW50LmdldEVsZW1lbnRCeUlkKCdvdXQnKSwgbXNnPWRvY3VtZW50LmdldEVsZW1lbnRCeUlkKCdtc2cnKSwKICAgICAgcmVzPWRvY3VtZW50LmdldEVsZW1lbnRCeUlkKCdyZXMnKSwgZ289ZG9jdW1lbnQuZ2V0RWxlbWVudEJ5SWQoJ2dvJyk7CiAgdmFyIGJvZHk9e307IHRoaXMucXVlcnlTZWxlY3RvckFsbCgnaW5wdXQsdGV4dGFyZWEnKS5mb3JFYWNoKGZ1bmN0aW9uKGVsKXsgYm9keVtlbC5uYW1lXT1lbC52YWx1ZTsgfSk7CiAgd2luZG93Ll9fb21Ub29sQnVzeT10cnVlOyBpZihnbyl7Z28uZGlzYWJsZWQ9dHJ1ZTsgZ28udGV4dENvbnRlbnQ9J9io2YrZg9iq2KjigKYnO30KICBvdXQudGV4dENvbnRlbnQ9Jyc7IHJlcy5zdHlsZS5kaXNwbGF5PSdub25lJzsKICBtc2cudGV4dENvbnRlbnQ9J9io2YPYqtio4oCmINmF2YXZg9mGINmK2KfYrtivINmE2K3YryDZhti1INiv2YLZitmC2KkuJzsKICBmZXRjaCgnL2FwaS90b29scy8lcycse21ldGhvZDonUE9TVCcsaGVhZGVyczp7J2NvbnRlbnQtdHlwZSc6J2FwcGxpY2F0aW9uL2pzb24nfSxib2R5OkpTT04uc3RyaW5naWZ5KGJvZHkpfSkKICAgIC50aGVuKGZ1bmN0aW9uKHIpeyByZXR1cm4gci5qc29uKCkuY2F0Y2goZnVuY3Rpb24oKXsgcmV0dXJuIHt9OyB9KTsgfSkKICAgIC50aGVuKGZ1bmN0aW9uKGopewogICAgICBpZihqICYmIGoub3V0cHV0KXsKICAgICAgICBvdXQudGV4dENvbnRlbnQ9ai5vdXRwdXQ7IHJlcy5zdHlsZS5kaXNwbGF5PSdibG9jayc7CiAgICAgICAgaWYodHlwZW9mIGoubGVmdF90b2RheT09PSdudW1iZXInKXsKICAgICAgICAgIG1zZy50ZXh0Q29udGVudCA9IGoubGVmdF90b2RheT4wCiAgICAgICAgICAgID8gJ9iu2YTYtdiqLiDZgdin2LbZhCDZhNmDICcrai5sZWZ0X3RvZGF5Kycg2KfYs9iq2K7Yr9in2YUg2KfZhNmG2YfYp9ix2K/YqSDZgdmKINin2YTYo9iv2KfYqSDYr9mKLicKICAgICAgICAgICAgOiAn2K7ZhNi12KouINiv2Ycg2YPYp9mGINii2K7YsSDYp9iz2KrYrtiv2KfZhSDZhNmK2YMg2KfZhNmG2YfYp9ix2K/YqSDZgdmKINin2YTYo9iv2KfYqSDYr9mKLic7CiAgICAgICAgfSBlbHNlIHsgbXNnLnRleHRDb250ZW50PSfYrtmE2LXYqi4nOyB9CiAgICAgIH0gZWxzZSB7IG1zZy50ZXh0Q29udGVudD0oaiYmai5lcnJvcil8fCfZhdi0INmC2KfYr9ixINij2YPYqtioINiv2YTZiNmC2KrZitiMINis2LHZkdioINiq2KfZhtmKLic7IH0KICAgIH0pCiAgICAuY2F0Y2goZnVuY3Rpb24oKXsgbXNnLnRleHRDb250ZW50PSfZhdi0INmC2KfYr9ixINij2YPYqtioINiv2YTZiNmC2KrZitiMINis2LHZkdioINiq2KfZhtmKLic7IH0pCiAgICAudGhlbihmdW5jdGlvbigpeyB3aW5kb3cuX19vbVRvb2xCdXN5PWZhbHNlOyBpZihnbyl7Z28uZGlzYWJsZWQ9ZmFsc2U7IGdvLnRleHRDb250ZW50PSfYp9mD2KrYqNmHJzt9IH0pOwp9KTsKKGZ1bmN0aW9uKCl7CiAgdmFyIGI9ZG9jdW1lbnQuZ2V0RWxlbWVudEJ5SWQoJ2NvcHknKSwgbz1kb2N1bWVudC5nZXRFbGVtZW50QnlJZCgnb3V0Jyk7CiAgaWYoIWJ8fCFvKSByZXR1cm47CiAgYi5hZGRFdmVudExpc3RlbmVyKCdjbGljaycsZnVuY3Rpb24oKXsKICAgIHZhciB0eHQ9by50ZXh0Q29udGVudHx8Jyc7CiAgICB2YXIgZG9uZT1mdW5jdGlvbigpeyBiLnRleHRDb250ZW50PSfYp9iq2YbYs9iuJzsgc2V0VGltZW91dChmdW5jdGlvbigpeyBiLnRleHRDb250ZW50PSfZhtiz2K4nOyB9LDE4MDApOyB9OwogICAgdmFyIGxlZ2FjeT1mdW5jdGlvbigpeyB2YXIgdGE9ZG9jdW1lbnQuY3JlYXRlRWxlbWVudCgndGV4dGFyZWEnKTsgdGEudmFsdWU9dHh0OwogICAgICB0YS5zdHlsZS5wb3NpdGlvbj0nZml4ZWQnOyB0YS5zdHlsZS5vcGFjaXR5PScwJzsgZG9jdW1lbnQuYm9keS5hcHBlbmRDaGlsZCh0YSk7IHRhLnNlbGVjdCgpOwogICAgICB0cnl7IGlmKGRvY3VtZW50LmV4ZWNDb21tYW5kKCdjb3B5JykpeyBkb25lKCk7IH0gfWNhdGNoKGUpe30gdGEucmVtb3ZlKCk7IH07CiAgICBpZihuYXZpZ2F0b3IuY2xpcGJvYXJkJiZuYXZpZ2F0b3IuY2xpcGJvYXJkLndyaXRlVGV4dCl7CiAgICAgIG5hdmlnYXRvci5jbGlwYm9hcmQud3JpdGVUZXh0KHR4dCkudGhlbihkb25lLGZ1bmN0aW9uKCl7IGxlZ2FjeSgpOyB9KTsKICAgIH0gZWxzZSB7IGxlZ2FjeSgpOyB9CiAgfSk7Cn0pKCk7Cjwvc2NyaXB0PiIiIiAlIChfQVVUSF9NQVJLX1VSSSwgX2h0bWxfZXNjYXBlKHRbInRpdGxlIl0pLCBfaHRtbF9lc2NhcGUodFsibGVhZCJdKSwgX2NhcCwgZmllbGRzLAogICAgICAgICAgICAgICBfaHRtbF9lc2NhcGUodFsiaWQiXSkpKQoKCg=="
).decode("utf-8")
s = s[:start] + new_fn + s[end:]
n += 1

old_photo = '''@app.get("/photo-tool")
def photo_tool_page():
    """The client's photo tool. Runs entirely in the browser: nothing is uploaded or stored."""
    _h = _PHOTO_HTML
    for _k, _v in _PHOTO_STRINGS.items():
        _h = _h.replace("__%s__" % _k.upper(), _htmllib.escape(_v))
    return HTMLResponse(_h, headers={"cache-control": "no-store, max-age=0"})
'''
new_photo = base64.b64decode(
    "ZGVmIF9waG90b19oZWFkKCkgLT4gc3RyOgogICAgIiIiMy41LjM4NzogL3Bob3RvLXRvb2wgaXMgcHVibGljIGFuZCBpbmRleGFibGUgYW5kIGNhcnJpZWQgbm8gZm9udCBvZiBvdXJzLCBubyBkZXNjcmlwdGlvbgogICAgYW5kIG5vIGJyYW5kLiBUaGlzIGlzIHRoZSBoZWFkIGl0IHdhcyBtaXNzaW5nOyB0aGUgdG9vbCBpdHNlbGYgaXMgdW50b3VjaGVkLiIiIgogICAgcmV0dXJuICgnPG1ldGEgbmFtZT0iZGVzY3JpcHRpb24iIGNvbnRlbnQ9Iti02YrZhCDYrtmE2YHZitipINin2YTYtdmI2LHYqSDZgdmKINin2YTZhdiq2LXZgditINmF2YYg2LrZitixINix2YHYuSDZiNmE2Kcg2KrYs9is2YrZhNiMICcKICAgICAgICAgICAgJ9mF2YYg2KPYr9mI2KfYqiDYo9mI2YXZitis2KcuIj4nCiAgICAgICAgICAgICc8bWV0YSBuYW1lPSJyb2JvdHMiIGNvbnRlbnQ9ImluZGV4LGZvbGxvdyI+JwogICAgICAgICAgICAnPGxpbmsgcmVsPSJwcmVjb25uZWN0IiBocmVmPSJodHRwczovL2ZvbnRzLmdzdGF0aWMuY29tIiBjcm9zc29yaWdpbj4nCiAgICAgICAgICAgICc8bGluayByZWw9InN0eWxlc2hlZXQiIGhyZWY9Imh0dHBzOi8vZm9udHMuZ29vZ2xlYXBpcy5jb20vY3NzMj8nCiAgICAgICAgICAgICdmYW1pbHk9Q2Fpcm86d2dodEA0MDA7NjAwOzcwMDs4MDAmZGlzcGxheT1zd2FwIj4nCiAgICAgICAgICAgICc8c3R5bGU+Ym9keXtmb250LWZhbWlseToiQ2Fpcm8iLHN5c3RlbS11aSwtYXBwbGUtc3lzdGVtLCJTZWdvZSBVSSIsVGFob21hLHNhbnMtc2VyaWZ9JwogICAgICAgICAgICAnaDF7Zm9udC13ZWlnaHQ6ODAwfTwvc3R5bGU+JykKCgpkZWYgX3Bob3RvX25hdigpIC0+IHN0cjoKICAgIHJldHVybiAoJzxuYXYgc3R5bGU9ImRpc3BsYXk6ZmxleDthbGlnbi1pdGVtczpjZW50ZXI7anVzdGlmeS1jb250ZW50OnNwYWNlLWJldHdlZW47Z2FwOjEycHg7JwogICAgICAgICAgICAnbWFyZ2luOjAgMCAxNnB4Ij48YSBocmVmPSIvIiBzdHlsZT0iZGlzcGxheTpmbGV4O2FsaWduLWl0ZW1zOmNlbnRlcjtnYXA6OHB4OycKICAgICAgICAgICAgJ3RleHQtZGVjb3JhdGlvbjpub25lO2NvbG9yOiNlOGVhZWQ7Zm9udC13ZWlnaHQ6ODAwO2ZvbnQtc2l6ZToxNXB4Ij4nCiAgICAgICAgICAgICc8aW1nIHNyYz0iJyArIF9BVVRIX01BUktfVVJJICsgJyIgYWx0PSIiIHdpZHRoPSIyNiIgaGVpZ2h0PSIyNiIgJwogICAgICAgICAgICAnc3R5bGU9ImRpc3BsYXk6YmxvY2s7Ym9yZGVyLXJhZGl1czo4cHgiPk9NRUdBPC9hPicKICAgICAgICAgICAgJzxhIGhyZWY9Ii90b29scyIgc3R5bGU9ImNvbG9yOiNiNmE2ZjI7Zm9udC1zaXplOjEzcHg7Zm9udC13ZWlnaHQ6NzAwOycKICAgICAgICAgICAgJ3RleHQtZGVjb3JhdGlvbjpub25lO3BhZGRpbmc6OHB4IDAiPtmD2YQg2KfZhNij2K/ZiNin2Ko8L2E+PC9uYXY+JykKCgpkZWYgX3Bob3RvX2Zvb3QoKSAtPiBzdHI6CiAgICByZXR1cm4gKCc8ZGl2IHN0eWxlPSJtYXJnaW4tdG9wOjI2cHg7cGFkZGluZy10b3A6MTZweDtib3JkZXItdG9wOjFweCBzb2xpZCAjMmEyZDMzOycKICAgICAgICAgICAgJ2Rpc3BsYXk6ZmxleDtmbGV4LXdyYXA6d3JhcDtnYXA6MTRweDtmb250LXNpemU6MTIuNXB4Ij4nCiAgICAgICAgICAgICc8YSBocmVmPSIvIiBzdHlsZT0iY29sb3I6I2I2YTZmMjt0ZXh0LWRlY29yYXRpb246bm9uZSI+2KfZhNmF2K3Yp9iv2KvYqTwvYT4nCiAgICAgICAgICAgICc8YSBocmVmPSIvc2VydmljZXMiIHN0eWxlPSJjb2xvcjojYjZhNmYyO3RleHQtZGVjb3JhdGlvbjpub25lIj7Yp9mE2K7Yr9mF2KfYqiDZiNin2YTYo9iz2LnYp9ixPC9hPicKICAgICAgICAgICAgJzxhIGhyZWY9Ii9wcml2YWN5IiBzdHlsZT0iY29sb3I6I2I2YTZmMjt0ZXh0LWRlY29yYXRpb246bm9uZSI+2KfZhNiu2LXZiNi12YrYqTwvYT4nCiAgICAgICAgICAgICc8YSBocmVmPSIvY29udGFjdCIgc3R5bGU9ImNvbG9yOiNiNmE2ZjI7dGV4dC1kZWNvcmF0aW9uOm5vbmUiPtiq2YjYp9i12YQg2YXYudin2YbYpzwvYT48L2Rpdj4nKQoKCkBhcHAuZ2V0KCIvcGhvdG8tdG9vbCIpCmRlZiBwaG90b190b29sX3BhZ2UoKToKICAgICIiIlRoZSBjbGllbnQncyBwaG90byB0b29sLiBSdW5zIGVudGlyZWx5IGluIHRoZSBicm93c2VyOiBub3RoaW5nIGlzIHVwbG9hZGVkIG9yIHN0b3JlZC4iIiIKICAgIF9oID0gX1BIT1RPX0hUTUwKICAgIGZvciBfaywgX3YgaW4gX1BIT1RPX1NUUklOR1MuaXRlbXMoKToKICAgICAgICBfaCA9IF9oLnJlcGxhY2UoIl9fJXNfXyIgJSBfay51cHBlcigpLCBfaHRtbGxpYi5lc2NhcGUoX3YpKQogICAgIyAzLjUuMzg3OiB0aGUgcGFnZSB3YXMgYSBiYXJlIHRvb2wgd2l0aCBubyBicmFuZCBhbmQgbm8gd2F5IGJhY2sgdG8gdGhlIHNpdGUuCiAgICBfaCA9IF9oLnJlcGxhY2UoIjwvaGVhZD4iLCBfcGhvdG9faGVhZCgpICsgIjwvaGVhZD4iLCAxKQogICAgX2ggPSBfaC5yZXBsYWNlKCI8bWFpbj4iLCAiPG1haW4+IiArIF9waG90b19uYXYoKSwgMSkKICAgIF9oID0gX2gucmVwbGFjZSgiPC9tYWluPiIsIF9waG90b19mb290KCkgKyAiPC9tYWluPiIsIDEpCiAgICByZXR1cm4gSFRNTFJlc3BvbnNlKF9oLCBoZWFkZXJzPXsiY2FjaGUtY29udHJvbCI6ICJuby1zdG9yZSwgbWF4LWFnZT0wIn0pCg=="
).decode("utf-8")
sub(old_photo, new_photo, "photo_tool_page")

# a way back, as the house .back pill (44px, pill radius, brand2 on a faint purple), on the
# right of the card. It sits in the card's empty corner, so it adds no height: the page is
# 868px tall at 390 before and after.
sub('<section class="card">\n    <div class="mark">',
    '<section class="card">\n    <a href="/" style="position:absolute;top:12px;right:12px;'
    'display:inline-flex;align-items:center;min-height:44px;padding:0 12px;border-radius:999px;'
    'border:1px solid rgba(255,255,255,.10);background:rgba(124,92,255,.08);color:#b6a6f2;'
    'font-size:12px;font-weight:600;text-decoration:none">\u0631\u062c\u0648\u0639 '
    '\u0644\u0644\u0645\u062d\u0627\u062f\u062b\u0629</a>\n    <div class="mark">',
    "login back link")

sub('<div class="mark"><img src="data:image/png;base64,',
    '<a class="mark" href="/" aria-label="OMEGA AI" style="display:block">'
    '<img src="data:image/png;base64,',
    "login mark open")

sub('alt="OMEGA AI"></div>', 'alt="OMEGA AI"></a>', "login mark close")

sub('''    _btn = (''', '''    _why_map = {"/leakwatch": "\u0641\u062d\u0635 \u0627\u0644\u0645\u0633\u062a\u0648\u062f\u0639\u0627\u062a",
                "/codeaudit": "\u0641\u062d\u0635 \u0627\u0644\u0643\u0648\u062f",
                "/monitor": "\u0645\u062a\u0627\u0628\u0639\u0629 \u0627\u0644\u0635\u0641\u062d\u0627\u062a",
                "/vault": "\u0627\u0644\u062e\u0632\u0646\u0629",
                "/orders": "\u0637\u0644\u0628\u0627\u062a\u0643",
                "/prompt-lab": "\u0645\u0639\u0645\u0644 \u0627\u0644\u0623\u0648\u0627\u0645\u0631",
                "/knowledge": "\u0645\u062d\u0631\u0643 \u0627\u0644\u0645\u0639\u0631\u0641\u0629",
                "/brief": "\u0628\u0631\u064a\u0641 \u0627\u0644\u0645\u0634\u0631\u0648\u0639",
                "/photo-tool": "\u0634\u064a\u0644 \u0627\u0644\u062e\u0644\u0641\u064a\u0629"}
    _why = _why_map.get(_nx_q, "")
    _btn = (''', "login why map")

sub('""".replace("@BTN@", _AUTH_LOGIN_FORM + _AUTH_OR + _btn)',
    '''""".replace("@BTN@", _AUTH_LOGIN_FORM + _AUTH_OR + _btn)
    if _why:
        _body = _body.replace(
            '<p class="sub">\u0633\u062c\u0651\u0644 \u062f\u062e\u0648\u0644\u0643 \u0623\u0648 \u0627\u0639\u0645\u0644 \u062d\u0633\u0627\u0628 \u062c\u062f\u064a\u062f \u0639\u0634\u0627\u0646 \u062a\u0634\u0648\u0641 \u0645\u062d\u0627\u062f\u062b\u0627\u062a\u0643 \u0648\u0637\u0644\u0628\u0627\u062a\u0643.</p>',
            '<p class="sub">\u0633\u062c\u0651\u0644 \u062f\u062e\u0648\u0644\u0643 \u0639\u0634\u0627\u0646 \u062a\u0641\u062a\u062d ' + _html_escape(_why)
            + '\u060c \u0623\u0648 \u0627\u0639\u0645\u0644 \u062d\u0633\u0627\u0628 \u062c\u062f\u064a\u062f.</p>')''', "login why text")

io.open(P, "w", encoding="utf-8").write(s)
print("tools_387: %d edits applied" % n)
