import json
import numpy
import chromadb
from src.ingest import fix_spaced_text, extract_text, load_pdf, load_website, split_pdf_chunks, split_website_chunks, save_to_chroma


def test_fix_spaced_text():
    text = "W e l c o m e  t o  Z A I O"
    assert fix_spaced_text(text) == "Welcome to ZAIO"


def test_fix_spaced_text_many_lines():
    text = "H e l l o  w o r l d\nB y e"
    assert fix_spaced_text(text) == "Hello world\nBye"


def test_load_pdf_missing_file():
    assert load_pdf("this_file_does_not_exist.pdf") == None


class FakePage:
    def __init__(self, text):
        self.text = text

    def extract_text(self):
        return self.text


def test_extract_text_fixes_spaced_pages():
    pages = [FakePage("F e e s  a r e  h i g h"), FakePage("Normal text here")]
    result = extract_text(pages)
    assert result[0] == {"page": 1, "text": "Fees are high"}
    assert result[1] == {"page": 2, "text": "Normal text here"}


def test_split_pdf_chunks_metadata():
    pages = [{"page": 5, "text": "a" * 1200}]
    chunks = split_pdf_chunks(pages)
    assert len(chunks) == 3
    for c in chunks:
        assert c["source"] == "Handbook"
        assert c["page"] == 5
        assert c["url"] == ""
        assert len(c["text"]) <= 500


def test_split_website_chunks_metadata():
    pages = [{"url": "https://www.zaio.io/contact", "title": "Contact | Zaio", "text": "Phone us on 021 300 6808."}]
    chunks = split_website_chunks(pages)
    assert len(chunks) == 1
    assert chunks[0]["source"] == "Website"
    assert chunks[0]["url"] == "https://www.zaio.io/contact"
    assert chunks[0]["page"] == 0
    assert chunks[0]["text"].startswith("Contact | Zaio")


def test_split_chunks_skip_empty():
    assert split_pdf_chunks([{"page": 1, "text": "   "}]) == []
    assert split_website_chunks([{"url": "https://www.zaio.io/x", "title": "", "text": "  "}]) == []


def test_load_website(tmp_path):
    path = tmp_path / "pages.json"
    f = open(path, "w", encoding="utf-8")
    json.dump([{"url": "https://www.zaio.io", "title": "Home", "text": "Hello"}], f)
    f.close()
    pages = load_website(str(path))
    assert pages[0]["url"] == "https://www.zaio.io"


def test_load_website_missing_file():
    assert load_website("no_such_file.json") == []


def test_save_to_chroma_stores_both_sources(tmp_path):
    chunks = [
        {"text": "Total Fees: R 38,950", "source": "Handbook", "page": 16, "url": ""},
        {"text": "Zaio offers bootcamps", "source": "Website", "page": 0, "url": "https://www.zaio.io/bootcamps"},
    ]
    embeddings = numpy.array([[0.1, 0.2, 0.3], [0.3, 0.2, 0.1]])
    client = chromadb.PersistentClient(path=str(tmp_path / "db"))
    collection = save_to_chroma(chunks, embeddings, client, None, None)

    assert collection.count() == 2
    data = collection.get(ids=["chunk_0", "chunk_1"])
    assert data["metadatas"][0] == {"source": "Handbook", "page": 16, "url": ""}
    assert data["metadatas"][1] == {"source": "Website", "page": 0, "url": "https://www.zaio.io/bootcamps"}


def test_save_to_chroma_twice_has_no_duplicates(tmp_path):
    chunks = [{"text": "abc", "source": "Handbook", "page": 1, "url": ""}]
    embeddings = numpy.array([[0.1, 0.2, 0.3]])
    client = chromadb.PersistentClient(path=str(tmp_path / "db"))
    save_to_chroma(chunks, embeddings, client, None, None)
    collection = save_to_chroma(chunks, embeddings, client, None, None)
    assert collection.count() == 1
