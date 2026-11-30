
import os
import json
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
import chromadb


def load_pdf(path):
    if os.path.exists(path) == False:
        print("ERROR: file not found")
        return None
    reader = PdfReader(path)
    pages = reader.pages
    return pages


def fix_spaced_text(text):
    lines = text.split("\n")
    new_lines = []
    for line in lines:
        words = line.split("  ")
        new_words = []
        for w in words:
            w = w.replace(" ", "")
            if w != "":
                new_words.append(w)
        new_line = " ".join(new_words)
        new_lines.append(new_line)
    result = "\n".join(new_lines)
    return result


def extract_text(pages):
    all_pages = []
    i = 0
    for page in pages:
        i = i + 1
        text = page.extract_text()
        if text == None:
            text = ""
        spaces = 0
        for ch in text:
            if ch == " ":
                spaces = spaces + 1
        if len(text) > 0:
            if spaces / len(text) > 0.3:
                text = fix_spaced_text(text)
            else:
                text = text
        text = text.replace("�", "'")
        text = text.replace("\t", " ")
        all_pages.append({"page": i, "text": text})
    return all_pages


def load_website(path):
    if os.path.exists(path) == False:
        print("ERROR: website file not found, did you run src/crawl.py?")
        return []
    f = open(path, encoding="utf-8")
    pages = json.load(f)
    f.close()
    return pages


def split_pdf_chunks(all_pages):
    chunks = []
    for p in all_pages:
        text = p["text"]
        start = 0
        while start < len(text):
            end = start + 500
            chunk = text[start:end]
            if len(chunk.strip()) > 20:
                chunks.append({"text": chunk, "source": "Handbook", "page": p["page"], "url": ""})
            start = start + 500 - 100
    return chunks


def split_website_chunks(website_pages):

    chunks = []
    for p in website_pages:
        text = p["title"] + "\n" + p["text"]
        start = 0
        while start < len(text):
            end = start + 500
            chunk = text[start:end]
            if len(chunk.strip()) > 20:
                chunks.append({"text": chunk, "source": "Website", "page": 0, "url": p["url"]})
            start = start + 500 - 100
    return chunks


def make_embeddings(chunks, model):
    texts = []
    for c in chunks:
        texts.append(c["text"])
    embeddings = model.encode(texts)
    return embeddings


def save_to_chroma(chunks, embeddings, chroma_client, model, pdf_path):

    try:
        chroma_client.delete_collection("knowledge_base")
    except:
        pass
    collection = chroma_client.create_collection("knowledge_base")

    ids = []
    documents = []
    metadatas = []
    vectors = []
    for i in range(len(chunks)):
        ids.append("chunk_" + str(i))
        documents.append(chunks[i]["text"])
        # chromadb does not allow None in metadata so we use 0 and "" when there is no page or url
        metadatas.append({"source": chunks[i]["source"], "page": chunks[i]["page"], "url": chunks[i]["url"]})
        vectors.append(embeddings[i].tolist())

    start = 0
    while start < len(ids):
        end = start + 500
        collection.add(ids=ids[start:end], documents=documents[start:end], metadatas=metadatas[start:end], embeddings=vectors[start:end])
        start = end
    return collection


def run_ingest(pdf_path="data/March 2026 Fullstack AI Engineer Bootcamp handbook.pdf", website_path="data/website_pages.json", db_path="vectorstore"):
    print("Loading pdf...")
    pages = load_pdf(pdf_path)
    if pages == None:
        return 0
    print("Pages: " + str(len(pages)))
    all_pages = extract_text(pages)
    pdf_chunks = split_pdf_chunks(all_pages)
    print("Handbook chunks: " + str(len(pdf_chunks)))

    print("Loading website pages...")
    website_pages = load_website(website_path)
    print("Website pages: " + str(len(website_pages)))
    website_chunks = split_website_chunks(website_pages)
    print("Website chunks: " + str(len(website_chunks)))

    chunks = pdf_chunks + website_chunks

    print("Making embeddings (this can take a minute the first time)...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    embeddings = make_embeddings(chunks, model)

    print("Saving to chromadb...")
    chroma_client = chromadb.PersistentClient(path=db_path)
    save_to_chroma(chunks, embeddings, chroma_client, model, pdf_path)

    print("Done! Total chunks: " + str(len(chunks)))
    return len(chunks)


if __name__ == "__main__":
    run_ingest()
