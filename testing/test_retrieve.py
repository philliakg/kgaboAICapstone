import src.retrieve as rag
from src.retrieve import is_answer_found, build_prompt, format_source, get_source_number, remove_source_line

NOT_FOUND = "I could not find that information in the available knowledge base."

HANDBOOK_CHUNK = {"text": "Total Fees: R 38,950", "source": "Handbook", "page": 16, "url": "", "distance": 0.4}
WEBSITE_CHUNK = {"text": "Zaio offers bootcamps and occupational certificates", "source": "Website", "page": 0, "url": "https://www.zaio.io/programmes", "distance": 0.5}
BAD_CHUNK = {"text": "x", "source": "Website", "page": 0, "url": "https://www.zaio.io", "distance": 1.9}


def fake_search(chunks):
    return lambda q, c, m, cc, n: chunks


def test_is_answer_found_good_chunk():
    assert is_answer_found([HANDBOOK_CHUNK]) == True


def test_is_answer_found_bad_chunks():
    assert is_answer_found([BAD_CHUNK, BAD_CHUNK]) == False


def test_is_answer_found_second_chunk_good():
    assert is_answer_found([BAD_CHUNK, WEBSITE_CHUNK]) == True


def test_is_answer_found_empty():
    assert is_answer_found([]) == False


def test_format_source_handbook():
    assert format_source(HANDBOOK_CHUNK) == "Student Handbook - Page 16"


def test_format_source_website():
    assert format_source(WEBSITE_CHUNK) == "https://www.zaio.io/programmes"


def test_build_prompt_has_both_sources():
    prompt = build_prompt("What does Zaio offer?", [HANDBOOK_CHUNK, WEBSITE_CHUNK])
    assert "What does Zaio offer?" in prompt
    assert "[Source 1: Student Handbook - Page 16]" in prompt
    assert "[Source 2: https://www.zaio.io/programmes]" in prompt
    assert NOT_FOUND in prompt


def test_get_source_number():
    assert get_source_number("The fees are R 38,950.\nSOURCE: 2") == 2
    assert get_source_number("SOURCE: 10.") == 10
    assert get_source_number("No source here") == None
    assert get_source_number("SOURCE: none") == None


def test_remove_source_line():
    assert remove_source_line("The fees are R 38,950.\nSOURCE: 2") == "The fees are R 38,950."
    assert remove_source_line("Just an answer") == "Just an answer"


def test_search_knowledge_base_searches_both_sources():
    class FakeCollection:
        def __init__(self):
            self.wheres = []

        def query(self, query_embeddings, n_results, where):
            self.wheres.append(where)
            if where["source"] == "Handbook":
                return {"documents": [["fees"]], "metadatas": [[{"source": "Handbook", "page": 16, "url": ""}]], "distances": [[0.9]]}
            return {"documents": [["courses"]], "metadatas": [[{"source": "Website", "page": 0, "url": "https://www.zaio.io"}]], "distances": [[0.3]]}

    collection = FakeCollection()
    found = rag.search_knowledge_base("question", collection, rag.model, None, 1)
    assert collection.wheres == [{"source": "Handbook"}, {"source": "Website"}]
    assert found[0]["source"] == "Website"
    assert found[1]["source"] == "Handbook"


def test_answer_question_not_found(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: "fake")
    monkeypatch.setattr(rag, "search_knowledge_base", fake_search([BAD_CHUNK]))
    result = rag.answer_question("What is the capital of France?")
    assert result == {"answer": NOT_FOUND, "source": "Not found"}


def test_answer_question_uses_source_from_llm(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: "fake")
    monkeypatch.setattr(rag, "search_knowledge_base", fake_search([HANDBOOK_CHUNK, WEBSITE_CHUNK]))
    monkeypatch.setattr(rag, "ask_llm", lambda prompt: "Zaio offers bootcamps.\nSOURCE: 2")
    result = rag.answer_question("What courses does Zaio offer?")
    assert result == {"answer": "Zaio offers bootcamps.", "source": "https://www.zaio.io/programmes"}


def test_answer_question_llm_without_source_uses_best_chunk(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: "fake")
    monkeypatch.setattr(rag, "search_knowledge_base", fake_search([HANDBOOK_CHUNK, WEBSITE_CHUNK]))
    monkeypatch.setattr(rag, "ask_llm", lambda prompt: "The fees are R 38,950.")
    result = rag.answer_question("How much are the fees?")
    assert result == {"answer": "The fees are R 38,950.", "source": "Student Handbook - Page 16"}


def test_answer_question_llm_bad_source_number(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: "fake")
    monkeypatch.setattr(rag, "search_knowledge_base", fake_search([HANDBOOK_CHUNK, WEBSITE_CHUNK]))
    monkeypatch.setattr(rag, "ask_llm", lambda prompt: "The fees are R 38,950.\nSOURCE: 9")
    result = rag.answer_question("How much are the fees?")
    assert result["source"] == "Student Handbook - Page 16"


def test_answer_question_no_llm_uses_chunk(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: "fake")
    monkeypatch.setattr(rag, "search_knowledge_base", fake_search([WEBSITE_CHUNK, HANDBOOK_CHUNK]))
    monkeypatch.setattr(rag, "ask_llm", lambda prompt: None)
    result = rag.answer_question("What courses does Zaio offer?")
    assert result == {"answer": "Zaio offers bootcamps and occupational certificates", "source": "https://www.zaio.io/programmes"}


def test_answer_question_llm_says_not_found(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: "fake")
    monkeypatch.setattr(rag, "search_knowledge_base", fake_search([HANDBOOK_CHUNK]))
    monkeypatch.setattr(rag, "ask_llm", lambda prompt: NOT_FOUND)
    result = rag.answer_question("Who won the world cup?")
    assert result == {"answer": NOT_FOUND, "source": "Not found"}


def test_answer_question_no_database(monkeypatch):
    monkeypatch.setattr(rag, "get_collection", lambda: None)
    result = rag.answer_question("anything")
    assert "Error" in result["answer"]
