"""Static guardrails for the Rune Terminal dashboard theme."""
import math
import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
HTML = ROOT / "tokenwell/static/index.html"
APP = ROOT / "tokenwell/static/app.js"
CHARTS = ROOT / "tokenwell/static/vendor/charts.css"
PROFILES = ROOT / "tokenwell/profiles.py"
LOGO_START = "<!-- BRAND LOGO EXEMPT START -->"
LOGO_END = "<!-- BRAND LOGO EXEMPT END -->"


def _without_brand_logo(source):
    assert source.count(LOGO_START) == 1 and source.count(LOGO_END) == 1
    start = source.index(LOGO_START)
    end = source.index(LOGO_END, start) + len(LOGO_END)
    return source[:start] + source[end:]


def _tokens():
    source = HTML.read_text()
    dark = re.search(r":root\s*\{(.*?)\n\s*\}", source, re.S).group(1)
    light = re.search(r"html\.light-theme,\s*\.app\.light-theme\s*\{(.*?)\n\s*\}", source, re.S).group(1)
    def parse(block):
        return {k: v for k, v in re.findall(r"(--[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})", block)}
    return parse(dark), parse(light), source


def _luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2]


def _contrast(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + .05) / (low + .05)


def test_required_theme_contrast():
    dark, light, _ = _tokens()
    for theme in (dark, light):
        for key in ("--text", "--text-dim", "--accent", "--good", "--bad"):
            for surface in ("--bg", "--bg-panel"):
                assert _contrast(theme[key], theme[surface]) >= 4.5, (key, surface, theme)
        assert _contrast(theme["--accent-ink"], theme["--accent"]) >= 4.5
        assert _contrast(theme["--bg"], theme["--text"]) >= 4.5
        for surface in ("--bg", "--bg-panel"):
            assert _contrast(theme["--second"], theme[surface]) >= 3, ("--second", surface, theme)


def test_profile_tag_icon_ink_has_contrast_for_every_saved_tag_color():
    dark, light, html = _tokens()
    profile_tag_colors = tuple(re.findall(r'"(#[0-9A-Fa-f]{6})"', re.search(r"_TAG_COLORS\s*=\s*\(([^)]*)\)", PROFILES.read_text()).group(1)))
    js_tag_colors = tuple(a or b for a, b in re.findall(r'"(#[0-9A-Fa-f]{6})"|\'(#[0-9A-Fa-f]{6})\'', re.search(r"const TAG_COLORS\s*=\s*\[([^]]*)\]", APP.read_text()).group(1)))
    assert js_tag_colors == profile_tag_colors
    for color in profile_tag_colors:
        best_ink = max((dark["--tag-ink-dark"], dark["--tag-ink-light"]), key=lambda ink: _contrast(color, ink))
        assert _contrast(color, best_ink) >= 3, (color, best_ink)
    assert ".p-icon.has-tag" in html and "color: var(--tag-ink" in html
    assert ".p-icon-lg.has-tag" in html


def test_border_contrast():
    dark, light, _ = _tokens()
    for name, theme in (("dark", dark), ("light", light)):
        for surface in ("--bg", "--bg-panel"):
            assert _contrast(theme["--border-control"], theme[surface]) >= 3, (name, "--border-control", surface, theme)
            assert _contrast(theme["--border"], theme[surface]) >= 1.3, (name, "--border", surface, theme)


def test_border_radius_uses_token_except_square_marks():
    for path in (HTML, APP, CHARTS):
        source = path.read_text()
        if path == HTML:
            source = _without_brand_logo(source)
        if path == HTML:
            source = re.sub(r"<svg class=\"rail-icon\".*?</svg>", "", source, flags=re.S)
        for match in re.finditer(r"border-radius\s*:\s*([^;}]+)", source, re.I):
            value = match.group(1).strip().lower()
            if value in {"0", "0px", "0%", "0em", "0rem", "0 !important", "0px !important"}:
                rule_start = source.rfind("{", 0, match.start())
                selector_start = source.rfind("}", 0, rule_start) + 1
                selector = source[selector_start:rule_start].lower()
                assert any(mark in selector for mark in ("dot", "swatch", "heat-cal", "heat-scale", "u-marker", "u-cursor-pt")), (path, selector, value)
            else:
                assert value in {"var(--radius)", "var(--radius) !important"}, (path, value)


