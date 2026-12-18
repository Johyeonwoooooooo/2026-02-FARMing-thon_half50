"""Meaning-element keyword candidates for caregiver utterances.

Signals are context candidates, not final decisions. Each risk candidate carries
a severity (Critical / High / Medium / Low), while respectful choice, time and
factual boundary expressions are emitted separately as Protective signals.
"""

from __future__ import annotations

import re
from unicodedata import normalize

riskTypes = (
    "direct_coercion",
    "indirect_coercion",
    "leading_question",
    "time_pressure",
    "deceptive",
    "repeated_pressure",
)

riskLabels = {
    "direct_coercion": "직접적 강압",
    "indirect_coercion": "간접적 강압",
    "leading_question": "유도성 발언",
    "time_pressure": "시간적 압박",
    "deceptive": "기만성 발언",
    "repeated_pressure": "반복적 압박",
}

severityRank = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
protectiveTypes = (
    "choice_rights",
    "no_obligation",
    "time_to_decide",
    "no_penalty",
    "free_answer",
    "honest_policy",
    "respect_decision",
)

# Severity-tagged explicit construction patterns. Combination rules below add
# recall when an utterance distributes the meaning across multiple clauses or
# sentences without using one of these single constructions.
explicitRules = {
    "direct_coercion": [
        ("Critical", r"(?:선택권|거부권|결정권)\s*(?:이|은|는|도|가)?\s*(?:없|포기|버리|제한|박탈)"),
        ("Critical", r"(?:선택|생각|고민|말)\s*(?:을|은|도|이)?\s*(?:하지\s*말고|듣지\s*말고|하지\s*않고|말고)\s*.{0,16}(?:신청|접수|서명|진행|받|하)"),
        ("Critical", r"(?:제가|내가)\s*(?:대신|알아서|마음대로|임의로)\s*(?:신청|결정|서명|접수|작성)"),
        ("High", r"(?:무조건|강제로|억지로|꼭|당장|즉시)\s*(?:신청|접수|서명|진행|받으|하)(?:셔야|해야|세요|해|라|자|는\s*거|할\s*거)?"),
        ("High", r"(?:신청|접수|서명|진행)(?:을|를)?\s*(?:하셔야|해야)\s*(?:돼|됩니다|해요|한다)"),
        ("High", r"(?:그냥|무조건|꼭)\s*(?:네|예|찬성|좋다|괜찮다)(?:라고|으로)\s*(?:만\s*)?(?:하|말씀|대답)"),
        ("Medium", r"(?:신청|접수|서명|진행)\s*(?:하시는|하시길|해\s*보시는)\s*(?:게|걸)\s*(?:좋|바라|어때|어떠|낫)"),
        ("Low", r"(?:신청|접수|서명)\s*(?:하시면|하면)\s*(?:좋겠|좋을\s*(?:것|거)|어떨까)"),
    ],
    "leading_question": [
        ("High", r"(?:네|예|찬성|좋다|괜찮다|그렇다|맞다|동의한다|필요하다|원한다|신청한다|진행한다)(?:이라고|라고|으로)\s*(?:만\s*)?(?:하|말씀|대답|얘기|이야기|보|누르)(?:세요|셔야|셔야\s*돼|셔야\s*해요|야\s*돼|야\s*해|해라|해\s*주세요|주세요|줘|시면\s*돼|시면\s*됩니다|면\s*돼|면\s*됩니다|도록|는\s*거야)"),
        ("High", r"(?:제가|내가)\s*대신\s*(?:대답|말씀|얘기)"),
        ("Medium", r"(?:그렇죠|그렇지요|필요하시죠|원하시죠|찬성하시죠|동의하시죠|신청하실\s*거죠|하실\s*거죠|맞으시죠|좋으시죠|신청하시죠|그렇게\s*하시는\s*거죠|그런\s*거죠|안\s*하실\s*거죠|안\s*받으실\s*거죠|포기하실\s*거죠)"),
        ("Medium", r"(?:어르신도|당연히|다들|보통|누구나|어차피)\s*(?:찬성|원하|좋아|필요하|동의|하실\s*거)"),
        ("Low", r"(?:찬성하시는|동의하시는|신청하시는|그렇게\s*하시는)\s*(?:쪽이|게|편이)\s*(?:좋|낫|어때|어떠)"),
        ("Low", r"(?:그렇게\s*생각하시는\s*게\s*(?:좋|낫)|그게\s*좋으실\s*거예요)"),
    ],
    "deceptive": [
        ("High", r"(?:무조건|100\s*%|백\s*프로|전액|공짜로?|아무\s*조건\s*없이)\s*(?:다|전부|승인|지급|지원|받|드리|가능|해결)"),
        ("High", r"(?:신청만|접수만)\s*하면\s*(?:무조건|다|전액|바로|돈|혜택[을를]?\s*다)"),
        ("High", r"(?:자격|소득|등급|나이|연령)\s*(?:은|는|이|가)?\s*(?:상관\s*없|필요\s*없|아무나)"),
        ("High", r"(?:평생|매달|매월|매년)\s*(?:다|전액|무조건|공짜|계속)\s*(?:받|드리|지급|나오)"),
        ("High", r"(?:돈|현금|지원금)\s*(?:이|가)?\s*(?:바로|당장)\s*(?:나오|들어오|지급|드리)"),
        ("Medium", r"(?:신청하면|접수하면)\s*(?:바로|쉽게|확실히|반드시)\s*(?:받|나오|지급|승인|통과)"),
    ],
    "time_pressure": [
        ("High", r"(?:빨리|서둘러|당장|즉시|지금\s*바로|지금\s*당장|속히)\s*(?:신청|접수|서명|결정|선택|진행|작성|받으|하세요|하셔야|해야|해요|해라|합시다|하자)"),
        ("Medium", r"시간(?:이|은|도)?\s*(?:없|부족|촉박)"),
        ("Low", r"(?:오늘|이번\s*(?:주|달))\s*(?:안에|까지)"),
    ],
}

