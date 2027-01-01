"""Intent recognition, sentiment analysis, lead category, and course/service extraction
aligned strictly with 'AIM Computers - AI Calling Agent System Prompt and Script.docx'."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class NLUResult:
    intents: List[str] = field(default_factory=list)
    primary_intent: str = "general_question"
    sentiment: str = "neutral"  # positive, neutral, negative
    customer_type: Optional[str] = None
    lead_category: Optional[str] = None  # Education Lead | Software Solutions Lead
    detected_course: Optional[str] = None
    wants_opt_out: bool = False
    whatsapp_permission: bool = False
    callback_time_hint: Optional[str] = None
    consultation_requested: bool = False


INTENT_PATTERNS = {
    "opt_out": [
        "do not call", "don't call", "dont call", "stop calling", "remove my number",
        "opt out", "unsubscribe", "never call", "block", "మళ్లీ కాల్ చేయకండి",
        "మళ్ళీ చేయొద్దు", "కాల్ చేయొద్దు", "call cheyoddu", "malli call cheyakandi",
        "remove number", "dnd",
    ],
    "wrong_number": [
        "wrong number", "wrong person", "not me", "తప్పు నంబర్", "wrong no",
    ],
    "wants_end_call": [
        "bye", "goodbye", "hang up", "have to go", "talk later bye", "end call",
        "సరే బై", "నమస్కారం ఉంటాను", "thank you bye", "ok bye", "ఉంటాను",
    ],
    "not_interested": [
        "not interested", "no thanks", "no thank you", "don't need", "dont need",
        "no need", "అవసరం లేదు", "ఇష్టం లేదు", "vaddu", "voddu", "avasaram ledu",
        "interest ledu", "వద్దు",
    ],
    "asking_if_human": [
        "are you human", "are you a robot", "are you ai", "real person", "bot",
        "మీరు మనిషా", "మీరు ai ఆ", "మీరు ఎవరు", "who are you", "who is this",
        "robot", "computer voice",
    ],
    "speak_to_human": [
        "speak to a human", "talk to a human", "senior advisor", "manager", "counselor",
        "counsellor", "advisor", "human agent", "మనిషితో మాట్లాడాలి", "సార్ తో మాట్లాడాలి",
    ],
    "busy": [
        "i am busy", "i'm busy", "busy right now", "busy", "driving", "in a meeting",
        "call later", "not a good time", "బిజీగా ఉన్నాను", "బిజీ", "తర్వాత", "tarvata",
        "busy ga", "ippudu kudaradu", "ఇప్పుడు కుదరదు", "సమయం లేదు",
    ],
    "wants_consultation": [
        "consultation", "11 am", "11am", "11 గంటలకు", "afternoon", "మధ్యాహ్నం",
        "book consultation", "schedule consultation", "tomorrow at 11", "visit",
        "appointment", "counseling", "counselling", "కన్సల్టేషన్", "వస్తాను", "రేపు 11",
    ],
    "wants_callback": [
        "call me back", "callback", "call back", "call tomorrow", "call evening",
        "call morning", "tomorrow morning", "tomorrow evening", "quick ring",
        "మళ్లీ కాల్", "తిరిగి కాల్", "call cheyandi", "repu call", "evening call",
        "morning call", "రేపు ఉదయం", "రేపు సాయంత్రం", "సాయంత్రం చేయండి",
    ],
    "wants_whatsapp": [
        "whatsapp", "send details", "send brochure", "send me details", "email",
        "send message", "brochure", "వివరాలు పంపండి", "వాట్సాప్", "బ్రోచర్",
        "details pampandi", "మెసేజ్ పంపండి", "పంపండి",
    ],
    "asking_fees": [
        "fee", "fees", "cost", "price", "pricing", "charges", "how much",
        "ఫీజు", "ఫీజ్", "ధర", "ఎంత", "entha", "fees entha",
    ],
    "asking_courses_list": [
        "what courses", "which courses", "courses available", "list of courses",
        "tell me about courses", "ఏ కోర్సులు", "కోర్సులు ఏమున్నాయి", "ఏమేమి కోర్సులు",
        "courses enti", "courses emunnayi", "em courses", "కోర్సుల వివరాలు",
    ],
    "asking_services_list": [
        "what services", "software services", "what do you build", "ఏ సర్వీసులు",
        "సాఫ్ట్‌వేర్ సేవలు", "services enti",
    ],
    "asking_placement": [
        "placement", "placements", "job assistance", "job support", "get a job", "ప్లేస్‌మెంట్", "ప్లేస్మెంట్",
    ],
    "business_software_inquiry": [
        "software", "billing", "inventory", "website", "web app", "web application",
        "mobile app", "ios", "android", "automation", "it consulting", "technical support",
        "my business", "business", "shop", "store", "company", "workflow",
        "బిజినెస్", "వ్యాపారం", "సాఫ్ట్‌వేర్", "బిల్లింగ్", "ఇన్వెంటరీ", "మొబైల్ యాప్",
    ],
    "interested_course": [
        "interested", "want to learn", "upgrade", "skills", "career growth", "course",
        "courses", "training", "beginner", "certification", "placement", "job assistance",
        "ms office", "office automation", "internet", "typing", "python", "java", "c++",
        "full-stack", "web development", "data analytics", "ai/ml", "machine learning",
        "hardware", "networking", "cybersecurity",
        "నేర్చుకోవాలి", "నేర్చుకోవాలనుకుంటున్నాను", "కోర్స్", "చేరాలి", "పైథాన్", "జావా",
        "ఎంఎస్ ఆఫీస్", "కంప్యూటర్", "ట్రైనింగ్", "సర్టిఫికేషన్",
    ],
    "affirmative": [
        "yes", "yeah", "yep", "speaking", "this is", "sure", "okay", "ok", "fine",
        "go ahead", "tell me", "good time", "hello", "hi", "ha", "haa", "haan",
        "అవును", "చెప్పండి", "సరే", "హలో", "నమస్కారం", "నమస్తే", "మాట్లాడుతున్నాను",
        "avunu", "cheppandi", "cheppu", "sare", "namaskaram",
    ],
}

COURSE_KEYWORDS = {
    "Basic Computer Skills & Office Automation (MS Office, Internet, Typing)": [
        "ms office", "office automation", "basic computer", "typing", "internet",
        "excel", "word", "ఎంఎస్ ఆఫీస్", "ఆఫీస్ ఆటోమేషన్", "టైపింగ్",
    ],
    "Python": ["python", "పైథాన్"],
    "Java": ["java", "జావా"],
    "C++": ["c++", "cpp", "సి++"],
    "Full-Stack Web Development": ["full-stack", "full stack", "web development", "web dev", "వెబ్ డెవలప్‌మెంట్"],
    "Data Analytics & AI/ML Basics": ["data analytics", "ai/ml", "machine learning", "ai ml", "data science", "డేటా అనలిటిక్స్"],
    "Hardware, Networking & Cybersecurity Fundamentals": ["hardware", "networking", "cybersecurity", "cyber security", "హార్డ్‌వేర్", "నెట్‌వర్కింగ్"],
    "Professional Certification Courses": ["certification", "professional certification", "సర్టిఫికేషన్"],
}

SERVICE_KEYWORDS = {
    "Custom Software & Web Application Development": ["custom software", "web application", "web app", "website", "కస్టమ్ సాఫ్ట్‌వేర్"],
    "Mobile App Development (iOS & Android)": ["mobile app", "ios", "android", "మొబైల్ యాప్"],
    "Business Automation & Inventory/Billing Software": ["inventory", "billing", "automation", "బిల్లింగ్", "ఇన్వెంటరీ"],
    "IT Consulting & Technical Support": ["it consulting", "technical support", "consulting", "ఐటి కన్సల్టింగ్"],
}

SEGMENT_KEYWORDS = {
    "Parent": ["my son", "my daughter", "my child", "someone else", "for my kid", "నా కొడుకు", "నా కూతురు", "abbayi", "ammayi", "వేరే వాళ్ళ", "పిల్లల"],
    "Business Owner": ["business", "shop", "company", "owner", "store", "billing", "inventory", "workflow", "client", "బిజినెస్", "వ్యాపారం", "షాప్"],
    "Working Professional": ["working", "job", "employee", "career growth", "upskill", "ఉద్యోగం", "వర్కింగ్"],
    "Student": ["student", "studying", "college", "degree", "btech", "b.tech", "my own", "beginner", "certification", "చదువుతున్నాను", "విద్యార్థి", "నా స్వంత"],
}


def analyze_utterance(text: str) -> NLUResult:
    lower = f" {(text or '').strip().lower()} "
    intents: List[str] = []

    for intent, patterns in INTENT_PATTERNS.items():
        if any(p in lower for p in patterns):
            intents.append(intent)

    detected_course = None
    for course_name, kws in COURSE_KEYWORDS.items():
        if any(kw in lower for kw in kws):
            detected_course = course_name
            break
    if not detected_course:
        for svc_name, kws in SERVICE_KEYWORDS.items():
            if any(kw in lower for kw in kws):
                detected_course = svc_name
                break

    customer_type = None
    for seg, kws in SEGMENT_KEYWORDS.items():
        if any(kw in lower for kw in kws):
            customer_type = seg
            break

    lead_category = None
    if customer_type == "Business Owner" or "business_software_inquiry" in intents or "asking_services_list" in intents:
        lead_category = "Software Solutions Lead"
    elif customer_type in ("Student", "Parent", "Working Professional") or "interested_course" in intents or "asking_courses_list" in intents:
        lead_category = "Education Lead"

    wants_opt_out = "opt_out" in intents
    whatsapp_permission = (
        "wants_whatsapp" in intents
        and not any(neg in lower for neg in ["no whatsapp", "don't send", "vaddu", "వద్దు"])
    ) or ("@" in lower)

    callback_time_hint = None
    for hint in [
        "tomorrow at 11 am", "tomorrow 11 am", "11 am", "11am",
        "tomorrow morning", "tomorrow afternoon", "tomorrow evening", "tomorrow",
        "afternoon", "evening", "morning", "weekend",
        "రేపు ఉదయం", "రేపు సాయంత్రం", "రేపు 11", "11 గంటలకు", "రేపు", "సాయంత్రం", "మధ్యాహ్నం",
    ]:
        if hint in lower:
            callback_time_hint = hint
            break

    consultation_requested = "wants_consultation" in intents or any(
        k in lower for k in ["11 am", "11am", "11 గంటలకు", "afternoon", "మధ్యాహ్నం", "consultation", "కన్సల్టేషన్", "senior advisor"]
    )

    priority = [
        "opt_out",
        "wrong_number",
        "asking_if_human",
        "wants_end_call",
        "not_interested",
        "busy",
        "wants_whatsapp",
        "wants_consultation",
        "wants_callback",
        "asking_fees",
        "asking_courses_list",
        "asking_services_list",
        "asking_placement",
        "speak_to_human",
        "business_software_inquiry",
        "interested_course",
        "affirmative",
    ]
    primary_intent = "general_question"
    for p in priority:
        if p in intents:
            primary_intent = p
            break

    if primary_intent in ("opt_out", "not_interested", "wrong_number"):
        sentiment = "negative"
    elif primary_intent in (
        "interested_course", "wants_consultation", "wants_callback", "wants_whatsapp",
        "business_software_inquiry", "asking_courses_list", "asking_services_list",
        "asking_placement", "affirmative",
    ):
        sentiment = "positive"
    else:
        sentiment = "neutral"

    return NLUResult(
        intents=intents or ["general_question"],
        primary_intent=primary_intent,
        sentiment=sentiment,
        customer_type=customer_type,
        lead_category=lead_category,
        detected_course=detected_course,
        wants_opt_out=wants_opt_out,
        whatsapp_permission=whatsapp_permission,
        callback_time_hint=callback_time_hint,
        consultation_requested=consultation_requested,
    )
