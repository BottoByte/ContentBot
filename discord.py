"""
Discord webhook transport with multi-channel routing and file attachment support.
"""

import json
import os
import uuid
import urllib.error
import urllib.request
from common import _find_sets

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

USER_AGENT = "DiscordBot (https://github.com/YOUR_USERNAME/YOUR_REPOSITORY, 1.0)"

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _resolve_targets(target: str | None, config) -> list[tuple[str, str]]:
    """Return [(name, url), ...] for the requested target(s), skipping unset env vars."""
    if target is not None:
        if target not in config.DISCORD_WEBHOOKS:
            raise ValueError(f"Unknown webhook target: {target!r}")
        url = config.DISCORD_WEBHOOKS[target]
        return [(target, url)] if url else []

    return [(name, url) for name, url in config.DISCORD_WEBHOOKS.items() if url]

def _build_multipart(fields: dict, filename: str, file_bytes: bytes,
                     content_type: str = "application/json") -> tuple[str, bytes]:
    """Encode `fields` + one file as multipart/form-data per Discord's spec."""
    boundary = f"----DiscordBoundary{uuid.uuid4().hex}"
    parts: list[bytes] = []

    for name, value in fields.items():
        parts.append(f"--{boundary}\r\n".encode())
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        parts.append(value.encode("utf-8"))
        parts.append(b"\r\n")

    parts.append(f"--{boundary}\r\n".encode())
    parts.append(
        f'Content-Disposition: form-data; name="files[0]"; filename="{filename}"\r\n'.encode()
    )
    parts.append(f"Content-Type: {content_type}\r\n\r\n".encode())
    parts.append(file_bytes)
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())

    return boundary, b"".join(parts)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def discord_request(config,
                    payload: dict, target: str | None = None,
                    file_bytes: bytes | None = None,
                    filename: str = "data.json",
                    ) -> None:
    """
    POST `payload` to one or all configured Discord webhooks.

    - `target`: webhook name ("reddit" / "youtube"); None broadcasts to all configured.
    - `file_bytes` / `filename`: optional attachment. Use `discord_send_file()`
      rather than calling this directly with file args.

    Raises only if *every* targeted webhook fails, so one dead channel
    doesn't starve the others.
    """
    urls = _resolve_targets(target, config)
    if not urls:
        raise ValueError(
            "No Discord webhook URLs configured. "
            "Set DISCORD_WEBHOOK_REDDIT and/or DISCORD_WEBHOOK_YOUTUBE."
        )
        
    if file_bytes is not None:
        boundary, body = _build_multipart(
            {"payload_json": json.dumps(payload)},
            filename=filename,
            file_bytes=file_bytes,
        )
        content_type = f"multipart/form-data; boundary={boundary}"
        timeout = 60
    else:
        body = json.dumps(payload).encode("utf-8")
        content_type = "application/json"
        timeout = 30

    headers = {"Content-Type": content_type, "User-Agent": USER_AGENT}
    
    failures: list[str] = []
    for name, url in urls:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                print(f"✅ [{name}] HTTP {resp.status}")
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")
            print(f"❌ [{name}] HTTP {e.code}: {error_body[:2000]}")
            failures.append(name)
        except urllib.error.URLError as e:
            print(f"❌ [{name}] connection error: {e.reason}")
            failures.append(name)
    
    if len(failures) == len(urls):
        raise RuntimeError(f"All Discord webhooks failed: {failures}")
    if failures:
        print(f"⚠️  Delivered to {len(urls) - len(failures)}/{len(urls)}; failed: {failures}")
        
def discord_send_file(  config,
                        payload: dict, filename: str, data,
                        target: str | None = None) -> None:
    """Attach `data` (JSON-serialized) as `filename`, with `payload` as the message body."""
    file_bytes = json.dumps(data, indent=2, default=str).encode("utf-8")
    discord_request(config, payload, target=target, file_bytes=file_bytes, filename=filename)

def test_discord_connection(config) -> bool:
    """Smoke-test every configured webhook independently. Returns True on all-OK."""
    print("\n🚀 Testing Discord connection...")

    payload = {"content": "✅ Feed Finder is connected and running!"}
    
    configured = [name for name, url in config.DISCORD_WEBHOOKS.items() if url]
    missing    = [name for name, url in config.DISCORD_WEBHOOKS.items() if not url]
    
    if missing:
        print(f"⚠️  Skipping (env var not set): {', '.join(missing)}")
    if not configured:
        print("❌ No webhooks configured at all.")
        return False
    
    for bad in _find_sets(payload):
        print(f"🐛 set found in payload: {bad}")
    
    failures = 0
    for name in configured:
        try:
            print(f"→ Testing {name}...")
            discord_request(config, payload, target=name)
        except Exception as e:
            failures += 1
            print(f"❌ {name} failed: {e}")
            
    if failures:
        print(f"\n⚠️  {failures}/{len(configured)} webhook(s) failed.")
        return False
    
    print(f"\n✅ All {len(configured)} webhook(s) OK.")
    return True
