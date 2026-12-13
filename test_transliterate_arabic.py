#!/usr/bin/env python3
"""
Pytest tests for transliterate_arabic.py
"""

import pytest
import json
import sys
from pathlib import Path

# Add the script directory to path
sys.path.insert(0, str(Path(__file__).parent))

from transliterate_arabic import (
    ArabicTransliterator,
    TransliterationScheme,
    detect_script,
    is_stage_direction,
    is_metadata_line,
    process_file,
    format_output,
    TransliterationResult,
    SCHEME_MAPS,
    DIN_31635_MAP,
    BUCKWALTER_MAP,
    ALA_LC_MAP,
    SIMPLE_MAP,
)


# ═══════════════════════════════════════════════════════════════════════════
# FIXTURES
# ═══════════════════════════════════════════════════════════════════════════

@pytest.fixture
def sample_arabic():
    return "أَسْتَوْدِعُ اللَّهَ فِي بَغْدَادَ لِي قَمَرًا"

@pytest.fixture
def sample_arabic_with_diacritics():
    return "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"

@pytest.fixture
def sample_mixed():
    return "Hello أَسْتَوْدِعُ World"

@pytest.fixture
def temp_input_file(tmp_path):
    """Create a temporary input file with test content."""
    content = """classical arabic, melismatic, microtonal ornaments

[Intro | single clean guitar]
أَسْتَوْدِعُ اللَّهَ فِي بَغْدَادَ لِي قَمَرًا
بِالْكَرْخِ مِنْ فَلَكِ الْأَزْرَارِ مَطْلَعُهُ...

[Verse 1]
وَدَّعْتُهُ وَبِوُدِّي لَوْ يُوَدِّعُنِي"""
    f = tmp_path / "test_input.txt"
    f.write_text(content, encoding='utf-8')
    return str(f)


# ═══════════════════════════════════════════════════════════════════════════
# TRANSLITERATOR TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestArabicTransliterator:
    """Test the ArabicTransliterator class with different schemes."""

    def test_din31635_basic(self, sample_arabic):
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate(sample_arabic)
        assert isinstance(result, str)
        assert len(result) > 0
        # Check some expected patterns
        assert 'ʾaastawdiʿu' in result or 'astawdi' in result.lower()
        assert 'baġda' in result.lower()

    def test_buckwalter_basic(self, sample_arabic):
        t = ArabicTransliterator(TransliterationScheme.BUCKWALTER)
        result = t.transliterate(sample_arabic)
        assert isinstance(result, str)
        # Buckwalter uses ASCII only
        assert all(ord(c) < 128 for c in result)

    def test_ala_lc_basic(self, sample_arabic):
        t = ArabicTransliterator(TransliterationScheme.ALA_LC)
        result = t.transliterate(sample_arabic)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_simple_basic(self, sample_arabic):
        t = ArabicTransliterator(TransliterationScheme.SIMPLE)
        result = t.transliterate(sample_arabic)
        assert isinstance(result, str)
        # Simple should not have combining diacritics
        assert 'ʿ' not in result and 'ʾ' not in result

    def test_shadda_gemination_din(self):
        """Test shadda (gemination) handling in DIN scheme."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        # شَدَّ -> šadda (doubled d)
        result = t.transliterate("شَدَّ")
        # Should have doubled consonant
        assert 'dd' in result or 'ḏḏ' in result

    def test_shadda_gemination_buckwalter(self):
        """Test shadda in Buckwalter uses ~"""
        t = ArabicTransliterator(TransliterationScheme.BUCKWALTER)
        result = t.transliterate("شَدَّ")
        assert '~' in result

    def test_sukun_removal(self):
        """Test sukun is removed."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("بْ")
        assert result == 'b'

    def test_tanwin(self):
        """Test tanwin (nunation) handling."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("كتابًا")
        assert 'an' in result

    def test_ta_marbuta(self):
        """Test ta marbuta."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("كتابَة")
        assert result.endswith('t') or result.endswith('h')

    def test_alif_maqsura(self):
        """Test alif maqsura."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("مُصْطَفَى")
        assert 'ā' in result or 'a' in result

    def test_hamza_forms(self):
        """Test different hamza forms."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        # Hamza on alif, below alif, on waw, on ya
        for char in ['أ', 'إ', 'ؤ', 'ئ']:
            result = t.transliterate(char)
            assert 'ʾ' in result, f"Hamza form {char} -> {result}"

    def test_punctuation(self):
        """Test Arabic punctuation mapping."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        assert t.transliterate("،") == ","
        assert t.transliterate("؛") == ";"
        assert t.transliterate("؟") == "?"

    def test_empty_string(self):
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        assert t.transliterate("") == ""

    def test_preserves_latin(self):
        """Latin characters should pass through unchanged."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("Hello أَسْتَوْدِعُ World")
        assert "Hello " in result
        assert " World" in result

    def test_preserves_numbers(self):
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("123 أَسْتَوْدِعُ 456")
        assert "123" in result
        assert "456" in result