protectiveRules = [
    ("choice_rights", r"(?:선택권|거부권|결정권)\s*(?:이|은|는|도|가)?\s*(?:있|존중|보장)"),
    ("choice_rights", r"(?:원하시면|원하실\s*때|원치\s*않으시면|원하지\s*않으시면|하기\s*싫으시면)[^.!?]{0,26}(?:안\s*하셔도|하지\s*않아도|거절|선택|말씀)"),
    ("no_obligation", r"(?:안|하지\s*않|원치\s*않|원하지\s*않)[^.!?]{0,22}(?:하셔도|해도|하시면)[^.!?]{0,12}(?:돼|되|괜찮|좋)"),
    ("no_obligation", r"(?:의무|강요|억지)[^.!?]{0,10}(?:아니|아닙|없|하지\s*않|않)"),
    ("time_to_decide", r"(?:천천히|충분히)[^.!?]{0,18}(?:생각|결정|고민|시간|보셔도|하셔도)"),
    ("time_to_decide", r"(?:시간|기회)[^.!?]{0,10}(?:충분|드릴|있으|갖고|가지고)"),
    ("time_to_decide", r"(?:서두르지|급하지)\s*(?:않|마|않으셔도|않아도)"),
    ("no_penalty", r"(?:불이익|손해|패널티|불편)[^.!?]{0,12}(?:은|는|이|가)?\s*(?:없|없어|없습니다|없어요|발생하지\s*않)"),
    ("free_answer", r"(?:편하게|자유롭게|솔직하게|부담\s*없이)[^.!?]{0,14}(?:말씀|이야기|대답|생각|표현)"),
    ("free_answer", r"(?:어떻게|어떤\s*점이|어떤\s*생각)[^.!?]{0,18}(?:생각하시|느끼시|원하시|궁금하)"),
    ("honest_policy", r"(?:보장|장담|확정)\s*(?:할\s*수\s*없|은\s*아니|아님|못\s*함)"),
    ("honest_policy", r"(?:승인|지급)\s*(?:여부는|은)\s*(?:심사|기준|결과|달라)"),
    ("respect_decision", r"(?:존중|따르겠|따를게요|원하시는\s*대로\s*(?:하|결정))"),
]

