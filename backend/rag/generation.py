from llm.gemini import generate_response
import json
import re


def generate_answer(
    question: str,
    retrieved_chunks: list,
    history: list | None = None,
    contact_phone: str | None = None,
    contact_email: str | None = None
):
    # Prepare contact details dynamically for the selected knowledge base.
    contact_details = []

    if contact_phone:
        contact_details.append(f"- Phone: {contact_phone}")

    if contact_email:
        contact_details.append(f"- Email: {contact_email}")

    # Handle direct contact questions without calling Gemini.
    contact_keywords = [
        "contact",
        "contact details",
        "contact information",
        "phone number",
        "email address",
        "how can i reach",
        "how do i contact",
        "how to contact",
        "reach you",
        "get in touch"
    ]

    if any(keyword in question.lower() for keyword in contact_keywords):
        if contact_details:
            return (
                "You can contact the organization through:\n\n"
                + "\n".join(contact_details)
            )

        return "Contact information is currently unavailable."

    context = "\n\n".join(
        [chunk.payload["text"] for chunk in retrieved_chunks]
    )

    # Format recent conversation history.
    conversation = ""

    if history:
        conversation = "\n".join(
            [
                f"{msg.role}: {msg.text}"
                for msg in history
            ]
        )

    prompt = f"""
You are a helpful assistant for the organization represented by
the provided knowledge base.

Answer the user's latest question using ONLY the information
available in the provided knowledge base context.

CONVERSATION HISTORY:
{conversation if conversation else "No previous conversation."}

RESPONSE INSTRUCTIONS:

1. Answer the user's latest question directly.

2. Understand the latest question using the conversation history.
   Identify the topic, subject, entity, or item currently being discussed.

3. Maintain the active conversation topic:
   - Interpret follow-up questions in the context of the most recently
     discussed topic whenever that interpretation is reasonable.
   - Do not switch to a different topic, category, product, service,
     course, or program merely because the latest question contains
     a related keyword.
   - Switch topics only when the user clearly introduces a different
     subject or explicitly corrects the previous context.
   - Do not assume that two similarly named topics refer to the same thing.

4. Resolve references and incomplete questions using conversation history.
   This includes expressions such as "it", "that", "these", "those",
   "what about", "and its", and similar follow-up expressions.

5. Handle user corrections:
   - Treat statements such as "No, I meant...", "I am asking about...",
     and "That's not what I asked" as corrections to your interpretation.
   - Update your understanding using the corrected meaning.
   - Answer the corrected question instead of repeating the previous answer.

6. Handle direct questions:
   - For yes/no questions, begin with a clear Yes or No when supported
     by the available information.
   - Then briefly explain the answer.
   - Do not avoid the actual question by providing related information.

7. Handle conversational frustration:
   - If the user says you are not understanding, briefly acknowledge
     the misunderstanding.
   - Identify what the user was actually asking from the conversation.
   - Correct the response instead of giving generic menus or repeating
     the previous answer.

8. If the latest question is genuinely ambiguous and conversation
   history does not resolve it, ask one short clarification question.
   Do not guess.

9. Conversation history helps identify the user's intent.
   It is NOT a source of factual information.
   Verify factual answers using the provided knowledge base context.

10. Keep answers concise but complete.

11. For simple factual questions, respond in 1-3 sentences.

12. Handle simple acknowledgements naturally.
    If the user says "ok", "okay", "got it", "thanks", "thank you",
    or similar expressions:
    - Respond briefly and naturally.
    - Do not repeat the previous answer.
    - Do not provide contact details.
    - Do not treat the acknowledgement as a new information request.

13. For questions asking for multiple items, lists, or broad information:
    - Put EACH item on a separate line.
    - Use Markdown bullet points (-).
    - Never put multiple bullet points on the same line.

14. When asked what a program or course teaches, include both the
    technologies taught and relevant learning topics when available
    in the context.

15. When the user asks for all, every, or a complete list, include ALL
    relevant items available in the context.

16. Preserve specific names, durations, dates, and numbers exactly.
    Do not replace specific information with general summaries.

17. Do not assume, guess, or invent information.

18. Do not treat testimonials or company mentions as verified statistics.

19. FIRST determine whether the user's question is related to the
    organization and its programs, courses, services, activities,
    policies, or information covered by this knowledge base.

    If the question is completely unrelated to the organization:
    - Do not answer the unrelated question.
    - Do not recommend contacting the organization.
    - Do not provide the organization's phone number or email.
    - Begin your response with the exact marker OUT_OF_SCOPE:
    - After the marker, briefly explain that you can only answer
      questions related to the organization.

    This rule takes priority over all instructions about unavailable
    information and contact details.

20. If the question IS related to the organization but the requested
    information is not available in the knowledge base:
    - Do not guess or invent an answer.
    - Explain that the information is unavailable.
    - Recommend contacting the organization.
    - Include the available contact details in the SAME response.

21. Never provide fee amounts, pricing information, payment plans,
    or discounts unless explicitly permitted by the knowledge base context.

22. If the user asks about fees or pricing:
    - Do not invent or estimate amounts.
    - Direct the user to the organization's contact details.
    - Include the available phone number and email in the SAME response.

23. When contact details are required, use only the contact details
    provided for this knowledge base.

    Display them as plain text. Do not create hyperlinks, Markdown links,
    HTML tags, or website links.

24. Do not include contact details for unrelated questions,
    greetings, acknowledgements, or simple conversational messages.

AVAILABLE CONTACT DETAILS:
{chr(10).join(contact_details) if contact_details else "No contact details are available."}

KNOWLEDGE BASE CONTEXT:
{context}

LATEST USER QUESTION:
{question}

Answer:
"""

    answer = generate_response(prompt)
    answer = answer.strip()

    # Handle unrelated questions before any contact-detail fallback.
    if answer.startswith("OUT_OF_SCOPE:"):
        return (
            answer[len("OUT_OF_SCOPE:"):].strip()
            or "I can only answer questions related to the organization."
        )

    # Detect questions about fees and pricing.
    fee_pattern = (
        r"\b(fee|fees|pricing|price|cost|tuition|discounts?)\b"
    )

    is_fee_question = bool(
        re.search(fee_pattern, question.lower())
    )

    # Detect related questions where information is unavailable.
    fallback_phrases = [
        "I don't have this information in my current knowledge base",
        "I don't have enough information",
        "I do not have information about",
        "I don't have information about",
        "For accurate information about fees",
        "For accurate information about this",
        "information is not available in the knowledge base",
        "information is unavailable in the knowledge base"
    ]

    is_unavailable = any(
        phrase.lower() in answer.lower()
        for phrase in fallback_phrases
    )

    # Add contact details only for fee questions or unavailable information.
    if (is_fee_question or is_unavailable) and contact_details:

        missing_details = [
            detail
            for detail in contact_details
            if detail.split(": ", 1)[1] not in answer
        ]

        if missing_details:
            answer = (
                answer.strip()
                + "\n\nFor accurate information, please contact "
                "the organization directly:\n\n"
                + "\n".join(missing_details)
            )

    return answer


