"""
One-time YouTube setup: gets the refresh token that lets Unscroll upload Shorts.

1. In Google Cloud Console: create a project, enable "YouTube Data API v3",
   create an OAuth client of type "Desktop app", and copy its ID and secret.
2. Run:  python scripts/youtube_auth.py YOUR_CLIENT_ID YOUR_CLIENT_SECRET
3. Sign in with the Google account that owns your YouTube channel.
4. Put the three values it prints into .env and into GitHub Secrets
   (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN).
"""
import http.server
import json
import sys
import urllib.parse
import urllib.request
import webbrowser

cid, secret = sys.argv[1], sys.argv[2]
redirect = "http://localhost:8765"
url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
    "client_id": cid, "redirect_uri": redirect, "response_type": "code",
    "scope": "https://www.googleapis.com/auth/youtube.upload", "access_type": "offline", "prompt": "consent"})
code = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        code["c"] = q.get("code", [""])[0]
        self.send_response(200); self.end_headers()
        self.wfile.write(b"Done. You can close this tab and go back to the terminal.")

    def log_message(self, *a):
        pass


print("Opening your browser to sign in to YouTube...\n" + url)
webbrowser.open(url)
http.server.HTTPServer(("localhost", 8765), H).handle_request()
data = urllib.parse.urlencode({"code": code["c"], "client_id": cid, "client_secret": secret,
                               "redirect_uri": redirect, "grant_type": "authorization_code"}).encode()
tok = json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data))
print(f"\nYT_CLIENT_ID={cid}\nYT_CLIENT_SECRET={secret}\nYT_REFRESH_TOKEN={tok['refresh_token']}")