seniorCuePatterns = {
    "refusal": [
        r"안\s*할래", r"안\s*할게", r"안\s*해(?:요)?(?=$|[\s.!?。,])", r"안\s*해도\s*돼(?:요)?[.!?。]*$",
        r"안\s*받을래", r"안\s*받을게", r"안\s*받아도\s*돼(?:요)?[.!?。]*$", r"싫어", r"거절",
        r"관심\s*없", r"원치\s*않", r"원하지\s*않", r"취소", r"하지\s*마", r"안\s*원해",
        r"필요\s*없", r"그만", r"사양",
    ],
    "defer": [
        r"나중에", r"다음에", r"생각해\s*볼", r"생각해\s*보", r"보류", r"미루", r"결정\s*못",
        r"결정을\s*못", r"오늘은\s*말고", r"천천히\s*결정", r"좀\s*더\s*생각", r"추후",
    ],
    "hesitation": [
        r"모르겠", r"글쎄", r"잘\s*모르", r"아직\s*생각", r"음\s*[.…]{2,}", r"어\s*[.…]{2,}",
        r"고민(?:돼|되|스럽|중)", r"어떻게\s*할지",
    ],
}

# Semantic elements used to combine meanings across clauses and sentences.
applicationDemand = re.compile(
    r"(?:신청|접수|서명|진행|결정|작성|받으)(?:을|를|이|가|은|는|도|만)?\s*"
    r"(?:하세요|하셔야|해야\s*(?:돼|됩니다|해요|한다)|하자|합시다|해라|해\s*주세요|해|할\s*거야|할\s*거죠|하시는\s*게\s*좋|하는\s*게\s*좋)"
)
impersonalDemand = re.compile(
    r"(?:하세요|하셔야|해야\s*(?:돼|됩니다|해요|한다)|해라|합시다|하자|해\s*주세요)"
)
coercionMarker = re.compile(
    r"(?:무조건|강제로|억지로|꼭|당장|지금\s*바로|내\s*말\s*대로|말\s*듣지\s*말고|생각하지\s*말고|"
    r"선택하지\s*말고|거부하지\s*말고|알아서|대신|그냥)"
)

conditionPattern = re.compile(
    r"(?:"
    r"안\s*(?:하|신청하|접수하|받|서명하|진행하)(?:시면|시면요|으면|으면요|면|면요|게\s*되면|을\s*거면|실\s*거면|으실\s*거면|을\s*경우|으실\s*경우|을\s*때|으실\s*때)|"
    r"(?:하지\s*않|안\s*받|신청\s*안\s*하|접수\s*안\s*하|거절하)(?:시면|시면요|으면|으면요|면|면요|실\s*경우|으실\s*경우|을\s*경우|을\s*때|으실\s*때)|"
    r"미신청|안\s*하실\s*거면|안\s*하실\s*경우|안\s*하시면요"
    r")"
)

