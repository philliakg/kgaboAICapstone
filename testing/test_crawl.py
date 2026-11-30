import src.crawl as crawl


FAKE_PAGE = """
<html>
<head><title>Fullstack AI Engineer | Zaio</title><style>body {color: red}</style></head>
<body>
  <header><a href="/">Home</a> Student login</header>
  <nav><a href="/programmes">Programmes</a></nav>
  <main>
    <nav>Home / Schools / Fullstack AI Engineer</nav>
    <h1>Fullstack AI Engineer</h1>
    <p>A seven-month bootcamp.</p>
    <script>console.log("hello")</script>
    <a href="/programmes/data-science-bootcamp">Data Science</a>
    <a href="https://www.zaio.io/contact/">Contact</a>
    <a href="https://www.zaio.io/intakes#2027">Intakes</a>
    <a href="/blog?tag=student-stories">Stories</a>
    <a href="https://www.facebook.com/zaiotechnology/">Facebook</a>
    <a href="mailto:hello@zaio.io">Email</a>
  </main>
  <footer>Copyright Zaio. All rights reserved.</footer>
</body>
</html>
"""

PAGE_WITHOUT_MAIN = """
<html><body>
  <header>Top menu</header>
  <nav>Menu links</nav>
  <div><p>Contact us on 021 300 6808</p></div>
  <footer>Footer text</footer>
</body></html>
"""


def test_clean_html_keeps_main_content():
    text = crawl.clean_html(FAKE_PAGE)
    assert "Fullstack AI Engineer" in text
    assert "A seven-month bootcamp." in text


def test_clean_html_removes_header_nav_footer():
    text = crawl.clean_html(FAKE_PAGE)
    assert "Student login" not in text
    assert "Programmes" not in text
    assert "All rights reserved" not in text
    assert "Home / Schools" not in text


def test_clean_html_removes_scripts_and_styles():
    text = crawl.clean_html(FAKE_PAGE)
    assert "console.log" not in text
    assert "color: red" not in text


def test_clean_html_without_main_tag():
    text = crawl.clean_html(PAGE_WITHOUT_MAIN)
    assert "Contact us on 021 300 6808" in text
    assert "Top menu" not in text
    assert "Menu links" not in text
    assert "Footer text" not in text


def test_clean_html_has_no_empty_lines():
    text = crawl.clean_html(FAKE_PAGE)
    for line in text.split("\n"):
        assert line.strip() != ""


def test_get_title():
    assert crawl.get_title(FAKE_PAGE) == "Fullstack AI Engineer | Zaio"


def test_get_links_only_zaio_pages():
    links = crawl.get_links(FAKE_PAGE, "https://www.zaio.io")
    assert "https://www.zaio.io/programmes/data-science-bootcamp" in links
    for link in links:
        assert link.startswith("https://www.zaio.io")


def test_get_links_cleans_urls():
    links = crawl.get_links(FAKE_PAGE, "https://www.zaio.io")
    assert "https://www.zaio.io/contact" in links
    assert "https://www.zaio.io/intakes" in links
    assert "https://www.zaio.io/blog" in links
    assert len(links) == len(set(links))


def test_is_allowed():
    assert crawl.is_allowed("https://www.zaio.io/programmes") == True
    assert crawl.is_allowed("https://www.zaio.io/admin") == False
    assert crawl.is_allowed("https://www.zaio.io/api/something") == False
    assert crawl.is_allowed("https://www.zaio.io/go/apply") == False
    assert crawl.is_allowed("https://www.zaio.io/icon.png") == False
    assert crawl.is_allowed("https://www.zaio.io/prospectus.pdf") == False


def test_crawl_website_follows_links(monkeypatch):
    fake_site = {
        "https://www.zaio.io": "<html><head><title>Home</title></head><body><main><p>Welcome to Zaio, a tech school that teaches coding and business online.</p><a href='/about'>About</a><a href='/contact'>Contact</a></main></body></html>",
        "https://www.zaio.io/about": "<html><head><title>About</title></head><body><main><p>Zaio was started to teach people in South Africa how to code.</p><a href='/'>Home</a></main></body></html>",
        "https://www.zaio.io/contact": "<html><head><title>Contact</title></head><body><main><p>Phone us on 021 300 6808 or email us at hello@zaio.io.</p></main></body></html>",
    }
    monkeypatch.setattr(crawl, "get_page", lambda url: fake_site.get(url))
    monkeypatch.setattr(crawl.time, "sleep", lambda seconds: None)
    pages = crawl.crawl_website("https://www.zaio.io", 10)
    urls = []
    for p in pages:
        urls.append(p["url"])
    assert urls == ["https://www.zaio.io", "https://www.zaio.io/about", "https://www.zaio.io/contact"]
    assert pages[1]["title"] == "About"


def test_crawl_website_stops_at_max_pages(monkeypatch):
    def fake_get_page(url):
        links = ""
        for i in range(5):
            links = links + "<a href='" + url + "/" + str(i) + "'>link</a>"
        return "<html><body><main><p>This is a page with enough text to keep.</p>" + links + "</main></body></html>"
    monkeypatch.setattr(crawl, "get_page", fake_get_page)
    monkeypatch.setattr(crawl.time, "sleep", lambda seconds: None)
    pages = crawl.crawl_website("https://www.zaio.io", 4)
    assert len(pages) == 4