# ═══════════════════════════════════════════════════════════════════════════
# SCHEME MAP COMPLETENESS TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestSchemeMaps:
    """Verify all scheme maps have required characters."""

    def test_all_schemes_have_basic_consonants(self):
        basic_consonants = ['ب', 'ت', 'ث', 'ج', 'ح', 'خ', 'د', 'ذ', 'ر', 'ز', 'س', 'ش', 'ص', 'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق', 'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ي']
        for scheme_name, char_map in SCHEME_MAPS.items():
            for c in basic_consonants:
                assert c in char_map, f"{scheme_name} missing {c}"

    def test_all_schemes_have_diacritics(self):
        diacritics = ['َ', 'ِ', 'ُ', 'ً', 'ٍ', 'ٌ', 'ْ', 'ّ']
        for scheme_name, char_map in SCHEME_MAPS.items():
            for d in diacritics:
                assert d in char_map, f"{scheme_name} missing {d}"

    def test_din31635_specific_chars(self):
        """DIN 31635 should have specific diacritic letters."""
        assert 'ḥ' in DIN_31635_MAP.values()
        assert 'ḫ' in DIN_31635_MAP.values()
        assert 'ṣ' in DIN_31635_MAP.values()
        assert 'ḍ' in DIN_31635_MAP.values()
        assert 'ṭ' in DIN_31635_MAP.values()
        assert 'ẓ' in DIN_31635_MAP.values()
        assert 'ʿ' in DIN_31635_MAP.values()
        assert 'ʾ' in DIN_31635_MAP.values()

    def test_buckwalter_ascii_only(self):
        """Buckwalter should only use ASCII."""
        for v in BUCKWALTER_MAP.values():
            assert all(ord(c) < 128 for c in v), f"Non-ASCII in Buckwalter: {v}"

    def test_simple_no_diacritics_on_output(self):
        """Simple scheme output chars should be basic Latin."""
        for v in SIMPLE_MAP.values():
            # Allow basic Latin + apostrophe + hyphen
            assert all(c.isascii() for c in v)


# ═══════════════════════════════════════════════════════════════════════════
# UTILITY FUNCTION TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestUtilityFunctions:
    """Test helper functions."""

    def test_detect_script_arabic(self):
        assert detect_script("أَهْلًا بِكُمْ") == 'arabic'
        assert detect_script("بِسْمِ اللَّهِ") == 'arabic'

    def test_detect_script_english(self):
        assert detect_script("Hello World") == 'english'
        assert detect_script("This is English text") == 'english'

    def test_detect_script_mixed(self):
        # More Latin than Arabic -> english
        assert detect_script("Hello World أَسْتَوْدِعُ") == 'english'
        assert detect_script("This is English أَ") == 'english'
        # More Arabic than Latin -> arabic
        assert detect_script("أَهْلًا بِكُمْ World") == 'arabic'
        # Equal-ish -> mixed (4 Arabic base letters vs 4 Latin letters)
        # "أَهْلًا" = 4 base letters (أ, ه, ل, ا), "Hell" = 4 letters
        assert detect_script("أَهْلًا Hell") == 'mixed'

    def test_detect_script_neutral(self):
        assert detect_script("123 !@#") == 'neutral'
        assert detect_script("") == 'neutral'

    def test_is_stage_direction_true(self):
        assert is_stage_direction("[Intro]") == True
        assert is_stage_direction("[Verse 1 | vocals]") == True
        assert is_stage_direction("  [Chorus]  ") == True

    def test_is_stage_direction_false(self):
        assert is_stage_direction("أَسْتَوْدِعُ") == False
        assert is_stage_direction("Hello World") == False
        assert is_stage_direction("[Not closed") == False
        assert is_stage_direction("Not opened]") == False
        assert is_stage_direction("") == False

    def test_is_metadata_line(self):
        assert is_metadata_line("classical arabic, melismatic, microtonal") == True
        assert is_metadata_line("tag1, tag2, tag3") == True
        assert is_metadata_line("أَسْتَوْدِعُ") == False
        assert is_metadata_line("[Intro]") == False
        assert is_metadata_line("Hello World") == False