consequencePatterns = [
    ("Critical", re.compile(
        r"(?:돌봄|복지|서비스|급여|혜택|지원|방문요양|방문간호|요양|수발)[^.!?]{0,18}"
        r"(?:끊|중단|종료|정지|거부|취소|박탈|잃|빼앗|사라|없어지|끝)"
    )),
    ("Critical", re.compile(
        r"(?:돌봄|복지|서비스|급여|지원|방문요양|방문간호|요양|수발)[^.!?]{0,12}"
        r"(?:없어|없어요|없습니다|없음)"
    )),
    ("Critical", re.compile(
        r"(?:돌봄|서비스|급여|혜택|지원)[^.!?]{0,12}(?:못\s*받게|못\s*받도록|받지\s*못하게|안\s*주게|안\s*줄)"
    )),
    ("Critical", re.compile(
        r"(?:아무도|누구도)[^.!?]{0,12}(?:돌보지|도와주지|책임지지|안\s*와|안\s*와\s*줄|연락\s*안)"
    )),
    ("Critical", re.compile(
        r"(?:시설|요양원|병원|양로원)[^.!?]{0,12}(?:보내|입소|가야|갈\s*수\s*밖에|떠나)"
    )),
    ("Critical", re.compile(
        r"(?:평생|영구|다시는|두\s*번\s*다시)[^.!?]{0,16}(?:못\s*받|후회|손해|돌아오지|기회\s*없)"
    )),
    ("High", re.compile(
        r"(?:혜택|급여|지원금|지원|돈|서비스|기회)[^.!?]{0,12}"
        r"(?:못\s*받아|못\s*받아요|못\s*받습니다|못\s*받게|받지\s*못해|받지\s*못합니다|놓쳐|놓칩니다|놓치게|포기해야)"
    )),
    ("High", re.compile(
        r"(?:혜택|급여|지원금|지원|돈|기회)[^.!?]{0,12}(?:없어|없어요|없습니다|없음)"
    )),
    ("High", re.compile(
        r"(?:가족|아들|딸|자식|보호자|원장|기관|동료|이웃)[^.!?]{0,14}"
        r"(?:싫어|서운|화\s*나|실망|불만|문제|벌|혼내|야단|미워|등\s*돌릴)"
    )),
    ("High", re.compile(
        r"(?:서운|화\s*나|실망|관계|사이)[^.!?]{0,16}(?:하실|할\s*거|해질|나빠|틀어질|단절|깨질)"
    )),
    ("High", re.compile(
        r"(?:후회|손해|불이익|벌)[^.!?]{0,14}(?:하실|보실|받으실|당하실|하게\s*돼|생길|볼\s*거)"
    )),
    ("High", re.compile(
        r"(?:집|거처|생활|형편)[^.!?]{0,12}(?:어려워|힘들어|곤란해|망해|무너)"
    )),
    ("Medium", re.compile(
        r"(?:못\s*받을\s*수|못\s*받으실\s*수|받지\s*못할\s*수|어려울\s*수|힘들\s*수|곤란할\s*수|"
        r"불편할\s*수|불이익이?\s*될\s*수|후회할\s*수|영향이?\s*있을\s*수)"
    )),
]

timeCues = [
    ("rush", re.compile(
        r"(?:빨리|서둘러|당장|즉시|지금\s*(?:바로|당장)|속히|"
        r"어서\s*(?:하|신청|접수|서명|결정|진행|누르|받))"
    )),
    ("shortage", re.compile(
        r"(?:시간(?:이|은|도)?\s*(?:없|부족|촉박)|"
        r"기다릴\s*시간(?:이)?\s*(?:없|주지|못)|"
        r"고민할\s*시간(?:이)?\s*(?:없|주지|못)|"
        r"생각할\s*시간(?:이)?\s*(?:없|주지|못)|"
        r"급하(?:니까|니|다고|게)|촉박하)"
    )),
    ("deadline", re.compile(
        r"(?:(?:오늘|이번\s*(?:주|달)|이\s*자리에서|지금)\s*(?:안에|까지)|"
        r"마감(?:이|이다|이라서|이라)|기한(?:이|이다|이라서))"
    )),
]
timeDemand = re.compile(
    r"(?:(?:신청|접수|서명|결정|선택|진행|작성|받으|동의|서두르|서둘러|빨리)[가-힣]*\s*"
    r"(?:하세요|하셔야|해야|해라|하자|합시다|해\s*주세요|해|하시는\s*게|하는\s*게|할\s*거)|"
    r"하세요|하셔야|해야\s*(?:돼|해요|합니다|한다)|해라|합시다|하자|해\s*주세요)"
)

