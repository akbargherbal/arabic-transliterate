#!/usr/bin/env python3
"""
Arabic Transliteration CLI Script

Transliterates vocalized Arabic text to Latin script (DIN 31635 / ISO 233-2 compliant).
Supports filtering English text, handling stage directions, and various output formats.

Usage:
    python transliterate_arabic.py input.txt [options]
    echo "أَهْلًا بِكُمْ" | python transliterate_arabic.py - [options]

Examples:
    # Basic transliteration (removes English by default)
    python transliterate_arabic.py lyrics.txt

    # Keep English text (stage directions, metadata)
    python transliterate_arabic.py lyrics.txt --keep-english

    # Output only Arabic lines with transliteration side-by-side
    python transliterate_arabic.py lyrics.txt --side-by-side

    # Output as JSON for programmatic use
    python transliterate_arabic.py lyrics.txt --json

    # Custom transliteration scheme
    python transliterate_arabic.py lyrics.txt --scheme buckwalter
"""

import sys
import re
import json
import argparse
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum


class TransliterationScheme(Enum):
    """Supported transliteration schemes."""
    DIN_31635 = "din31635"      # DIN 31635 / ISO 233-2 (default, academic)
    BUCKWALTER = "buckwalter"    # Buckwalter transliteration (ASCII-only)
    ALA_LC = "ala_lc"            # ALA-LC Romanization (Library of Congress)
    SIMPLE = "simple"            # Simplified, no diacritics on Latin


@dataclass
class TransliterationResult:
    """Result of transliterating a line."""
    original: str
    transliterated: str
    is_arabic: bool
    is_english: bool
    is_stage_direction: bool
    line_number: int


# ═══════════════════════════════════════════════════════════════════════════
# TRANSLITERATION MAPPINGS
# ═══════════════════════════════════════════════════════════════════════════

# DIN 31635 / ISO 233-2 mapping (academic standard with diacritics)
DIN_31635_MAP = {
    # Consonants
    'ا': 'ā', 'أ': 'ʾa', 'إ': 'ʾi', 'آ': 'ʾā',
    'ب': 'b', 'ت': 't', 'ث': 'ṯ', 'ج': 'ǧ',
    'ح': 'ḥ', 'خ': 'ḫ', 'د': 'd', 'ذ': 'ḏ',
    'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'š',
    'ص': 'ṣ', 'ض': 'ḍ', 'ط': 'ṭ', 'ظ': 'ẓ',
    'ع': 'ʿ', 'غ': 'ġ', 'ف': 'f', 'ق': 'q',
    'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n',
    'ه': 'h', 'و': 'w', 'ي': 'y', 'ء': 'ʾ',
    'ؤ': 'ʾ', 'ئ': 'ʾ',  # Hamza on waw, hamza on ya
    'ى': 'ā', 'ة': 't',  # Alif maqsura, Ta marbuta
    
    # Diacritics (harakat)
    'َ': 'a',   # Fatha
    'ِ': 'i',   # Kasra
    'ُ': 'u',   # Damma
    'ً': 'an',  # Fathatan
    'ٍ': 'in',  # Kasratan
    'ٌ': 'un',  # Dammatan
    'ْ': '',    # Sukun (silent)
    'ّ': '',    # Shadda (handled specially - gemination)
    'ٰ': 'ā',   # Dagger alif
    'ٱ': 'ʾ',   # Alif wasla
    
    # Punctuation
    '،': ',', '؛': ';', '؟': '?', '۔': '.',
    '٪': '%', '٫': '.', '٬': ',',
}

