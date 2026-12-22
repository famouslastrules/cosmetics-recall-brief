"""Send through Brevo: create the campaign, then release it."""
import json, urllib.request


def call(base, path, key, body=None):
    req = urllib.request.Request(base + path, method="POST", data=json.dumps(body or {}).encode(),
                                 headers={"api-key": key, "content-type": "application/json", "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}


def send(cfg, key, subject, html, name, base="https://api.brevo.com/v3"):
    c = call(base, "/emailCampaigns", key, {
        "name": name, "subject": subject, "htmlContent": html,
        "sender": {"name": cfg["sender_name"], "email": cfg["sender_email"]},
        "recipients": {"listIds": [cfg["brevo_list_id"]]}})
    call(base, f"/emailCampaigns/{c['id']}/sendNow", key)
    return c["id"]