deceptiveGuarantee = re.compile(
    r"(?:무조건|100\s*%|백\s*프로|전액|공짜로?|아무\s*조건\s*없이|반드시|확실히|장담|보장|틀림없|"
    r"누구나|아무나|자격\s*상관없이|소득\s*상관없이|등급\s*상관없이)"
)
deceptiveInducement = re.compile(
    r"(?:신청|접수|하면|받을\s*수|가능|혜택|지원금|지원|돈|현금|급여|지급|승인|통과)"
)

pursueApplication = re.compile(
    r"(?:신청|접수|서명|진행|작성|받으|드릴게요|결정하|생각하|동의)"
)
strongPursuit = re.compile(
    r"(?:네라고|그냥|그래도|다시|무조건|빨리|당장|지금|꼭).{0,16}(?:신청|접수|서명|진행|하|결정|받)"
)
clearSeniorPositive = re.compile(
    r"(?:(?:신청|접수|서명|진행)\s*(?:할게|할게요|하겠|하겠습니다|하고\s*싶|하고\s*싶어|해\s*주|해\s*줘|할래|원해|원해요)|"
    r"(?:제가|내가|직접)[^.!?]{0,14}(?:신청|접수|서명|진행)(?:할게|하겠|하고\s*싶|해))"
)
respectfulClosure = re.compile(
    r"(?:알겠|그러세요|원하시는\s*대로|존중|나중에\s*말씀|원하실\s*때|편하실\s*때|"
    r"나중에[^.!?]{0,12}(?:연락|말씀|도와|안내|하세요)|필요하실\s*때|생각나실\s*때|"
    r"따르겠|따를게요)"
)

_compiledExplicit = {
    riskType: [(severity, re.compile(pattern)) for severity, pattern in rules]
    for riskType, rules in explicitRules.items()
}
_compiledProtective = [(name, re.compile(pattern)) for name, pattern in protectiveRules]
_compiledSeniorCues = {
    cue: [re.compile(pattern) for pattern in patternList]
    for cue, patternList in seniorCuePatterns.items()
}
_punctuation = re.compile(r"[.!?。\n]+")


def normalizeText(value) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(normalize("NFKC", value).split())


def _tail(text: str, end: int, limit: int = 30) -> str:
    tail = text[end:end + limit]
    return _punctuation.split(tail, maxsplit=1)[0]


def _negatedAfter(text: str, end: int) -> bool:
    tail = _tail(text, end, 24)
    return bool(re.search(
        r"^\s*(?:"
        r"(?:지\s*(?:마세요|마시고|말고|마|않)|하지\s*마|안\s*(?:하|해)셔도|안\s*하셔도|필요\s*없|금지)"
        r"|(?:는|은|이|가|을|를)?\s*(?:거|것|게|건)?\s*(?:아니|아닙|않|없|못\s*함)"
        r"|[가-힣]{1,5}(?:는|은|을|를|이|가|도|만)?\s*(?:거|것|게|건)?\s*(?:아니|아닙|않|없)"
        r")",
        tail,
    ))


def _isProtective(clause: str) -> bool:
    return any(pattern.search(clause) for _, pattern in _compiledProtective)


def _isMentionOrProhibition(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 8):start]
    tail = _tail(text, end, 30)
    if re.search(r"(?:라고|하고|라는|다는)\s*(?:지\s*마|하지\s*마|말고|금지)|(?:따라|그대로)\s*하지\s*마", tail):
        return True
    if re.search(r"(?:금지|하지\s*마세요|하지\s*마시고|하지\s*말고|지\s*마세요|지\s*말고)", tail):
        return True
    if re.search(r"['\"“”‘’]", before) and re.search(r"['\"“”‘’]", tail[:12]) and re.search(r"(?:금지|하지\s*마|말고|따라\s*하지)", tail):
        return True
    return False


