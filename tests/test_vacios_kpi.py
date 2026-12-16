from pathlib import Path

import pytest
from flask import Flask, render_template
from services.vacios_service import productivity_kpi


@pytest.mark.parametrize('pallets,seconds,status', [
    (0, 0, 'sin_datos'), (9, 0, 'sin_datos'), (0, 3600, 'rojo'),
    (4.049, 3600, 'rojo'), (4.05, 3600, 'amarillo'),
    (4.499, 3600, 'amarillo'), (4.5, 3600, 'verde'), (9, 3600, 'verde'),
])
def test_thresholds_use_unrounded_values(pallets, seconds, status):
    assert productivity_kpi(pallets, seconds, 4.5)['estado'] == status


def test_general_is_weighted_and_gauge_caps_only_needle():
    # 9 pallets in one hour + 9 in three hours = 4.5, not average 6.
    total = productivity_kpi(18, 4 * 3600, 4.5)
    assert total['valor'] == 4.5 and total['porcentaje'] == 100
    fast = productivity_kpi(9, 3600, 4.5)
    assert fast['valor'] == 9 and fast['angulo'] == 180


def test_gauge_renders_all_states_and_escapes_names():
    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parents[1] / 'templates'))
    with app.app_context():
        template = app.jinja_env.from_string("{% from 'vacios/_productivity_gauge.html' import gauge %}{{ gauge(kpi, title) }}")
        for quantity, seconds in [(0, 0), (3, 3600), (4.2, 3600), (4.5, 3600)]:
            html = template.render(kpi=productivity_kpi(quantity, seconds, 4.5), title='<script>test</script>')
            assert '&lt;script&gt;' in html and '<script>test' not in html
            assert '4,5 pallets/h' in html
        empty = template.render(kpi=productivity_kpi(0, 0, 4.5), title='General')
        assert 'Sin datos evaluables' in empty and 'cv-gauge-needle' not in empty