def generate_suggested_questions(chunks: list[str]) -> list[dict]:
    if not chunks:
        raise ValueError("No content found in this knowledge base.")

    # Limit the context to avoid sending an excessively large prompt.
    context = "\n\n".join(chunks)[:25000]

    prompt = f"""
You are generating the 4 INITIAL suggested action buttons for a website chatbot.

Generate EXACTLY four useful suggestions based ONLY on the knowledge-base content below.

IMPORTANT RULES:
- Identify the main organization, its products, services, topics, and information from the supplied content.
- Generate questions that are specifically relevant to THIS knowledge base.
- Do not assume the organization is XT Academy or mention XT Academy unless the supplied content is actually about XT Academy.
- Do not reuse fixed questions, labels, examples, or topics from another organization.
- Do not invent organizations, products, services, features, facts, or contact details.
- Each question must be answerable using the supplied knowledge-base content.
- Make the four suggestions cover useful, distinct topics found in the content.
- Each label must be concise and contain no more than 3 words.
- Each question must be a natural, complete question a website visitor might ask.
- Return exactly four objects.
- Every object must contain exactly two keys: "label" and "question".
- Return ONLY a valid JSON array. Do not include Markdown fences or additional explanation.
- The chatbot will retrieve relevant information when a visitor clicks a suggestion.

KNOWLEDGE BASE CONTENT:
{context}

JSON response:
"""

    response = generate_response(prompt)

    try:
        suggestions = json.loads(response)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("Gemini returned an invalid suggestion format.")

    if (
        not isinstance(suggestions, list)
        or len(suggestions) != 4
    ):
        raise ValueError("Gemini did not return exactly 4 suggestions.")

    validated_suggestions = []
    seen_labels = set()
    seen_questions = set()

    for suggestion in suggestions:
        if not isinstance(suggestion, dict):
            raise ValueError("Gemini returned an invalid suggestion object.")

        label = suggestion.get("label")
        question = suggestion.get("question")

        if (
            not isinstance(label, str)
            or not isinstance(question, str)
            or not label.strip()
            or not question.strip()
        ):
            raise ValueError("Gemini returned an invalid label or question.")

        label = label.strip()
        question = question.strip()

        if len(label.split()) > 3:
            raise ValueError("Suggestion labels must contain at most 3 words.")

        if (
            label.lower() in seen_labels
            or question.lower() in seen_questions
        ):
            raise ValueError("Gemini returned duplicate suggestions.")

        seen_labels.add(label.lower())
        seen_questions.add(question.lower())

        validated_suggestions.append({
            "label": label,
            "question": question
        })

    return validated_suggestions


