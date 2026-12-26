"""Narrow conversational intents shared by the Studio and avatar."""
import re
import unicodedata


def words(text):
    value = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def greeting_only(text):
    """Match a standalone greeting without swallowing a sales question."""
    return bool(re.fullmatch(
        r"(?:xin )?(?:chao|hello|hi)(?: (?:shop|ban|anh|em|chi|ad|ca nha|moi nguoi|a|nhe|nha))*",
        words(text),
    ))


def introduction(text):
    # Match the entire utterance. Do not mask an additional product question.
    value = words(text)
    if re.fullmatch(r"(?:(?:xin )?chao )?(?:ban|em|chi|shop|anh|ad) la ai(?: vay| the)?(?: a)?", value):
        return "identity"
    if re.fullmatch(
        r"(?:(?:ben )?(?:ban|han|shop|em|chi|minh|cua hang) )?(?:hay )?"
        r"(?:(?:co|ban|co ban) (?:cac |nhung )?(?:san pham|mat hang|mon|do) (?:gi|nao)"
        r"|(?:co |ban )gi|gioi thieu (?:cho (?:toi|minh|em|anh|chi) )?"
        r"(?:(?:(?:mot|1) )?(?:vai|so) |cac |nhung )?(?:san pham|mat hang)(?: cua (?:ban|shop|minh))?)"
        r"(?: di| nhe| a| vay)?(?: shop)?", value
    ):
        return "catalog"
    return None
