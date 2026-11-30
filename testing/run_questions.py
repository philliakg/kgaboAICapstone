import sys
import datetime
import requests

url = "http://127.0.0.1:8000/ask"
if len(sys.argv) > 1:
    url = sys.argv[1]

questions = [
    ["When does the bootcamp start?", "Student Handbook"],
    ["What time are the live classes?", "Student Handbook"],
    ["How is the final grade calculated?", "Student Handbook"],
    ["How do I get XP points on Discord?", "Student Handbook"],
    ["Who is the lead instructor?", "Student Handbook"],
    ["What courses does ZAIO offer?", "ZAIO Website"],
    ["Is ZAIO accredited?", "ZAIO Website"],
    ["How do I apply to ZAIO?", "ZAIO Website"],
    ["Where are the ZAIO campuses?", "ZAIO Website"],
    ["When does the next intake start?", "ZAIO Website"],
    ["What is the capital of France?", "Neither (should refuse)"],
    ["How do I bake a chocolate cake?", "Neither (should refuse)"],
    ["Who won the 2022 FIFA World Cup?", "Neither (should refuse)"],
    ["What is the weather in Cape Town tomorrow?", "Neither (should refuse)"],
    ["What is the price of Bitcoin?", "Neither (should refuse)"],
]

results = []
for q in questions:
    print("Asking: " + q[0])
    try:
        r = requests.post(url, json={"question": q[0]})
        data = r.json()
        results.append({"question": q[0], "expected": q[1], "answer": data.get("answer", ""), "source": data.get("source", "")})
    except:
        print("ERROR: is the API running?")
        results.append({"question": q[0], "expected": q[1], "answer": "ERROR", "source": ""})

for r in results:
    if r["expected"] == "Student Handbook":
        r["correct"] = r["source"].startswith("Student Handbook")
    elif r["expected"] == "ZAIO Website":
        r["correct"] = r["source"].startswith("https://www.zaio.io")
    else:
        r["correct"] = r["source"] == "Not found"

f = open("test_results.md", "w", encoding="utf-8")
f.write("# Test Results\n\n")
f.write("Generated on " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M") + " by `src/testing/run_questions.py`\n\n")

f.write("## Summary\n\n")
f.write("| # | Question | Should come from | Retrieved Source | OK? |\n")
f.write("|---|---|---|---|---|\n")
n = 1
correct = 0
for r in results:
    if r["correct"] == True:
        ok = "Yes"
        correct = correct + 1
    else:
        ok = "No"
    f.write("| " + str(n) + " | " + r["question"] + " | " + r["expected"] + " | " + r["source"] + " | " + ok + " |\n")
    n = n + 1
f.write("\n**" + str(correct) + " of " + str(len(results)) + "** came from the expected type of source.\n\n")

f.write("## Test Cases\n\n")
n = 1
for r in results:
    f.write("### Test " + str(n) + " (" + r["expected"] + ")\n\n")
    f.write("**Question:** " + r["question"] + "\n\n")
    f.write("**Retrieved Source:** " + r["source"] + "\n\n")
    f.write("**Generated Answer:**\n\n")
    for line in r["answer"].split("\n"):
        f.write("> " + line + "\n")
    f.write("\n---\n\n")
    n = n + 1
f.close()
print("Saved to test_results.md (" + str(correct) + "/" + str(len(results)) + " from the expected source)")
