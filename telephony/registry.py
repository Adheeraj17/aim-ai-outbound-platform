"""Provider registry for Telephony integrations."""
from database.config import get_settings
from telephony.base import BaseTelephonyProvider
from telephony.bolna import BolnaTelephonyProvider
from telephony.exotel import ExotelTelephonyProvider
from telephony.mock_provider import MockTelephonyProvider
from telephony.plivo import PlivoTelephonyProvider
from telephony.twilio_adapter import TwilioTelephonyProvider


def get_telephony_provider(provider_name: str | None = None) -> BaseTelephonyProvider:
    name = (provider_name or get_settings().TELEPHONY_PROVIDER).lower()
    if name == "bolna":
        return BolnaTelephonyProvider()
    if name == "exotel":
        return ExotelTelephonyProvider()
    if name == "plivo":
        return PlivoTelephonyProvider()
    if name == "twilio":
        return TwilioTelephonyProvider()
    return MockTelephonyProvider()
