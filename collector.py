import json
import re
import sys
import time
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser


ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
ORIGIN = "https://ko.wikipedia.org"
SOURCE = ORIGIN + "/wiki/" + quote("2026년_한국시리즈")
ROBOTS = ORIGIN + "/robots.txt"
USER_AGENT = "cnc-collector/1.0 (https://github.com/Lunalumen/cnc-2026-lja)"
COLUMNS = ("일시", "경기", "원정팀(선공)", "스코어", "홈팀(후공)", "개최 구장")


class NoRedirect(HTTPRedirectHandler):
    # 지정한 주소에서 다른 주소로 넘어가는 추가 요청을 막는다.
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def cached_get(url, path):
    if path.is_file():
        return path.read_bytes()

    request = Request(url, headers={"User-Agent": USER_AGENT})
    opener = build_opener(NoRedirect())
    for attempt in range(2):
        try:
            with opener.open(request, timeout=20) as response:
                body = response.read()
        except HTTPError as error:
            with error:
                retry_after = error.headers.get("Retry-After")
                if error.code != 429 or attempt or not retry_after:
                    raise
                try:
                    seconds = int(retry_after)
                except ValueError:
                    try:
                        retry_at = parsedate_to_datetime(retry_after)
                        seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
                    except (ValueError, TypeError, OverflowError) as invalid:
                        raise ValueError("HTTP 429의 Retry-After를 읽을 수 없습니다.") from invalid
            print(f"HTTP 429. {max(0, seconds):g}초 후 한 번 재시도합니다.", file=sys.stderr)
            time.sleep(max(0, seconds))
            continue

        path.parent.mkdir(exist_ok=True)
        path.write_bytes(body)
        return body


class SummaryParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_section = False
        self.depth = 0
        self.tables = []
        self.anchors = set()
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.anchors.add(attrs["id"])
        if tag == "h2":
            self.in_section = attrs.get("id") == "경기_기록"
        if not self.in_section:
            return
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.tables.append([])
        if self.depth != 1:
            return
        if tag == "tr":
            self.row = []
            self.tables[-1].append(self.row)
        if tag in {"th", "td"} and self.row is not None:
            # 링크와 굵은 글씨는 내부의 표시 텍스트만 모은다.
            self.cell = []
            self.row.append((self.cell, int(attrs.get("rowspan", 1)), int(attrs.get("colspan", 1))))

    def handle_endtag(self, tag):
        if self.depth == 1:
            if tag in {"th", "td"}:
                self.cell = None
            if tag == "tr":
                self.row = None
        if tag == "table" and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.depth == 1 and self.cell is not None:
            self.cell.append(data)


def expand_rows(table):
    # 세로로 합쳐진 구장 셀을 다음 행의 같은 열에도 채운다.
    spans = {}
    for row in table:
        values = {column: value for column, (value, _) in spans.items()}
        spans = {column: (value, left - 1) for column, (value, left) in spans.items() if left > 1}
        column = 0
        for parts, rowspan, colspan in row:
            while column in values:
                column += 1
            value = " ".join("".join(parts).split())
            for position in range(column, column + colspan):
                values[position] = value
                if rowspan > 1:
                    spans[position] = (value, rowspan - 1)
            column += colspan
        yield [values.get(index, "") for index in range(max(values, default=-1) + 1)]


def collect_items(html):
    parser = SummaryParser()
    parser.feed(html)
    parser.close()
    for table in parser.tables:
        rows = iter(expand_rows(table))
        header = next(rows, [])
        if all(column in header for column in COLUMNS):
            break
    else:
        raise ValueError("‘경기 기록’ 절에서 필수 열을 갖춘 요약 표를 찾지 못했습니다.")

    items = {}
    for row in rows:
        fields = dict(zip(header, row))
        game = fields.get("경기", "")
        if not re.fullmatch(r"[1-5]차전", game):
            continue
        if game in items or game not in parser.anchors:
            raise ValueError(f"{game} 행이 중복되었거나 원문 링크의 위치가 없습니다.")
        day = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일(?:\s*\([^)]*\))?", fields.get("일시", ""))
        score = re.fullmatch(r"([0-9]+)\s*[-–−:]\s*([0-9]+)", fields.get("스코어", ""))
        away = fields.get("원정팀(선공)", "")
        home = fields.get("홈팀(후공)", "")
        stadium = fields.get("개최 구장", "")
        if not (day and score and away and home and stadium):
            raise ValueError(f"{game}에서 날짜, 팀, 점수 또는 구장을 읽을 수 없습니다.")
        date_kst = date(2026, *map(int, day.groups())).isoformat()
        away_score, home_score = map(int, score.groups())
        result = "무승부"
        if away_score != home_score:
            winner = away if away_score > home_score else home
            result = f"승리 팀 {winner}"
        items[game] = {
            "title": f"{away} {away_score} : {home_score} {home}",
            "detail": f"{date_kst} · 2026 KBO 한국시리즈 {game} · {result} · {stadium}",
            "url": f"{SOURCE}#{game}",
            "date_kst": date_kst,
        }
    if len(items) != 5:
        raise ValueError(f"한국시리즈 1~5차전 중 {len(items)}건만 읽었습니다.")
    return sorted(items.values(), key=lambda item: item["date_kst"], reverse=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    html_path = CACHE / "kbo-2026.html"
    try:
        # 이미 가져온 원본은 그대로 사용한다. 새 요청 전에 robots.txt를 확인한다.
        if not html_path.is_file():
            robots = RobotFileParser()
            rules = cached_get(ROBOTS, CACHE / "kbo-robots.txt").decode("utf-8-sig")
            robots.parse(rules.splitlines())
            if not robots.can_fetch(USER_AGENT, SOURCE):
                raise ValueError("robots.txt 규칙에 따라 지정 문서를 요청할 수 없습니다.")
        html = cached_get(SOURCE, html_path).decode("utf-8")
        items = collect_items(html)
        collected_at = datetime.fromtimestamp(html_path.stat().st_mtime, timezone.utc)
        result = {
            "source_id": "kbo",
            "title": "KBO 최근 경기 결과",
            "source_name": "한국어 위키백과",
            "source_url": SOURCE,
            "license": "CC BY-SA 4.0",
            "collected_at": collected_at.isoformat(timespec="seconds"),
            "items": items,
        }
        output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        temporary = CACHE / "kbo-collected.tmp"
        temporary.write_text(output, encoding="utf-8")
        temporary.replace(ROOT / "collected.json")
    except (OSError, URLError, ValueError) as error:
        print(f"수집 중단 — {error}", file=sys.stderr)
        return 1
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