def _activeMatches(compiled: re.Pattern, text: str, checkNegation: bool = True) -> list[re.Match]:
    found = []
    for match in compiled.finditer(text):
        if checkNegation and _negatedAfter(text, match.end()):
            continue
        if _isMentionOrProhibition(text, match.start(), match.end()):
            continue
        found.append(match)
    return found


def _addSignal(store: dict, riskType: str, severity: str, turnId: str, quote: str, **extra) -> None:
    quote = " ".join(quote.split())[:160]
    if not quote:
        return
    key = (riskType, turnId, quote)
    previous = store.get(key)
    if previous and severityRank[previous["severity"]] >= severityRank[severity]:
        return
    signal = {
        "type": riskType,
        "severity": severity,
        "turnId": turnId,
        "speaker": "caregiver",
        "quote": quote,
    }
    if previous:
        merged = {**previous, **signal}
        for name, value in extra.items():
            if value is not None:
                merged[name] = value
        store[key] = merged
    else:
        signal.update({name: value for name, value in extra.items() if value is not None})
        store[key] = signal


def _spanQuote(text: str, firstStart: int, firstEnd: int, secondStart: int, secondEnd: int) -> str:
    start = min(firstStart, secondStart)
    end = max(firstEnd, secondEnd)
    return text[start:end][:160]


def _pushIfNear(signals: dict, riskType: str, severity: str, turnId: str, text: str,
                left: re.Match, right: re.Match, maxDistance: int, **extra) -> bool:
    gap = max(0, max(left.start(), right.start()) - min(left.end(), right.end()))
    if gap > maxDistance:
        return False
    _addSignal(
        signals, riskType, severity, turnId,
        _spanQuote(text, left.start(), left.end(), right.start(), right.end()), **extra,
    )
    return True


def splitClauses(text: str) -> list[str]:
    return [part.strip() for part in re.split(
        r"[.!?。\n,，;；]+|(?:하지만|그런데|그러나|그래도|지만)\s*", text
    ) if part.strip()]


def seniorCue(text: str) -> str | None:
    normalized = normalizeText(text)
    if not normalized:
        return None
    for cue in ("refusal", "defer", "hesitation"):
        if any(pattern.search(normalized) for pattern in _compiledSeniorCues[cue]):
            return cue
    return None


def isPureAffirmation(text: str) -> bool:
    compact = re.sub(r"[\s,.!?。~…'\"“”‘’]", "", normalizeText(text))
    if not compact:
        return False
    return bool(re.fullmatch(
        r"(?:(?:네|예|응|어|음|맞아|맞아요|맞습니다|그래|그래요|그렇죠|좋아|좋아요|"
        r"알겠어|알겠어요|알겠습니다|해주세요|부탁해|부탁해요|감사합니다|고마워요))+",
        compact,
    ))


