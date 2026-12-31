
import os
import json
import re
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from groq import Groq


# =========================================
# 1. LOAD ENVIRONMENT VARIABLES
# =========================================

env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError(
        "GROQ_API_KEY is missing. Check backend/.env"
    )

client = Groq(api_key=api_key)

MODEL_NAME = "openai/gpt-oss-20b"


# =========================================
# 2. CREATE FASTAPI APPLICATION
# Version 2.2.0: explicit feature recovery and clearer classification
# =========================================

app = FastAPI(
    title="BriefReady API",
    version="2.2.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://brief-ready-nu-two.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# =========================================
# 3. REQUEST MODEL
# =========================================

class AnalysisRequest(BaseModel):

    request: str = Field(
        min_length=10,
        max_length=8000
    )


# =========================================
# 4. TEXT UTILITIES
# =========================================

def normalize_text(value):

    return re.sub(
        r"\s+",
        " ",
        str(value)
    ).strip().casefold()


def exact_evidence_exists(evidence, original_request):

    evidence = normalize_text(evidence)
    original = normalize_text(original_request)

    return bool(evidence) and evidence in original


def remove_duplicates(items):

    result = []
    seen = set()

    for item in items:

        key = normalize_text(item.get("text", ""))

        if key and key not in seen:

            seen.add(key)
            result.append(item)

    return result


# =========================================
# 5. VAGUE WORDING DETECTION
# =========================================

VAGUE_TERMS = [
    "as soon as possible",
    "high quality",
    "user friendly",
    "user-friendly",
    "easy to use",
    "modern",
    "quickly",
    "attractive",
    "beautiful",
    "innovative",
    "affordable",
    "intuitive",
    "simple",
    "soon",
    "fast",
    "easy"
]


def contains_vague_wording(text):

    normalized = normalize_text(text)

    for term in VAGUE_TERMS:

        pattern = (
            r"\b" + re.escape(term) + r"\b"
        )

        if re.search(pattern, normalized):
            return True

    return False


def extract_vague_phrases(original_request):

    matches_found = []

    # Find every vague word or phrase and remember its position.
    for term in VAGUE_TERMS:

        pattern = r"\b" + re.escape(term) + r"\b"

        for match in re.finditer(
            pattern,
            original_request,
            re.IGNORECASE
        ):

            matches_found.append({
                "text": match.group(0),
                "start": match.start(),
                "end": match.end()
            })

    # Sort by position. If two matches begin at the same place,
    # prefer the longer phrase (for example, "easy to use" over "easy").
    matches_found.sort(
        key=lambda item: (
            item["start"],
            -(item["end"] - item["start"])
        )
    )

    selected = []

    for item in matches_found:

        already_covered = any(
            existing["start"] <= item["start"]
            and existing["end"] >= item["end"]
            for existing in selected
        )

        if not already_covered:
            selected.append(item)

    return [item["text"] for item in selected]


# =========================================
# 6. MOBILE REQUIREMENT DETECTION
# =========================================

def extract_mobile_requirement(original_request):

    pattern = (
        r"\bmobile phones?\b|"
        r"\bmobile devices?\b|"
        r"\bmobile-friendly\b|"
        r"\bresponsive\b|"
        r"\bsmartphones?\b"
    )

    match = re.search(
        pattern,
        original_request,
        re.IGNORECASE
    )

    if match:

        return {
            "text": "Mobile compatibility",
            "evidence": match.group(0)
        }

    return None



# =========================================
# 6A. EXPLICIT FEATURE DETECTION
# =========================================

def extract_explicit_features(original_request):
    """
    Detect clearly stated common features.
    Evidence is always copied from the original request.
    """

    patterns = [
        {
            "id": "menu",
            "pattern": r"\bview\s+(?:our\s+)?menu\b",
            "text": "Customers can view the menu",
            "deliverable": "Menu browsing"
        },
        {
            "id": "cart",
            "pattern": (
                r"\badd\s+(?:the\s+)?(?:food\s+)?items?\s+"
                r"to\s+(?:their|the|a)\s+cart\b"
            ),
            "text": "Customers can add food items to the cart",
            "deliverable": "Shopping cart"
        },
        {
            "id": "online_order",
            "pattern": r"\bplace\s+orders?\s+online\b",
            "text": "Customers can place orders online",
            "deliverable": "Online ordering"
        },
        {
            "id": "payment",
            "pattern": r"\bonline\s+payment\b|\bpay\s+online\b",
            "text": "Online payment",
            "deliverable": "Online payment"
        },
        {
            "id": "tracking",
            "pattern": (
                r"\border\s+tracking\b|"
                r"\btrack\s+(?:their\s+)?orders?\b"
            ),
            "text": "Order tracking",
            "deliverable": "Order tracking"
        }
    ]

    found = {}

    for item in patterns:
        match = re.search(
            item["pattern"],
            original_request,
            re.IGNORECASE
        )

        if match:
            found[item["id"]] = {
                "id": item["id"],
                "text": item["text"],
                "evidence": match.group(0),
                "deliverable": item["deliverable"]
            }

    return found


def confirmed_has_feature(confirmed, feature_id):
    """Check whether the AI has already confirmed this feature."""

    for item in confirmed:
        text = normalize_text(item.get("text", ""))

        if feature_id == "menu":
            if "menu" in text and (
                "view" in text or "brows" in text
            ):
                return True

        elif feature_id == "cart":
            if "cart" in text and (
                "add" in text or "shopping" in text
            ):
                return True

        elif feature_id == "online_order":
            if "order" in text and (
                "online" in text or "place" in text
            ):
                return True

        elif feature_id == "payment":
            if "payment" in text and (
                "online" in text or "pay" in text
            ):
                return True

        elif feature_id == "tracking":
            if "tracking" in text or (
                "track" in text and "order" in text
            ):
                return True

    return False


def add_explicit_features_to_confirmed(
    confirmed,
    confirmed_evidence,
    features
):
    """
    Recover explicit features that the AI omitted or returned with
    invalid evidence. Each evidence phrase comes from the request.
    """

    for feature_id, feature in features.items():
        if confirmed_has_feature(confirmed, feature_id):
            continue

        confirmed.append({
            "text": feature["text"],
            "evidence": feature["evidence"]
        })

        confirmed_evidence[feature["text"]] = feature["evidence"]

    return confirmed, confirmed_evidence


def refine_unclear_items_for_explicit_features(items, features):
    """
    Keep an explicitly requested feature confirmed while moving only
    unspecified implementation details into the unclear section.
    """

    refined = []

    for item in items:
        if not isinstance(item, dict):
            continue

        text = str(item.get("text", "")).strip()
        reason = str(item.get("reason", "")).strip()
        evidence = str(item.get("evidence", "")).strip()
        normalized = normalize_text(text)

        if not text:
            continue

        # Menu browsing and adding items to a cart are explicit features.
        if "menu" in features and "menu" in normalized and (
            "view" in normalized or "brows" in normalized
        ):
            continue

        if "cart" in features and "cart" in normalized and (
            "add" in normalized or "shopping" in normalized
        ):
            continue

        # The online payment feature is confirmed; implementation details
        # such as gateway and accepted methods still need clarification.
        if "payment" in features and (
            "payment" in normalized or "pay online" in normalized
        ):
            refined.append({
                "text": "Payment gateway and supported payment methods",
                "reason": (
                    "The client requested online payment, but did not "
                    "specify the payment provider or accepted methods."
                ),
                "evidence": features["payment"]["evidence"]
            })
            continue

        # The tracking feature is confirmed; tracking behaviour is unclear.
        if "tracking" in features and (
            "tracking" in normalized or (
                "track" in normalized and "order" in normalized
            )
        ):
            refined.append({
                "text": "Order tracking method and status updates",
                "reason": (
                    "The client requested order tracking, but did not "
                    "specify how tracking should work or which status "
                    "updates customers should receive."
                ),
                "evidence": features["tracking"]["evidence"]
            })
            continue

        refined.append({
            "text": text,
            "reason": reason or (
                "This wording needs clarification from the client."
            ),
            "evidence": evidence
        })

    # Add these implementation questions even if the AI did not return
    # a corresponding unclear item. The requested features remain confirmed.
    refined_texts = {
        normalize_text(item.get("text", ""))
        for item in refined
    }

    if "payment" in features and not any(
        "payment" in value and (
            "gateway" in value or "method" in value
        )
        for value in refined_texts
    ):
        refined.append({
            "text": "Payment gateway and supported payment methods",
            "reason": (
                "The client requested online payment, but did not "
                "specify the payment provider or accepted methods."
            ),
            "evidence": features["payment"]["evidence"]
        })

    if "tracking" in features and not any(
        "tracking" in value and (
            "method" in value or "status" in value or "update" in value
        )
        for value in refined_texts
    ):
        refined.append({
            "text": "Order tracking method and status updates",
            "reason": (
                "The client requested order tracking, but did not "
                "specify how tracking should work or which status "
                "updates customers should receive."
            ),
            "evidence": features["tracking"]["evidence"]
        })

    return remove_duplicates(refined)


# =========================================
# 7. VALIDATE CONFIRMED REQUIREMENTS
# =========================================

def validate_confirmed(items, original_request):

    confirmed = []
    unsupported_confirmed = []

    confirmed_evidence = {}

    for item in items:

        if not isinstance(item, dict):
            continue

        text = str(
            item.get("text", "")
        ).strip()

        evidence = str(
            item.get("evidence", "")
        ).strip()

        if not text:
            continue

        evidence_valid = exact_evidence_exists(
            evidence,
            original_request
        )

        vague = contains_vague_wording(text)

        if evidence_valid and not vague:

            confirmed.append({
                "text": text,
                "evidence": evidence
            })

            confirmed_evidence[text] = evidence

        elif vague:

            # Do not mark vague requirements as confirmed.
            # Individual vague phrases are added separately.

            continue

        else:

            unsupported_confirmed.append({
                "text": text,
                "reason": (
                    "This requirement needs clearer "
                    "supporting evidence from the client."
                ),
                "evidence": ""
            })

    confirmed = remove_duplicates(confirmed)

    return (
        confirmed,
        unsupported_confirmed,
        confirmed_evidence
    )


# =========================================
# 8. BUILD DRAFT PROJECT BRIEF
# =========================================

def build_draft_brief(
    original_request,
    confirmed,
    unclear,
    missing,
    deliverables,
    questions
):

    lines = []

    lines.append("# PROJECT BRIEF")
    lines.append("")

    lines.append("## 1. Original Client Request")
    lines.append(original_request)
    lines.append("")

    lines.append("## 2. Confirmed Requirements")

    if confirmed:

        for item in confirmed:

            lines.append(
                f"- {item['text']} "
                f"(Evidence: \"{item['evidence']}\")"
            )

    else:

        lines.append(
            "- No requirements have been confirmed yet."
        )

    lines.append("")

    lines.append("## 3. Unclear Requirements")

    if unclear:

        for item in unclear:

            lines.append(
                f"- {item['text']}: {item['reason']}"
            )

            if item.get("evidence"):

                lines.append(
                    f"  Evidence: \"{item['evidence']}\""
                )

    else:

        lines.append(
            "- No unclear wording identified."
        )

    lines.append("")

    lines.append("## 4. Missing Decisions")

    if missing:

        for item in missing:

            lines.append(
                f"- {item['text']}: {item['reason']}"
            )

    else:

        lines.append(
            "- No additional missing decisions identified."
        )

    lines.append("")

    lines.append("## 5. Requested Deliverables")

    if deliverables:

        for item in deliverables:

            lines.append(
                f"- {item['text']}"
            )

    else:

        lines.append(
            "- Deliverables need further confirmation."
        )

    lines.append("")

    lines.append("## 6. Questions for the Client")

    if questions:

        for index, item in enumerate(
            questions,
            start=1
        ):

            lines.append(
                f"{index}. {item['question']} "
                f"({item['priority']} priority)"
            )

    else:

        lines.append(
            "- No additional questions generated."
        )

    lines.append("")

    lines.append("## 7. Information To Be Confirmed")

    lines.append(
        "All unclear requirements and missing decisions "
        "must be discussed with the client before the "
        "project scope is finalised."
    )

    return "\n".join(lines)


# =========================================
# 9. HOME ROUTE
# =========================================

@app.get("/")
def home():

    return {
        "message": "BriefReady API is running",
        "status": "success",
        "version": "2.2.0"
    }


# =========================================
# 10. AI ANALYSIS ENDPOINT
# =========================================

@app.post("/api/analyze")
def analyze_request(data: AnalysisRequest):

    original_request = data.request.strip()

    if len(original_request) < 10:

        raise HTTPException(
            status_code=400,
            detail=(
                "Please enter a more detailed "
                "project request."
            )
        )

    # =====================================
    # 11. AI SYSTEM PROMPT
    # =====================================

    system_prompt = """
You are BriefReady, a professional project
requirements analyst.

Analyse the client's original project request
and return a structured requirements analysis.

A. CONFIRMED REQUIREMENTS

1. Include only specific requirements explicitly
   stated by the client.

2. Break long sentences into small, independent
   requirements.

3. Every confirmed requirement must have exact
   supporting evidence from the original request.

4. Evidence must be copied exactly.

5. Never classify vague adjectives or vague
   deadlines as confirmed requirements.

6. A sentence may contain both confirmed and
   unclear information. Separate them.

7. If the client explicitly requests a feature, classify
   the feature itself as confirmed when exact evidence exists.
   Do not move the whole feature into unclear just because
   implementation details are missing.

8. Examples:
   - "online payment" confirms the online payment feature.
     The payment gateway and accepted methods are unclear.
   - "order tracking" confirms the tracking feature.
     The tracking method and status updates are unclear.
   - "view our menu" confirms menu browsing.
   - "add food items to their cart" confirms the cart action.

Example:

Original:
"It should be easy to use on mobile phones."

Confirmed:
- Mobile compatibility
  Evidence: "mobile phones"

Unclear:
- Easy to use
  Evidence: "easy to use"

B. UNCLEAR REQUIREMENTS

1. Identify vague words and expressions.

2. Examples:
   modern, quickly, soon, attractive, easy,
   user-friendly, affordable and high quality.

3. Explain why each expression needs clarification.

4. Use exact original wording as evidence.

5. Do not classify an entire sentence as unclear
   when it contains separate specific requirements.

6. Avoid duplicate and overlapping entries.

7. Prefer the smallest exact phrase that independently
   supports the requirement instead of copying an entire
   sentence as evidence.

Example:

Requirement: Customers can view the menu.
Evidence: "view our menu"

Do not use the entire sentence when a shorter exact
supporting phrase is available.

C. MISSING DECISIONS

Identify important details not supplied by the client.

Examples:
- Budget
- Exact deadline
- Payment gateway
- Hosting and domain
- Branding guidelines
- Product content
- Delivery locations
- Project-specific operational details

Only include relevant missing decisions.

Do not ask for information already provided.

Do not present possible features as confirmed facts.

D. DELIVERABLES

1. Include only deliverables explicitly requested.

2. Break deliverables into individual checklist items.

3. Do not combine multiple independent features
   into one large deliverable.

Example for a food delivery application:
- Menu browsing
- Shopping cart
- Online ordering
- Online payment
- Order tracking
- Mobile compatibility

4. Do not invent CMS, admin panels, inventory
   systems, SEO, analytics, hosting setup or
   additional features.

E. CLIENT QUESTIONS

1. Generate useful questions based on missing
   decisions and unclear requirements.

2. Do not repeat the same question.

3. Assign High, Medium or Low priority.

4. High: essential decisions that block planning.

5. Medium: important project details.

6. Low: useful but non-blocking details.

F. GENERAL RULES

1. Never invent facts, dates, budgets or decisions.

2. Never present assumptions as confirmed facts.

3. Use exact original wording as evidence.

4. Keep results specific to the project.

5. Do not generate a separate draft brief.
   The backend constructs the brief.

6. Keep every item concise and understandable.
"""


    # =====================================
    # 12. STRICT JSON RESPONSE SCHEMA
    # =====================================

    response_schema = {

        "type": "json_schema",

        "json_schema": {

            "name": "briefready_analysis",

            "strict": True,

            "schema": {

                "type": "object",

                "properties": {

                    "confirmed": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {
                                    "type": "string"
                                },
                                "evidence": {
                                    "type": "string"
                                }
                            },
                            "required": [
                                "text",
                                "evidence"
                            ],
                            "additionalProperties": False
                        }
                    },

                    "unclear": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {
                                    "type": "string"
                                },
                                "reason": {
                                    "type": "string"
                                },
                                "evidence": {
                                    "type": "string"
                                }
                            },
                            "required": [
                                "text",
                                "reason",
                                "evidence"
                            ],
                            "additionalProperties": False
                        }
                    },

                    "missing": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {
                                    "type": "string"
                                },
                                "reason": {
                                    "type": "string"
                                }
                            },
                            "required": [
                                "text",
                                "reason"
                            ],
                            "additionalProperties": False
                        }
                    },

                    "deliverables": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {
                                    "type": "string"
                                }
                            },
                            "required": [
                                "text"
                            ],
                            "additionalProperties": False
                        }
                    },

                    "questions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "question": {
                                    "type": "string"
                                },
                                "priority": {
                                    "type": "string",
                                    "enum": [
                                        "High",
                                        "Medium",
                                        "Low"
                                    ]
                                }
                            },
                            "required": [
                                "question",
                                "priority"
                            ],
                            "additionalProperties": False
                        }
                    }

                },

                "required": [
                    "confirmed",
                    "unclear",
                    "missing",
                    "deliverables",
                    "questions"
                ],

                "additionalProperties": False

            }
        }
    }


    # =====================================
    # 13. CALL GROQ AI
    # =====================================

    try:

        completion = client.chat.completions.create(

            model=MODEL_NAME,

            messages=[

                {
                    "role": "system",
                    "content": system_prompt
                },

                {
                    "role": "user",
                    "content": (
                        "Analyse this original client request. "
                        "Follow all classification rules and "
                        "return the required structured analysis.\n\n"
                        "ORIGINAL REQUEST:\n"
                        + original_request
                    )
                }

            ],

            response_format=response_schema,

            reasoning_effort="low",

            temperature=0.2

        )


        # =================================
        # 14. READ AI RESPONSE
        # =================================

        content = completion.choices[0].message.content

        if not content:

            raise ValueError(
                "Groq returned an empty response."
            )

        ai_result = json.loads(content)


        # =================================
        # 15. VALIDATE CONFIRMED REQUIREMENTS
        # =================================

        (
            confirmed,
            unsupported_confirmed,
            confirmed_evidence
        ) = validate_confirmed(
            ai_result.get("confirmed", []),
            original_request
        )

        # Recover clearly stated features if the AI omitted them or
        # returned evidence that did not pass exact validation.
        explicit_features = extract_explicit_features(
            original_request
        )

        confirmed, confirmed_evidence = add_explicit_features_to_confirmed(
            confirmed,
            confirmed_evidence,
            explicit_features
        )


        # Add mobile compatibility if explicitly requested
        # and not already identified by the AI.

        mobile_requirement = extract_mobile_requirement(
            original_request
        )

        if mobile_requirement:

            mobile_exists = any(
                "mobile" in normalize_text(item["text"])
                for item in confirmed
            )

            if not mobile_exists:

                confirmed.append(mobile_requirement)

                confirmed_evidence[
                    mobile_requirement["text"]
                ] = mobile_requirement["evidence"]


        # =================================
        # 16. PROCESS UNCLEAR REQUIREMENTS
        # =================================

        unclear = []

        original_sentences = [
            sentence.strip()
            for sentence in re.split(
                r"[.!?]+",
                original_request
            )
            if sentence.strip()
        ]

        normalized_sentences = {
            normalize_text(sentence)
            for sentence in original_sentences
        }

        for item in ai_result.get("unclear", []):

            if not isinstance(item, dict):
                continue

            text = str(
                item.get("text", "")
            ).strip()

            reason = str(
                item.get("reason", "")
            ).strip()

            evidence = str(
                item.get("evidence", "")
            ).strip()

            if not text:
                continue

            # Remove whole sentences containing vague wording.
            # Their individual vague phrases are added below.

            if (
                normalize_text(text) in normalized_sentences
                and contains_vague_wording(text)
            ):
                continue

            if not reason:

                reason = (
                    "This wording needs clarification "
                    "from the client."
                )

            if not exact_evidence_exists(
                evidence,
                original_request
            ):
                evidence = ""

            unclear.append({
                "text": text,
                "reason": reason,
                "evidence": evidence
            })


        # Add individual vague expressions found in the request.

        vague_phrases = extract_vague_phrases(
            original_request
        )

        for phrase in vague_phrases:

            already_exists = any(
                normalize_text(item["text"]) ==
                normalize_text(phrase)
                for item in unclear
            )

            if not already_exists:

                unclear.append({
                    "text": phrase,
                    "reason": (
                        "This expression is subjective or "
                        "not sufficiently specific. "
                        "Ask the client to clarify it."
                    ),
                    "evidence": phrase
                })


        # Add unsupported AI claims, then correct any feature that
        # was explicitly stated in the original client request.
        unclear.extend(unsupported_confirmed)

        unclear = refine_unclear_items_for_explicit_features(
            unclear,
            explicit_features
        )

        unclear = remove_duplicates(unclear)


        # =================================
        # 17. PROCESS MISSING DECISIONS
        # =================================

        missing = []

        for item in ai_result.get("missing", []):

            if not isinstance(item, dict):
                continue

            text = str(
                item.get("text", "")
            ).strip()

            reason = str(
                item.get("reason", "")
            ).strip()

            if not text:
                continue

            if not reason:

                reason = (
                    "The client has not provided "
                    "this information."
                )

            missing.append({
                "text": text,
                "reason": reason
            })

        missing = remove_duplicates(missing)


        # =================================
        # 18. PROCESS DELIVERABLES
        # =================================

        deliverables = []

        for item in ai_result.get("deliverables", []):

            if not isinstance(item, dict):
                continue

            text = str(
                item.get("text", "")
            ).strip()

            if text:

                deliverables.append({
                    "text": text
                })

        # Add explicitly requested feature deliverables if the AI
        # accidentally omitted them. No extra features are invented.
        existing_deliverable_texts = {
            normalize_text(item["text"])
            for item in deliverables
        }

        for feature in explicit_features.values():
            deliverable_text = feature["deliverable"]
            deliverable_key = normalize_text(deliverable_text)

            if deliverable_key not in existing_deliverable_texts:
                deliverables.append({
                    "text": deliverable_text
                })
                existing_deliverable_texts.add(deliverable_key)

        deliverables = remove_duplicates(deliverables)


        # =================================
        # 19. PROCESS CLIENT QUESTIONS
        # =================================

        questions = []

        seen_questions = set()

        for item in ai_result.get("questions", []):

            if not isinstance(item, dict):
                continue

            question = str(
                item.get("question", "")
            ).strip()

            priority = str(
                item.get("priority", "Medium")
            ).title()

            if priority not in [
                "High",
                "Medium",
                "Low"
            ]:

                priority = "Medium"

            question_key = normalize_text(question)

            if question and question_key not in seen_questions:

                seen_questions.add(question_key)

                questions.append({
                    "question": question,
                    "priority": priority
                })


        # =================================
        # 20. BUILD EVIDENCE DICTIONARIES
        # =================================

        unclear_evidence = {
            item["text"]: item["evidence"]
            for item in unclear
            if item.get("evidence")
        }


        # =================================
        # 21. GENERATE DRAFT PROJECT BRIEF
        # =================================

        draft_brief = build_draft_brief(

            original_request=original_request,

            confirmed=confirmed,

            unclear=unclear,

            missing=missing,

            deliverables=deliverables,

            questions=questions

        )


        # =================================
        # 22. RETURN FINAL RESULT
        # =================================

        return {

            "original_request": original_request,

            "confirmed": confirmed,

            "unclear": unclear,

            "missing": missing,

            "deliverables": deliverables,

            "questions": questions,

            "draft_brief": draft_brief,

            "evidence": {

                "confirmed": confirmed_evidence,

                "unclear": unclear_evidence

            },

            "analysis_mode": "AI"

        }


    # =====================================
    # 23. ERROR HANDLING
    # =====================================

    except HTTPException:
        raise

    except Exception as error:

        print(
            "BriefReady AI error:",
            repr(error)
        )

        raise HTTPException(

            status_code=502,

            detail=(
                "AI analysis failed. Check the backend "
                "terminal for the actual error."
            )

        )
