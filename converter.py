"""GBK / UTF-8 mojibake (乱码) auto-detection and conversion engine."""

from __future__ import annotations

from dataclasses import dataclass

_MISSING = -1


@dataclass(frozen=True)
class ConversionResult:
    """Result of automatic text detection and GBK/UTF-8 conversion."""

    output: str
    mode: str
    status_label: str
    mojibake_segments: int
    has_lossy_fffd: bool


def _is_gb2312_level1(ch: str) -> bool:
    """Return True if *ch* is a GB2312 Level-1 common character (area 16-55)."""
    try:
        b = ch.encode("gbk")
    except UnicodeEncodeError:
        return False
    if len(b) != 2:
        return False
    b0, b1 = b[0], b[1]
    if not (0xB0 <= b0 <= 0xD7 and 0xA1 <= b1 <= 0xFE):
        return False
    return not (b0 == 0xD7 and b1 >= 0xFA)


def _is_cjk_ideograph(ch: str) -> bool:
    """Return True if *ch* is a BMP CJK Unified Ideograph."""
    cp = ord(ch)
    return (
        0x4E00 <= cp <= 0x9FFF
        or 0x3400 <= cp <= 0x4DBF
        or 0xF900 <= cp <= 0xFAFF
    )


def _is_cjk_or_cjk_punct(ch: str) -> bool:
    """Return True if *ch* is a CJK ideograph or common CJK punctuation."""
    if _is_cjk_ideograph(ch):
        return True
    cp = ord(ch)
    return (
        0x3000 <= cp <= 0x303F
        or 0xFF00 <= cp <= 0xFFEF
        or 0x2010 <= cp <= 0x2027
    )


def _is_emoji(ch: str) -> bool:
    """Return True if *ch* falls in common Unicode emoji blocks."""
    cp = ord(ch)
    return 0x1F300 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF


def _is_pua(ch: str) -> bool:
    """Return True if *ch* is in the BMP Private Use Area."""
    return 0xE000 <= ord(ch) <= 0xF8FF


def _to_gb18030_2byte(ch: str) -> bytes | None:
    """Return the 2-byte GB18030 encoding for non-ASCII *ch*, or None."""
    if ord(ch) < 0x80 or ch == "\ufffd":
        return None
    try:
        encoded = ch.encode("gb18030")
    except UnicodeEncodeError:
        return None
    return encoded if len(encoded) == 2 else None


def normal_to_mojibake(text: str) -> str:
    """Encode *text* as UTF-8 and interpret bytes via 1-byte ASCII + 2-byte GB18030."""
    raw = text.encode("utf-8")
    out: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        b0 = raw[i]
        if b0 < 0x80:
            out.append(chr(b0))
            i += 1
        elif i + 1 < n and 0x81 <= b0 <= 0xFE:
            b1 = raw[i + 1]
            if 0x40 <= b1 <= 0xFE and b1 != 0x7F:
                out.append(bytes([b0, b1]).decode("gb18030"))
                i += 2
                continue
            out.append("\ufffd")
            i += 1
        else:
            out.append("\ufffd")
            i += 1
    return "".join(out)


def _is_valid_cont(b: int) -> bool:
    return b == _MISSING or (0x80 <= b <= 0xBF)


def _try_decode_utf8_span(run: str, start: int) -> tuple[int, str] | None:
    """Try decoding a UTF-8 mojibake span starting at *run[start]*.

    Returns ``(end_idx, decoded_str)`` in *run* coordinates, or ``None``.
    """
    first_ch = run[start]
    if first_ch == "\ufffd":
        return None
    first_bytes = _to_gb18030_2byte(first_ch)
    if first_bytes is None:
        return None
    lead = first_bytes[0]
    if not (0xE0 <= lead <= 0xEF or 0xF0 <= lead <= 0xF4):
        return None

    tokens: list[int] = []
    char_end: list[int] = []
    for idx in range(start, len(run)):
        ch = run[idx]
        if ch == "\ufffd":
            tokens.append(_MISSING)
            char_end.append(idx + 1)
        else:
            pair = _to_gb18030_2byte(ch)
            if pair is None:
                break
            tokens.append(pair[0])
            char_end.append(-1)
            tokens.append(pair[1])
            char_end.append(idx + 1)

    t = 0
    n_tok = len(tokens)
    cur_out: list[str] = []
    best_end = -1
    best_decoded = ""

    while t < n_tok:
        b0 = tokens[t]
        if b0 == _MISSING:
            break
        if 0x00 <= b0 <= 0x7F:
            cur_out.append(chr(b0))
            t += 1
        elif 0xC2 <= b0 <= 0xDF:
            # Chinese GBK/UTF-8 mojibake does not use 2-byte UTF-8 sequences;
            # stopping prevents swallowing trailing normal words like "什么".
            break
        elif 0xE0 <= b0 <= 0xEF:
            if t + 2 >= n_tok:
                break
            b1 = tokens[t + 1]
            b2 = tokens[t + 2]
            if b0 == 0xE0:
                b1_ok = b1 == _MISSING or (0xA0 <= b1 <= 0xBF)
            elif b0 == 0xED:
                b1_ok = b1 == _MISSING or (0x80 <= b1 <= 0x9F)
            else:
                b1_ok = _is_valid_cont(b1)
            if not (b1_ok and _is_valid_cont(b2)):
                break
            if b1 == _MISSING or b2 == _MISSING:
                cur_out.append("\ufffd")
            else:
                try:
                    ch = bytes([b0, b1, b2]).decode("utf-8")
                except UnicodeDecodeError:
                    break
                if not (_is_cjk_or_cjk_punct(ch) or _is_emoji(ch)):
                    break
                cur_out.append(ch)
            t += 3
        elif 0xF0 <= b0 <= 0xF4:
            if t + 3 >= n_tok:
                break
            b1 = tokens[t + 1]
            b2 = tokens[t + 2]
            b3 = tokens[t + 3]
            if b0 == 0xF0:
                b1_ok = b1 == _MISSING or (0x90 <= b1 <= 0xBF)
            elif b0 == 0xF4:
                b1_ok = b1 == _MISSING or (0x80 <= b1 <= 0x8F)
            else:
                b1_ok = _is_valid_cont(b1)
            if not (b1_ok and _is_valid_cont(b2) and _is_valid_cont(b3)):
                break
            if b1 == _MISSING or b2 == _MISSING or b3 == _MISSING:
                cur_out.append("\ufffd")
            else:
                try:
                    ch = bytes([b0, b1, b2, b3]).decode("utf-8")
                except UnicodeDecodeError:
                    break
                cur_out.append(ch)
            t += 4
        else:
            break

        if char_end[t - 1] != -1:
            best_end = char_end[t - 1]
            best_decoded = "".join(cur_out)

    if best_end == -1:
        return None
    return best_end, best_decoded


