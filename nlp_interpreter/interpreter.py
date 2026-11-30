
"""Deterministic phrase-pattern interpreter for supported string languages."""

from __future__ import annotations

import re
from collections.abc import Sequence

from .ambiguity import clarification_result, detect_ambiguous
from .condition_schema import ConditionResult

_QUOTED = r"(?:'([^']*)'|\"([^\"]*)\"|`([^`]*)`)"
_PARITY = {"even": "even", "odd": "odd"}


def _quoted_value(match: re.Match[str]) -> str:
    return next(
        (group for group in match.groups() if group is not None),
        ""
    )


def _alphabet_from_text(
    text: str,
    supplied: Sequence[str] | None
) -> tuple[list[str] | None, bool]:
    """Return alphabet and whether it was explicitly supplied."""

    if supplied is not None:
        symbols = list(supplied)

        if (
            not symbols
            or any(
                not isinstance(item, str) or len(item) != 1
                for item in symbols
            )
            or len(set(symbols)) != len(symbols)
        ):
            return None, True

        return symbols, True

    match = re.search(
        r"\b(?:alphabet|over)\s*(?:is|of|=|:)?\s*[\[{(]([^\]})]+)[\]})]",
        text,
        re.I
    )

    if match:
        symbols = re.findall(
            r"[A-Za-z0-9]|[^\s,|]",
            match.group(1)
        )
        symbols = list(dict.fromkeys(symbols))

        if symbols:
            return symbols, True

        return None, True

    if re.search(r"\b(?:unary|one-symbol alphabet)\b", text, re.I):
        return ["1"], False

    return ["0", "1"], False


def _extract_symbol(text: str, kind: str) -> str | None:
    quoted = re.search(
        rf"\b{kind}\b\s*(?:of|is|with|=|to)?\s*{_QUOTED}",
        text,
        re.I
    )

    if quoted:
        value = _quoted_value(quoted)
        return value if len(value) == 1 else None

    if kind == "zero":
        return "0"

    if kind == "one":
        return "1"

    return None


