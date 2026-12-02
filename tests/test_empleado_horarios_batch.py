from unittest.mock import Mock

import pytest
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader
from werkzeug.datastructures import MultiDict

import repositories.empleado_horario_repository as repo
import web.empleado_horarios.empleado_horarios_routes as routes
import web.auth.decorators as auth


@pytest.fixture
def setup(monkeypatch):
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.secret_key = 'test'
    app.config['TESTING'] = True
    app.jinja_loader = ChoiceLoader([DictLoader({'base.html': '{% block content %}{% endblock %}'}), app.jinja_loader])
    app.jinja_env.globals['csrf_token'] = lambda: 'test'
    app.register_blueprint(routes.empleado_horarios_bp)
    monkeypatch.setattr(auth, 'has_role', lambda *args: True)
    empleados = [dict(id=i, nombre=f'Persona {i}', apellido='Prueba', empresa_id=1, sucursal_id=2, activo=1) for i in (1, 2)]
    monkeypatch.setattr(routes, 'get_all', lambda **kw: empleados)
    monkeypatch.setattr(routes, 'get_actuales_by_empleados', lambda ids: {1: {'horario_nombre': 'Turno mañana'}})
    monkeypatch.setattr(routes, 'get_horarios', lambda **kw: [dict(id=3, nombre='Mañana', empresa_id=1, sucursal_id=2)])
    save = Mock(return_value=[10, 11])
    monkeypatch.setattr(routes, 'create_asignaciones_batch', save)
    monkeypatch.setattr(routes, 'log_audit', Mock())
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['user_id'] = 1
    return client, save, empleados


def post(client, ids=('1', '2'), **changes):
    data = dict(horario_id='3', fecha_desde='2026-12-02', fecha_hasta='')
    data.update(changes)
    return client.post('/empleado-horarios/', data=MultiDict(list(data.items()) + [('empleado_ids', i) for i in ids]))


def test_list_shows_current_schedule_and_unassigned(setup):
    client, _, _ = setup
    response = client.get('/empleado-horarios/')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<th>Horario actual</th>' in html
    assert 'Turno mañana' in html
    assert 'Sin horario asignado' in html


def test_group_success_deduplicates_and_redirects(setup):
    client, save, empleados = setup
    assert post(client, ('1', '2', '1')).status_code == 302
    save.assert_called_once_with(empleados, 3, '2026-12-02', None)
    with client.session_transaction() as sess:
        assert '2 personas' in sess['_flashes'][0][1]


@pytest.mark.parametrize('ids,changes', [
    ((), {}), (('unknown',), {}), (('99',), {}),
    (('1',), {'horario_id': '99'}), (('1',), {'fecha_desde': 'invalid'}),
    (('1',), {'fecha_hasta': '2026-01-01'}),
])
def test_invalid_group_never_saves(setup, ids, changes):
    client, save, _ = setup
    assert post(client, ids, **changes).status_code == 400
    save.assert_not_called()


@pytest.mark.parametrize('field', ['empresa_id', 'sucursal_id'])
def test_scope_mismatch_rejects_entire_group(setup, field):
    client, save, empleados = setup
    empleados[1][field] = 99
    response = post(client)
    assert response.status_code == 400
    assert b'Persona 2' in response.data
    save.assert_not_called()


def test_overlap_retains_selection(setup):
    client, save, _ = setup
    save.side_effect = ValueError('Hay horarios superpuestos')
    response = post(client)
    assert response.status_code == 400
    assert b'Hay horarios superpuestos' in response.data
    assert response.data.count(b' checked') == 2
    assert b'value="2026-12-02"' in response.data


@pytest.mark.parametrize('conflict', [False, True])
def test_repository_atomic_transaction(monkeypatch, conflict):
    db = Mock()
    cursor = db.cursor.return_value
    cursor.fetchone.return_value = {'id': 1}
    cursor.lastrowid = 10
    monkeypatch.setattr(repo, 'get_db', lambda: db)
    monkeypatch.setattr(repo, '_overlap_exists', Mock(side_effect=[False, conflict]))
    empleados = [dict(id=i, empresa_id=1, nombre=f'Persona {i}') for i in (1, 2)]
    if conflict:
        with pytest.raises(ValueError, match='Persona 2'):
            repo.create_asignaciones_batch(empleados, 3, '2026-12-02', None)
        db.rollback.assert_called_once()
        db.commit.assert_not_called()
        assert not any('INSERT' in call.args[0] for call in cursor.execute.call_args_list)
    else:
        assert repo.create_asignaciones_batch(empleados, 3, '2026-12-02', None) == [10, 10]
        db.commit.assert_called_once()
        db.rollback.assert_not_called()
    cursor.close.assert_called_once()
    db.close.assert_called_once()