def _is_valid_mojibake_match(raw_sub: str, decoded: str) -> bool:
    """Validate that a decoded span genuinely represents mojibake rather than normal Chinese."""
    cjk_all = sum(1 for c in decoded if _is_cjk_or_cjk_punct(c) or _is_emoji(c))
    raw_pua = sum(1 for c in raw_sub if _is_pua(c))
    raw_fffd = raw_sub.count("\ufffd")
    raw_l1 = sum(1 for c in raw_sub if _is_gb2312_level1(c))
    dec_l1 = sum(1 for c in decoded if _is_gb2312_level1(c))

    if cjk_all >= 1:
        if raw_fffd == 0 and raw_pua == 0 and len(raw_sub) <= 3:
            return dec_l1 >= raw_l1
        return True

    # Allow 1-char odd-byte damaged mojibake like "涓\ufffd" (from "中"),
    # while rejecting normal GB2312 Level-1 text.
    return (
        decoded == "\ufffd"
        and len(raw_sub) == 2
        and raw_sub[1] == "\ufffd"
        and raw_l1 == 0
    )


def _is_run_char(ch: str) -> bool:
    return ch == "\ufffd" or _to_gb18030_2byte(ch) is not None


def _decode_run(run: str) -> tuple[str, int, int]:
    """Decode mojibake spans within a contiguous GB18030/FFFD run.

    Returns ``(output_str, mojibake_segments, normal_nonascii_chars)``.
    """
    out: list[str] = []
    i = 0
    n = len(run)
    segments = 0
    normal_nonascii = 0

    while i < n:
        match = _try_decode_utf8_span(run, i)
        if match is not None:
            end_idx, decoded = match
            raw_sub = run[i:end_idx]
            if _is_valid_mojibake_match(raw_sub, decoded):
                out.append(decoded)
                segments += 1
                i = end_idx
                continue

        ch = run[i]
        out.append(ch)
        if ord(ch) > 127 and ch != "\ufffd":
            normal_nonascii += 1
        i += 1

    return "".join(out), segments, normal_nonascii


def convert_text(text: str) -> ConversionResult:
    """Automatically detect input text type and convert between GBK/UTF-8 mojibake and normal text."""
    if text == "":
        return ConversionResult(
            output="",
            mode="empty",
            status_label="等待输入...",
            mojibake_segments=0,
            has_lossy_fffd=False,
        )

    out_parts: list[str] = []
    mojibake_segments = 0
    normal_nonascii_chars = 0

    i = 0
    n = len(text)
    while i < n:
        if _is_run_char(text[i]):
            j = i + 1
            while j < n and _is_run_char(text[j]):
                j += 1
            decoded_run, segs, norm_cnt = _decode_run(text[i:j])
            out_parts.append(decoded_run)
            mojibake_segments += segs
            normal_nonascii_chars += norm_cnt
            i = j
        else:
            j = i + 1
            while j < n and not _is_run_char(text[j]):
                j += 1
            plain = text[i:j]
            out_parts.append(plain)
            for ch in plain:
                if ord(ch) > 127 and ch != "\ufffd":
                    normal_nonascii_chars += 1
            i = j

    decoded_text = "".join(out_parts)

    if mojibake_segments > 0 and normal_nonascii_chars == 0:
        has_fffd = "\ufffd" in text or "\ufffd" in decoded_text
        return ConversionResult(
            output=decoded_text,
            mode="mojibake_to_normal",
            status_label="检测到：乱码 → 已转为正常文字",
            mojibake_segments=mojibake_segments,
            has_lossy_fffd=has_fffd,
        )

    if mojibake_segments > 0 and normal_nonascii_chars > 0:
        has_fffd = "\ufffd" in text or "\ufffd" in decoded_text
        return ConversionResult(
            output=decoded_text,
            mode="mixed_to_normal",
            status_label="检测到：混合文本 → 已还原其中乱码（全正常文字）",
            mojibake_segments=mojibake_segments,
            has_lossy_fffd=has_fffd,
        )

    if normal_nonascii_chars > 0:
        mojibake_out = normal_to_mojibake(text)
        has_fffd = "\ufffd" in text or "\ufffd" in mojibake_out
        return ConversionResult(
            output=mojibake_out,
            mode="normal_to_mojibake",
            status_label="检测到：正常文字 → 已转为乱码",
            mojibake_segments=0,
            has_lossy_fffd=has_fffd,
        )

    return ConversionResult(
        output=text,
        mode="ascii_only",
        status_label="检测到：纯英文/数字/符号（GBK 与 UTF-8 一致）",
        mojibake_segments=0,
        has_lossy_fffd="\ufffd" in text,
    )
