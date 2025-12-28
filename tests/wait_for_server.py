import argparse
import time
import urllib.request
from urllib.error import URLError


def wait_for(url: str, timeout: int) -> None:
    start = time.time()
    while True:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except URLError:
            pass
        if time.time() - start > timeout:
            raise RuntimeError(f"Server did not become ready within {timeout}s: {url}")
        time.sleep(0.5)


def main() -> None:
    parser = argparse.ArgumentParser(description="Wait for server readiness")
    parser.add_argument("--url", default="http://127.0.0.1:8000/")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()
    wait_for(args.url, args.timeout)
    print("Server is ready.")


if __name__ == "__main__":
    main()
