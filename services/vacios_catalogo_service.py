"""Company-scoped catalog with logical removal, optimistic locking and audit."""
import json
import re
import unicodedata
from uuid import uuid4
from repositories import vacios_repository as repo
from services.carga_service import CargaError, text_field, now_local

LEGACY_TYPES = ('propios', 'competencia', 'mixtos')


def catalog(c, company, *, active_only=False, lock=False):
    return repo.all_rows(c, 'SELECT * FROM cv_tipos WHERE empresa_id=%s' +
        (' AND activo=1' if active_only else '') + ' ORDER BY id' + (' FOR UPDATE' if lock else ''), (company,))


def require_type(c, company, code, *, active=True):
    item = repo.one(c, 'SELECT * FROM cv_tipos WHERE empresa_id=%s AND codigo=%s FOR UPDATE', (company, code))
    if not item or (active and not item['activo']):
        raise CargaError('El tipo de envase no existe o está anulado. Actualice la pantalla.', 409)
    return item


def save(company, actor, data, type_id=None):
    name = text_field(data, 'nombre', 100)
    description = text_field(data, 'descripcion', 500, False)
    with repo.transaction() as c:
        # Shared with planning/editing: no allocation can pass a concurrent deactivation.
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (company,))
        before = None
        if type_id:
            before = repo.one(c, 'SELECT * FROM cv_tipos WHERE id=%s AND empresa_id=%s FOR UPDATE', (type_id,company))
            if not before:
                raise CargaError('Tipo de envase no encontrado.', 404)
            if str(before['revision']) != str(data.get('revision')):
                raise CargaError('El tipo cambió. Recargue antes de guardar.', 409)
            c.execute('UPDATE cv_tipos SET nombre=%s,descripcion=%s,revision=revision+1 WHERE id=%s', (name,description,type_id))
        else:
            slug = re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', name).encode('ascii','ignore').decode().lower()).strip('-')[:42]
            code = slug or 'envase'
            if repo.one(c, 'SELECT id FROM cv_tipos WHERE empresa_id=%s AND codigo=%s', (company,code)):
                code += '-' + uuid4().hex[:8]
            type_id = repo.insert(c, 'cv_tipos', dict(empresa_id=company,codigo=code,nombre=name,
                descripcion=description,activo=1,revision=0,creado_por=actor,creado_at=now_local()))
        event(c,type_id,actor,'editar' if before else 'crear',dict(nombre=name,descripcion=description,anterior=before and before['nombre']))
    return type_id


def set_active(company, actor, type_id, data):
    if data.get('activo') not in ('0','1'):
        raise CargaError('Estado inválido.')
    reason = text_field(data, 'motivo', 500)
    with repo.transaction() as c:
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (company,))
        row = repo.one(c, 'SELECT * FROM cv_tipos WHERE id=%s AND empresa_id=%s FOR UPDATE', (type_id,company))
        if not row:
            raise CargaError('Tipo de envase no encontrado.',404)
        if str(row['revision']) != str(data.get('revision')):
            raise CargaError('El tipo cambió. Recargue antes de continuar.',409)
        active = int(data['activo'])
        if active == row['activo']:
            raise CargaError('El tipo ya tiene ese estado.',409)
        c.execute('UPDATE cv_tipos SET activo=%s,revision=revision+1 WHERE id=%s',(active,type_id))
        event(c,type_id,actor,'reactivar' if active else 'anular',dict(motivo=reason))


def event(c, type_id, actor, action, data):
    repo.insert(c,'cv_tipos_eventos',dict(tipo_id=type_id,actor_id=actor,accion=action,
        datos=json.dumps(data,ensure_ascii=False),creado_at=now_local()))