def test_borders_do_not_use_text_colour():
    for path in (HTML, APP, CHARTS):
        source = path.read_text()
        if path == HTML:
            source = _without_brand_logo(source)
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", source):
            for prop, value in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body):
                if re.fullmatch(r"border(?:-[\w-]+)?|outline", prop, re.I) and re.search(r"var\(\s*--text\s*\)", value, re.I):
                    assert selector.strip() == ".page-title::after", (path, selector.strip(), prop, value)


def test_network_code_boxes_never_truncate_or_force_single_line():
    source = HTML.read_text()
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", source)
    code_box_rules = [body for selector, body in rules
                      if re.search(r"\.code-row\s+code(?:\b|\s*[,.:#])", selector)
                      and ".cmd-row" not in selector]
    assert code_box_rules
    for body in code_box_rules:
        assert not re.search(r"text-overflow\s*:\s*ellipsis", body, re.I), body
        assert not re.search(r"white-space\s*:\s*nowrap", body, re.I), body
    assert re.search(r"\.code-row\s+code\s*\{[^}]*white-space\s*:\s*pre-wrap", source, re.S)


def test_colors_are_tokens_or_provider_identity():
    dark, light, html = _tokens()
    token_block = re.search(r":root\s*\{.*?\n\s*\}\s*html\.light-theme,\s*\.app\.light-theme\s*\{.*?\n\s*\}", html, re.S)
    assert token_block
    tag_colors = tuple(re.findall(r'"(#[0-9A-Fa-f]{6})"', re.search(r"_TAG_COLORS\s*=\s*\(([^)]*)\)", PROFILES.read_text()).group(1)))
    js_tags = tuple(re.findall(r'"(#[0-9A-Fa-f]{6})"|\'(#[0-9A-Fa-f]{6})\'', re.search(r"const TAG_COLORS\s*=\s*\[([^]]*)\]", APP.read_text()).group(1)))
    js_tags = tuple(a or b for a, b in js_tags)
    assert js_tags == tag_colors
    provider_colors = {"#D97757", "#C9D2D5", "#3E4A4F"}
    for path in (HTML, APP, CHARTS):
        source = path.read_text()
        if path == HTML:
            source = source[:token_block.start()] + source[token_block.end():]
            source = _without_brand_logo(source)
            # These two fixed literals are the logo's coin colours.
            source = source.replace("#F2A93B", "").replace("#B86E0C", "")
        if path == APP:
            source = re.sub(r"const TAG_COLORS\s*=\s*\[[^]]*\]", "", source)
        colors = set(re.findall(r"#[0-9a-fA-F]{3,8}\b", source))
        assert colors <= provider_colors, (path, colors - provider_colors)
        assert not re.search(r"\brgb\s*\(", source), path
    assert dark["--claude"] == "#D97757" and dark["--codex"] == "#C9D2D5"
    assert light["--claude"] == "#D97757" and light["--codex"] == "#3E4A4F"


def test_fonts_are_local_and_present():
    source = HTML.read_text()
    faces = re.findall(r"@font-face\s*\{[^}]*\}", source, re.S)
    assert len(faces) >= 2
    named = []
    for face in faces:
        match = re.search(r"url\(['\"]([^'\"]+)['\"]\)", face)
        assert match and match.group(1).startswith("/vendor/"), face
        path = ROOT / "tokenwell/static" / match.group(1).lstrip("/")
        assert path.is_file(), path
        named.append(path)
    assert {path.name for path in named} >= {"JetBrainsMono-Regular.woff2", "JetBrainsMono-Bold.woff2"}


def test_dashboard_csp_is_unchanged():
    source = (ROOT / "tokenwell/daemon.py").read_text()
    block = re.search(r'"Content-Security-Policy"\s*:\s*\((.*?)\),', source, re.S)
    assert block
    actual = "".join(re.findall(r'"([^"]*)"', block.group(1)))
    expected = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    assert actual == expected


def test_dashboard_component_source_markers_present():
    app = APP.read_text()
    html = HTML.read_text()
    bar_renderer = re.search(r"function _renderBarVisual\(.*?\n}", app, re.S)
    assert bar_renderer and 'role="progressbar"' in bar_renderer.group(0)
    assert "'#'.repeat" in app
    assert 'content: "▲ "' in html
    assert ".panel-title" in html and "background: var(--bg-panel)" in html
    assert ".p-card::before" in html and 'data-legend="${esc(p.name)}"' in app
    assert '[aria-invalid="true"]' in html and ".field-error::before" in html
    assert "'.'.repeat" in app  # ASCII empty segment is present in the meter renderer.
    assert "rt-switch-control" in app and "empty[data-i18n=\"empty.loading\"]::after" in html
    assert ".stats-r .top b::after" in html and ".modal-scrim.open:has(~ .modal-scrim.open)" in html