# ═══════════════════════════════════════════════════════════════════════════
# PROCESS_FILE TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestProcessFile:
    """Test the main process_file function."""

    def test_process_file_basic(self, temp_input_file):
        results = process_file(
            temp_input_file,
            TransliterationScheme.DIN_31635,
            keep_english=False,
            keep_stage_directions=False,
            side_by_side=False,
            json_output=False,
            remove_diacritics=False,
        )
        # Should have Arabic lines only (3 Arabic lines in test file)
        arabic_results = [r for r in results if r.is_arabic]
        assert len(arabic_results) == 3
        # No English lines
        english_results = [r for r in results if r.is_english]
        assert len(english_results) == 0

    def test_process_file_keep_english(self, temp_input_file):
        results = process_file(
            temp_input_file,
            TransliterationScheme.DIN_31635,
            keep_english=True,
            keep_stage_directions=False,
            side_by_side=False,
            json_output=False,
            remove_diacritics=False,
        )
        english_results = [r for r in results if r.is_english]
        assert len(english_results) > 0
        # Should include metadata line and stage directions
        assert any(r.is_stage_direction for r in english_results)

    def test_process_file_keep_stage_directions(self, temp_input_file):
        results = process_file(
            temp_input_file,
            TransliterationScheme.DIN_31635,
            keep_english=False,
            keep_stage_directions=True,
            side_by_side=False,
            json_output=False,
            remove_diacritics=False,
        )
        stage_results = [r for r in results if r.is_stage_direction]
        assert len(stage_results) == 2  # [Intro] and [Verse 1]

    def test_process_file_scheme_buckwalter(self, temp_input_file):
        results = process_file(
            temp_input_file,
            TransliterationScheme.BUCKWALTER,
            keep_english=False,
            keep_stage_directions=False,
            side_by_side=False,
            json_output=False,
            remove_diacritics=False,
        )
        arabic_results = [r for r in results if r.is_arabic]
        # Buckwalter should be ASCII only
        for r in arabic_results:
            assert all(ord(c) < 128 for c in r.transliterated)

    def test_process_file_strip_diacritics(self, temp_input_file):
        results = process_file(
            temp_input_file,
            TransliterationScheme.DIN_31635,
            keep_english=False,
            keep_stage_directions=False,
            side_by_side=False,
            json_output=False,
            remove_diacritics=True,
        )
        arabic_results = [r for r in results if r.is_arabic]
        for r in arabic_results:
            # Should not have DIN-specific diacritic chars
            assert 'ḥ' not in r.transliterated
            assert 'ḫ' not in r.transliterated
            assert 'ṣ' not in r.transliterated
            assert 'ḍ' not in r.transliterated
            assert 'ṭ' not in r.transliterated
            assert 'ẓ' not in r.transliterated
            assert 'ʿ' not in r.transliterated
            assert 'ʾ' not in r.transliterated

    def test_process_file_stdin(self, monkeypatch, capsys):
        """Test processing from stdin."""
        input_text = "أَهْلًا بِكُمْ\n[Test]\nHello World"
        monkeypatch.setattr(sys, 'stdin', type('', (), {'read': lambda self: input_text})())
        
        results = process_file(
            '-',
            TransliterationScheme.DIN_31635,
            keep_english=False,
            keep_stage_directions=False,
            side_by_side=False,
            json_output=False,
            remove_diacritics=False,
        )
        assert len(results) == 1  # Only Arabic line
        assert results[0].is_arabic


