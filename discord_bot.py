import argparse
import json
import math
import os
import re
import sys
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


ROOT = Path(__file__).resolve().parent
WEBHOOK_KEY = "DISCORD_WEBHOOK_URL"
USER_AGENT = "cnc-discord-notifier/1.0 (https://github.com/Lunalumen/cnc-2026-lja)"
LICENSE_URLS = {
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
}


def required_text(record, key):
    value = record.get(key) if isinstance(record, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"collected.json의 {key} 항목이 비어 있거나 형식이 잘못됐습니다.")
    return value


def link(label, url):
    parsed = urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc or re.search(r"[\s<>]", url):
        raise ValueError("collected.json에 올바르지 않은 출처 또는 원문 링크가 있습니다.")
    return f"[{label}](<{url}>)"


def build_payload(data):
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list) or len(items) != 5:
        raise ValueError("collected.json에 항목이 정확히 5건 있어야 합니다.")
    title = required_text(data, "title")
    source = required_text(data, "source_name")
    attribution = "출처 " + link(source, required_text(data, "source_url"))
    if "license" not in data:
        raise ValueError("collected.json에 license 항목이 없습니다.")
    license_name = data["license"]
    if license_name is not None:
        if not isinstance(license_name, str) or license_name not in LICENSE_URLS:
            raise ValueError("collected.json의 라이선스 링크를 확인할 수 없습니다.")
        attribution += "\n데이터 가공 · " + link(license_name, LICENSE_URLS[license_name])

    fields = [
        {
            "name": required_text(item, "title"),
            "value": required_text(item, "detail") + "\n" + link("원문", required_text(item, "url")),
            "inline": False,
        }
        for item in items
    ]
    # 다섯 번째 필드 아래에 출처를 붙여 링크를 클릭할 수 있게 한다.
    fields[-1]["value"] += "\n\n" + attribution
    payload = {"embeds": [{"title": title, "fields": fields}], "allowed_mentions": {"parse": []}}
    if len(payload["embeds"]) != 1 or len(fields) != len(items):
        raise ValueError("전송할 Embed 또는 필드 수가 수집 결과와 일치하지 않습니다.")
    if not fields[-1]["value"].endswith(attribution):
        raise ValueError("출처 또는 라이선스 표시가 전송 내용에서 누락됐습니다.")
    if len(title) > 256 or any(len(f["name"]) > 256 or len(f["value"]) > 1024 for f in fields):
        raise ValueError("Discord의 제목 또는 필드 글자 수 제한을 초과했습니다.")
    if len(title) + sum(len(f["name"]) + len(f["value"]) for f in fields) > 6000:
        raise ValueError("Discord의 Embed 전체 글자 수 제한을 초과했습니다.")
    return payload


def load_webhook():
    # .env가 없는 경우에만 실행 환경의 값을 사용한다.
    env_path = ROOT / ".env"
    try:
        lines = env_path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return os.environ.get(WEBHOOK_KEY, "").strip()

    value = ""
    for line in lines:
        match = re.fullmatch(r"\s*(?:export\s+)?DISCORD_WEBHOOK_URL\s*=\s*(.*)", line)
        if match:
            value = match[1].strip()
            if value.startswith(("'", '"')):
                quoted = re.fullmatch(r"""(['"])(.*?)\1\s*(?:#.*)?""", value)
                value = quoted[2].strip() if quoted else ""
            else:
                value = value.split("#", 1)[0].strip()
    return value


def webhook_endpoint(value):
    parsed = urlsplit(value)
    hosts = {"discord.com", "discordapp.com", "canary.discord.com", "ptb.discord.com"}
    if (parsed.scheme != "https" or parsed.netloc.lower() not in hosts or parsed.fragment
            or not re.fullmatch(r"/api(?:/v[0-9]+)?/webhooks/[0-9]+/[A-Za-z0-9_-]+/?", parsed.path)
            or re.search(r"\s", value)):
        raise ValueError("Discord Webhook 주소 형식이 올바르지 않습니다.")
    # 서버의 메시지 저장 확인을 요청하고 기존 스레드 옵션은 유지한다.
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["wait"] = "true"
    return parsed._replace(query=urlencode(query)).geturl()


