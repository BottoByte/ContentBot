import json
import urllib.request


def get_json(url: str, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "ViralScanner/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def add_result(results, title, url, source, metrics):
    results.append({
        "title": title, 
        "url": url, 
        "source": source, 
        "metrics": metrics
    })