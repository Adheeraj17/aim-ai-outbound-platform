# Indian Telephony Evaluation & TRAI Regulatory Compliance Guide

## 1. Telephony Provider Evaluation for India (Telugu & AI Voice)

| Provider | Indian Number Availability | TRAI 140/1600 Support | Real-Time Voice Streaming | Call Recording & Webhooks | Recommendation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Exotel** | Indian virtual numbers, 140 & 1600 commercial series | Native DLT & Indian enterprise compliance | Voicebot Applet (Bidirectional WebSocket) | Full webhook + recording URLs | **Primary Recommended** for AIM COMPUTERS in Andhra Pradesh / India |
| **Plivo** | Indian DID / SIP trunking | Supported via Indian carrier partners | Audio Streaming WebSockets | Full webhook + recording | Strong Secondary |
| **Twilio** | International / SIP Elastic Trunking | Requires Indian carrier partner for domestic promotional | Media Streams (WebSockets) | Full webhook + recording | Best for global/SIP testing |
| **Mock Telephony** | None (local dev only) | N/A | Local REST/WS | Simulated | Development & QA Testing ONLY |

## 2. Recommended Indian Voice AI Stack for Natural Telugu
- **LLM**: **Groq (`llama-3.3-70b-versatile`)** for ultra-low-latency (<300ms) Telugu & Telugu-English conversational turns.
- **STT**: **Sarvam AI (`saarika:v2`)** — purpose-built for Telugu (`te-IN`), Indian English (`en-IN`), and natural code-mixed Telugu-English speech.
- **TTS**: **Sarvam AI (`bulbul:v1` / `meera`)** — natural Indian accent with clear Telugu pronunciation and adjustable pace.

## 3. Mandatory Indian TRAI / DoT / DPDP Compliance Steps Before Going Live
1. **Do NOT use ordinary personal 10-digit SIM cards** or SIM boxes for automated promotional calling.
2. **Register as a Principal Entity (PE) on TRAI DLT** (e.g., Jio TrueConnect, Airtel DLT, Vodafone-Idea Vilpower, or BSNL DLT) to obtain your **TRAI DLT Entity ID**.
3. **Register / link an authorized Telemarketer (TM) ID** with your chosen Indian telephony provider (Exotel or Plivo).
4. **Obtain a designated commercial number series**:
   - **140-series** for promotional calls, or
   - **1600-series** for transactional / service calls (subject to current TRAI allocation rules).
5. **Declare Auto-Dialer / AI Voice Agent usage** to your access provider / telephony vendor and verify current TRAI regulations for automated AI promotional voice calls.
6. **Maintain Verifiable Consent** (timestamp + inquiry form / website opt-in reference) for every lead before calling, and scrub against **TRAI DND preferences**.
7. **Honor Permitted Calling Hours**: TRAI restricts commercial promotional calls to **9:00 AM – 9:00 PM IST**.
8. **AI Disclosure & Opt-Out**: Alex always identifies itself honestly as an AI assistant calling from AIM COMPUTERS and immediately adds anyone who opts out to the permanent Do Not Call suppression list.
9. **Recording Consent & Retention**: Only retain call recordings where legally permitted and customer consent is given, and periodically purge expired recordings under Compliance Settings.
