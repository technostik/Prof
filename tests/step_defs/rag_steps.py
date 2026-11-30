# file: tests/step_defs/rag_steps.py
"""
pytest-bdd step definitions for RAG system testing.
"""
import re
import time
import pytest
from pytest_bdd import given, when, then, scenarios, parsers
from playwright.sync_api import Page, Locator, expect
from typing import Optional

from tests.step_defs.page_helpers import *
from tests.step_defs.app_start_steps import *
from tests.step_defs.common_steps import *
from tests.step_defs.user_steps import *
from tests.step_defs.conversation_common_steps import *

from st_shared.cached import get_config


scenarios("../../tests/features/rag.feature")

pytestmark = [pytest.mark.bdd, pytest.mark.playwright, pytest.mark.rag]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _select_rag_llm(page: Page, model_ids: list, debug_enabled: bool = False) -> bool:
    """Select an LLM from the dropdown matching any of the given model IDs."""
    wait_for_app_stable(page)

    # Get the full config to map IDs to display names
    cfg = get_config() if callable(get_config) else {}
    llms_config = cfg.get("llms", {}) if cfg else {}

    # Convert model IDs to their display names for dropdown selection
    model_names = []
    for model_id in model_ids:
        llm_cfg = llms_config.get(model_id)
        model_names.append(
            llm_cfg.get("name", model_id) if isinstance(llm_cfg, dict) else model_id
        )

    if debug_enabled:
        print(f"  Looking for models: {model_names} (from IDs: {model_ids})")

    llm_selectbox = find_llm_selectbox(page)
    if not llm_selectbox:
        print("  ⚠ LLM selectbox not found — assuming correct model already selected")
        return True

    matched = select_llm_option(page, llm_selectbox, model_names)
    if matched:
        print(f"  ✓ Selected LLM from ID list: {model_ids[model_names.index(matched)]}")
        return True

    print(f"  ⚠ None of {model_names} (from IDs: {model_ids}) found in LLM dropdown")
    return False


def _find_rag_toggle(page: Page) -> Optional[Locator]:
    """Locate the sidebar 'Inject RAG Context' toggle, opening its expander.

    The widget is rendered even when its expander is collapsed, so visibility
    (not existence) decides whether the expander has to be opened. A rerun
    collapses the expander again, hence the bounded retry.
    """
    sidebar = page.locator("[data-testid='stSidebar']")
    checkbox_sel = "input[type='checkbox'][aria-label*='RAG']"

    for _ in range(3):
        checkbox = sidebar.locator(checkbox_sel)
        if checkbox.count() > 0 and checkbox.first.is_visible():
            return checkbox.first

        expander = sidebar.get_by_text(re.compile(r"RAG Settings", re.IGNORECASE))
        if expander.count() == 0:
            break
        expander.first.click()
        page.wait_for_timeout(POLL_INTERVAL)

    checkbox = sidebar.locator(checkbox_sel)
    return checkbox.first if checkbox.count() > 0 else None


def _rag_active_engines(page: Page) -> List[str]:
    """Engine types the sidebar marks as active (🔵), read from its status list."""
    active: List[str] = []
    captions = page.locator("[data-testid='stSidebar'] [data-testid='stCaptionContainer']")
    for i in range(captions.count()):
        text = captions.nth(i).text_content() or ""
        if "🔵" in text:
            active.append(text.replace("🔵", "").strip())
    return active


def _click_rag_toggle(page: Page, checkbox: Locator, enable: bool, timeout: int) -> None:
    """Click the switch and wait for the server-side confirmation message.

    The click only flips the DOM. The sidebar confirmation is rendered by the
    rerun that actually applied the change server-side, so waiting for it is the
    only reliable "the backend state changed" signal: networkidle does not see
    websocket-driven Streamlit reruns.
    """
    # Click the visible switch track, not the hidden input: a programmatic
    # ``input.click()`` flips the DOM without firing React's change event, so
    # Streamlit never reruns and the backend state stays unchanged.
    label = checkbox.locator("xpath=ancestor::label[1]")
    track = label.locator("div").first if label.count() > 0 else None
    if track is not None and track.count() > 0:
        track.click()
    else:
        page.evaluate("(cb) => cb.click()", checkbox.element_handle())

    confirmation = (
        "RAG context injection enabled" if enable else "RAG context injection disabled"
    )
    expect(
        page.locator("[data-testid='stSidebar']").get_by_text(confirmation)
    ).to_be_visible(timeout=timeout)


