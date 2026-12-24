"""Save the newest official Helldivers 2 posts from Steam into news.js.

Steam does not let web pages read its feed, so a GitHub job runs this instead.
Post text is escaped; only a short list of formatting tags is turned into HTML.
"""
import html
import json
import re
import sys
import urllib.request

FEED = ("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
        "?appid=553850&count=8&feeds=steam_community_announcements")
IMAGES = "https://clan.akamai.steamstatic.com/images/"
OUT = "news.js"
TAGS = {"p": "p", "b": "b", "i": "i", "u": "u", "h1": "h4", "h2": "h4", "h3": "h5",
        "list": "ul", "olist": "ol", "*": "li", "url": "a"}
BLOCK = r"</?(?:p|h4|h5|ul|ol|li)>|<img [^>]*>"
TOKEN = re.compile(r"\[(/?)(p|b|i|u|h[1-3]|list|olist|\*|url|img)((?:=|\s)[^\]]*)?\]", re.I)


def attr(raw, name=""):
    m = re.search(name + r"=\s*(?:\"([^\"]*)\"|([^\s\"]+))", raw or "")
    return (m.group(1) or m.group(2) or "").strip() if m else ""


def text(raw):
    return html.escape(raw.replace("\\[", "[").replace("\\]", "]"))


def image(src):
    src = src.strip().replace("{STEAM_CLAN_IMAGE}/", IMAGES)
    if not re.fullmatch(re.escape(IMAGES) + r"[\w/.-]+", src):
        return ""
    return f'<img src="{src}" alt="" loading="lazy">'


def to_html(src):
    out, stack, pos = [], [], 0

    def close(tag):
        while stack:
            top = stack.pop()
            out.append(f"</{TAGS[top]}>")
            if top == tag:
                return

    while m := TOKEN.search(src, pos):
        out.append(text(src[pos:m.start()]).replace("\n", "<br>"))
        pos, ending, tag, raw = m.end(), m.group(1), m.group(2).lower(), m.group(3)
        if tag == "img":
            if not ending:
                link = attr(raw, "src")
                end = src.lower().find("[/img]", pos)
                if end >= 0:
                    link = link or src[pos:end]
                    pos = end + 6
                out.append(image(link))
        elif ending:
            if tag in stack:
                close(tag)
        else:
            if tag == "*":
                for open_tag in reversed(stack):
                    if open_tag in ("list", "olist"):
                        break
                    if open_tag == "*":
                        close("*")
                        break
            if tag == "url":
                link = attr(raw)
                safe = re.match(r"https?://", link, re.I)
                href = f' href="{html.escape(link)}"' if safe else ""
                out.append(f'<a{href} target="_blank" rel="noopener noreferrer">')
            else:
                out.append(f"<{TAGS[tag]}>")
            stack.append(tag)
    out.append(text(src[pos:]).replace("\n", "<br>"))
    while stack:
        out.append(f"</{TAGS[stack.pop()]}>")
    done = re.sub(r"<(p|b|h4|h5)>(?:\s|<br>)*</\1>", " ", "".join(out))
    # Blocks and pictures already start on a new line
    done = re.sub(rf"(?:\s|<br>)*({BLOCK})(?:\s|<br>)*", r"\1", done)
    return re.sub(r"<br>(?:\s*<br>)+", "<br><br>", done)


def excerpt(body):
    plain = html.unescape(re.sub(r"<[^>]+>", " ", body))
    plain = re.sub(r"\s+", " ", plain).strip()
    return plain if len(plain) <= 130 else plain[:130].rsplit(" ", 1)[0] + "…"


def main():
    with urllib.request.urlopen(FEED, timeout=30) as reply:
        items = json.load(reply)["appnews"]["newsitems"]
    posts = []
    for item in items:
        body = to_html(item["contents"])
        posts.append({"id": str(item["gid"]), "d": int(item["date"]), "t": item["title"],
                      "u": item["url"], "x": excerpt(body), "h": body})
    if not posts:
        sys.exit("Steam returned no posts; keeping the current news.js")
    posts.sort(key=lambda p: p["d"], reverse=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("// Official Helldivers 2 posts from Steam. Written by tools/fetch_news.py; do not edit.\n")
        f.write("window.HD2_NEWS=" + json.dumps(posts, separators=(",", ":")) + ";\n")
    print(len(posts), "posts, newest:", posts[0]["t"])


if __name__ == "__main__":
    main()