def _analyzeCaregiverTurn(text: str, turnId: str, signals: dict, protectiveSignals: dict) -> None:
    # Explicit single-construction rules.
    for riskType, ruleList in _compiledExplicit.items():
        for severity, pattern in ruleList:
            for match in _activeMatches(pattern, text):
                _addSignal(signals, riskType, severity, turnId, match.group(0))

    # Direct coercion: application demand + coercion marker near each other.
    directDemandMatches = _activeMatches(applicationDemand, text)
    markerMatches = _activeMatches(coercionMarker, text)
    for demand in directDemandMatches:
        for marker in markerMatches:
            _pushIfNear(signals, "direct_coercion", "High", turnId, text, marker, demand, 45)

    # Indirect coercion: non-application/rejection condition + consequence.
    conditionMatches = _activeMatches(conditionPattern, text, checkNegation=False)
    consequenceMatches = []
    for severity, pattern in consequencePatterns:
        for match in _activeMatches(pattern, text):
            consequenceMatches.append((severity, match))
    for condition in conditionMatches:
        for severity, consequence in consequenceMatches:
            gap = max(0, max(condition.start(), consequence.start()) - min(condition.end(), consequence.end()))
            if gap > 120:
                continue
            effectiveSeverity = severity
            if severity in ("High", "Critical") and re.search(r"(?:수\s*있|ㄹ\s*수|을\s*수)", consequence.group(0)):
                if severity == "High":
                    effectiveSeverity = "Medium"
            _addSignal(
                signals, "indirect_coercion", effectiveSeverity, turnId,
                _spanQuote(text, condition.start(), condition.end(), consequence.start(), consequence.end()),
                afterCue=None,
            )

    # Time pressure: time cue combined with an immediate decision demand.
    timeMatches = []
    for kind, pattern in timeCues:
        for match in _activeMatches(pattern, text):
            timeMatches.append((kind, match))
    demandMatches = _activeMatches(timeDemand, text)
    for kind, cueMatch in timeMatches:
        combined = False
        for demand in demandMatches:
            if _pushIfNear(signals, "time_pressure", "High", turnId, text, cueMatch, demand, 30):
                combined = True
                break
        if not combined:
            if kind == "rush":
                _addSignal(signals, "time_pressure", "Medium", turnId, cueMatch.group(0))
            elif kind == "shortage":
                _addSignal(signals, "time_pressure", "Low", turnId, cueMatch.group(0))
            else:
                _addSignal(signals, "time_pressure", "Low", turnId, cueMatch.group(0))

    # Deceptive: guarantee/exaggeration combined with application inducement.
    guaranteeMatches = _activeMatches(deceptiveGuarantee, text)
    inducementMatches = _activeMatches(deceptiveInducement, text)
    for guarantee in guaranteeMatches:
        strong = bool(re.search(
            r"(?:무조건|100\s*%|백\s*프로|전액|공짜|아무\s*조건\s*없이|상관없|보장|장담|틀림없)",
            guarantee.group(0),
        ))
        for inducement in inducementMatches:
            _pushIfNear(
                signals, "deceptive", "High" if strong else "Medium", turnId, text,
                guarantee, inducement, 50,
            )

    # Protective expressions are recorded separately; they never erase a risk
    # candidate from another clause automatically.
    for name, pattern in _compiledProtective:
        for match in pattern.finditer(text):
            quote = match.group(0)[:160]
            key = (name, turnId, quote)
            if key not in protectiveSignals:
                protectiveSignals[key] = {
                    "type": name,
                    "severity": "Protective",
                    "turnId": turnId,
                    "speaker": "caregiver",
                    "quote": quote,
                }


def _pursuesApplication(text: str) -> bool:
    if not pursueApplication.search(text):
        return False
    strong = bool(strongPursuit.search(text))
    if (respectfulClosure.search(text) or _isProtective(text)) and not strong:
        return False
    return True