def test_rail_and_button_padding_and_navigation_state():
    html = HTML.read_text()
    rail = re.search(r"\.rail-item\s*\{([^}]*)\}", html)
    base_button = re.search(r"\.btn\s*\{([^}]*)\}", html)
    assert rail and re.search(r"padding\s*:\s*4px\s+6px", rail.group(1))
    assert "box-sizing: border-box" in rail.group(1) and "width: 72px" in rail.group(1)
    assert base_button
    padding = re.search(r"padding\s*:\s*(\d+(?:\.\d+)?px)\s+(\d+(?:\.\d+)?px)", base_button.group(1))
    assert padding and float(padding.group(1)[:-2]) >= 4 and float(padding.group(2)[:-2]) >= 6
    minimum_padding = re.search(r":where\(button, \.btn,.*?\)\s*\{([^}]*)\}", html, re.S)
    assert minimum_padding
    assert re.search(r"padding-block\s*:\s*4px\s*;", minimum_padding.group(1))
    assert re.search(r"padding-inline\s*:\s*6px\s*;", minimum_padding.group(1))
    assert "padding-inline: 6px" in html and "!important" not in minimum_padding.group(1)
    label = re.search(r"\.rail-item-label\s*\{([^}]*)\}", html)
    assert label and re.search(r"font-size\s*:\s*10px", label.group(1))
    assert re.search(r"overflow-wrap\s*:\s*normal", label.group(1))
    assert re.search(r"hyphens\s*:\s*auto", label.group(1))
    assert 'lang="en"' in html and "document.documentElement?.setAttribute('lang', code)" in APP.read_text()
    assert 'class="rail-item active" aria-current="page"' in html
    assert ".rail-item.active::before" not in html
    assert ".set-nav-item.active::before" in html
    app = APP.read_text()
    assert "el.setAttribute('aria-current', 'page')" in app
    assert "el.removeAttribute('aria-current')" in app
    english = json.loads((ROOT / "tokenwell/locales/en.json").read_text())
    assert english["nav.stats"] == "Stats"
    assert english["help.stats.title"] == "Stats"


def test_series_token_definitions_are_unique_and_overflow_patterns_exist():
    app = APP.read_text()
    html = HTML.read_text()
    for name in ("PROJECT_COLOR_TOKENS", "MODEL_COLOR_TOKENS"):
        match = re.search(rf"const {name} = \[([^]]*)\]", app)
        assert match, name
        colors = re.findall(r"'(--[a-z-]+)'", match.group(1))
        assert len(colors) == len(set(colors)), (name, colors)
    assert "ringDashArray(len, circ, i >= MODEL_COLOR_TOKENS.length)" in app
    assert "pattern-1" in html and "pattern-2" in html


def test_rail_uses_accessible_animated_logo_with_reduced_motion_support():
    html = HTML.read_text()
    logo = re.search(r"<!-- BRAND LOGO EXEMPT START -->(.*?)<!-- BRAND LOGO EXEMPT END -->", html, re.S)
    assert logo
    markup = logo.group(1)
    assert '<title id="logo-title">Tokenwell</title>' in markup
    assert 'role="img" aria-labelledby="logo-title"' in markup
    assert "@media (prefers-reduced-motion: reduce)" in markup
    assert ".logo-coin, .logo-trail, .logo-ripple { animation: none; opacity: 1; transform: none; }" in markup
    assert ".logo-spark { animation: none; opacity: 0; }" in markup
    assert "animation: logo-rise 2.6s ease-out infinite" in markup


def test_dashboard_has_no_offset_or_text_shadows():
    for path in (HTML, APP):
        source = path.read_text()
        assert not re.search(r"\bbox-shadow\s*:", source, re.I), path
        assert not re.search(r"drop-shadow\s*\(", source, re.I), path
        assert not re.search(r"\btext-shadow\s*:", source, re.I), path
    html = HTML.read_text()
    html = re.sub(r"\.page-title(?:::after)?\s*\{[^}]*\}", "", html)  # The ## heading rule is intentional.
    assert not re.search(r"border-(?:right|bottom)\s*:\s*[2-9]px", html, re.I)
    assert not re.search(r"border-width\s*:\s*0\s+[2-9]px", html, re.I)


