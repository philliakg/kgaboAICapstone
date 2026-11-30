import time
import json
import requests
from bs4 import BeautifulSoup


def get_page(url):
    try:
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (ZAIO student RAG project)"}, timeout=20)
        if response.status_code != 200:
            print("ERROR: got status " + str(response.status_code) + " for " + url)
            return None
        if "text/html" not in response.headers.get("content-type", ""):
            return None
        return response.text
    except:
        print("ERROR: could not download " + url)
        return None


def clean_html(html):
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup.find_all(["script", "style", "noscript", "svg", "iframe", "form"]):
        tag.decompose()

    main = soup.find("main")
    if main != None:
        for tag in main.find_all("nav"):
            tag.decompose()
        content = main
    else:
        for tag in soup.find_all(["header", "nav", "footer", "aside"]):
            tag.decompose()
        content = soup.body
        if content == None:
            content = soup

    text = content.get_text(separator="\n")

    lines = text.split("\n")
    clean_lines = []
    for line in lines:
        line = line.strip()
        line = line.replace("⁠", "")
        if line != "":
            clean_lines.append(line)
    clean_text = "\n".join(clean_lines)
    return clean_text


def get_title(html):
    soup = BeautifulSoup(html, "html.parser")
    if soup.title != None:
        return soup.title.get_text().strip()
    return ""


def get_links(html, current_url):
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for a in soup.find_all("a"):
        href = a.get("href")
        if href == None:
            continue
        if href.startswith("/"):
            href = "https://www.zaio.io" + href
        if href.startswith("https://www.zaio.io") == False:
            continue
        if "#" in href:
            href = href.split("#")[0]
        if "?" in href:
            href = href.split("?")[0]
        if href.endswith("/"):
            href = href[:-1]
        if href not in links:
            links.append(href)
    return links


def is_allowed(url):

    if "/admin" in url or "/api" in url or "/app-next-steps" in url or "/go/" in url:
        return False
    if "/_next/" in url:
        return False
    if url.endswith(".png") or url.endswith(".jpg") or url.endswith(".svg") or url.endswith(".pdf") or url.endswith(".css") or url.endswith(".js") or url.endswith(".woff2"):
        return False
    return True


def crawl_website(start_url="https://www.zaio.io", max_pages=40):
    to_visit = [start_url]
    visited = []
    pages = []

    while len(to_visit) > 0 and len(pages) < max_pages:
        url = to_visit.pop(0)
        if url in visited:
            continue
        visited.append(url)
        if is_allowed(url) == False:
            continue

        print("Crawling (" + str(len(pages) + 1) + "/" + str(max_pages) + "): " + url)
        html = get_page(url)
        if html == None:
            continue

        text = clean_html(html)
        title = get_title(html)
        if len(text) > 50:
            pages.append({"url": url, "title": title, "text": text})

        for link in get_links(html, url):
            if link not in visited and link not in to_visit:
                to_visit.append(link)

        time.sleep(1)

    return pages


def save_pages(pages, path):
    f = open(path, "w", encoding="utf-8")
    json.dump(pages, f, indent=2, ensure_ascii=False)
    f.close()


if __name__ == "__main__":
    pages = crawl_website()
    save_pages(pages, "data/website_pages.json")
    print("Done! Saved " + str(len(pages)) + " pages to data/website_pages.json")
