"""
Pytest fixtures for Playwright-based voice input tests.

Provides:
- `page`: Playwright page fixture
- `mock_speech(page)`: Fixture that injects a mock webkitSpeechRecognition
"""
import os
import pytest
from playwright.sync_api import sync_playwright


# Set library path for Chromium (system missing libnspr4, libnss3, etc.)
_extra_lib_path = os.path.expanduser("~/.local/lib/chromium-deps")
if os.path.isdir(_extra_lib_path):
    env = os.environ.copy()
    existing = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = f"{_extra_lib_path}:{existing}" if existing else _extra_lib_path
    os.environ.update(env)


@pytest.fixture(scope="module")
def browser():
    """Launch a headless Chromium once per module."""
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox"])
        yield b
        b.close()


@pytest.fixture
def page(browser):
    """Create a new page for each test."""
    context = browser.new_context(
        viewport={"width": 1280, "height": 720},
    )
    p = context.new_page()
    yield p
    context.close()


@pytest.fixture
def mock_speech(page):
    """Inject a mock webkitSpeechRecognition into the page.

    Usage:
        def test_something(page, mock_speech):
            page.goto("/")
            # Trigger a result:
            page.evaluate('window.__mockRecognition.mockResult("你好")')
            # Trigger an error:
            page.evaluate('window.__mockRecognition.mockError("not-allowed")')
    """
    page.add_init_script("""
        (() => {
            class MockSpeechRecognition {
                constructor() {
                    this.lang = 'zh-CN';
                    this.continuous = false;
                    this.interimResults = false;
                    this.onresult = null;
                    this.onerror = null;
                    this.onend = null;
                    this._started = false;
                    window.__mockRecognition = this;
                }

                start() {
                    this._started = true;
                }

                stop() {
                    this._started = false;
                    if (this.onend) {
                        setTimeout(() => this.onend(), 0);
                    }
                }

                abort() {
                    this._started = false;
                }

                mockResult(transcript, isFinal = true) {
                    if (this.onresult) {
                        // SpeechRecognitionResult is an array-like with .isFinal
                        var result = [{ transcript: transcript, confidence: 0.95 }];
                        result.isFinal = isFinal;
                        this.onresult({
                            results: [result],
                            resultIndex: 0,
                        });
                    }
                    if (isFinal) {
                        this._started = false;
                        if (this.onend) this.onend();
                    }
                }

                mockError(errorType) {
                    if (this.onerror) {
                        this.onerror({ error: errorType, message: 'Mock: ' + errorType });
                    }
                    this._started = false;
                    if (this.onend) this.onend();
                }
            }

            window.SpeechRecognition = MockSpeechRecognition;
            window.webkitSpeechRecognition = MockSpeechRecognition;
        })();
    """)
    return page


@pytest.fixture
def unsupported_browser(page):
    """Remove webkitSpeechRecognition to simulate Firefox/Safari."""
    page.add_init_script("""
        delete window.SpeechRecognition;
        delete window.webkitSpeechRecognition;
    """)
    return page