# ═══════════════════════════════════════════════════════════════════════════
# FORMAT_OUTPUT TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestFormatOutput:
    """Test output formatting."""

    def test_format_plain(self):
        results = [
            TransliterationResult("أَهْلًا", "ʾahlan", True, False, False, 1),
            TransliterationResult("بِكُمْ", "bikum", True, False, False, 2),
        ]
        output = format_output(results, side_by_side=False, json_output=False, show_line_numbers=False)
        lines = output.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "ʾahlan"
        assert lines[1] == "bikum"

    def test_format_plain_with_line_numbers(self):
        results = [
            TransliterationResult("أَهْلًا", "ʾahlan", True, False, False, 1),
        ]
        output = format_output(results, side_by_side=False, json_output=False, show_line_numbers=True)
        assert "1" in output
        assert "ʾahlan" in output

    def test_format_side_by_side(self):
        results = [
            TransliterationResult("أَهْلًا", "ʾahlan", True, False, False, 1),
            TransliterationResult("[Intro]", "[Intro]", False, True, True, 2),
        ]
        output = format_output(results, side_by_side=True, json_output=False, show_line_numbers=False)
        lines = output.strip().split('\n')
        assert "➜" in lines[0]
        assert "أَهْلًا" in lines[0]
        assert "ʾahlan" in lines[0]
        # English line shown once
        assert lines[1] == "[Intro]"

    def test_format_json(self):
        results = [
            TransliterationResult("أَهْلًا", "ʾahlan", True, False, False, 1),
        ]
        output = format_output(results, side_by_side=False, json_output=True, show_line_numbers=False)
        parsed = json.loads(output)
        assert len(parsed) == 1
        assert parsed[0]['original'] == "أَهْلًا"
        assert parsed[0]['transliterated'] == "ʾahlan"
        assert parsed[0]['is_arabic'] == True


# ═══════════════════════════════════════════════════════════════════════════
# INTEGRATION TESTS (using actual file)
# ═══════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """Integration tests with the actual lyrics file."""

    def test_actual_file_exists(self):
        assert Path("/content/TRANS/04_lyrics_and_style.txt").exists()

    def test_actual_file_processing(self):
        results = process_file(
            "/content/TRANS/04_lyrics_and_style.txt",
            TransliterationScheme.DIN_31635,
            keep_english=False,
            keep_stage_directions=False,
            side_by_side=False,
            json_output=False,
            remove_diacritics=False,
        )
        # Should have Arabic lines (verses, chorus, etc.)
        arabic_results = [r for r in results if r.is_arabic]
        assert len(arabic_results) > 10
        # First line should be the refrain
        assert "qamaran" in arabic_results[0].transliterated.lower()

    def test_actual_file_all_schemes(self):
        for scheme in TransliterationScheme:
            results = process_file(
                "/content/TRANS/04_lyrics_and_style.txt",
                scheme,
                keep_english=False,
                keep_stage_directions=False,
                side_by_side=False,
                json_output=False,
                remove_diacritics=False,
            )
            arabic_results = [r for r in results if r.is_arabic]
            assert len(arabic_results) > 0
            # All should produce output
            for r in arabic_results:
                assert len(r.transliterated) > 0


# ═══════════════════════════════════════════════════════════════════════════
# EDGE CASES
# ═══════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Test edge cases and special characters."""

    def test_quranic_basmala(self):
        """Test Basmala with all diacritics."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        basmala = "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"
        result = t.transliterate(basmala)
        assert 'bismi' in result.lower()
        # اللَّهِ -> ālllahi (alif + lam + lam with shadda + ha)
        assert 'ālllahi' in result.lower() or 'allāhi' in result.lower()
        # الرَّحْمَٰنِ -> ālrraḥmaāni (with tanwin)
        assert 'raḥmaāni' in result.lower() or 'rahmaani' in result.lower()
        # الرَّحِيمِ -> ālrraḥiymi
        assert 'raḥiymi' in result.lower() or 'rahiymi' in result.lower()

    def test_dagger_alif(self):
        """Test dagger alif (ٰ)."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("رَّحْمَٰنِ")
        assert 'ā' in result or 'an' in result

    def test_alif_wasla(self):
        """Test alif wasla (ٱ)."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("ٱسْمِ")
        assert 'ʾ' in result or result.startswith('i') or result.startswith('a')

    def test_multiple_spaces(self):
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("أَهْلًا   بِكُمْ")
        # Should preserve internal spacing
        assert ' ' in result

    def test_newlines_in_text(self):
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("أَهْلًا\nبِكُمْ")
        assert '\n' in result

    def test_unknown_chars_preserved(self):
        """Unknown Unicode should pass through."""
        t = ArabicTransliterator(TransliterationScheme.DIN_31635)
        result = t.transliterate("أَهْلًا 🌟 بِكُمْ")
        assert '🌟' in result


# ═══════════════════════════════════════════════════════════════════════════
# RUN TESTS
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    pytest.main([__file__, '-v'])