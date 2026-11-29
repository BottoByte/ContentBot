import json
import urllib.request


def get_json(url: str, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "ViralScanner/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def add_result(results, title, url, source, metrics):
    if any(r["url"] == url for r in results):
        return
    results.append({
        "title": title, 
        "url": url, 
        "source": source, 
        "metrics": metrics
    })
    
def _find_sets(obj, path="$"):
    """Yield paths of any sets inside obj."""
    if isinstance(obj, set):
        yield f"{path} = {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _find_sets(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            yield from _find_sets(v, f"{path}[{i}]")