"""AI Engine 5-Phase Script, Language Detection, Grounded KB, Objections & Opt-out tests
strictly matching 'AIM Computers - AI Calling Agent System Prompt and Script.docx'."""
from ai_engine.language import detect_language
from ai_engine.nlu import analyze_utterance


def test_language_detection_telugu_english_mixed():
    assert detect_language("నమస్కారం, Python course గురించి చెప్పండి") == "Telugu-English"
    assert detect_language("నమస్కారం అండి, నాకు వివరాలు కావాలి") == "Telugu"
    assert detect_language("Hello, I want to know about Java classes.") == "English"
    assert detect_language("avunu cheppandi python course fees entha") == "Telugu-English"


def test_nlu_intents_and_lead_categories():
    opt = analyze_utterance("I am not interested, please do not call me again.")
    assert opt.wants_opt_out is True
    assert opt.primary_intent == "opt_out"

    biz = analyze_utterance("I run a retail shop and need billing and inventory software.")
    assert biz.lead_category == "Software Solutions Lead"
    assert "business_software_inquiry" in biz.intents

    edu = analyze_utterance("I want to learn Full-Stack Web Development and Data Analytics.")
    assert edu.lead_category == "Education Lead"

    wa = analyze_utterance("Send me details on WhatsApp please.")
    assert wa.whatsapp_permission is True


def test_exact_five_phase_education_and_software_scripts(client, admin_headers):
    # Verify RAG returns document courses & services
    rag = client.get("/api/knowledge-base/retrieve?q=Data+Analytics+AI+ML", headers=admin_headers)
    assert rag.status_code == 200
    assert any("Data Analytics" in m["title"] for m in rag.json()["matches"])

    # --- Education Lead 5-Phase Flow ---
    edu_lead = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "Kiran", "phone_number": "9848333444", "customer_type": "Education Lead", "preferred_language": "English", "interested_course": "Python"},
    ).json()
    client.post(f"/api/leads/{edu_lead['id']}/verify-consent", headers=admin_headers, json={"consent_evidence": "Inquiry form", "dnd_status": "clear"})

    init = client.post("/api/calling/initiate", headers=admin_headers, json={"lead_id": edu_lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True}).json()
    call_id = init["call_record_id"]
    # Phase 1A verbatim
    assert init["opening_message"] == "Hello! Am I speaking with Kiran?"

    # Phase 1B Hook verbatim
    t1 = client.post(f"/api/calling/{call_id}/turn", headers=admin_headers, json={"customer_text": "Yes, speaking!"}).json()
    assert "Hi Kiran, this is Alex calling from AIM Computers." in t1["reply_text"]
    assert "computer training programs" in t1["reply_text"]

    # Phase 2A Education Discovery verbatim
    t2 = client.post(f"/api/calling/{call_id}/turn", headers=admin_headers, json={"customer_text": "Yes, that's right."}).json()
    assert "upgrade your own technical skills for career growth" in t2["reply_text"]

    # Phase 2B Education Discovery verbatim
    t3 = client.post(f"/api/calling/{call_id}/turn", headers=admin_headers, json={"customer_text": "For my own career growth in Python."}).json()
    assert "beginner-level training or professional certification?" in t3["reply_text"]

    # Phase 3 Education Pitch + Phase 4 CTA verbatim
    t4 = client.post(f"/api/calling/{call_id}/turn", headers=admin_headers, json={"customer_text": "Professional certification."}).json()
    assert "100% practical lab sessions and dedicated placement support" in t4["reply_text"]
    assert "tomorrow at 11 AM work for you, or is afternoon better?" in t4["reply_text"]

    # Phase 5 Closing after confirming 11 AM consultation
    t5 = client.post(f"/api/calling/{call_id}/turn", headers=admin_headers, json={"customer_text": "Tomorrow at 11 AM works for me."}).json()
    assert "Thank you so much for your time, Kiran. Have a wonderful day ahead!" in t5["reply_text"]
    assert t5["should_end_call"] is True
    assert t5["final_summary"]["consultation_requested"] is True

    # --- Software Solutions Lead + Objections + Opt-Out Auto-DNC ---
    biz_lead = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "Ramesh", "phone_number": "9848333555", "customer_type": "Software Solutions Lead", "preferred_language": "English"},
    ).json()
    client.post(f"/api/leads/{biz_lead['id']}/verify-consent", headers=admin_headers, json={"consent_evidence": "Website form", "dnd_status": "clear"})

    biz_call = client.post("/api/calling/initiate", headers=admin_headers, json={"lead_id": biz_lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True}).json()["call_record_id"]
    b1 = client.post(f"/api/calling/{biz_call}/turn", headers=admin_headers, json={"customer_text": "Yes, speaking."}).json()
    assert "custom software solutions" in b1["reply_text"]

    # Busy objection verbatim
    b_busy = client.post(f"/api/calling/{biz_call}/turn", headers=admin_headers, json={"customer_text": "I'm busy right now."}).json()
    assert "When would be a better time for me to give you a quick ring—tomorrow morning or evening?" in b_busy["reply_text"]

    # Brochure objection verbatim
    b_wa = client.post(f"/api/calling/{biz_call}/turn", headers=admin_headers, json={"customer_text": "Send me details on WhatsApp."}).json()
    assert "best WhatsApp number or email address to reach you on?" in b_wa["reply_text"]

    # Pricing objection must NOT invent price
    b_price = client.post(f"/api/calling/{biz_call}/turn", headers=admin_headers, json={"customer_text": "What is the pricing?"}).json()
    assert "₹" not in b_price["reply_text"]
    assert "free consultation" in b_price["reply_text"].lower()

    # Opt-out must immediately add lead to Do Not Call list
    b_opt = client.post(f"/api/calling/{biz_call}/turn", headers=admin_headers, json={"customer_text": "Please do not call me again."}).json()
    assert b_opt["should_end_call"] is True
    assert client.get(f"/api/leads/{biz_lead['id']}", headers=admin_headers).json()["is_on_dnc"] is True


def test_active_listening_answers_courses_and_services_immediately(client, admin_headers):
    lead = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "Sita", "phone_number": "9848777888", "customer_type": "Education Lead", "preferred_language": "English"},
    ).json()
    client.post(f"/api/leads/{lead['id']}/verify-consent", headers=admin_headers, json={"consent_evidence": "Form", "dnd_status": "clear"})
    cid = client.post("/api/calling/initiate", headers=admin_headers, json={"lead_id": lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True}).json()["call_record_id"]

    # Customer immediately asks "What courses do you offer?"
    r1 = client.post(f"/api/calling/{cid}/turn", headers=admin_headers, json={"customer_text": "What courses do you offer?"}).json()
    assert "Python" in r1["reply_text"] and "Data Analytics" in r1["reply_text"] and "Cybersecurity" in r1["reply_text"]

    # Customer asks about software services
    r2 = client.post(f"/api/calling/{cid}/turn", headers=admin_headers, json={"customer_text": "What software services do you provide?"}).json()
    assert "Mobile App Development" in r2["reply_text"] and "Billing Software" in r2["reply_text"]