# Buckwalter mapping (ASCII-only, common in NLP)
BUCKWALTER_MAP = {
    'ا': 'A', 'أ': '>', 'إ': '<', 'آ': '|',
    'ب': 'b', 'ت': 't', 'ث': 'v', 'ج': 'j',
    'ح': 'H', 'خ': 'x', 'د': 'd', 'ذ': '*',
    'ر': 'r', 'ز': 'z', 'س': 's', 'ش': '$',
    'ص': 'S', 'ض': 'D', 'ط': 'T', 'ظ': 'Z',
    'ع': 'E', 'غ': 'g', 'ف': 'f', 'ق': 'q',
    'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n',
    'ه': 'h', 'و': 'w', 'ي': 'y', 'ء': '\'',
    'ى': 'Y', 'ة': 'p',
    'َ': 'a', 'ِ': 'i', 'ُ': 'u',
    'ً': 'F', 'ٍ': 'K', 'ٌ': 'N',
    'ْ': 'o', 'ّ': '~', 'ٰ': '`', 'ٱ': '{',
    '،': ',', '؛': ';', '؟': '?',
}

# ALA-LC mapping (Library of Congress)
ALA_LC_MAP = {
    'ا': 'ā', 'أ': 'a', 'إ': 'i', 'آ': 'ā',
    'ب': 'b', 'ت': 't', 'ث': 'th', 'ج': 'j',
    'ح': 'ḥ', 'خ': 'kh', 'د': 'd', 'ذ': 'dh',
    'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'sh',
    'ص': 'ṣ', 'ض': 'ḍ', 'ط': 'ṭ', 'ظ': 'ẓ',
    'ع': 'ʿ', 'غ': 'gh', 'ف': 'f', 'ق': 'q',
    'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n',
    'ه': 'h', 'و': 'w', 'ي': 'y', 'ء': 'ʾ',
    'ى': 'á', 'ة': 't',
    'َ': 'a', 'ِ': 'i', 'ُ': 'u',
    'ً': 'an', 'ٍ': 'in', 'ٌ': 'un',
    'ْ': '', 'ّ': '', 'ٰ': 'ā', 'ٱ': 'ʾ',
    '،': ',', '؛': ';', '؟': '?',
}

# Simple mapping (no diacritics on output)
SIMPLE_MAP = {
    'ا': 'a', 'أ': 'a', 'إ': 'i', 'آ': 'a',
    'ب': 'b', 'ت': 't', 'ث': 'th', 'ج': 'j',
    'ح': 'h', 'خ': 'kh', 'د': 'd', 'ذ': 'dh',
    'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'sh',
    'ص': 's', 'ض': 'd', 'ط': 't', 'ظ': 'z',
    'ع': "'", 'غ': 'gh', 'ف': 'f', 'ق': 'q',
    'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n',
    'ه': 'h', 'و': 'w', 'ي': 'y', 'ء': "'",
    'ى': 'a', 'ة': 't',
    'َ': 'a', 'ِ': 'i', 'ُ': 'u',
    'ً': 'an', 'ٍ': 'in', 'ٌ': 'un',
    'ْ': '', 'ّ': '', 'ٰ': 'a', 'ٱ': '',
    '،': ',', '؛': ';', '؟': '?',
}

SCHEME_MAPS = {
    TransliterationScheme.DIN_31635: DIN_31635_MAP,
    TransliterationScheme.BUCKWALTER: BUCKWALTER_MAP,
    TransliterationScheme.ALA_LC: ALA_LC_MAP,
    TransliterationScheme.SIMPLE: SIMPLE_MAP,
}


# ═══════════════════════════════════════════════════════════════════════════
# CORE TRANSLITERATION LOGIC
# ═══════════════════════════════════════════════════════════════════════════