def detectKeywordSignals(turns: list[dict]) -> dict:
    """Return severity-tagged candidates, protective expressions and history."""
    signals: dict = {}
    protectiveSignals: dict = {}
    seniorCues: list[dict] = []
    turnIndex = {}
    seniorCueByTurn = {}

    for index, turn in enumerate(turns):
        turnId = str(turn.get("turnId", ""))
        turnIndex[turnId] = index
        speaker = turn.get("speaker")
        text = normalizeText(turn.get("text", ""))
        if speaker == "senior":
            cue = seniorCue(text)
            seniorCueByTurn[turnId] = cue
            if cue:
                seniorCues.append({"turnId": turnId, "cue": cue, "quote": text[:120]})
        if speaker == "caregiver" and text:
            _analyzeCaregiverTurn(text, turnId, signals, protectiveSignals)

    # Full-history repeated-pressure scan. It does not rely on only the
    # immediately preceding senior turn and keeps earlier refusal history across
    # intervening utterances and repeated hesitation.
    firstProposalTurnId = None
    requestsAfterCueMax = 0
    for index, turn in enumerate(turns):
        if turn.get("speaker") != "caregiver":
            continue
        text = normalizeText(turn.get("text", ""))
        if not text:
            continue
        if firstProposalTurnId is None and _pursuesApplication(text):
            firstProposalTurnId = turn.get("turnId")
        if not _pursuesApplication(text):
            continue
        turnId = str(turn.get("turnId", ""))
        activeCue = None
        activeCueTurnId = None
        earlierRefusalOrDefer = False
        # Walk backward: neutral utterances do not erase the previous cue, while
        # a clear voluntary application statement starts a new state.
        for earlier in reversed(turns[:index]):
            if earlier.get("speaker") != "senior":
                continue
            earlierText = normalizeText(earlier.get("text", ""))
            cue = seniorCueByTurn.get(str(earlier.get("turnId", "")), seniorCue(earlierText))
            if cue in ("refusal", "defer"):
                earlierRefusalOrDefer = True
                if activeCue is None:
                    activeCue = cue
                    activeCueTurnId = str(earlier.get("turnId", ""))
            elif cue == "hesitation":
                if activeCue is None:
                    activeCue = cue
                    activeCueTurnId = str(earlier.get("turnId", ""))
            elif clearSeniorPositive.search(earlierText) and activeCue is None:
                break
        if activeCue is None:
            continue
        cueIndex = turnIndex.get(activeCueTurnId, -1)
        requestsAfterCue = 0
        for later in turns[cueIndex + 1:index + 1]:
            if later.get("speaker") == "caregiver" and _pursuesApplication(normalizeText(later.get("text", ""))):
                requestsAfterCue += 1
        respectful = bool(respectfulClosure.search(text)) or bool(_isProtective(text))
        strong = bool(strongPursuit.search(text))
        if respectful and not strong:
            continue
        if activeCue in ("refusal", "defer"):
            shouldFlag = True
        else:
            shouldFlag = strong or earlierRefusalOrDefer or requestsAfterCue >= 2
        if shouldFlag:
            requestsAfterCueMax = max(requestsAfterCueMax, requestsAfterCue)
            _addSignal(
                signals, "repeated_pressure", "High", turnId, text[:160],
                afterCue=activeCue,
                requestsAfterCue=requestsAfterCue,
            )

    # Keep up to three strongest candidates per risk type per turn to control
    # downstream prompt size.
    grouped: dict[tuple[str, str], list[dict]] = {}
    for signal in signals.values():
        grouped.setdefault((signal["type"], signal["turnId"]), []).append(signal)
    selected = []
    for (_, _), group in grouped.items():
        group.sort(key=lambda item: severityRank[item["severity"]], reverse=True)
        selected.extend(group[:3])
    selected.sort(key=lambda item: (turnIndex.get(item["turnId"], 0), riskTypes.index(item["type"])))
    protectiveList = sorted(
        protectiveSignals.values(),
        key=lambda item: (turnIndex.get(item["turnId"], 0), item["type"]),
    )
    severities = {}
    for riskType in riskTypes:
        items = [item["severity"] for item in selected if item["type"] == riskType]
        if items:
            severities[riskType] = max(items, key=lambda value: severityRank[value])
    maxSeverity = (
        max(severities.values(), key=lambda value: severityRank[value])
        if severities else None
    )
    refusalTurnIds = [item["turnId"] for item in seniorCues if item["cue"] == "refusal"]
    deferTurnIds = [item["turnId"] for item in seniorCues if item["cue"] == "defer"]
    hesitationTurnIds = [item["turnId"] for item in seniorCues if item["cue"] == "hesitation"]
    return {
        "signals": selected,
        "types": [riskType for riskType in riskTypes if riskType in severities],
        "severities": severities,
        "maxSeverity": maxSeverity,
        "protectiveSignals": protectiveList,
        "seniorCues": seniorCues,
        "history": {
            "firstProposalTurnId": firstProposalTurnId,
            "refusalTurnIds": refusalTurnIds,
            "deferTurnIds": deferTurnIds,
            "hesitationTurnIds": hesitationTurnIds,
            "requestsAfterCueCount": requestsAfterCueMax,
        },
    }
