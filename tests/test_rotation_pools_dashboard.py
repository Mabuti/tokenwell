import json
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_rotation_pools_dashboard_controls_and_retired_profile_controls():
    html = (ROOT / 'tokenwell/static/index.html').read_text()
    app = (ROOT / 'tokenwell/static/app.js').read_text()
    assert 'id="rotationPoolsSection"' in html
    assert 'id="rotationPoolCards"' in html
    assert 'rotation_pools:payload' in app
    assert "body:JSON.stringify({rotation_pools:payload})" in app
    for retired in ('id="f_priority_val"', 'id="pd_priority_val"',
                    'id="f_automatic_toggle"', 'id="pd_automatic_toggle"',
                    'data-step="f_priority"', 'data-pd-step="priority"'):
        assert retired not in html
    assert 'priority-cell' not in app and 'sort_priority' not in html


def test_rotation_pool_locale_keys_have_parity_and_translated_values():
    locales = {path.stem: json.loads(path.read_text()) for path in (ROOT / 'tokenwell/locales').glob('*.json')}
    keys = [key for key in locales['en'] if key.startswith('settings.pools.') or key in ('profiles.take_over_for', 'profiles.current_for')]
    assert keys
    assert all(set(keys) <= set(locale) for locale in locales.values())
    assert all(locales[lang][key] != locales['en'][key] for lang in ('de', 'es', 'ro') for key in keys)