class NoRedirect(HTTPRedirectHandler):
    # 리디렉션으로 Webhook 주소나 메시지를 다른 곳에 재전송하지 않는다.
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def retry_delay(error):
    value = error.headers.get("Retry-After") if error.headers else None
    if value is None:
        try:
            body = json.loads(error.read(8192))
            value = body.get("retry_after") if isinstance(body, dict) else None
        except (OSError, HTTPException, UnicodeError, ValueError):
            return None
    try:
        seconds = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return math.ceil(seconds) if math.isfinite(seconds) and seconds >= 0 else None


def send(payload, webhook):
    try:
        endpoint = webhook_endpoint(webhook)
    except ValueError:
        print("전송 중단 · DISCORD_WEBHOOK_URL의 Discord Webhook 주소 형식을 확인하세요.", file=sys.stderr)
        return 1

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            status = response.status
    except HTTPError as error:
        with error:
            status = error.code
            if status in {401, 404}:
                message = f"전송 실패 · HTTP {status}. 새 Webhook을 만들고 설정을 갱신하세요."
            elif status == 429:
                delay = retry_delay(error)
                wait = f"{delay}초 이상 기다리세요." if delay is not None else "대기 시간을 확인할 수 없습니다."
                message = f"전송 실패 · HTTP 429. {wait} 자동 재전송하지 않습니다."
            else:
                message = f"전송 실패 또는 상태 미확인 · HTTP {status}. 자동 재전송하지 않습니다."
        print(message, file=sys.stderr)
        return 1
    except (OSError, HTTPException, ValueError):
        # 예외에 주소가 포함될 수 있어 상태만 안내한다.
        print("전송 상태 미확인 · 네트워크 오류 또는 응답 시간 초과. 자동 재전송하지 않습니다.", file=sys.stderr)
        return 1

    if status not in {200, 204}:
        print(f"전송 상태 미확인 · HTTP {status}. 자동 재전송하지 않습니다.", file=sys.stderr)
        return 1
    print(f"Discord 요청 성공 · HTTP {status}. 채널에서 항목 5개가 모두 보이는지 확인해 주세요.")
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="수집 결과를 Discord Webhook 메시지로 구성합니다.")
    parser.add_argument("--send", action="store_true", help="미리보기 대신 Discord로 한 번 전송")
    args = parser.parse_args()

    try:
        data = json.loads((ROOT / "collected.json").read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError):
        print("준비 실패 · collected.json을 읽을 수 없거나 JSON 형식이 잘못됐습니다.", file=sys.stderr)
        return 1
    try:
        payload = build_payload(data)
    except ValueError as error:
        # 입력값을 포함할 수 있는 URL 파서 오류는 그대로 출력하지 않는다.
        message = error.args[0]
        if not message.startswith(("collected.json", "전송할", "출처 또는", "Discord의")):
            message = "collected.json의 링크 또는 필드 형식을 확인하세요."
        print(f"메시지 구성 실패 · {message}", file=sys.stderr)
        return 1

    if not args.send:
        print("미리보기 · Embed 1개, 항목 필드 5개")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    try:
        webhook = load_webhook()
    except (OSError, UnicodeError):
        print("전송 중단 · .env를 읽을 수 없습니다. 파일 형식과 권한을 확인하세요.", file=sys.stderr)
        return 1
    if not webhook:
        print("전송 중단 · .env에 DISCORD_WEBHOOK_URL을 설정하세요.", file=sys.stderr)
        return 1
    return send(payload, webhook)


if __name__ == "__main__":
    raise SystemExit(main())
