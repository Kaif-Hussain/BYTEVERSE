from groq import Groq
import json

client = Groq(api_key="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")
MODEL = "llama-3.3-70b-versatile"

def call_groq(prompt):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=1000,
    )
    return response.choices[0].message.content

def analyze_case(user_case, category, local_cases):
    case_summaries = "\n".join([
        f"{i+1}. {c['title']} ({c['year']}): {c['summary']} → {c['outcome']}"
        for i, c in enumerate(local_cases[:5])
    ])
    prompt = f"""You are a senior Indian legal advocate.
Client case: "{user_case}"
Category: {category}
Similar local cases:
{case_summaries}

Return ONLY valid JSON:
{{
  "caseStrength": "Strong",
  "strengthScore": 75,
  "strengthReason": "reason here",
  "relevantLaw": "Section 384 IPC",
  "likelyOutcome": "outcome here",
  "urgentAction": "action here",
  "timeline": "6-12 months",
  "summary": "2 sentence summary",
  "riskFactors": ["risk 1", "risk 2"]
}}"""
    result = call_groq(prompt)
    cleaned = result.replace("```json","").replace("```","").strip()
    return json.loads(cleaned)

def score_matches(user_case, local_cases):
    case_list = "\n".join([
        f'{i}: title="{c["title"]}" facts="{",".join(c["key_facts"])}"'
        for i, c in enumerate(local_cases)
    ])
    prompt = f"""Legal case matching AI.
User case: "{user_case}"
Cases:
{case_list}

Return ONLY JSON array:
[{{"index": 0, "score": 85, "reason": "similar facts"}}]
Include ALL {len(local_cases)} cases. No markdown."""
    result = call_groq(prompt)
    cleaned = result.replace("```json","").replace("```","").strip()
    return json.loads(cleaned)

def detect_category(case_text):
    prompt = f"""Return ONE word only:
criminal, civil, family, corporate, constitutional, environmental

Case: "{case_text}"
One word:"""
    return call_groq(prompt).strip().lower()