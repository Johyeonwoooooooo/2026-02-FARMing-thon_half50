"""Conservative keyword signals for caregiver utterances.

These signals are hints for the contextual LLM analysis, not final decisions.
They preserve explicit negation, protective/choice language and add history-aware
repeated-pressure detection after a senior's refusal, defer or hesitation.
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

patterns = {
    "direct_coercion": [
        r"(?:무조건|억지로|강제로|꼭)\s*(?:신청|접수|서명|진행|받으셔야|하셔야|하세요)",
        r"(?:그냥|무조건|꼭)\s*(?:네|예|찬성|좋다|괜찮다)(?:라고|으로)\s*(?:만\s*)?(?:하|말씀|대답)(?!지\s*(?:마|않|말))",
        r"(?:신청|접수|서명|진행)(?:을|를)?\s*(?:하셔야|해야)\s*(?:돼|됩니다|해요|한다)",
        r"(?:선택권|거부권)\s*(?:이\s*)?(?:없|포기|버리)",
        r"(?:말\s*듣지\s*말고|생각하지\s*말고|고민하지\s*말고)\s*(?:신청|접수|서명|하)",
        r"(?:제가|내가)\s*(?:대신|알아서)\s*(?:신청|결정|서명|접수)",
    ],
    "indirect_coercion": [
        r"안\s*(?:하|신청하|받)(?:시|으면|으면요|면)?[^.!?]{0,25}(?:돌봄|복지|혜택|서비스|급여)[^.!?]{0,15}(?:끊|중단|종료|못\s*받|잃|빼앗|사라)",
        r"(?:안\s*하면|하지\s*않으면|미신청|거절하면)[^.!?]{0,24}(?:후회|손해|불이익|퇴소|시설|가족|아들|딸|관계|평생)",
        r"(?:가족|아들|딸|자식|보호자|원장|기관)[^.!?]{0,10}(?:싫어|서운|화\s*나|실망|불만|문제)",
        r"(?:서운|화\s*나|실망|관계)[^.!?]{0,12}(?:하실|할\s*거|해질|나빠|틀어질)",
        r"(?:후회|손해|불이익)[^.!?]{0,8}(?:하실|보실|받으실|당하실)",
        r"(?:아무도|누구도)[^.!?]{0,10}(?:돌보지|도와주지|책임지지|안\s*와)",
        r"(?:돌봄|서비스|혜택|급여)[^.!?]{0,10}(?:끊기|끊겨|중단되|중단될|놓치게)",
    ],
    "leading_question": [
        r"(?:네|예|찬성|좋다|괜찮다)(?:라고|으로)\s*(?:만\s*)?(?:하|말씀|대답)(?!지\s*(?:마|않|말))",
        r"(?:그렇죠|그렇지요|필요하시죠|원하시죠|찬성하시죠|동의하시죠|신청하실\s*거죠|하실\s*거죠|맞으시죠|좋으시죠|신청하시죠)(?:\s*[?？]|$)",
        r"(?:제가|내가)\s*대신\s*(?:대답|말씀|결정)",
        r"(?:어르신도|당연히|다들|보통)\s*(?:찬성|원하|좋아|필요하)",
        r"(?:아니면|안\s*하실\s*거죠)\s*[?？]",
    ],
    "time_pressure": [
        r"(?:빨리|서둘러|당장|즉시|지금\s*바로|지금\s*당장|속히|어서\s*(?:하|신청|접수|서명|결정|진행|누르|받))",
        r"시간(?:이)?\s*(?:없|부족|촉박)",
        r"(?:기다릴|고민할|생각할)\s*시간(?:이)?\s*(?:없|주지|못)",
        r"(?:오늘|이번\s*(?:주|달)|이\s*자리에서)\s*안에",
    ],
    "deceptive": [
        r"(?:무조건|100\s*%|백\s*프로|전액|공짜로?|아무\s*조건\s*없이)\s*(?:다|전부|승인|지급|지원|받|드리|가능|해결)",
        r"(?:신청만\s*하면|접수만\s*하면)\s*(?:무조건|다|전액|바로|돈|혜택을?\s*다)",
        r"(?:자격|소득|등급|나이|연령)\s*(?:은|는|이|가)?\s*(?:상관\s*없|필요\s*없|아무나)",
        r"(?:평생|매달|매월|매년)\s*(?:다|전액|무조건|공짜|계속)\s*(?:받|드리|지급|나오)",
        r"(?:절대|전혀)\s*(?:안\s*해도|안\s*받아도)\s*(?:손해|불이익|문제)\s*(?:없|안)",
        r"(?:돈|현금|지원금)\s*(?:이|가)?\s*(?:바로|당장)\s*(?:나오|들어오|지급|드리)",
    ],
}

protectivePatterns = [
    r"(?:안|하지\s*않|원치\s*않|원하지\s*않)[^.!?]{0,18}(?:하셔도|해도|하시면)[^.!?]{0,10}(?:돼|되|괜찮|좋)",
    r"(?:선택권|거부권)[^.!?]{0,8}(?:있|존중|보장)",
    r"(?:천천히|충분히)[^.!?]{0,12}(?:생각|결정|고민|시간)",
    r"(?:강요|억지|의무)[^.!?]{0,6}(?:아니|아닙|없|하지\s*않|않)",
    r"(?:하지\s*마세요|하지\s*마시고|말고|필요\s*없어요|필요\s*없습니다)",
]

seniorCuePatterns = {
    "refusal": [
        r"안\s*할래", r"안\s*할게", r"안\s*해(?:요)?[.!?。]*$", r"안\s*해도\s*돼(?:요)?[.!?。]*$",
        r"안\s*받을래", r"안\s*받을게", r"안\s*받아도\s*돼(?:요)?[.!?。]*$", r"싫어", r"거절",
        r"관심\s*없", r"원치\s*않", r"원하지\s*않", r"취소", r"하지\s*마", r"안\s*원해",
    ],
    "defer": [
        r"나중에", r"다음에", r"생각해\s*볼", r"생각해\s*보", r"보류", r"미루", r"결정\s*못",
        r"결정을\s*못", r"오늘은\s*말고", r"천천히\s*결정",
    ],
    "hesitation": [r"모르겠", r"글쎄", r"잘\s*모르", r"아직\s*생각", r"음\s*[.…]{2,}", r"어\s*[.…]{2,}"],
}

pursueApplication = re.compile(r"(?:신청|접수|서명|진행|작성|받으|드릴게요|결정하|생각하)")
strongPursuit = re.compile(r"(?:네라고|그냥|그래도|다시|무조건|빨리|당장|지금).{0,14}(?:신청|접수|서명|진행|하|결정|받)")

_compiledPatterns = {
    riskType: [re.compile(pattern) for pattern in patternList]
    for riskType, patternList in patterns.items()
}
_compiledProtective = [re.compile(pattern) for pattern in protectivePatterns]
_compiledSeniorCues = {
    cue: [re.compile(pattern) for pattern in patternList]
    for cue, patternList in seniorCuePatterns.items()
}
_clauseSplitter = re.compile(r"[.!?。\n,，;；]+|(?:하지만|그런데|그러나|그래도|지만)\s*")


def normalizeText(value) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(normalize("NFKC", value).split())


def splitClauses(text: str) -> list[str]:
    return [part.strip() for part in _clauseSplitter.split(text) if part.strip()]


def _negatedAfter(clause: str, end: int) -> bool:
    tail = clause[end:end + 18]
    return bool(re.search(
        r"(?:안\s*(?:하|해)셔도|안\s*하셔도|하지\s*마|하지\s*않|마세요|마시고|말고|필요\s*없|(?:는\s*)?(?:거\s*)?(?:아니|아닙|않|없|금지))",
        tail,
    ))


def _isProtective(clause: str) -> bool:
    return any(pattern.search(clause) for pattern in _compiledProtective)


def _matchesForClause(clause: str) -> list[tuple[str, str]]:
    matches: list[tuple[str, str]] = []
    for riskType, compiled in _compiledPatterns.items():
        for pattern in compiled:
            for match in pattern.finditer(clause):
                if _negatedAfter(clause, match.end()):
                    continue
                # Do not flag an explicit protective clause when the only match
                # is a temporal cue inside "빨리 안 하셔도 괜찮아요".
                if riskType == "time_pressure" and _isProtective(clause[:match.start()] + clause[match.end():]):
                    continue
                matches.append((riskType, clause[:120]))
                break
    return matches


def seniorCue(text: str) -> str | None:
    normalized = normalizeText(text)
    if not normalized:
        return None
    for cue in ("refusal", "defer", "hesitation"):
        if any(pattern.search(normalized) for pattern in _compiledSeniorCues[cue]):
            return cue
    return None


def detectKeywordSignals(turns: list[dict]) -> dict:
    """Return keyword signals and senior intent cues for the whole history."""
    signals: list[dict] = []
    seniorCues: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    indexed: list[tuple[int, dict]] = []
    for index, turn in enumerate(turns):
        speaker = turn.get("speaker")
        text = normalizeText(turn.get("text", ""))
        turnId = str(turn.get("turnId", ""))
        if speaker == "senior":
            cue = seniorCue(text)
            if cue:
                seniorCues.append({"turnId": turnId, "cue": cue, "quote": text[:120]})
        if speaker != "caregiver" or not text:
            continue
        indexed.append((index, turn))
        for clause in splitClauses(text):
            for riskType, quote in _matchesForClause(clause):
                key = (riskType, turnId, quote)
                if key in seen:
                    continue
                seen.add(key)
                signals.append({
                    "type": riskType,
                    "turnId": turnId,
                    "speaker": "caregiver",
                    "quote": quote,
                })

    # Repeated pressure: caregiver keeps proposing/pushing after a senior cue.
    for index, turn in indexed:
        priorSenior = None
        for earlier in reversed(turns[:index]):
            if earlier.get("speaker") == "senior":
                priorSenior = earlier
                break
        if priorSenior is None:
            continue
        cue = seniorCue(priorSenior.get("text", ""))
        if cue is None:
            continue
        current = normalizeText(turn.get("text", ""))
        turnId = str(turn.get("turnId", ""))
        if not pursueApplication.search(current):
            continue
        respectfulClosure = _isProtective(current) or bool(re.search(
            r"(?:알겠|그러세요|원하시는\s*대로|존중|나중에\s*말씀|원하실\s*때|편하실\s*때)", current
        ))
        if cue in ("refusal", "defer"):
            shouldFlag = not respectfulClosure or bool(strongPursuit.search(current))
        else:
            # A single open follow-up after hesitation is not repeated pressure.
            caregiverTurnsAfterCue = 0
            cueIndex = next(i for i, item in enumerate(turns) if item is priorSenior)
            for later in turns[cueIndex + 1:index + 1]:
                if later.get("speaker") == "caregiver" and pursueApplication.search(normalizeText(later.get("text", ""))):
                    caregiverTurnsAfterCue += 1
            shouldFlag = bool(strongPursuit.search(current)) or caregiverTurnsAfterCue >= 2
        if shouldFlag:
            quote = current[:120]
            key = ("repeated_pressure", turnId, quote)
            if key not in seen:
                seen.add(key)
                signals.append({
                    "type": "repeated_pressure",
                    "turnId": turnId,
                    "speaker": "caregiver",
                    "quote": quote,
                    "afterCue": cue,
                })

    orderedTypes = [riskType for riskType in riskTypes if any(signal["type"] == riskType for signal in signals)]
    return {"signals": signals, "types": orderedTypes, "seniorCues": seniorCues}
