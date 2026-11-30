"""Static guardrails for Overview's client-side project usage pager."""

import json
import re

import tokenwell.daemon as daemon


_APP_JS = (daemon._STATIC_DIR / "app.js").read_text(encoding="utf-8")


def _function_body(source, name):
    start = source.index(f"function {name}(")
    next_function = source.find("\nfunction ", start + 1)
    return source[start:] if next_function == -1 else source[start:next_function]


def test_project_page_size_is_ten():
    assert re.search(r"const PROJECT_PAGE_SIZE = 10;", _APP_JS)


def test_project_usage_renderer_slices_current_page_and_keeps_global_colors():
    body = _function_body(_APP_JS, "renderProjectUsageList")
    assert "projects.slice(startIndex, startIndex + PROJECT_PAGE_SIZE)" in body
    assert "const globalIndex = startIndex + pageIndex" in body
    assert "PROJECT_COLORS[globalIndex % PROJECT_COLORS.length]" in body


def test_project_usage_pager_only_renders_above_page_size():
    body = _function_body(_APP_JS, "renderProjectUsageList")
    assert "projects.length > PROJECT_PAGE_SIZE ?" in body
    assert "data-action=\"project-page-prev\"" in body
    assert "data-action=\"project-page-next\"" in body
    assert "type=\"button\"" in body
    assert "aria-label=" in body
    assert "_projectUsagePage === 1 ? 'disabled' : ''" in body
    assert "_projectUsagePage === pageCount ? 'disabled' : ''" in body


def test_pager_click_renders_cached_projects_without_fetching():
    start = _APP_JS.index("document.addEventListener('click', (e) => {", _APP_JS.index("function renderProjectUsageList"))
    end = _APP_JS.index("\n});", start) + len("\n});")
    body = _APP_JS[start:end]
    assert "renderProjectUsageList(_lastProjects)" in body
    assert "api(" not in body


def test_project_usage_pager_strings_exist_in_every_locale():
    required = {
        "project_usage.pagination",
        "project_usage.previous_page",
        "project_usage.next_page",
        "project_usage.previous",
        "project_usage.next",
        "project_usage.page_label",
    }
    locale_dir = daemon._STATIC_DIR.parent / "locales"
    for code in ("en", "de", "es", "ro"):
        path = locale_dir / f"{code}.json"
        strings = json.loads(path.read_text(encoding="utf-8"))
        assert required <= strings.keys(), f"{path.name} is missing pager strings"
