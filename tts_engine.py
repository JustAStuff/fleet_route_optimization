"""
============================================================
  LogiRoute AI - Text-to-Speech & Translation Engine
============================================================

Provides VOICE output for X-AI explanations with multilingual
support. Drivers and managers hear spoken alerts, not just
read text on screen.

Architecture:
  1. X-AI generates English explanation text
  2. Translation engine converts to target language
  3. gTTS generates speech audio (MP3)
  4. Audio encoded as base64 → sent via Socket.IO
  5. Frontend plays audio on the client device

Supported Languages:
  ┌──────────┬────────────────┬──────────┐
  │ Code     │ Language       │ gTTS Code│
  ├──────────┼────────────────┼──────────┤
  │ en       │ English        │ en       │
  │ ta       │ Tamil (தமிழ்)   │ ta       │
  │ hi       │ Hindi (हिन्दी)  │ hi       │
  │ te       │ Telugu (తెలుగు) │ te       │
  │ kn       │ Kannada (ಕನ್ನಡ) │ kn       │
  │ ml       │ Malayalam (മല) │ ml       │
  │ mr       │ Marathi (मराठी) │ mr       │
  │ bn       │ Bengali (বাংলা) │ bn       │
  └──────────┴────────────────┴──────────┘

Dependencies (all free):
  • gTTS  - Google Text-to-Speech (free, no API key)
  • deep-translator - Google Translate wrapper (free)

The audio is generated in-memory (BytesIO), never saved
to disk, and streamed as base64 to minimize latency.
============================================================
"""

import io
import base64
import logging
import hashlib
from typing import Optional
from functools import lru_cache

from gtts import gTTS
from deep_translator import GoogleTranslator

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────
#  SUPPORTED LANGUAGES
# ──────────────────────────────────────────────────

SUPPORTED_LANGUAGES = {
    "en": {"name": "English",    "native": "English",    "gtts": "en"},
    "ta": {"name": "Tamil",      "native": "தமிழ்",       "gtts": "ta"},
    "hi": {"name": "Hindi",      "native": "हिन्दी",      "gtts": "hi"},
    "te": {"name": "Telugu",     "native": "తెలుగు",      "gtts": "te"},
    "kn": {"name": "Kannada",    "native": "ಕನ್ನಡ",       "gtts": "kn"},
    "ml": {"name": "Malayalam",  "native": "മലയാളം",     "gtts": "ml"},
    "mr": {"name": "Marathi",    "native": "मराठी",       "gtts": "mr"},
    "bn": {"name": "Bengali",    "native": "বাংলা",       "gtts": "bn"},
    "gu": {"name": "Gujarati",   "native": "ગુજરાતી",     "gtts": "gu"},
    "pa": {"name": "Punjabi",    "native": "ਪੰਜਾਬੀ",      "gtts": "pa"},
}

# Default language for drivers & managers
DEFAULT_LANG = "en"

# ──────────────────────────────────────────────────
#  SIMPLE IN-MEMORY AUDIO CACHE
# ──────────────────────────────────────────────────
#
# Cache structure: { "hash_of_text_lang" : "base64_audio" }
# Prevents regenerating audio for identical messages.
# Limited to 200 entries to avoid memory issues.
#

_audio_cache = {}
_CACHE_MAX_SIZE = 200


def _cache_key(text: str, lang: str) -> str:
    """Generate a cache key from text + language."""
    return hashlib.md5(f"{lang}:{text}".encode()).hexdigest()


def _cache_get(text: str, lang: str) -> Optional[str]:
    """Retrieve cached audio base64 if available."""
    key = _cache_key(text, lang)
    return _audio_cache.get(key)


