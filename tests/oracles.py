"""Các oracle độc lập: kiểm tra trực tiếp định nghĩa ngôn ngữ, không gọi PDA."""
from __future__ import annotations

def is_anbn(s: str) -> bool:
    """L = {a^n b^n | n >= 0}; quy ước hiện tại của PDA mẫu cho phép epsilon."""
    if not isinstance(s, str):
        return False
    i = 0
    while i < len(s) and s[i] == "a":
        i += 1
    j = i
    while j < len(s) and s[j] == "b":
        j += 1
    return j == len(s) and i == len(s) - i

def is_balanced(s: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    opens = set(pairs.values())
    stack = []
    for ch in s:
        if ch in opens:
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
        else:
            return False
    return not stack

def is_wwr(s: str) -> bool:
    """Chuỗi chẵn đối xứng trên {a,b}, tức w theo sau w đảo."""
    return isinstance(s, str) and all(c in "ab" for c in s) and s == s[::-1] and len(s) % 2 == 0

def is_anb2n(s: str) -> bool:
    """L = {a^n b^(2n) | n >= 1}."""
    if not isinstance(s, str) or not s:
        return False
    i = 0
    while i < len(s) and s[i] == "a":
        i += 1
    j = i
    while j < len(s) and s[j] == "b":
        j += 1
    n = i
    return n >= 1 and j == len(s) and len(s) - i == 2 * n

def is_equal_ab(s: str) -> bool:
    return isinstance(s, str) and all(c in "ab" for c in s) and s.count("a") == s.count("b")
