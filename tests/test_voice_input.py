"""
Playwright UI state tests for voice input feature.

These tests verify the UI behavior of the voice input feature using
a mock SpeechRecognition API (since real microphone audio cannot be
tested in headless Playwright).

Tier 1: Playwright-verifiable UI states only.
Tier 2 (manual): Requires real microphone + Chrome browser.
"""

import re
import pytest


BASE_URL = "http://localhost:5000"


class TestMicButtonRendering:
    """Mic button visibility and basic rendering."""

    def test_mic_button_visible_in_chrome(self, page, mock_speech):
        """The mic button should be visible when SpeechRecognition is supported."""
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        expect(mic_btn).to_be_visible()
        assert mic_btn.inner_text() == "中"

    def test_mic_button_hidden_in_firefox(self, page, unsupported_browser):
        """The mic button should be hidden when SpeechRecognition is not supported."""
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        expect(mic_btn).not_to_be_visible()

    def test_mic_button_default_lang(self, page, mock_speech):
        """Default language should be zh-CN with '中' displayed."""
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        assert mic_btn.get_attribute("data-lang") == "zh-CN"
        assert mic_btn.inner_text() == "中"

    def test_input_wrapper_exists(self, page):
        """The textarea should be wrapped in .input-wrapper."""
        page.goto(BASE_URL)
        wrapper = page.locator(".input-wrapper")
        expect(wrapper).to_be_visible()
        textarea = wrapper.locator("textarea")
        expect(textarea).to_be_visible()


class TestLanguageToggle:
    """Language toggle between zh-CN and ja-JP."""

    def test_toggle_to_japanese(self, page, mock_speech):
        """Clicking lang-toggle should switch to Japanese."""
        page.goto(BASE_URL)
        toggle = page.locator(".lang-toggle")
        toggle.click()
        mic_btn = page.locator("#mic-btn")
        assert mic_btn.get_attribute("data-lang") == "ja-JP"
        assert mic_btn.inner_text() == "日"

    def test_toggle_back_to_chinese(self, page, mock_speech):
        """Clicking toggle twice should cycle back to Chinese."""
        page.goto(BASE_URL)
        toggle = page.locator(".lang-toggle")
        toggle.click()
        toggle.click()
        mic_btn = page.locator("#mic-btn")
        assert mic_btn.get_attribute("data-lang") == "zh-CN"
        assert mic_btn.inner_text() == "中"

    def test_toggle_cycles_correctly(self, page, mock_speech):
        """Toggle should cycle zh-CN -> ja-JP -> zh-CN."""
        page.goto(BASE_URL)
        toggle = page.locator(".lang-toggle")
        languages = []
        for _ in range(3):
            languages.append(page.locator("#mic-btn").get_attribute("data-lang"))
            toggle.click()
        assert languages == ["zh-CN", "ja-JP", "zh-CN"]


class TestRecordingState:
    """Recording state CSS and behavior."""

    def test_start_recording_adds_recording_class(self, page, mock_speech):
        """Clicking mic button should add .recording class."""
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        expect(mic_btn).to_have_class(re.compile(r"\brecording\b"))

    def test_stop_recording_removes_recording_class(self, page, mock_speech):
        """Clicking mic button again (or mock ending) should remove .recording."""
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        expect(mic_btn).to_have_class(re.compile(r"\brecording\b"))
        # Stop by triggering mock result (which fires onend)
        page.evaluate("window.__mockRecognition.mockResult('テスト')")
        expect(mic_btn).not_to_have_class(re.compile(r"\brecording\b"))


class TestVoiceResultReplacesText:
    """Voice recognition result replaces textarea content."""

    def test_result_replaces_existing_text(self, page, mock_speech):
        """Voice result should REPLACE (not append) existing textarea content."""
        page.goto(BASE_URL)
        textarea = page.locator("#input-text")
        textarea.fill("旧文本")
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        page.evaluate('window.__mockRecognition.mockResult("新语音文本")')
        assert textarea.input_value() == "新语音文本"

    def test_empty_textarea_filled(self, page, mock_speech):
        """Voice result should fill an empty textarea."""
        page.goto(BASE_URL)
        textarea = page.locator("#input-text")
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        page.evaluate('window.__mockRecognition.mockResult("こんにちは")')
        assert textarea.input_value() == "こんにちは"


class TestErrorHandling:
    """Error messages for various recognition failures."""

    @pytest.mark.parametrize("error_type,expected_keyword", [
        ("not-allowed", "权限"),
        ("no-speech", "语音"),
        ("network", "网络"),
        ("language-not-supported", "语言"),
        ("aborted", "错误"),
    ])
    def test_error_shows_message(self, page, mock_speech, error_type, expected_keyword):
        """Each error type should display a user-visible message containing related keyword."""
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        page.evaluate(f'window.__mockRecognition.mockError("{error_type}")')
        # Error should appear in dedicated mic-error area
        error_area = page.locator("#mic-error")
        expect(error_area).to_be_visible()
        assert expected_keyword in error_area.inner_text()


class TestGrammarCheckInteraction:
    """Voice input should clear old grammar check results."""

    def test_voice_clears_grammar_result(self, page, mock_speech):
        """After voice input, grammar check results should be cleared."""
        page.goto(BASE_URL)

        # First, enter Japanese text and translate to make grammar available
        textarea = page.locator("#input-text")
        textarea.fill("これはテストです")
        translate_btn = page.locator("#translate-btn")
        translate_btn.click()

        # Wait for translation result
        page.wait_for_selector("#result .translation", timeout=5000)

        # Check that grammar button appeared (language is ja)
        grammar_btn = page.locator("#grammar-btn")
        expect(grammar_btn).to_be_visible()

        # Now trigger voice input
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        page.evaluate('window.__mockRecognition.mockResult("新しい入力")')

        # Grammar button should be hidden and grammar result cleared
        expect(grammar_btn).not_to_be_visible()
        grammar_result = page.locator("#grammar-result")
        expect(grammar_result).not_to_be_visible()


class TestTranslateDuringRecording:
    """Translate button should work during recording."""

    def test_translate_during_recording(self, page, mock_speech):
        """Clicking translate while recording should work."""
        page.goto(BASE_URL)
        textarea = page.locator("#input-text")
        textarea.fill("テスト")
        mic_btn = page.locator("#mic-btn")
        mic_btn.click()
        # Verify recording state
        expect(mic_btn).to_have_class(re.compile(r"\brecording\b"))
        # Click translate - should stop recording and translate
        translate_btn = page.locator("#translate-btn")
        translate_btn.click()
        # Recording should stop
        expect(mic_btn).not_to_have_class(re.compile(r"\brecording\b"))


class TestMobileResponsive:
    """Voice input on mobile viewport."""

    def test_mic_button_visible_mobile(self, page, mock_speech):
        """Mic button should be visible and positioned correctly on mobile."""
        page.set_viewport_size({"width": 375, "height": 667})
        page.goto(BASE_URL)
        mic_btn = page.locator("#mic-btn")
        expect(mic_btn).to_be_visible()
        # Check it's within the viewport
        box = mic_btn.bounding_box()
        assert box is not None
        assert box["x"] + box["width"] <= 375
        assert box["y"] + box["height"] <= 667

    def test_lang_toggle_visible_mobile(self, page, mock_speech):
        """Language toggle should be visible on mobile."""
        page.set_viewport_size({"width": 375, "height": 667})
        page.goto(BASE_URL)
        toggle = page.locator(".lang-toggle")
        expect(toggle).to_be_visible()


# Helper to avoid importing expect globally
def expect(locator):
    from playwright.sync_api import expect as _expect
    return _expect(locator)
