"""Objetivo anual de KPIs compartido por web y mobile, sin valores fijos."""
import math
from collections import defaultdict
from repositories import vacios_repository as repo
from services.carga_service import CargaError

PALLET_UNITS = ('pallets/hs', 'pallets/h', 'pallets/hora', 'pallet/h')
BOX_UNITS = ('cajones/hs', 'cajones/h', 'cajones/hora', 'cajon/h', 'cajón/h')
RATE_UNITS = PALLET_UNITS + BOX_UNITS


def configuration(c, company, first_year, last_year):
    config = repo.one(c, '''SELECT v.kpi_id,v.revision,k.nombre,k.sector_id,k.activo,k.tipo_acumulacion,k.unidad
        FROM cv_configuracion_kpi v LEFT JOIN kpis_definicion k ON k.id=v.kpi_id AND k.empresa_id=v.empresa_id
        WHERE v.empresa_id=%s''', (company,)) or dict(kpi_id=None, revision=0, nombre=None, sector_id=None)
    rows = repo.all_rows(c, '''SELECT anio,objetivo_valor,condicion FROM kpis_sector_objetivo
        WHERE empresa_id=%s AND sector_id=%s AND kpi_id=%s AND anio BETWEEN %s AND %s''',
        (company, config['sector_id'], config['kpi_id'], first_year, last_year)) if config['kpi_id'] else []
    valid = config.get('activo') and config.get('tipo_acumulacion') == 'promedio' and (config.get('unidad') or '').lower().replace(' ', '') in RATE_UNITS
    factor = 50 if (config.get('unidad') or '').lower().replace(' ', '') in BOX_UNITS else 1
    found = {r['anio']: float(r['objetivo_valor']) / factor for r in rows if valid and r['condicion'] == 'gte'
             and r['objetivo_valor'] is not None and r['objetivo_valor'] > 0}
    config['objetivos'] = [dict(anio=y, pallets_hora=found.get(y), cajones_hora=found[y]*50 if y in found else None) for y in range(first_year, last_year + 1)]
    config['empresa_id'] = company
    return config


def save_link(company, actor, data):
    try:
        kid = int(data['kpi_id']) if data.get('kpi_id') else None
        revision = int(data['revision'])
    except (KeyError, TypeError, ValueError):
        raise CargaError('Seleccione un KPI y una revisión válida.')
    with repo.transaction() as c:
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (company,))
        previous = repo.one(c, 'SELECT revision FROM cv_configuracion_kpi WHERE empresa_id=%s FOR UPDATE', (company,))
        if revision != (previous['revision'] if previous else 0):
            raise CargaError('La configuración cambió. Recargue antes de guardar.', 409)
        if kid:
            selected = repo.one(c, "SELECT unidad FROM kpis_definicion WHERE id=%s AND empresa_id=%s AND activo=1 AND tipo_acumulacion='promedio'", (kid, company))
            if not selected or (selected.get('unidad') or '').lower().replace(' ', '') not in RATE_UNITS:
                raise CargaError('Seleccione un KPI activo de promedio, en pallets/h o cajones/h, de esta empresa.')
        c.execute('''INSERT INTO cv_configuracion_kpi (empresa_id,kpi_id,revision,actualizado_por)
            VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE kpi_id=VALUES(kpi_id),revision=VALUES(revision),
            actualizado_por=VALUES(actualizado_por),actualizado_at=CURRENT_TIMESTAMP''', (company, kid, revision + 1, actor))


def productivity_kpi(pallets, seconds, target=None):
    target = float(target) if target is not None else None
    if target is not None and (not math.isfinite(target) or target <= 0):
        target = None
    rate = pallets * 3600 / seconds if seconds > 0 else None
    status = 'sin_objetivo' if target is None else 'sin_datos' if rate is None else 'verde' if rate >= target else 'amarillo' if rate >= target * .9 else 'rojo'
    return dict(cajones_hora=round(rate * 50, 2) if rate is not None else None, objetivo_cajones_hora=target * 50 if target is not None else None, valor=round(rate, 2) if rate is not None else None, objetivo=target,
        amarillo_desde=round(target * .9, 4) if target else None, escala_max=target * 1.5 if target else None,
        porcentaje=round(rate / target * 100, 1) if rate is not None and target else None,
        estado=status, angulo=min(max(rate / (target * 1.5), 0), 1) * 180 if rate is not None and target else None)


def apply_targets(rows, groups, config):
    targets = {r['anio']: r['pallets_hora'] for r in config['objetivos']}
    by_employee = defaultdict(list)
    approved = [r for r in rows if r['estado'] == 'aprobada']
    for row in approved:
        by_employee[row['empleado_id']].append(row)

    def target_for(tasks):
        used = [r for r in tasks if r['metricas']['segundos_efectivos'] > 0]
        if used:
            if any(targets.get(r['fecha'].year) is None for r in used):
                return None
            seconds = sum(r['metricas']['segundos_efectivos'] for r in used)
            return sum(targets[r['fecha'].year] * r['metricas']['segundos_efectivos'] for r in used) / seconds
        distinct = set(targets.values())
        return next(iter(distinct)) if len(distinct) == 1 else None

    for group in groups:
        group['kpi'] = productivity_kpi(group['pallets'], group['segundos'], target_for(by_employee[group['empleado_id']]))
    return productivity_kpi(sum(g['pallets'] for g in groups), sum(g['segundos'] for g in groups), target_for(approved))