def interpret_condition(
    text: str,
    alphabet: Sequence[str] | None = None
) -> dict:
    """
    Return a normalized condition object or a clarification response.

    The interpreter recognizes documented condition families using
    deterministic patterns. It never computes ACCEPT/REJECT.

    Args:
        text: User's natural-language condition.
        alphabet: Optional explicit sequence of one-character symbols.
    """

    if not isinstance(text, str):
        return clarification_result(
            "Please provide the condition as text."
        )

    normalized = " ".join(text.strip().lower().split())

    symbols, alphabet_was_explicit = _alphabet_from_text(
        normalized,
        alphabet
    )

    if symbols is None:
        return clarification_result(
            "Please provide a non-empty alphabet of unique one-character symbols."
        )

    if not normalized:
        return clarification_result(
            "Please describe the string condition you want to recognize.",
            alphabet=symbols
        )

    ambiguity = detect_ambiguous(normalized)

    if ambiguity:
        return clarification_result(
            ambiguity,
            alphabet=symbols
        )

    family: str | None = None
    parameters: dict[str, str] = {}
    confidence = 1.0

    # ---------------------------------------------------------
    # 1. EXACT STRING CONDITIONS
    # ---------------------------------------------------------

    exact_patterns = (
        rf"\b(?:is|equals?|exactly|equal to)\s*{_QUOTED}",
        rf"\b(?:only|exactly)\s+the\s+string\s*{_QUOTED}",
    )

    exact_match = next(
        (
            match
            for pattern in exact_patterns
            if (
                match := re.search(
                    pattern,
                    normalized,
                    re.I
                )
            )
        ),
        None
    )

    if exact_match and re.search(
        r"\b(?:exactly|exact string|only the string|is exactly|equals?)\b",
        normalized
    ):
        family = "exact_string"
        parameters = {
            "value": _quoted_value(exact_match)
        }

    # ---------------------------------------------------------
    # 2. EMPTY / NON-EMPTY STRING CONDITIONS
    # ---------------------------------------------------------

    if family is None:

        emptiness = re.search(
            r"\b(non[- ]empty|nonempty|empty)\b",
            normalized
        )

        if emptiness and re.search(
            r"\b(?:strings?|inputs?)\b",
            normalized
        ):

            family = "empty_or_nonempty"

            value = (
                "empty"
                if emptiness.group(1) == "empty"
                else "nonempty"
            )

            if re.search(
                r"\bnot\s+empty\b",
                normalized
            ):
                value = "nonempty"

            # IMPORTANT:
            # Machine builder expects "mode", not "value".
            parameters = {
                "mode": value
            }

    # ---------------------------------------------------------
    # 3. EVEN / ODD CONDITIONS
    # ---------------------------------------------------------

    if family is None:

        parity = re.search(
            r"\b(even|odd)\b",
            normalized
        )

        if parity and re.search(
            r"\b(?:length|number of symbols|symbols|characters)\b",
            normalized
        ):

            family = "length_parity"

            parameters = {
                "parity": _PARITY[parity.group(1)]
            }

        elif parity:

            count_match = re.search(
                r"\b(?:number|count)\s+of\s+(zeros?|0s?|ones?|1s?)\b"
                r"|\b(even|odd)\s+(zeros?|0s?|ones?|1s?)\b",
                normalized
            )

            if count_match:

                token = (
                    count_match.group(1)
                    or count_match.group(3)
                ).rstrip("s")

                symbol = (
                    "0"
                    if token in {"zero", "0"}
                    else "1"
                )

                family = "count_parity"

                parameters = {
                    "symbol": symbol,
                    "parity": parity.group(1)
                }

    # ---------------------------------------------------------
    # 4. STARTS WITH AND ENDS WITH
    # ---------------------------------------------------------

    if family is None:

        start_form = (
            r"(?:start(?:s|ing)?\s+(?:with|in)"
            r"|begin(?:s|ning)?\s+with)"
        )

        end_form = (
            r"(?:end(?:s|ing)?\s+(?:with|in)"
            r"|finish(?:es|ing)?\s+with)"
        )

        start_end = re.search(
            rf"\b{start_form}\s*{_QUOTED}.*?"
            rf"\b{end_form}\s*{_QUOTED}",
            normalized,
            re.I
        )

        if start_end:

            start = _quoted_value_from_groups(
                start_end,
                0
            )

            end = _quoted_value_from_groups(
                start_end,
                3
            )

            family = "starts_and_ends"

            parameters = {
                "start_symbol": start,
                "end_symbol": end
            }

        else:

            plain = re.search(
                rf"\b{start_form}\s+([a-z0-9])\b.*?"
                rf"\b{end_form}\s+([a-z0-9])\b",
                normalized
            )

            if plain:

                family = "starts_and_ends"

                parameters = {
                    "start_symbol": plain.group(1),
                    "end_symbol": plain.group(2)
                }

    # ---------------------------------------------------------
    # 5. CONTAINS / DOES NOT CONTAIN
    # ---------------------------------------------------------

    if family is None:

        # Handle rejection phrasing explicitly:
        # "Reject strings containing 11"
        # "Reject strings containing '11'"
        #
        # This means the accepted language must NOT contain 11.

        reject_quoted = re.search(
            rf"\breject\s+(?:all\s+)?"
            rf"(?:binary\s+)?strings?\s+"
            rf"(?:that\s+)?contain(?:s|ing)?\s+"
            rf"(?:the\s+)?(?:substring\s+)?{_QUOTED}",
            normalized,
            re.I
        )

        reject_plain = re.search(
            r"\breject\s+(?:all\s+)?"
            r"(?:binary\s+)?strings?\s+"
            r"(?:that\s+)?contain(?:s|ing)?\s+"
            r"(?:the\s+)?(?:substring\s+)?([01]+)\b",
            normalized,
            re.I
        )

        if reject_quoted:

            family = "does_not_contain"

            parameters = {
                "substring": _quoted_value(reject_quoted)
            }

        elif reject_plain:

            family = "does_not_contain"

            parameters = {
                "substring": reject_plain.group(1)
            }

        else:

            # Standard negative substring conditions.

            negated = re.search(
                rf"\b(?:does not|doesn't|do not|don't|without|not)"
                rf"\s+(?:contain|include|have)?\s*"
                rf"(?:the\s+)?(?:substring\s+)?{_QUOTED}",
                normalized,
                re.I
            )

            positive = re.search(
                rf"\b(?:contain(?:s|ing)?|include(?:s|ing)?|has|have)"
                rf"\s*(?:the\s+)?(?:substring\s+)?{_QUOTED}",
                normalized,
                re.I
            )

            if negated:

                family = "does_not_contain"

                parameters = {
                    "substring": _quoted_value(negated)
                }

            elif positive:

                family = "contains"

                parameters = {
                    "substring": _quoted_value(positive)
                }

            else:

                # Unquoted binary substring conditions.

                negated_plain = re.search(
                    r"\b(?:does not|doesn't|do not|don't|without|not)"
                    r"\s+(?:contain|include)?\s*"
                    r"(?:the\s+)?(?:substring\s+)?([01]+)\b",
                    normalized
                )

                positive_plain = re.search(
                    r"\b(?:contain(?:s|ing)?|include(?:s|ing)?|has|have)"
                    r"\s*(?:the\s+)?(?:substring\s+)?([01]+)\b",
                    normalized
                )

                if negated_plain:

                    family = "does_not_contain"

                    parameters = {
                        "substring": negated_plain.group(1)
                    }

                elif positive_plain:

                    family = "contains"

                    parameters = {
                        "substring": positive_plain.group(1)
                    }

    # ---------------------------------------------------------
    # 6. STARTS WITH / ENDS WITH
    # ---------------------------------------------------------

    if family is None:

        for direction, forms in (
            (
                "starts_with",
                r"start(?:s|ing)?\s+(?:with|in)"
                r"|begin(?:s|ning)?\s+with|prefix(?:ed)?\s+by"
            ),
            (
                "ends_with",
                r"end(?:s|ing)?\s+(?:with|in)"
                r"|finish(?:es|ing)?\s+with|suffix(?:ed)?\s+by"
            ),
        ):

            match = re.search(
                rf"\b(?:{forms})\s*{_QUOTED}",
                normalized,
                re.I
            )

            if match:

                symbol = _quoted_value(match)

                if len(symbol) == 1:

                    family = direction

                    parameters = {
                        "symbol": symbol
                    }

                    break

            plain = re.search(
                rf"\b(?:{forms})\s+([a-z0-9])\b",
                normalized,
                re.I
            )

            if plain:

                family = direction

                parameters = {
                    "symbol": plain.group(1)
                }

                break

    # ---------------------------------------------------------
    # 7. FALLBACK EXACT STRING CONDITION
    # ---------------------------------------------------------

    if family is None and re.search(
        r"\b(?:exactly|is|equals?)\b",
        normalized
    ):

        quoted = re.search(
            _QUOTED,
            normalized
        )

        if quoted and re.search(
            r"\bstring\b",
            normalized
        ):

            family = "exact_string"

            parameters = {
                "value": _quoted_value(quoted)
            }

    # ---------------------------------------------------------
    # 8. UNSUPPORTED CONDITION
    # ---------------------------------------------------------

    if family is None:

        reason = (
            "I couldn't match that condition to a supported pattern. "
            "Please rephrase it using a documented condition, "
            "or clarify the intended rule."
        )

        return clarification_result(
            reason,
            alphabet=symbols
        )

    # ---------------------------------------------------------
    # 9. PARAMETER VALIDATION
    # ---------------------------------------------------------

    if family in {"starts_with", "ends_with"}:

        if len(parameters["symbol"]) != 1:

            return clarification_result(
                "Please specify one symbol for the beginning or ending condition.",
                alphabet=symbols
            )

    if family in {"contains", "does_not_contain"}:

        if not parameters["substring"]:

            return clarification_result(
                "Please specify a non-empty substring to include or exclude.",
                alphabet=symbols
            )

    if family == "starts_and_ends":

        if (
            len(parameters["start_symbol"]) != 1
            or len(parameters["end_symbol"]) != 1
        ):

            return clarification_result(
                "Please specify one symbol for both the beginning and ending.",
                alphabet=symbols
            )

    # ---------------------------------------------------------
    # 10. ALPHABET VALIDATION
    # ---------------------------------------------------------

    symbol_keys = {
        "symbol",
        "substring",
        "start_symbol",
        "end_symbol",
        "value"
    }

    if family == "empty_or_nonempty":
        symbol_keys = set()

    mentioned = set(
        "".join(
            parameters[key]
            for key in symbol_keys
            if key in parameters
        )
    )

    outside = mentioned.difference(symbols)

    if outside and alphabet_was_explicit:

        return clarification_result(
            (
                f"The condition uses symbol(s) "
                f"{', '.join(sorted(outside))} outside "
                f"the supplied alphabet. Please correct "
                f"the condition or alphabet."
            ),
            alphabet=symbols
        )

    if outside and not alphabet_was_explicit:

        return clarification_result(
            (
                "The condition uses symbols outside the "
                "default binary alphabet. Please provide "
                "the complete input alphabet."
            ),
            alphabet=symbols
        )

    # ---------------------------------------------------------
    # 11. BUILD FINAL CONDITION RESULT
    # ---------------------------------------------------------

    result = ConditionResult(
        family=family,
        parameters=parameters,
        alphabet=symbols,
        confidence=confidence,
        needs_clarification=False,
        clarification_question=None
    )

    return result.to_dict()


def _quoted_value_from_groups(
    match: re.Match[str],
    start: int
) -> str:
    """Get one quoted capture from an expression with two quoted groups."""

    return next(
        (
            group
            for group in match.groups()[start:start + 3]
            if group is not None
        ),
        ""
    )
