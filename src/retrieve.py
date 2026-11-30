import os
import chromadb
from sentence_transformers import SentenceTransformer
import anthropic
import openai
from google import genai
from dotenv import load_dotenv

load_dotenv()

model = SentenceTransformer("all-MiniLM-L6-v2")
chroma_client = chromadb.PersistentClient(path="vectorstore")


def get_collection():
    try:
        collection = chroma_client.get_collection("knowledge_base")
        return collection
    except:
        print("ERROR: no collection, did you run src/ingest.py?")
        return None


def search_knowledge_base(question, collection, model, chroma_client, n):
    question_embedding = model.encode([question])[0].tolist()
    found = []
    handbook_results = collection.query(query_embeddings=[question_embedding], n_results=n, where={"source": "Handbook"})
    for i in range(len(handbook_results["documents"][0])):
        found.append({
            "text": handbook_results["documents"][0][i],
            "source": handbook_results["metadatas"][0][i]["source"],
            "page": handbook_results["metadatas"][0][i]["page"],
            "url": handbook_results["metadatas"][0][i]["url"],
            "distance": handbook_results["distances"][0][i],
        })
    website_results = collection.query(query_embeddings=[question_embedding], n_results=n, where={"source": "Website"})
    for i in range(len(website_results["documents"][0])):
        found.append({
            "text": website_results["documents"][0][i],
            "source": website_results["metadatas"][0][i]["source"],
            "page": website_results["metadatas"][0][i]["page"],
            "url": website_results["metadatas"][0][i]["url"],
            "distance": website_results["distances"][0][i],
        })
    found = sorted(found, key=lambda c: c["distance"])
    return found


def is_answer_found(chunks):
    found = False
    if len(chunks) > 0:
        if chunks[0]["distance"] < 1.2:
            found = True
        else:
            if len(chunks) > 1:
                if chunks[1]["distance"] < 1.2:
                    found = True
                else:
                    found = False
            else:
                found = False
    else:
        found = False
    if found == True:
        return True
    else:
        return False


def format_source(chunk):
    if chunk["source"] == "Handbook":
        return "Student Handbook - Page " + str(chunk["page"])
    elif chunk["source"] == "Website":
        return chunk["url"]
    else:
        return "Unknown"


def build_prompt(question, chunks):
    context = ""
    number = 1
    for c in chunks:
        if c["source"] == "Handbook":
            context = context + "[Source " + str(number) + ": Student Handbook - Page " + str(c["page"]) + "]\n" + c["text"] + "\n\n"
        else:
            context = context + "[Source " + str(number) + ": " + c["url"] + "]\n" + c["text"] + "\n\n"
        number = number + 1
    prompt = "Here is some information from the ZAIO Student Handbook and the ZAIO website:\n\n" + context
    prompt = prompt + "Question: " + question + "\n\n"
    prompt = prompt + "Answer the question using ONLY the information above. "
    prompt = prompt + "If the answer is not in the information, reply with exactly: I could not find that information in the available knowledge base.\n"
    prompt = prompt + "At the end of your answer write SOURCE: and the number of the source you used the most, for example SOURCE: 2"
    return prompt


def get_source_number(answer):
    if "SOURCE:" not in answer:
        return None
    after = answer.split("SOURCE:")[-1].strip()
    number = ""
    for ch in after:
        if ch.isdigit():
            number = number + ch
        else:
            break
    if number == "":
        return None
    return int(number)


def remove_source_line(answer):
    if "SOURCE:" in answer:
        answer = answer.split("SOURCE:")[0]
    return answer.strip()


def ask_llm(prompt):
    provider = os.environ.get("LLM_PROVIDER")
    if provider == None or provider == "":
        provider = "claude"
    provider = provider.lower().strip()

    if provider == "claude":
        return ask_claude(prompt)
    elif provider == "openai":
        return ask_openai(prompt)
    elif provider == "gemini":
        return ask_gemini(prompt)
    else:
        print("ERROR: unknown LLM_PROVIDER " + provider + " (use claude, openai or gemini)")
        return None


def ask_claude(prompt):
    if os.environ.get("ANTHROPIC_API_KEY") == None or os.environ.get("ANTHROPIC_API_KEY") == "":
        print("WARNING: no ANTHROPIC_API_KEY set")
        return None
    model_name = os.environ.get("LLM_MODEL")
    if model_name == None or model_name == "":
        model_name = "claude-opus-5-5"
    try:
        client = anthropic.Anthropic()
        response = client.beta.messages.create(
            model=model_name,
            max_tokens=1000,
            system="You are a helpful assistant for students and visitors of ZAIO. Keep answers short.",
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            return None
        answer = ""
        for block in response.content:
            if block.type == "text":
                answer = answer + block.text
        return answer
    except Exception as e:
        print("ERROR calling claude: " + str(e))
        return None


def ask_openai(prompt):
    if os.environ.get("OPENAI_API_KEY") == None or os.environ.get("OPENAI_API_KEY") == "":
        print("WARNING: no OPENAI_API_KEY set")
        return None
    model_name = os.environ.get("LLM_MODEL")
    if model_name == None or model_name == "":
        model_name = "gpt-5-nano"
    try:
        client = openai.OpenAI()
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a helpful assistant for students and visitors of ZAIO. Keep answers short."},
                {"role": "user", "content": prompt},
            ],
        )
        answer = response.choices[0].message.content
        return answer
    except Exception as e:
        print("ERROR calling openai: " + str(e))
        return None


def ask_gemini(prompt):
    if os.environ.get("GEMINI_API_KEY") == None or os.environ.get("GEMINI_API_KEY") == "":
        print("WARNING: no GEMINI_API_KEY set")
        return None
    model_name = os.environ.get("LLM_MODEL")
    if model_name == None or model_name == "":
        model_name = "gemini-3.8-flash"
    try:
        client = genai.Client()
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config={"system_instruction": "You are a helpful assistant for students and visitors of ZAIO. Keep answers short."},
        )
        answer = response.text
        return answer
    except Exception as e:
        print("ERROR calling gemini: " + str(e))
        return None


def answer_question(question):
    collection = get_collection()
    if collection == None:
        return {"answer": "Error: database not ready", "source": ""}

    chunks = search_knowledge_base(question, collection, model, chroma_client, 3)

    if is_answer_found(chunks) == False:
        return {"answer": "I could not find that information in the available knowledge base.", "source": "Not found"}

    prompt = build_prompt(question, chunks)
    answer = ask_llm(prompt)

    if answer == None:
        answer = chunks[0]["text"].strip()
        return {"answer": answer, "source": format_source(chunks[0])}

    if "I could not find that information in the available knowledge base" in answer:
        return {"answer": "I could not find that information in the available knowledge base.", "source": "Not found"}

    number = get_source_number(answer)
    if number != None and number >= 1 and number <= len(chunks):
        best_chunk = chunks[number - 1]
    else:
        best_chunk = chunks[0]

    answer = remove_source_line(answer)
    return {"answer": answer, "source": format_source(best_chunk)}