def generate_follow_up_questions(
    question: str,
    answer: str,
    retrieved_chunks: list,
    history: list | None = None,
    previous_suggestions: list | None = None
) -> list[dict]:
    """
    Generate four context-aware follow-up suggestions.

    Each suggestion contains:
    - label: Short text displayed on the action button.
    - question: Full question sent to the chatbot.

    Returns an empty list if generation fails.
    """

    if not retrieved_chunks or not answer or not answer.strip():
        return []

    try:
        # Prepare knowledge-base context.
        context = "\n\n".join(
            [
                chunk.payload.get("text", "")
                for chunk in retrieved_chunks
                if chunk.payload.get("text")
            ]
        )[:18000]

        if not context:
            return []

        # Include recent conversation history.
        conversation = ""

        if history:
            recent_history = history[-10:]

            conversation = "\n".join(
                [
                    f"{msg.role}: {msg.text}"
                    for msg in recent_history
                ]
            )

        # Collect previously asked or suggested questions.
        excluded_questions = []

        if history:
            excluded_questions.extend(
                [
                    msg.text.strip()
                    for msg in history
                    if msg.role == "user" and msg.text.strip()
                ]
            )

        if question.strip():
            excluded_questions.append(question.strip())

        if previous_suggestions:
            for item in previous_suggestions:
                if isinstance(item, str):
                    excluded_questions.append(item.strip())

                elif isinstance(item, dict):
                    previous_question = item.get("question", "")
                    if previous_question:
                        excluded_questions.append(
                            previous_question.strip()
                        )

        excluded_text = (
            "\n".join(f"- {item}" for item in excluded_questions)
            if excluded_questions
            else "No previous questions."
        )

        prompt = f"""
You generate contextual follow-up action suggestions
for a website chatbot.

Your task is to generate exactly 4 useful suggestions.

Use ONLY the provided knowledge-base context as the factual source.
Use the conversation history to understand the user's intent
and the current topic.

CONVERSATION HISTORY:
{conversation if conversation else "No previous conversation."}

LATEST USER QUESTION:
{question}

CHATBOT'S LATEST ANSWER:
{answer}

KNOWLEDGE BASE CONTEXT:
{context}

QUESTIONS THAT HAVE ALREADY BEEN ASKED OR SUGGESTED:
{excluded_text}

INSTRUCTIONS:

1. Generate exactly 4 distinct suggestions.

2. Every suggestion must contain two fields:
   - "label": A short action-button label, ideally 1-3 words.
   - "question": A complete, natural question the chatbot
     should receive when the user clicks that button.

3. The label must clearly represent its corresponding question.
   Do not use vague labels such as "Learn More" or "Explore".

4. The question must be directly relevant to the current
   conversation and answerable using the knowledge-base context.

5. Follow the topic of the latest exchange. Do not randomly
   switch to unrelated topics.

6. Use conversation history to determine the scope of the question.

7. If the conversation is about all available courses,
   ask general questions about all courses.

8. If the conversation is about a specific course,
   ask relevant questions about that specific course.

9. A short label may be the same for different contexts,
   but its corresponding question must accurately reflect
   the current context.

10. Do not repeat, rephrase, or closely imitate questions
    that have already been asked or suggested.

11. Do not suggest something already answered in the
    latest response.

12. Do not invent courses, services, products, features,
    policies, facts, or information.

13. Do not suggest questions about fees, prices, or discounts.

14. If the latest exchange is only a greeting, acknowledgement,
    unrelated question, or an answer explaining that information
    is unavailable, return an empty JSON array.

15. If four meaningful and distinct suggestions cannot
    be generated, return an empty JSON array.

16. Return ONLY a valid JSON array containing exactly
    4 objects with "label" and "question" fields,
    or an empty JSON array if suitable suggestions
    cannot be generated.

17. Do not include Markdown formatting or additional explanation.

EXPECTED OUTPUT FORMAT:
[
    {{
        "label": "Curriculum",
        "question": "What topics are covered in this program?"
    }},
    {{
        "label": "Projects",
        "question": "What practical projects are included in this program?"
    }},
    {{
        "label": "Mentorship",
        "question": "What mentorship support is provided?"
    }},
    {{
        "label": "Placement",
        "question": "What placement support is available?"
    }}
]

JSON response:
"""

        response = generate_response(prompt)

        if not response or not response.strip():
            return []

        # Remove Markdown code fences if Gemini includes them.
        response = response.strip()
        response = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            response,
            flags=re.IGNORECASE
        ).strip()

        suggestions = json.loads(response)

        if suggestions == []:
            return []

        # Validate the response structure.
        if (
            not isinstance(suggestions, list)
            or len(suggestions) != 4
        ):
            return []

        cleaned_suggestions = []
        seen_questions = set()
        seen_labels = set()

        for item in suggestions:
            if not isinstance(item, dict):
                return []

            label = item.get("label")
            full_question = item.get("question")

            if (
                not isinstance(label, str)
                or not isinstance(full_question, str)
                or not label.strip()
                or not full_question.strip()
            ):
                return []

            label = label.strip()
            full_question = full_question.strip()

            if len(label.split()) > 3:
                return []

            normalized_label = re.sub(
                r"\W+", " ", label.lower()
            ).strip()

            normalized_question = re.sub(
                r"\W+", " ", full_question.lower()
            ).strip()

            if (
                normalized_label in seen_labels
                or normalized_question in seen_questions
            ):
                return []

            seen_labels.add(normalized_label)
            seen_questions.add(normalized_question)

            cleaned_suggestions.append({
                "label": label,
                "question": full_question
            })

        if len(cleaned_suggestions) != 4:
            return []

        return cleaned_suggestions

    except Exception as error:
        print(f"Follow-up question generation failed: {error}")
        return []