def _toggle_rag(page: Page, enable: bool, debug_enabled: bool = False) -> bool:
    """Toggle the RAG context injection checkbox in the sidebar."""
    print(f"\n=== {'Enabling' if enable else 'Disabling'} RAG context injection ===")
    wait_for_app_stable(page)

    checkbox = _find_rag_toggle(page)
    if checkbox is None:
        print("  ⚠ RAG toggle checkbox not found")
        return False

    try:
        checkbox.scroll_into_view_if_needed()
        active = _rag_active_engines(page)
        print(f"  [RAG] active engines before toggle: {active}")

        # The widget and the backend can disagree (e.g. default_engine != active
        # engine): the toggle then shows the target state while RAG is still
        # injected. Only in that case force an explicit transition.
        in_sync = bool(active) == enable
        if checkbox.is_checked() == enable and in_sync:
            print(f"  RAG already {'enabled' if enable else 'disabled'}")
            return True

        if checkbox.is_checked() == enable:
            print("  ⚠ widget/backend out of sync — forcing a transition")
            _click_rag_toggle(page, checkbox, not enable, timeout=DEFAULT_TIMEOUT)
            checkbox = _find_rag_toggle(page) or checkbox

        _click_rag_toggle(page, checkbox, enable, timeout=DEFAULT_TIMEOUT)

        checkbox = _find_rag_toggle(page)
        active = _rag_active_engines(page)
        print(f"  [RAG] active engines after toggle: {active}")
        if checkbox is not None and checkbox.is_checked() != enable:
            raise AssertionError(
                f"RAG context injection toggle reads {checkbox.is_checked()} "
                f"instead of {enable}"
            )
        if bool(active) != enable:
            raise AssertionError(
                f"RAG injection is {'enabled' if active else 'disabled'} "
                f"but should be {'enabled' if enable else 'disabled'} (active: {active})"
            )
        return True

    except Exception as exc:
        print(f"  ⚠ Error toggling RAG: {exc}")
        return False


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

@given("I enable RAG context injection")
def enable_rag_injection(context: dict) -> dict:
    page: Page = context["page"]
    debug_enabled = context.get("debug_enabled", False)
    cfg = get_config() if callable(get_config) else {}
    model_ids = cfg.get("app.debug_llm") if cfg else ["ollama_qwen", "groq", "gemini"]
    _select_rag_llm(page, model_ids, debug_enabled)
    if not _toggle_rag(page, enable=True, debug_enabled=debug_enabled):
        screenshot_on_failure(page, "rag_enable_failed.png")
        raise AssertionError("Could not enable RAG context injection via the sidebar toggle.")
    # Wait for the app to fully stabilise after toggle
    wait_for_app_stable(page)
    time.sleep(0.5)
    context["rag_enabled"] = True
    return context


@given("I disable RAG context injection")
def disable_rag_injection(context: dict) -> dict:
    page: Page = context["page"]
    debug_enabled = context.get("debug_enabled", False)
    cfg = get_config() if callable(get_config) else {}
    model_ids = cfg.get("app.debug_llm") if cfg else ["ollama_qwen", "groq", "gemini"]
    _select_rag_llm(page, model_ids, debug_enabled)
    if not _toggle_rag(page, enable=False, debug_enabled=debug_enabled):
        screenshot_on_failure(page, "rag_disable_failed.png")
        raise AssertionError("Could not disable RAG context injection via the sidebar toggle.")
    wait_for_app_stable(page)
    time.sleep(0.5)
    context["rag_enabled"] = False
    return context


@when(parsers.parse('I ask "{question}"'))
def ask_question(context: dict, question: str) -> dict:
    return send_message(context, question)


@then("I should see a RAG-enhanced response with address information")
def verify_rag_enhanced_response(context: dict) -> dict:
    page: Page = context["page"]
    debug_enabled = context.get("debug_enabled", False)

    print("\n=== Verifying RAG-enhanced response ===")
    wait_for_app_stable(page)
    page.wait_for_timeout(3_000)

    address_patterns = (
        r"1 place du Louvre",
        r"place du Louvre",
        r"Paris",
        r"Louvre",
        r"Louvre.*Paris",
    )

    cfg = get_config() if callable(get_config) else {}
    poll_ms = int(cfg.get("app.llm_delay", 2000)) if cfg else 2000

    response_text = wait_for_response_stable(page, min_length=30, timeout_ms=180_000)

    for pattern in address_patterns:
        if re.search(pattern, response_text, re.IGNORECASE):
            print(f"  ✓ Address pattern found: '{pattern}'")
            return context

    screenshot_on_failure(page, "rag_no_address.png")
    raise AssertionError(
        f"RAG-enhanced address not found in response.\nResponse preview: {response_text[:400]}"
    )


@then("I should see a generic response without address information")
def verify_generic_response(context: dict) -> dict:
    page: Page = context["page"]
    debug_enabled = context.get("debug_enabled", False)

    print("\n=== Verifying generic response (RAG disabled) ===")
    response_text = wait_for_response_stable(page, min_length=30, timeout_ms=180_000)

    if not response_text or len(response_text.strip()) < 10:
        screenshot_on_failure(page, "no_response_received.png")
        raise AssertionError("No response received from LLM.")

    forbidden = (
        "1 place du Louvre",
        "place du Louvre",
        "1 place du Louvre, Paris",
        "Louvre",
        "Paris",
    )
    leaked = [f for f in forbidden if f.lower() in response_text.lower()]
    if leaked:
        screenshot_on_failure(page, "rag_leakage_detected.png")
        raise AssertionError(
            f"RAG information leaked when disabled: {leaked}\n"
            f"Response preview: {response_text[:400]}"
        )

    print("  ✓ No specific address information leaked")
    return context
