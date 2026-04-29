import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def get_llm_answer(question: str, applicant):
    api_key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    fallback_answer = (
        "My background is mainly in AI, software development and system integration. "
        "I have worked with Python, machine learning, deep learning, YOLO-based detection, "
        "web development and automation. I also have internship experience involving video "
        "analytics, access control systems, perimeter intrusion detection systems, PLC cabinet "
        "testing and Unity development. These experiences helped me understand how to break "
        "down technical problems and build practical solutions."
    )

    if not api_key:
        return fallback_answer, "fallback_no_api_key"

    try:
        client = OpenAI(api_key=api_key)

        applicant_summary = f"""
Name: {applicant.first_name} {applicant.last_name}
Location: {applicant.location}
LinkedIn: {applicant.linkedin}
GitHub: {applicant.github}
Profile: {applicant.resume_markdown}
"""

        prompt = f"""
Write a short answer for this job application question.

Question:
{question}

Applicant details:
{applicant_summary}

Keep the answer:
- in first person
- realistic
- simple
- under 120 words
- not too formal
"""

        result = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You write short and natural job application answers.",
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0.5,
        )

        answer = result.choices[0].message.content.strip()

        if not answer:
            return fallback_answer, "fallback_empty_answer"

        return answer, "llm_success"

    except Exception:
        return fallback_answer, "fallback_llm_error"