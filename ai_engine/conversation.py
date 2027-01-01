"""Stateful 5-Phase AI Voice Conversation Engine for Alex (AIM Computers).

Strictly follows the 5-phase calling script in:
'AIM Computers - AI Calling Agent System Prompt and Script.docx'
  Phase 1: Introduction & Hook (Step 1A name check -> wait -> Step 1B hook -> wait)
  Phase 2: Discovery (Education Lead 2-step vs Software Solutions Lead discovery)
  Phase 3: Pitch & Value Proposition (Education Pitch vs Software Pitch)
  Phase 4: Closing & Call to Action (Free consultation tomorrow at 11 AM or afternoon)
  Phase 5: Handling Objections & Wrap-up (Busy, WhatsApp/Email brochure, Pricing, Closing)
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ai_engine.knowledge_base import format_kb_context, retrieve_knowledge
from ai_engine.language import detect_language
from ai_engine.llm_providers import get_llm_provider
from ai_engine.nlu import NLUResult, analyze_utterance
from ai_engine.prompts import ALEX_SYSTEM_PROMPT, get_phase_script
from database.models import AIAgentConfig, CallRecord, Lead


PHASE_ORDER = [
    "phase_1a_greet",
    "phase_1b_hook",
    "phase_2_edu_1",
    "phase_2_edu_2",
    "phase_2_biz",
    "phase_3_pitch",
    "phase_4_cta",
    "phase_5_wrapup",
]

PHASE_LABELS = {
    "phase_1a_greet": "Phase 1: Introduction (Confirm Name)",
    "phase_1b_hook": "Phase 1: Hook & Context",
    "phase_2_edu_1": "Phase 2: Discovery (Education Lead)",
    "phase_2_edu_2": "Phase 2: Discovery (Skill Level / Goal)",
    "phase_2_biz": "Phase 2: Discovery (Software Solutions Lead)",
    "phase_3_pitch": "Phase 3: Pitch & Value Proposition",
    "phase_4_cta": "Phase 4: Closing & CTA (Free Consultation)",
    "phase_5_objection": "Phase 5: Objection Handling",
    "phase_5_wrapup": "Phase 5: Wrap-up & Closing",
}


class ConversationEngine:
    """Orchestrates strict 5-phase calls for Alex grounded in the uploaded document."""

    def __init__(self, db: Session):
        self.db = db

    def get_agent_config(self) -> AIAgentConfig:
        cfg = self.db.query(AIAgentConfig).first()
        if cfg:
            return cfg
        return AIAgentConfig(
            name="Alex",
            organization="AIM Computers",
            role_description="AI Assistant for AIM Computers",
            primary_system_prompt=ALEX_SYSTEM_PROMPT,
            default_language="English",
        )

    def _is_software_lead(self, lead: Optional[Lead], nlu: Optional[NLUResult] = None) -> bool:
        if nlu and nlu.lead_category == "Software Solutions Lead":
            return True
        if lead:
            ctype = (lead.customer_type or "").lower()
            if any(k in ctype for k in ("business", "software", "client")):
                return True
            if lead.business_requirements and lead.business_requirements.strip():
                return True
        return False

    def create_opening_turn(
        self,
        lead: Lead,
        language_override: Optional[str] = None,
        recording_consent_prompt: bool = False,
    ) -> Dict[str, Any]:
        """Phase 1 Step 1A: 'Hello! Am I speaking with [Customer Name]?' (Wait for response)."""
        lang = language_override or lead.preferred_language or "English"
        if lang not in ("English", "Telugu", "Telugu-English"):
            lang = "English"
        opening = get_phase_script("phase_1a_greet", lang, lead.full_name)
        return {
            "role": "assistant",
            "text": opening,
            "language": lang,
            "intent": "phase_1a_greet",
            "phase": "phase_1a_greet",
            "interrupted": False,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _last_assistant_phase(self, transcript: List[Dict[str, Any]]) -> str:
        for turn in reversed(transcript):
            if turn.get("role") == "assistant":
                return str(turn.get("phase") or turn.get("intent") or "phase_1a_greet")
        return "phase_1a_greet"

    async def process_customer_turn(
        self,
        call: CallRecord,
        customer_text: str,
        interrupted_agent: bool = False,
        custom_script_notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        agent_cfg = self.get_agent_config()
        transcript: List[Dict[str, Any]] = list(call.transcript or [])
        prev_phase = self._last_assistant_phase(transcript)

        if interrupted_agent and transcript and transcript[-1].get("role") == "assistant":
            transcript[-1]["interrupted"] = True

        detected_lang = (
            detect_language(customer_text, fallback=call.detected_language or agent_cfg.default_language)
            if agent_cfg.enable_auto_language_detection
            else (call.detected_language or agent_cfg.default_language)
        )
        if detected_lang not in ("English", "Telugu", "Telugu-English"):
            detected_lang = "English"

        nlu = analyze_utterance(customer_text)
        now_iso = datetime.now(timezone.utc).isoformat()
        transcript.append(
            {
                "role": "customer",
                "text": customer_text.strip(),
                "language": detected_lang,
                "intent": nlu.primary_intent,
                "interrupted": interrupted_agent,
                "timestamp": now_iso,
            }
        )

        kb_matches = retrieve_knowledge(self.db, customer_text, top_k=3)
        kb_context = format_kb_context(kb_matches)

        # Compute exact next phase & verbatim script line from the uploaded document
        next_phase, reply_text, should_end_call = self._advance_five_phase_script(
            prev_phase=prev_phase,
            nlu=nlu,
            language=detected_lang,
            lead=call.lead,
            kb_matches=kb_matches,
        )

        # If a live LLM (Groq/OpenAI) is configured AND we're answering a free-form KB question mid-call,
        # let the LLM formulate a concise natural response grounded strictly in the document prompt + KB.
        # For core scripted transitions (Phase 1A/1B/2/3/4/5), preserve the exact document wording!
        if not should_end_call and next_phase not in (
            "phase_1b_hook", "phase_2_edu_1", "phase_2_edu_2", "phase_2_biz",
            "phase_3_pitch", "phase_4_cta", "phase_5_objection", "phase_5_wrapup",
        ):
            llm = get_llm_provider()
            if llm.is_configured():
                try:
                    llm_messages = self._build_llm_messages(
                        agent_cfg=agent_cfg,
                        lead=call.lead,
                        transcript=transcript,
                        kb_context=kb_context,
                        detected_lang=detected_lang,
                        next_phase_label=PHASE_LABELS.get(next_phase, next_phase),
                        custom_script_notes=custom_script_notes,
                    )
                    generated = await llm.generate_reply(
                        messages=llm_messages,
                        temperature=agent_cfg.temperature,
                        max_tokens=agent_cfg.max_tokens,
                    )
                    if generated:
                        reply_text = generated
                except Exception:
                    pass

        assistant_turn = {
            "role": "assistant",
            "text": reply_text,
            "language": detected_lang,
            "intent": next_phase,
            "phase": next_phase,
            "interrupted": False,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        transcript.append(assistant_turn)

        intents_set = list(dict.fromkeys(list(call.detected_intents or []) + nlu.intents))
        call.transcript = transcript
        call.detected_language = detected_lang
        call.detected_intents = intents_set
        call.sentiment = nlu.sentiment

        if nlu.whatsapp_permission:
            call.whatsapp_permission_granted = True
        if nlu.callback_time_hint:
            call.next_callback_time = nlu.callback_time_hint
            call.follow_up_required = True
        if nlu.consultation_requested or nlu.primary_intent in ("interested_course", "wants_consultation", "business_software_inquiry"):
            call.interest_level = "high"
            call.follow_up_required = True
        elif nlu.primary_intent in ("asking_fees", "wants_callback", "wants_whatsapp", "busy"):
            if call.interest_level != "high":
                call.interest_level = "medium"
            call.follow_up_required = True
        elif nlu.primary_intent in ("opt_out", "not_interested"):
            call.interest_level = "none"
            call.follow_up_required = False

        if call.lead:
            if nlu.lead_category and call.lead.customer_type in ("Other", "Student"):
                call.lead.customer_type = nlu.lead_category
            elif nlu.customer_type and call.lead.customer_type == "Other":
                call.lead.customer_type = nlu.customer_type
            if nlu.detected_course and not call.lead.interested_course:
                call.lead.interested_course = nlu.detected_course
            if nlu.callback_time_hint:
                call.lead.preferred_callback_time = nlu.callback_time_hint

        self.db.commit()
        self.db.refresh(call)

        return {
            "reply_text": reply_text,
            "detected_language": detected_lang,
            "current_phase": next_phase,
            "phase_label": PHASE_LABELS.get(next_phase, next_phase),
            "nlu": {
                "primary_intent": nlu.primary_intent,
                "intents": nlu.intents,
                "sentiment": nlu.sentiment,
                "customer_type": nlu.customer_type,
                "lead_category": nlu.lead_category,
                "detected_course": nlu.detected_course,
                "wants_opt_out": nlu.wants_opt_out,
                "whatsapp_permission": nlu.whatsapp_permission,
                "callback_time_hint": nlu.callback_time_hint,
                "consultation_requested": nlu.consultation_requested,
            },
            "kb_sources": [{"id": m.id, "title": m.title, "category": m.category} for m in kb_matches],
            "should_end_call": should_end_call,
            "transcript_length": len(transcript),
        }

    def _advance_five_phase_script(
        self,
        prev_phase: str,
        nlu: NLUResult,
        language: str,
        lead: Optional[Lead],
        kb_matches: list,
    ) -> tuple[str, str, bool]:
        """Exact 5-phase state transitions strictly matching the uploaded DOCX script."""
        name = lead.full_name if lead else "there"
        is_software = self._is_software_lead(lead, nlu)
        inquiry_area = "custom software solutions" if is_software else "computer training programs"
        course_topic = (
            nlu.detected_course
            or (lead.interested_course if (lead and lead.interested_course) else None)
            or "Python / Web Development / Office Automation"
        )

        # --- Universal Phase 5 Objections & Compliance Triggers (can happen at any turn) ---
        if nlu.primary_intent == "opt_out":
            closing = get_phase_script("phase_5_closing", language, name)
            prefix = (
                "మీ preference ని Do Not Call list లో వెంటనే నమోదు చేస్తాను. "
                if language in ("Telugu", "Telugu-English")
                else "Understood—I have immediately recorded your preference on our Do Not Call list. "
            )
            return "phase_5_wrapup", f"{prefix}{closing}", True

        if nlu.primary_intent == "wrong_number":
            msg = (
                f"క్షమించండి! ఇది wrong number అని నోట్ చేసుకుంటాను. {get_phase_script('phase_5_closing', language, name)}"
                if language in ("Telugu", "Telugu-English")
                else f"I apologize for the mix-up! I will mark this as a wrong number. {get_phase_script('phase_5_closing', language, name)}"
            )
            return "phase_5_wrapup", msg, True

        if nlu.primary_intent in ("not_interested", "wants_end_call"):
            return "phase_5_wrapup", get_phase_script("phase_5_closing", language, name), True

        if nlu.primary_intent == "asking_if_human":
            reply = (
                "నేను AIM Computers తరఫున మాట్లాడుతున్న Alex అనే AI Assistant ని. "
                if language in ("Telugu", "Telugu-English")
                else "I'm Alex, an AI assistant calling on behalf of AIM Computers. "
            )
            # Continue smoothly with current phase
            next_line = get_phase_script("phase_1b_hook", language, name, inquiry_area) if prev_phase == "phase_1a_greet" else get_phase_script("phase_4_cta", language, name)
            return prev_phase, f"{reply}{next_line}", False

        if nlu.primary_intent == "busy":
            return "phase_5_objection", get_phase_script("phase_5_busy", language, name), False

        if nlu.primary_intent == "wants_whatsapp":
            return "phase_5_objection", get_phase_script("phase_5_brochure", language, name), False

        if nlu.primary_intent == "asking_fees":
            return "phase_4_cta", get_phase_script("phase_5_pricing_objection", language, name), False

        # Active Listening: Directly answer course/service/placement questions anytime the customer asks!
        if nlu.primary_intent == "asking_courses_list":
            ans = (
                "AIM Computers లో Basic Computer Skills & Office Automation (MS Office, Internet, Typing), "
                "Python, Java, C++, Full-Stack Web Development, Data Analytics & AI/ML Basics, "
                "Hardware, Networking & Cybersecurity, మరియు Job Assistance & Placement Support తో Professional Certification courses అందుబాటులో ఉన్నాయి. "
                "మీరు వీటిలో ఏ కోర్సు గురించి తెలుసుకోవాలనుకుంటున్నారు?"
                if language in ("Telugu", "Telugu-English")
                else "At AIM Computers, we offer Basic Computer Skills & Office Automation (MS Office, Internet, Typing), "
                "Python, Java, C++, Full-Stack Web Development, Data Analytics & AI/ML Basics, "
                "Hardware, Networking & Cybersecurity Fundamentals, and Professional Certification Courses with Job Assistance & Placement Support. "
                "Which of these interests you most?"
            )
            return "phase_2_edu_2", ans, False

        if nlu.primary_intent == "asking_services_list":
            ans = (
                "AIM Computers లో Custom Software & Web Application Development, iOS & Android Mobile App Development, "
                "Business Automation, Inventory & Billing Software, మరియు Small & Medium Businesses కోసం IT Consulting & Technical Support అందిస్తాము. "
                "మీ బిజినెస్ కోసం ఏ సొల్యూషన్ కావాలనుకుంటున్నారు?"
                if language in ("Telugu", "Telugu-English")
                else "At AIM Computers, we provide Custom Software & Web Application Development, Mobile App Development (iOS & Android), "
                "Business Automation & Inventory/Billing Software, and IT Consulting & Technical Support for Small & Medium Businesses. "
                "What specific business challenge are you looking to solve?"
            )
            return "phase_2_biz", ans, False

        if nlu.primary_intent == "asking_placement":
            pitch = get_phase_script("phase_3_edu_pitch", language, name)
            cta = get_phase_script("phase_4_cta", language, name)
            return "phase_4_cta", f"{pitch} {cta}", False

        if nlu.primary_intent == "speak_to_human":
            return "phase_4_cta", get_phase_script("phase_4_cta", language, name), False

        # If we just handled a busy/brochure objection and customer gave a time or WhatsApp/email -> wrap up politely!
        if prev_phase == "phase_5_objection":
            if nlu.callback_time_hint or nlu.whatsapp_permission or nlu.primary_intent in ("wants_callback", "affirmative"):
                ack = (
                    "తప్పకుండా నోట్ చేసుకున్నాను! "
                    if language in ("Telugu", "Telugu-English")
                    else "Noted, thank you! "
                )
                return "phase_5_wrapup", f"{ack}{get_phase_script('phase_5_closing', language, name)}", True

        # --- Core 5-Phase Script Progression ---
        # Phase 1A -> Phase 1B
        if prev_phase == "phase_1a_greet":
            # If the user already stated their course or software interest right away, acknowledge it naturally!
            if nlu.detected_course and not is_software:
                ack = (
                    f"చాలా మంచిది {name} గారు! {nlu.detected_course} గురించి మీ ఆసక్తి తెలుసుకున్నాను. "
                    if language in ("Telugu", "Telugu-English")
                    else f"Wonderful, {name}! I hear you're interested in {nlu.detected_course}. "
                )
                return "phase_2_edu_1", f"{ack}{get_phase_script('phase_2_edu_1', language, name)}", False
            if nlu.primary_intent == "business_software_inquiry":
                return "phase_2_biz", get_phase_script("phase_2_biz", language, name), False
            return "phase_1b_hook", get_phase_script("phase_1b_hook", language, name, inquiry_area), False

        # Phase 1B -> Phase 2 (Discovery)
        if prev_phase == "phase_1b_hook":
            if is_software:
                return "phase_2_biz", get_phase_script("phase_2_biz", language, name), False
            if nlu.detected_course:
                return "phase_2_edu_2", get_phase_script("phase_2_edu_2", language, name, course_topic=nlu.detected_course), False
            return "phase_2_edu_1", get_phase_script("phase_2_edu_1", language, name), False

        # Phase 2A (Education) -> Phase 2B (Education)
        if prev_phase == "phase_2_edu_1":
            if is_software:
                return "phase_2_biz", get_phase_script("phase_2_biz", language, name), False
            return "phase_2_edu_2", get_phase_script("phase_2_edu_2", language, name, course_topic=course_topic), False

        # Phase 2B (Education) or Phase 2 (Business) -> Phase 3 (Pitch) + Phase 4 (CTA)
        if prev_phase == "phase_2_edu_2":
            if kb_matches and kb_matches[0].score >= 4.0 and nlu.detected_course:
                extra = f"{kb_matches[0].content} "
            else:
                extra = ""
            pitch = get_phase_script("phase_3_edu_pitch", language, name)
            cta = get_phase_script("phase_4_cta", language, name)
            return "phase_4_cta", f"{extra}{pitch} {cta}", False

        if prev_phase == "phase_2_biz":
            pitch = get_phase_script("phase_3_biz_pitch", language, name)
            cta = get_phase_script("phase_4_cta", language, name)
            return "phase_4_cta", f"{pitch} {cta}", False

        # Phase 3 -> Phase 4 (CTA)
        if prev_phase == "phase_3_pitch":
            return "phase_4_cta", get_phase_script("phase_4_cta", language, name), False

        # Phase 4 (CTA) -> Phase 5 Closing once customer confirms slot or requests callback
        if prev_phase == "phase_4_cta":
            if nlu.consultation_requested or nlu.callback_time_hint or nlu.primary_intent in ("wants_consultation", "wants_callback", "affirmative"):
                slot = nlu.callback_time_hint or "tomorrow at 11 AM"
                confirm = (
                    f"చాలా మంచిది! మా సీనియర్ అడ్వైజర్‌తో మీ ఉచిత కన్సల్టేషన్ ({slot}) నోట్ చేసుకున్నాను. "
                    if language in ("Telugu", "Telugu-English")
                    else f"Wonderful! I have noted your free consultation with our senior advisor for {slot}. "
                )
                return "phase_5_wrapup", f"{confirm}{get_phase_script('phase_5_closing', language, name)}", True
            # If they asked a specific KB question during CTA
            if kb_matches and kb_matches[0].score >= 3.0:
                return "phase_4_cta", f"{kb_matches[0].content} {get_phase_script('phase_4_cta', language, name)}", False
            return "phase_5_wrapup", get_phase_script("phase_5_closing", language, name), True

        return "phase_5_wrapup", get_phase_script("phase_5_closing", language, name), True

    def handle_silence(self, call: CallRecord, consecutive_silences: int = 1) -> Dict[str, Any]:
        """Handle customer silence without EVER treating silence as consent."""
        lang = call.detected_language or "English"
        name = call.lead.full_name if call.lead else "there"
        should_end = consecutive_silences >= 2

        if should_end:
            text = get_phase_script("phase_5_closing", lang, name)
        else:
            text = (
                "హలో, మీరు వినగలుగుతున్నారా? ఇప్పుడు మాట్లాడటానికి అనుకూలంగా ఉందా?"
                if lang in ("Telugu", "Telugu-English")
                else "Hello, are you still there? I hope I'm catching you at a good time."
            )

        transcript = list(call.transcript or [])
        transcript.append(
            {
                "role": "system",
                "text": f"[Silence detected #{consecutive_silences} — not treated as consent]",
                "language": lang,
                "intent": "silence_detected",
                "interrupted": False,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        transcript.append(
            {
                "role": "assistant",
                "text": text,
                "language": lang,
                "intent": "silence_prompt" if not should_end else "phase_5_wrapup",
                "phase": self._last_assistant_phase(transcript),
                "interrupted": False,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        call.transcript = transcript
        self.db.commit()
        return {"reply_text": text, "should_end_call": should_end, "language": lang}

    def finalize_call_summary(self, call: CallRecord) -> Dict[str, Any]:
        """Generate structured summary, outcome, callback & consultation flags."""
        intents = set(call.detected_intents or [])
        transcript = call.transcript or []
        customer_turns = [t for t in transcript if t.get("role") == "customer"]

        consultation_requested = "wants_consultation" in intents or (
            call.next_callback_time is not None and any(k in str(call.next_callback_time).lower() for k in ("11", "afternoon"))
        )
        callback_requested = "wants_callback" in intents or "busy" in intents

        if "opt_out" in intents:
            outcome = "Opted Out"
            lead_status = "Do Not Call"
            interest = "none"
            follow_up = False
        elif "wrong_number" in intents:
            outcome = "Wrong Number"
            lead_status = "Invalid Number"
            interest = "none"
            follow_up = False
        elif "not_interested" in intents and "interested_course" not in intents and not consultation_requested:
            outcome = "Not Interested"
            lead_status = "Not Interested"
            interest = "none"
            follow_up = False
        elif consultation_requested:
            outcome = "Visit Requested"
            lead_status = "Visit Scheduled"
            interest = "high"
            follow_up = True
        elif callback_requested:
            outcome = "Callback Requested"
            lead_status = "Callback Requested"
            interest = "medium" if "interested_course" not in intents else "high"
            follow_up = True
        elif "interested_course" in intents or "business_software_inquiry" in intents or "asking_fees" in intents or "wants_whatsapp" in intents:
            outcome = "Interested"
            lead_status = "Interested"
            interest = "high" if ("interested_course" in intents or "business_software_inquiry" in intents) else "medium"
            follow_up = True
        elif len(customer_turns) > 0:
            outcome = "Answered"
            lead_status = call.lead.status if call.lead else "Eligible"
            interest = call.interest_level or "low"
            follow_up = call.follow_up_required
        else:
            outcome = call.outcome or "No Answer"
            lead_status = call.lead.status if call.lead else "Eligible"
            interest = "none"
            follow_up = False

        lead_name = call.lead.full_name if call.lead else call.phone_number
        course = call.lead.interested_course if (call.lead and call.lead.interested_course) else "general inquiry"
        seg = call.lead.customer_type if call.lead else "prospect"

        summary = (
            f"Outbound AI call with {lead_name} ({seg}) in {call.detected_language}. "
            f"Outcome: {outcome}. Consultation requested: {'Yes' if consultation_requested else 'No'}. "
            f"Callback requested: {'Yes' if callback_requested else 'No'}. "
            f"Topic: {course}."
            + (f" Preferred slot: {call.next_callback_time}." if call.next_callback_time else "")
            + (" Customer opted out; added to Do Not Call list." if outcome == "Opted Out" else "")
            + (" Brochure requested via WhatsApp/Email." if call.whatsapp_permission_granted else "")
        )

        call.outcome = outcome
        call.interest_level = interest
        call.follow_up_required = follow_up
        call.summary = summary
        if call.call_status not in ("no_answer", "busy", "failed"):
            call.call_status = "completed"
        if not call.ended_at:
            call.ended_at = datetime.now(timezone.utc)
        if call.started_at and call.ended_at:
            start = call.started_at if call.started_at.tzinfo else call.started_at.replace(tzinfo=timezone.utc)
            end = call.ended_at if call.ended_at.tzinfo else call.ended_at.replace(tzinfo=timezone.utc)
            call.duration_seconds = max(call.duration_seconds or 0, int((end - start).total_seconds()))

        self.db.commit()
        return {
            "outcome": outcome,
            "recommended_lead_status": lead_status,
            "interest_level": interest,
            "follow_up_required": follow_up,
            "consultation_requested": consultation_requested,
            "callback_requested": callback_requested,
            "summary": summary,
            "opt_out": outcome == "Opted Out",
        }

    def _build_llm_messages(
        self,
        agent_cfg: AIAgentConfig,
        lead: Optional[Lead],
        transcript: List[Dict[str, Any]],
        kb_context: str,
        detected_lang: str,
        next_phase_label: str,
        custom_script_notes: Optional[str],
    ) -> List[Dict[str, str]]:
        lead_ctx = (
            f"Customer Name: {lead.full_name}, Category: {lead.customer_type}, "
            f"Preferred Language: {detected_lang}, Interest: {lead.interested_course or 'General'}."
            if lead
            else f"Preferred Language: {detected_lang}."
        )
        system_prompt = (
            f"{agent_cfg.primary_system_prompt}\n\n"
            f"CURRENT CALL CONTEXT:\n{lead_ctx}\n"
            f"Current Script Stage: {next_phase_label}\n"
            f"Respond in {detected_lang} while preserving the exact meaning of the AIM Computers script. Keep reply concise (2-3 sentences).\n"
            f"{f'CAMPAIGN NOTES: {custom_script_notes}' if custom_script_notes else ''}\n\n"
            f"{kb_context}"
        )
        msgs = [{"role": "system", "content": system_prompt}]
        for turn in transcript[-12:]:
            role = "assistant" if turn["role"] == "assistant" else "user"
            msgs.append({"role": role, "content": turn["text"]})
        return msgs
