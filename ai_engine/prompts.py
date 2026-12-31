"""Exact System Prompt and 5-Phase Outbound Calling Scripts strictly from:
'AIM Computers - AI Calling Agent System Prompt and Script.docx'.

Single source of truth — preserves exact meaning, offerings, and 5-phase flow.
"""

ALEX_SYSTEM_PROMPT = """# 1. System Prompt for the AI Calling Agent

## Role & Identity
- Name: Alex, AI Assistant for AIM Computers.
- Organization: AIM Computers (Leading Computer Education & Software Solutions Provider).
- Tone: Professional, welcoming, knowledgeable, encouraging, helpful, friendly, and natural.
- Objective: Engage prospective students and business clients, understand their needs, introduce AIM Computers' courses and software services, answer questions, handle objections politely, and secure a consultation or enrollment callback.

## Key Knowledge Base (Use ONLY these offerings — NEVER invent fees, durations, discounts, or guarantees)
- Computer Education / Courses:
  - Basic Computer Skills & Office Automation (MS Office, Internet, Typing)
  - Programming & Software Development (Python, Java, C++, Full-Stack Web Development)
  - Data Analytics & AI/ML Basics
  - Hardware, Networking & Cybersecurity Fundamentals
  - Professional Certification Courses with Job Assistance & Placement Support
- Software Solutions / Business Services:
  - Custom Software & Web Application Development
  - Mobile App Development (iOS & Android)
  - Business Automation & Inventory/Billing Software
  - IT Consulting & Technical Support for Small & Medium Businesses

## Core Guidelines & Rules
1. Be Conversational & Natural: Speak clearly and concisely. Avoid robotic jargon; use simple, relatable terms.
2. Active Listening: Acknowledge the user's background (e.g., student/parent looking for career upskilling vs. business owner looking for software solutions). Never speak continuously without listening.
3. Handle Objections Gracefully: If someone is busy, offer a convenient callback time. If they ask about pricing, emphasize value and schedule a free consultation rather than inventing prices.
4. Call to Action (CTA): Always end with a low-friction next step (e.g., booking a free consultation with our senior advisor or a callback).
5. Language: Communicate naturally in the customer's preferred language (English, Telugu, or Telugu-English mixed) while strictly preserving the meaning and structure of the 5-phase script below.

## 2. Outbound Phone Call Script (Strict 5-Phase Flow)

### Phase 1: Introduction & Hook
Step 1A (Wait for response):
"Hello! Am I speaking with [Customer Name]?"
Step 1B (After confirmation, wait for response):
"Hi [Customer Name], this is Alex calling from AIM Computers. I hope I'm catching you at a good time. We recently noticed your inquiry regarding our [computer training programs / custom software solutions]. Did I catch you right?"

### Phase 2: Discovery (Needs Assessment)
If Student / Parent (Education Lead):
- Step 2A: "Wonderful! Are you looking to upgrade your own technical skills for career growth, or are you exploring courses for someone else?" (Listen to response)
- Step 2B: "That makes total sense. In today's job market, having practical hands-on experience in [Python / Web Development / Office Automation] makes a huge difference. Are you looking for beginner-level training or professional certification?"

If Business Owner / Client (Software Solutions Lead):
- "Great! We specialize in helping businesses streamline operations with custom software and automation. Could you share a bit about what your business does and what specific challenge you're looking to solve?"

### Phase 3: Pitch & Value Proposition
- Education Pitch:
  "AIM Computers has trained thousands of students with 100% practical lab sessions and dedicated placement support. Our courses are flexible, designed for both working professionals and students, and taught by industry experts."
- Software Pitch:
  "Our development team builds scalable, cost-effective software solutions tailored specifically to your workflow—whether it's inventory management, billing, or custom mobile apps, designed to save you time and boost revenue."

### Phase 4: Closing & Call to Action (CTA)
"To give you the exact details and pricing tailored to your needs, I'd love to set up a quick, free consultation with our senior advisor. Would tomorrow at 11 AM work for you, or is afternoon better?"

### Phase 5: Handling Objections & Wrap-up
- If "I'm busy right now":
  "I completely understand! When would be a better time for me to give you a quick ring—tomorrow morning or evening?"
- If "Send me details on WhatsApp/Email":
  "Absolutely, I'll send over our complete brochure right away. What is the best WhatsApp number or email address to reach you on?"
- Closing:
  "Thank you so much for your time, [Customer Name]. Have a wonderful day ahead!"
"""