class ArabicTransliterator:
    """Handles Arabic to Latin transliteration with multiple schemes."""
    
    def __init__(self, scheme: TransliterationScheme = TransliterationScheme.DIN_31635):
        self.scheme = scheme
        self.char_map = SCHEME_MAPS[scheme]
        # Shadda handling: gemination of previous consonant
        self.shadda_char = 'ّ'
    
    def transliterate(self, text: str) -> str:
        """Transliterate Arabic text preserving diacritics according to scheme."""
        if not text:
            return ""
        
        result = []
        i = 0
        while i < len(text):
            char = text[i]
            
            # Handle Shadda (gemination) - applies to previous consonant
            if char == self.shadda_char and result:
                # In DIN/ALA-LC: double the last consonant letter
                # In Buckwalter: represented by ~
                # In Simple: ignore
                if self.scheme in (TransliterationScheme.DIN_31635, TransliterationScheme.ALA_LC):
                    # Find last actual letter (not diacritic) and double it
                    last_letter_idx = len(result) - 1
                    while last_letter_idx >= 0 and result[last_letter_idx] in 'aiuāīūʿʾḥḫḏšṣḍṭẓġ':
                        last_letter_idx -= 1
                    if last_letter_idx >= 0:
                        result.insert(last_letter_idx + 1, result[last_letter_idx])
                elif self.scheme == TransliterationScheme.BUCKWALTER:
                    result.append('~')
            elif char in self.char_map:
                result.append(self.char_map[char])
            else:
                # Keep unknown characters as-is (including Latin, numbers, punctuation)
                result.append(char)
            i += 1
        
        return ''.join(result)
    
    def transliterate_word(self, word: str) -> str:
        """Transliterate a single word, cleaning up artifacts."""
        result = self.transliterate(word)
        # Clean up multiple spaces, normalize
        result = re.sub(r'\s+', ' ', result)
        return result.strip()


def detect_script(text: str) -> str:
    """Detect if text is primarily Arabic, English, or mixed."""
    # Arabic letter blocks (exclude diacritics range 064B-065F)
    arabic_chars = sum(1 for c in text 
        if ('\u0600' <= c <= '\u064A' or  # Arabic letters (before diacritics)
            '\u0660' <= c <= '\u066F' or  # Arabic-Indic digits
            '\u0670' <= c <= '\u06FF' or  # Extended Arabic letters
            '\u0750' <= c <= '\u077F' or  # Arabic Supplement
            '\u08A0' <= c <= '\u08FF' or  # Arabic Extended-A
            '\uFB50' <= c <= '\uFDFF' or  # Arabic Presentation Forms-A
            '\uFE70' <= c <= '\uFEFF'))   # Arabic Presentation Forms-B
    latin_chars = sum(1 for c in text if 'a' <= c.lower() <= 'z')
    total = arabic_chars + latin_chars
    
    if total == 0:
        return 'neutral'
    elif arabic_chars / total > 0.5:
        return 'arabic'
    elif latin_chars / total > 0.5:
        return 'english'
    else:
        return 'mixed'


def is_stage_direction(line: str) -> bool:
    """Check if line is a stage direction (enclosed in brackets)."""
    stripped = line.strip()
    return stripped.startswith('[') and stripped.endswith(']')


def is_metadata_line(line: str) -> bool:
    """Check if line is metadata (first line with comma-separated tags)."""
    stripped = line.strip()
    return ',' in stripped and not stripped.startswith('[') and not any('\u0600' <= c <= '\u06FF' for c in stripped)


# ═══════════════════════════════════════════════════════════════════════════
# MAIN PROCESSING
# ═══════════════════════════════════════════════════════════════════════════