def _cache_set(text: str, lang: str, audio_b64: str):
    """Store audio in cache, evicting old entries if needed."""
    if len(_audio_cache) >= _CACHE_MAX_SIZE:
        # Simple eviction: clear half the cache
        keys = list(_audio_cache.keys())
        for k in keys[:len(keys) // 2]:
            del _audio_cache[k]
    key = _cache_key(text, lang)
    _audio_cache[key] = audio_b64


# ──────────────────────────────────────────────────
#  TRANSLATION
# ──────────────────────────────────────────────────

def translate_text(text: str, target_lang: str) -> str:
    """
    Translate text from English to target language.

    Uses Google Translate via deep-translator (free, no API key).
    Falls back to original English text on failure.

    Args:
        text:        English text to translate
        target_lang: Target language code (e.g., "ta" for Tamil)

    Returns:
        Translated text string

    Example:
        >>> translate_text("Heavy traffic ahead", "ta")
        "முன்னால் கடுமையான போக்குவரத்து"
    """
    if target_lang == "en":
        return text  # Already in English

    if target_lang not in SUPPORTED_LANGUAGES:
        logger.warning(
            f"⚠️ Unsupported language '{target_lang}', "
            f"falling back to English"
        )
        return text

    try:
        translator = GoogleTranslator(source="en", target=target_lang)
        translated = translator.translate(text)

        if translated:
            logger.debug(
                f"🌐 Translated to {SUPPORTED_LANGUAGES[target_lang]['name']}: "
                f"'{text[:50]}...' → '{translated[:50]}...'"
            )
            return translated
        return text

    except Exception as e:
        logger.error(f"❌ Translation error ({target_lang}): {e}")
        return text  # Fallback to English


def translate_batch(texts: list, target_lang: str) -> list:
    """
    Translate multiple texts at once.

    Args:
        texts:       List of English strings
        target_lang: Target language code

    Returns:
        List of translated strings (same order)
    """
    return [translate_text(t, target_lang) for t in texts]


# ──────────────────────────────────────────────────
#  TEXT-TO-SPEECH (gTTS)
# ──────────────────────────────────────────────────

def generate_speech(
    text: str,
    lang: str = "en",
    slow: bool = False
) -> str:
    """
    Generate speech audio from text and return as base64.

    Uses Google Text-to-Speech (gTTS) - 100% free, no API key.
    Audio is generated in-memory (never saved to disk) and
    returned as a base64-encoded MP3 string.

    The frontend can play this audio directly:
        const audio = new Audio('data:audio/mp3;base64,' + base64_audio);
        audio.play();

    Args:
        text: Text to convert to speech
        lang: Language code (e.g., "ta" for Tamil)
        slow: Whether to speak slowly (default: False)

    Returns:
        Base64-encoded MP3 audio string

    Example:
        >>> audio_b64 = generate_speech("Route updated!", "en")
        >>> len(audio_b64) > 0
        True
    """
    # Check cache first
    cached = _cache_get(text, lang)
    if cached:
        logger.debug(f"🔊 Using cached audio for '{text[:30]}...'")
        return cached

    # Map to gTTS language code
    gtts_lang = SUPPORTED_LANGUAGES.get(lang, {}).get("gtts", "en")

    try:
        # Generate speech in-memory
        tts = gTTS(text=text, lang=gtts_lang, slow=slow)

        # Write to BytesIO buffer (no disk I/O)
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

        # Encode as base64
        audio_b64 = base64.b64encode(audio_buffer.read()).decode("utf-8")

        # Cache for future use
        _cache_set(text, lang, audio_b64)

        logger.info(
            f"🔊 Generated speech ({gtts_lang}): "
            f"'{text[:40]}...' → {len(audio_b64)} bytes"
        )

        return audio_b64

    except Exception as e:
        logger.error(f"❌ TTS generation error ({lang}): {e}")
        return ""  # Empty string = no audio (frontend handles gracefully)


# ──────────────────────────────────────────────────
#  COMBINED: TRANSLATE + SPEAK
# ──────────────────────────────────────────────────

def generate_voice_alert(
    english_text: str,
    target_lang: str = "en",
    slow: bool = False
) -> dict:
    """
    Full pipeline: Translate English text → Generate speech audio.

    This is the main function called by the X-AI engine.
    Returns everything the frontend needs to display text
    AND play voice audio.

    Args:
        english_text: Original English X-AI explanation
        target_lang:  Target language code (default: "en")
        slow:         Slow speech mode (default: False)

    Returns:
        dict with:
          - text_en: Original English text
          - text_translated: Text in target language
          - audio_base64: Base64 MP3 audio of translated text
          - language: Language code used
          - language_name: Human-readable language name
          - language_native: Native script language name

    Example:
        >>> result = generate_voice_alert(
        ...     "Heavy traffic on P2 to P3. Route updated.",
        ...     target_lang="ta"
        ... )
        >>> result["language_name"]
        "Tamil"
        >>> len(result["audio_base64"]) > 0
        True
    """
    # Step 1: Translate (skip if English)
    translated = translate_text(english_text, target_lang)

    # Step 2: Generate speech from translated text
    audio_b64 = generate_speech(translated, target_lang, slow)

    lang_info = SUPPORTED_LANGUAGES.get(target_lang, SUPPORTED_LANGUAGES["en"])

    return {
        "text_en": english_text,
        "text_translated": translated,
        "audio_base64": audio_b64,
        "language": target_lang,
        "language_name": lang_info["name"],
        "language_native": lang_info["native"],
    }


# ──────────────────────────────────────────────────
#  DRIVER LANGUAGE PREFERENCES
# ──────────────────────────────────────────────────
#
# Each driver can have a preferred language stored in Redis.
# The format in Redis is: driver_lang:<driver_id> = "ta"
#

def get_driver_language(redis_client, driver_id: str) -> str:
    """
    Get a driver's preferred language from Redis.

    Args:
        redis_client: RedisClient instance
        driver_id:    Driver identifier

    Returns:
        Language code string (default: "en")
    """
    lang = redis_client.client.get(f"driver_lang:{driver_id}")
    if lang and lang in SUPPORTED_LANGUAGES:
        return lang
    return DEFAULT_LANG


def set_driver_language(
    redis_client,
    driver_id: str,
    lang: str
) -> bool:
    """
    Set a driver's preferred language in Redis.

    Args:
        redis_client: RedisClient instance
        driver_id:    Driver identifier
        lang:         Language code (e.g., "ta")

    Returns:
        True if successfully set, False if invalid language
    """
    if lang not in SUPPORTED_LANGUAGES:
        logger.warning(f"⚠️ Invalid language code: {lang}")
        return False

    redis_client.client.set(f"driver_lang:{driver_id}", lang)
    logger.info(
        f"🌐 Driver #{driver_id} language set to "
        f"{SUPPORTED_LANGUAGES[lang]['name']} ({lang})"
    )
    return True


# ──────────────────────────────────────────────────
#  PREDEFINED VOICE TEMPLATES (Fast, cached)
# ──────────────────────────────────────────────────
#
# Common messages pre-translated for instant delivery.
# These avoid runtime translation latency for frequent alerts.
#

VOICE_TEMPLATES = {
    "route_optimized": {
        "en": "Your route has been optimized. Please follow the updated directions.",
        "ta": "உங்கள் வழி உகந்ததாக மாற்றப்பட்டது. புதுப்பிக்கப்பட்ட வழிகாட்டலைப் பின்பற்றவும்.",
        "hi": "आपका मार्ग अनुकूलित किया गया है। कृपया अपडेट किए गए निर्देशों का पालन करें।",
        "te": "మీ మార్గం ఆప్టిమైజ్ చేయబడింది. దయచేసి నవీకరించబడిన దిశలను అనుసరించండి.",
        "kn": "ನಿಮ್ಮ ಮಾರ್ಗವನ್ನು ಅತ್ಯುತ್ತಮವಾಗಿ ಮಾಡಲಾಗಿದೆ. ದಯವಿಟ್ಟು ನವೀಕರಿಸಿದ ಮಾರ್ಗಸೂಚಿಗಳನ್ನು ಅನುಸರಿಸಿ.",
        "ml": "നിങ്ങളുടെ വഴി ഒപ്റ്റിമൈസ് ചെയ്തു. ദയവായി പുതുക്കിയ ദിശകൾ പാലിക്കുക.",
    },
    "traffic_light": {
        "en": "Light traffic ahead. Minor delays expected.",
        "ta": "முன்னால் லேசான போக்குவரத்து. சிறிய தாமதம் எதிர்பார்க்கப்படுகிறது.",
        "hi": "आगे हल्का ट्रैफ़िक। मामूली देरी की उम्मीद है।",
        "te": "ముందు తేలికపాటి ట్రాఫిక్. స్వల్ప ఆలస్యాలు ఆశించవచ్చు.",
    },
    "traffic_extreme": {
        "en": "Warning! Heavy traffic jam detected. Your route is being updated automatically.",
        "ta": "எச்சரிக்கை! கடுமையான போக்குவரத்து நெரிசல் கண்டறியப்பட்டது. உங்கள் வழி தானாகவே புதுப்பிக்கப்படுகிறது.",
        "hi": "चेतावनी! भारी ट्रैफ़िक जाम का पता चला। आपका मार्ग स्वचालित रूप से अपडेट किया जा रहा है।",
        "te": "హెచ్చరిక! భారీ ట్రాఫిక్ జామ్ గుర్తించబడింది. మీ మార్గం స్వయంచాలకంగా నవీకరించబడుతోంది.",
    },
    "traffic_unexpected": {
        "en": "Alert! Road closure or blockage detected. Finding alternative route now.",
        "ta": "எச்சரிக்கை! சாலை மூடல் அல்லது தடுப்பு கண்டறியப்பட்டது. மாற்று வழி தேடப்படுகிறது.",
        "hi": "सावधान! सड़क बंद या अवरोध का पता चला। अभी वैकल्पिक मार्ग खोज रहे हैं।",
        "te": "హెచ్చరిక! రోడ్ మూసివేత లేదా అడ్డంకి గుర్తించబడింది. ఇప్పుడు ప్రత్యామ్నాయ మార్గం కనుగొనబడుతోంది.",
    },
    "delivery_complete": {
        "en": "Delivery completed! Proceed to next stop.",
        "ta": "டெலிவரி முடிந்தது! அடுத்த நிறுத்தத்திற்குச் செல்லுங்கள்.",
        "hi": "डिलीवरी पूरी हुई! अगले स्टॉप पर जाएं।",
        "te": "డెలివరీ పూర్తయింది! తదుపరి స్టాప్‌కు వెళ్ళండి.",
    },
    "new_order": {
        "en": "New delivery added to your route. Updated directions available.",
        "ta": "உங்கள் வழியில் புதிய டெலிவரி சேர்க்கப்பட்டது. புதுப்பிக்கப்பட்ட திசைகள் கிடைக்கின்றன.",
        "hi": "आपके मार्ग में नई डिलीवरी जोड़ दी गई। अपडेट किए गए निर्देश उपलब्ध हैं।",
        "te": "మీ మార్గంలో కొత్త డెలివరీ జోడించబడింది. నవీకరించబడిన దిశలు అందుబాటులో ఉన్నాయి.",
    },
    "weather_rain": {
        "en": "Rain detected in your area. Speed has been adjusted for safety.",
        "ta": "உங்கள் பகுதியில் மழை கண்டறியப்பட்டது. பாதுகாப்பிற்காக வேகம் சரிசெய்யப்பட்டது.",
        "hi": "आपके क्षेत्र में बारिश का पता चला। सुरक्षा के लिए गति समायोजित की गई है।",
        "te": "మీ ప్రాంతంలో వర్షం గుర్తించబడింది. భద్రత కోసం వేగం సర్దుబాటు చేయబడింది.",
    },
    "all_delivered": {
        "en": "All deliveries completed! Great job. Return to warehouse.",
        "ta": "அனைத்து டெலிவரிகளும் முடிந்தன! நல்ல வேலை. கிடங்குக்குத் திரும்புங்கள்.",
        "hi": "सभी डिलीवरी पूरी हो गई! बहुत बढ़िया। गोदाम वापस जाएं।",
        "te": "అన్ని డెలివరీలు పూర్తయ్యాయి! మంచి పని. గోదాముకు తిరిగి వెళ్ళండి.",
    },
}


def get_template_voice(
    template_key: str,
    lang: str = "en"
) -> dict:
    """
    Get a pre-translated voice template with audio.

    Faster than runtime translation for common messages.
    Falls back to English if language not in template.

    Args:
        template_key: Template name (e.g., "traffic_extreme")
        lang:         Language code

    Returns:
        dict with text + audio_base64
    """
    templates = VOICE_TEMPLATES.get(template_key, {})
    text = templates.get(lang, templates.get("en", ""))

    if not text:
        return {"text": "", "audio_base64": ""}

    audio_b64 = generate_speech(text, lang)

    return {
        "text": text,
        "audio_base64": audio_b64,
        "language": lang,
        "template": template_key
    }


# ──────────────────────────────────────────────────
#  UTILITY: List available languages
# ──────────────────────────────────────────────────

def list_languages() -> list:
    """
    Get list of all supported languages.

    Returns:
        List of dicts with code, name, native script name
    """
    return [
        {
            "code": code,
            "name": info["name"],
            "native": info["native"]
        }
        for code, info in SUPPORTED_LANGUAGES.items()
    ]