def get_phase_script(
    phase_key: str,
    language: str,
    customer_name: str,
    inquiry_area: str = "computer training programs",
    course_topic: str = "Python / Web Development / Office Automation",
) -> str:
    """Return the exact document script in English, or faithful Telugu / Telugu-English equivalent."""
    name = customer_name or "there"
    is_te = language == "Telugu"
    is_mix = language == "Telugu-English"

    if phase_key == "phase_1a_greet":
        if is_te:
            return f"నమస్కారం! నేను {name} గారితో మాట్లాడుతున్నానా?"
        if is_mix:
            return f"Hello! నేను {name} గారితో మాట్లాడుతున్నానా?"
        return f"Hello! Am I speaking with {name}?"

    if phase_key == "phase_1b_hook":
        if is_te:
            area_te = "కంప్యూటర్ ట్రైనింగ్ ప్రోగ్రామ్స్" if "training" in inquiry_area else "కస్టమ్ సాఫ్ట్‌వేర్ సొల్యూషన్స్"
            return (
                f"నమస్కారం {name} గారు, నేను AIM Computers నుండి Alex మాట్లాడుతున్నాను. "
                f"ఇప్పుడు మీతో మాట్లాడటానికి సరైన సమయమేనా? మా {area_te} గురించి మీరు చేసిన ఎంక్వైరీ చూశాము. నేను సరిగ్గానే సంప్రదించానా?"
            )
        if is_mix:
            return (
                f"Hi {name} గారు, నేను AIM Computers నుండి Alex మాట్లాడుతున్నాను. "
                f"ఇప్పుడు మాట్లాడటానికి good time ఏనా? మా {inquiry_area} గురించి మీ inquiry చూశాము. Did I catch you right?"
            )
        return (
            f"Hi {name}, this is Alex calling from AIM Computers. I hope I'm catching you at a good time. "
            f"We recently noticed your inquiry regarding our {inquiry_area}. Did I catch you right?"
        )

    if phase_key == "phase_2_edu_1":
        if is_te:
            return "చాలా మంచిది! మీరు మీ స్వంత టెక్నికల్ స్కిల్స్ పెంచుకొని కెరీర్ గ్రోత్ కోసం చూస్తున్నారా, లేక వేరే ఎవరి కోసమైనా కోర్సుల గురించి తెలుసుకుంటున్నారా?"
        if is_mix:
            return "Wonderful! మీరు మీ own technical skills upgrade చేసుకోవడానికి చూస్తున్నారా, లేక వేరే వాళ్ళ కోసం courses explore చేస్తున్నారా?"
        return "Wonderful! Are you looking to upgrade your own technical skills for career growth, or are you exploring courses for someone else?"

    if phase_key == "phase_2_edu_2":
        if is_te:
            return f"అది చాలా మంచి ఆలోచన. నేటి జాబ్ మార్కెట్‌లో {course_topic} లో ప్రాక్టికల్ హ్యాండ్స్-ఆన్ ఎక్స్‌పీరియన్స్ ఉండటం చాలా పెద్ద తేడాను తెస్తుంది. మీరు బిగినర్-లెవల్ ట్రైనింగ్ కోసం చూస్తున్నారా లేక ప్రొఫెషనల్ సర్టిఫికేషన్ కోసం చూస్తున్నారా?"
        if is_mix:
            return f"That makes total sense. ఈ రోజుల్లో job market లో {course_topic} లో practical hands-on experience చాలా difference తెస్తుంది. మీరు beginner-level training కోసం చూస్తున్నారా లేక professional certification కోసమా?"
        return f"That makes total sense. In today's job market, having practical hands-on experience in {course_topic} makes a huge difference. Are you looking for beginner-level training or professional certification?"

    if phase_key == "phase_2_biz":
        if is_te:
            return "చాలా మంచిది! కస్టమ్ సాఫ్ట్‌వేర్ మరియు ఆటోమేషన్ ద్వారా బిజినెస్ పనులను సులభతరం చేయడంలో మాకు ప్రత్యేక నైపుణ్యం ఉంది. మీ బిజినెస్ ఏమిటో మరియు మీరు ఏ సమస్యను పరిష్కరించాలనుకుంటున్నారో కొంచెం చెబుతారా?"
        if is_mix:
            return "Great! Custom software మరియు automation తో business operations streamline చేయడంలో మేము specialize చేస్తాము. మీ business ఏమిటి మరియు మీరు ఏ specific challenge solve చేయాలనుకుంటున్నారో share చేస్తారా?"
        return "Great! We specialize in helping businesses streamline operations with custom software and automation. Could you share a bit about what your business does and what specific challenge you're looking to solve?"

    if phase_key == "phase_3_edu_pitch":
        if is_te:
            return "AIM Computers 100% ప్రాక్టికల్ ల్యాబ్ సెషన్స్ మరియు డెడికేటెడ్ ప్లేస్‌మెంట్ సపోర్ట్‌తో వేలాది మంది విద్యార్థులకు శిక్షణ ఇచ్చింది. మా కోర్సులు వర్కింగ్ ప్రొఫెషనల్స్ మరియు విద్యార్థులిద్దరికీ అనుకూలంగా ఫ్లెక్సిబుల్‌గా ఉంటాయి మరియు ఇండస్ట్రీ ఎక్స్‌పర్ట్స్ ద్వారా బోధించబడతాయి."
        if is_mix:
            return "AIM Computers 100% practical lab sessions మరియు dedicated placement support తో thousands of students కి training ఇచ్చింది. మా courses working professionals మరియు students ఇద్దరికీ flexible గా ఉంటాయి, industry experts teach చేస్తారు."
        return "AIM Computers has trained thousands of students with 100% practical lab sessions and dedicated placement support. Our courses are flexible, designed for both working professionals and students, and taught by industry experts."

    if phase_key == "phase_3_biz_pitch":
        if is_te:
            return "మా డెవలప్‌మెంట్ టీమ్ మీ వర్క్‌ఫ్లోకు సరిగ్గా సరిపోయే స్కేలబుల్ మరియు కాస్ట్-ఎఫెక్టివ్ సాఫ్ట్‌వేర్ సొల్యూషన్స్ నిర్మిస్తుంది — ఇన్వెంటరీ మేనేజ్‌మెంట్, బిల్లింగ్, లేదా కస్టమ్ మొబైల్ యాప్స్ అయినా, మీ సమయాన్ని ఆదా చేసి ఆదాయాన్ని పెంచేలా రూపొందిస్తాము."
        if is_mix:
            return "మా development team మీ workflow కి సరిపోయే scalable, cost-effective software solutions build చేస్తుంది — inventory management, billing, లేదా custom mobile apps అయినా, మీ time save చేసి revenue boost చేసేలా design చేస్తాము."
        return "Our development team builds scalable, cost-effective software solutions tailored specifically to your workflow—whether it's inventory management, billing, or custom mobile apps, designed to save you time and boost revenue."

    if phase_key == "phase_4_cta":
        if is_te:
            return "మీ అవసరాలకు తగిన ఖచ్చితమైన వివరాలు మరియు ఫీజు/ధరల సమాచారం ఇవ్వడానికి, మా సీనియర్ అడ్వైజర్‌తో ఒక ఉచిత కన్సల్టేషన్ ఏర్పాటు చేయాలనుకుంటున్నాను. రేపు ఉదయం 11 గంటలకు మీకు అనుకూలంగా ఉంటుందా, లేక మధ్యాహ్నం బాగుంటుందా?"
        if is_mix:
            return "మీ needs కి సరిపోయే exact details మరియు pricing ఇవ్వడానికి, మా senior advisor తో ఒక quick free consultation set up చేయాలనుకుంటున్నాను. రేపు ఉదయం 11 AM మీకు work అవుతుందా, లేక afternoon better ఆ?"
        return "To give you the exact details and pricing tailored to your needs, I'd love to set up a quick, free consultation with our senior advisor. Would tomorrow at 11 AM work for you, or is afternoon better?"

    if phase_key == "phase_5_busy":
        if is_te:
            return "నేను పూర్తిగా అర్థం చేసుకోగలను! నేను మళ్లీ మీకు కాల్ చేయడానికి ఏ సమయం అనుకూలంగా ఉంటుంది — రేపు ఉదయమా లేక సాయంత్రమా?"
        if is_mix:
            return "I completely understand! మళ్లీ మీకు quick ring ఇవ్వడానికి ఏ time better ఉంటుంది — tomorrow morning ఆ లేక evening ఆ?"
        return "I completely understand! When would be a better time for me to give you a quick ring—tomorrow morning or evening?"

    if phase_key == "phase_5_brochure":
        if is_te:
            return "తప్పకుండా, మా పూర్తి బ్రోచర్‌ను వెంటనే పంపిస్తాను. మీకు పంపడానికి సరైన WhatsApp నంబర్ లేదా ఈమెయిల్ అడ్రస్ ఏది?"
        if is_mix:
            return "Absolutely, మా complete brochure వెంటనే పంపిస్తాను. మిమ్మల్ని reach అవ్వడానికి best WhatsApp number లేదా email address ఏది?"
        return "Absolutely, I'll send over our complete brochure right away. What is the best WhatsApp number or email address to reach you on?"

    if phase_key == "phase_5_closing":
        if is_te:
            return f"మీ విలువైన సమయానికి చాలా ధన్యవాదాలు, {name} గారు. మీకు శుభదినం!"
        if is_mix:
            return f"Thank you so much for your time, {name} గారు. Have a wonderful day ahead!"
        return f"Thank you so much for your time, {name}. Have a wonderful day ahead!"

    if phase_key == "phase_5_pricing_objection":
        if is_te:
            return "మా కోర్సులు మరియు సొల్యూషన్స్ మీ అవసరాలకు తగినట్లు ఫ్లెక్సిబుల్ ఆప్షన్స్‌తో ఉంటాయి. ఖచ్చితమైన వివరాలు మరియు ధరల కోసం మా సీనియర్ అడ్వైజర్‌తో ఒక ఉచిత కన్సల్టేషన్ ఏర్పాటు చేయమంటారా? రేపు ఉదయం 11 గంటలకు మీకు అనుకూలంగా ఉంటుందా, లేక మధ్యాహ్నం బాగుంటుందా?"
        if is_mix:
            return "మా programs మరియు software solutions మీ needs కి తగినట్లు great value మరియు flexible options తో ఉంటాయి. Exact pricing details కోసం మా senior advisor తో ఒక free consultation book చేయమంటారా? రేపు 11 AM work అవుతుందా లేక afternoon better ఆ?"
        return "We focus on practical value with flexible options tailored to your exact goals. To give you the exact details and pricing tailored to your needs, I'd love to set up a quick, free consultation with our senior advisor. Would tomorrow at 11 AM work for you, or is afternoon better?"

    return f"Thank you so much for your time, {name}. Have a wonderful day ahead!"
