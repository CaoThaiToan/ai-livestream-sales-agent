"""Local routing hints for Vietnamese TikTok sales questions."""

import csv
from dataclasses import dataclass
from functools import cache
from pathlib import Path
import re
import unicodedata


@dataclass(frozen=True)
class Decision:
    priority: int = 0
    group_key: tuple[str, str] | None = None
    skip_reason: str | None = None


def _fold(text: str) -> str:
    # Preserve '+' and '-' in model names. Never rewrite the actual comment.
    text = unicodedata.normalize('NFKD', text.casefold().replace('đ', 'd'))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'[^\w+-]+', ' ', text).strip()


@cache
def _alias_index():
    candidates = {}
    categories = {}
    path = Path(__file__).resolve().parents[1] / 'data/week9/aliases.csv'
    try:
        with path.open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream, strict=True):
                product = row['entity_id'] or ''
                alias = _fold(row['alias'] or '')
                if not alias or not re.fullmatch(r'SP\d+', product):
                    raise ValueError('invalid product alias')
                candidates.setdefault(alias, set()).add(product)
                candidates.setdefault(product.casefold(), set()).add(product)
                category = re.match(r'(chuot|ban phim|tai nghe|webcam|hub|den|lot chuot|gia do) ', alias)
                if category:
                    categories[product] = category[0]
    except (OSError, KeyError, ValueError, csv.Error):
        # A missing or malformed catalog disables grouping only.
        return {}, None
    # A brand on its own can map to several models. Match full names first.
    unique = {alias: next(iter(ids)) for alias, ids in candidates.items() if len(ids) == 1}
    for alias, product in list(unique.items()):
        category = categories.get(product)
        if category and not alias.startswith(category) and category + alias not in candidates:
            unique[category + alias] = product
    if not unique:
        return {}, None
    patterns = '|'.join(map(re.escape, sorted(unique, key=len, reverse=True)))
    return unique, re.compile(r'(?<![\w+-])(?:' + patterns + r')(?![\w+-])')


_AD = re.compile(r'\b(?:(?:tang|ban|buff|keo) (?:luot )?(?:follow|like|view|tuong tac)|'
                 r'(?:kiem tien|viec nhe) (?:online|tai nha|luong cao)|'
                 r'(?:vao|bam|click) (?:vao )?link .*(?:nhan qua|nhan tien))\b')
_OFF_TOPIC = re.compile(r'(?:(?:hom nay )?thoi tiet|ty so bong da|ket qua xo so)'
                        r'(?: hom nay)?(?: the nao|ra sao|bao nhieu)?'
                        r'|hat (?:mot |1 )?bai(?: di)?|(?:m|may) (?:bi )?(?:mu|dien|khung) (?:a|ha|sao)')
# Check these words before stripping accents so mưa/mùa and đắt do not
# become mua and đặt. Past purchases and setup queries keep normal rank.
_ORDER = re.compile(r'(?<!cài )(?<!cai )(?<!đã )(?<!da )(?<!không )(?<!khong )'
                    r'\b(?:chốt|chot|order|đặt|dat|lên đơn|len don|mua|'
                    r'(?:em|mình|minh|tôi|toi) (?:lấy|lay))\b')
_PRIORITY = re.compile(r'\b(?:(?<!danh )gia(?! do\b)|bao nhieu tien|may tien|bao tien|'
                       r'(?:duoi|toi da|khong qua) \d+|ton kho|het hang|'
                       r'con (?:hang|khong|ko|k|hk|khum|bao nhieu|may (?:chiec|cai)|\d+))\b')

# Accept only complete, unqualified requests. Unconsumed words, numbers or
# model names keep a question independent even when it has high priority.
_PRICE = re.compile(r'gia (?:cua )?#(?: (?:bao nhieu|bn)(?: tien)?)?'
                    r'|# (?:(?:co )?gia )?(?:(?:bao )?nhieu(?: tien)?|bn|bao tien|may tien|gia)')
_STOCK = re.compile(r'(?:# (?:co )?(?:con hang|het hang|con)|con (?:hang )?#|co #)'
                    r'(?: khong| ko| k| hk| khum| chua)?')


def classify(text: str) -> Decision:
    """Rank shopping intent and identify equivalent requests for the same SKU."""
    text = unicodedata.normalize('NFC', text.casefold())
    words = _fold(text)
    if (not any(c.isalnum() for c in words) or re.fullmatch(r'([a-z])\1{5,}', words)
            or re.fullmatch(r'(?:https?://|www\.)\S+', text.strip(), re.I) or _AD.search(words)):
        return Decision(skip_reason='spam')

    # Check each intent separately so a later positive order still wins.
    if any(not re.search(r'\b(?:không|khong|chưa|chua|đừng|dung|ko|k)\s+(?:(?:muốn|muon|cần|can|định|dinh)\s+)?$',
                         text[:match.start()]) for match in _ORDER.finditer(text)):
        return Decision(2)
    products, aliases = _alias_index()
    match = aliases.search(words) if aliases else None
    if match:
        words = words[:match.start()] + '#' + words[match.end():]
        simple = re.sub(r'^(?:(?:shop|oi|cho|minh|em|xin|hoi|bao|ma) )+', '', words)
        simple = re.sub(r'(?: (?:shop|oi|a|nhe|nha|vay|voi))+$', '', simple)
        for pattern, intent in ((_PRICE, 'price'), (_STOCK, 'stock')):
            if pattern.fullmatch(simple):
                return Decision(1, (products[match.group()], intent))
    if _PRIORITY.search(words):
        return Decision(1)
    if not match and _OFF_TOPIC.fullmatch(words):
        return Decision(skip_reason='off_topic')
    return Decision()