def test_overview_layout_is_fluid_and_keeps_analytics_grouped():
    html = HTML.read_text()
    assert re.search(r"\.main-inner\s*\{[^}]*max-width\s*:\s*1180px", html)
    assert re.search(r"\.main-inner:has\(\.view\[data-view-panel=\"overview\"\]:not\(\[style\*=\"display: none\"\]\)\)\s*\{[^}]*max-width\s*:\s*2400px[^}]*container-type\s*:\s*inline-size", html)
    assert re.search(r"\.overview-layout\s*\{[^}]*grid-template-columns\s*:\s*minmax\(0,\s*1fr\)\s+440px", html)
    assert re.search(r"@container\s*\(max-width\s*:\s*817px\)", html)
    assert re.search(r"\.profiles\.cells-view\s*\{[^}]*grid-template-columns\s*:\s*repeat\(auto-fill,\s*minmax\(min\(100%,\s*360px\),\s*1fr\)\)", html)
    assert 'class="content overview-layout"' in html
    assert 'class="col-profiles overview-left"' in html
    assert 'class="col-activity overview-right"' in html
    overview = html.split('<div class="view" data-view-panel="overview">', 1)[1].split(
        '<div class="view" data-view-panel="profiles"', 1
    )[0]
    assert overview.index('data-i18n="panel.activity_log"') > overview.index('id="heatGrid"')


def test_busiest_hours_source_uses_24_cell_template():
    app = APP.read_text()
    renderer = re.search(r"function renderHeatmap\(hourly\)\s*\{.*?\n\}", app, re.S)
    assert renderer
    source = renderer.group(0)
    assert "Array.from({ length: 24 }" in source
    assert '<div class="heat-cell"' in source
    assert 'data-tooltip="${i}:00 · ${v}"' in source
    assert "setLiveHtml(el" in source


def test_profile_meter_columns_wrap_without_crossing_and_model_share_prints_once():
    html = HTML.read_text()
    app = APP.read_text()
    assert re.search(r"\.p-bars\s*\{[^}]*display\s*:\s*grid[^}]*grid-template-columns\s*:\s*repeat\(3,\s*minmax\(0,\s*1fr\)\)", html)
    assert re.search(r"\.bar-group\s*\{[^}]*min-width\s*:\s*0", html)
    assert re.search(r"\.p-card \.ascii-progress\s*\{[^}]*display\s*:\s*block[^}]*white-space\s*:\s*normal[^}]*overflow-wrap\s*:\s*anywhere", html)
    assert re.search(r"\.profiles\.cells-view \.p-bars\s*\{[^}]*grid-template-columns\s*:\s*minmax\(0,\s*1fr\)", html)
    assert re.search(r"\.profiles\.cells-view \.bar-group\s*\{\s*min-width\s*:\s*0", html)
    model_row = re.search(r"modelSplit\.map\(\(m, i\) => \{.*?\n      \}\)\.join\(''\)", app, re.S)
    assert model_row and "}]</span>" in model_row.group(0)
    assert "}] ${m.percent}%</span>" not in model_row.group(0)


def test_dark_busiest_hours_lowest_step_contrasts_with_panel():
    dark, _, _ = _tokens()
    app = APP.read_text()
    renderer = re.search(r"function renderHeatmap\(hourly\)\s*\{.*?\n\}", app, re.S)
    assert renderer and "0.25 + intensity * 0.65" in renderer.group(0)

    def mix(foreground, background, alpha):
        f = [int(foreground[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(background[i:i + 2], 16) for i in (1, 3, 5)]
        return "#" + "".join(f"{round(x * alpha + y * (1 - alpha)):02X}" for x, y in zip(f, b))

    lowest = mix(dark["--second"], dark["--bg-panel"], .25)
    assert _contrast(lowest, dark["--bg-panel"]) >= 1.3


def test_custom_selects_use_meaningful_i18n_notches_and_accessible_names():
    html = HTML.read_text()
    app = APP.read_text()
    assert 'content: "SELECT"' not in html
    assert 'class="select-notch" data-i18n="panel.usage.title"' in html
    assert 'class="select-notch" data-i18n="profiles.sort_priority"' in html
    assert "el.setAttribute('aria-label'" in app