def process_file(
    input_path: str,
    scheme: TransliterationScheme,
    keep_english: bool,
    keep_stage_directions: bool,
    side_by_side: bool,
    json_output: bool,
    remove_diacritics: bool,
) -> List[TransliterationResult]:
    """Process input file and return transliteration results."""
    
    transliterator = ArabicTransliterator(scheme)
    results = []
    
    # Read input
    if input_path == '-':
        lines = sys.stdin.read().splitlines()
    else:
        with open(input_path, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
    
    for line_num, line in enumerate(lines, 1):
        original = line.rstrip('\n')
        stripped = original.strip()
        
        # Skip empty lines
        if not stripped:
            continue
        
        # Detect line type
        is_stage = is_stage_direction(stripped)
        is_meta = is_metadata_line(stripped) and line_num == 1
        script = detect_script(stripped)
        is_arabic = script == 'arabic'
        is_english = script == 'english' or is_stage or is_meta
        
        # Decide whether to process this line
        should_process = False
        if is_arabic:
            should_process = True
        elif is_english:
            if is_stage and keep_stage_directions:
                should_process = True
            elif is_meta and keep_english:
                should_process = True
            elif not is_stage and not is_meta and keep_english:
                should_process = True
        
        if should_process:
            if is_arabic:
                transliterated = transliterator.transliterate(stripped)
                if remove_diacritics and scheme != TransliterationScheme.SIMPLE:
                    # Strip diacritics from output for cleaner reading
                    transliterated = re.sub(r'[āīūḥḫḏšṣḍṭẓġʿʾ]', lambda m: {'ā':'a','ī':'i','ū':'u','ḥ':'h','ḫ':'kh','ḏ':'dh','š':'sh','ṣ':'s','ḍ':'d','ṭ':'t','ẓ':'z','ġ':'gh','ʿ':"'",'ʾ':"'"}.get(m.group(), m.group()), transliterated)
            else:
                transliterated = stripped
            
            results.append(TransliterationResult(
                original=original,
                transliterated=transliterated,
                is_arabic=is_arabic,
                is_english=is_english,
                is_stage_direction=is_stage,
                line_number=line_num,
            ))
        elif not keep_english:
            # Skip all English lines when not keeping them
            continue
        else:
            # Keep but mark as English (only when keep_english=True but not processed above)
            results.append(TransliterationResult(
                original=original,
                transliterated=stripped,
                is_arabic=False,
                is_english=True,
                is_stage_direction=is_stage,
                line_number=line_num,
            ))
    
    return results


def format_output(results: List[TransliterationResult], side_by_side: bool, json_output: bool, show_line_numbers: bool) -> str:
    """Format results for output."""
    
    if json_output:
        return json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2)
    
    lines = []
    for r in results:
        prefix = f"{r.line_number:4d} | " if show_line_numbers else ""
        
        if side_by_side and r.is_arabic:
            # Arabic | Transliteration
            lines.append(f"{prefix}{r.original}  ➜  {r.transliterated}")
        elif side_by_side and not r.is_arabic:
            # English lines just shown once
            lines.append(f"{prefix}{r.original}")
        else:
            # Just transliteration (default)
            lines.append(f"{prefix}{r.transliterated}")
    
    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Transliterate vocalized Arabic text to Latin script.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        'input',
        nargs='?',
        default='-',
        help="Input file path (use '-' for stdin, default: stdin)"
    )
    
    parser.add_argument(
        '-s', '--scheme',
        choices=[s.value for s in TransliterationScheme],
        default=TransliterationScheme.DIN_31635.value,
        help="Transliteration scheme (default: din31635)"
    )
    
    parser.add_argument(
        '-k', '--keep-english',
        action='store_true',
        help="Keep English text (stage directions, metadata) in output (default: remove)"
    )
    
    parser.add_argument(
        '--keep-stage-directions',
        action='store_true',
        help="Keep stage directions [like this] even when removing other English"
    )
    
    parser.add_argument(
        '-b', '--side-by-side',
        action='store_true',
        help="Show Arabic and transliteration side by side"
    )
    
    parser.add_argument(
        '-j', '--json',
        action='store_true',
        help="Output as JSON"
    )
    
    parser.add_argument(
        '-n', '--line-numbers',
        action='store_true',
        help="Show line numbers"
    )
    
    parser.add_argument(
        '-d', '--strip-diacritics',
        action='store_true',
        help="Strip diacritics from transliteration output (simpler reading)"
    )
    
    parser.add_argument(
        '-o', '--output',
        help="Output file path (default: stdout)"
    )
    
    args = parser.parse_args()
    
    scheme = TransliterationScheme(args.scheme)
    
    results = process_file(
        input_path=args.input,
        scheme=scheme,
        keep_english=args.keep_english,
        keep_stage_directions=args.keep_stage_directions,
        side_by_side=args.side_by_side,
        json_output=args.json,
        remove_diacritics=args.strip_diacritics,
    )
    
    output = format_output(
        results,
        side_by_side=args.side_by_side,
        json_output=args.json,
        show_line_numbers=args.line_numbers,
    )
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output + '\n')
    else:
        print(output)


if __name__ == '__main__':
    main()