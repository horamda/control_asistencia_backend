"""Desglose medido y objetivos versionados de clasificación."""
import json
from decimal import Decimal, InvalidOperation

from repositories import vacios_repository as repo
from services.carga_service import CargaError, now_local
from services import vacios_catalogo_service as catalogo
from services.vacios_unidades import unit

TIPOS = ('propios', 'competencia', 'mixtos')


def objectives(c, company):
    rows = repo.all_rows(c, '''SELECT o.* FROM cv_objetivos o JOIN
        (SELECT MAX(id) id FROM cv_objetivos WHERE empresa_id=%s GROUP BY tipo) v ON v.id=o.id''', (company,))
    found = {r['tipo']: r for r in rows}
    return [dict(tipo=k, id=found[k]['id'] if k in found else None,
                 pallets_hora=float(found[k]['pallets_hora']) if k in found and found[k]['pallets_hora'] is not None else None)
            for k in dict.fromkeys([r['codigo'] for r in catalogo.catalog(c, company)] + list(found))]


def save_objective(company, actor, data):
    kind = data.get('tipo')
    selected = unit(data.get('unidad_objetivo', 'pallets'))
    try:
        rate = None if data.get('activo') == '0' else Decimal(str(data.get('pallets_hora')))
        if rate is not None and selected == 'cajones':
            rate /= 50
        if rate is not None and (not rate.is_finite() or not Decimal('0.001') <= rate <= 1000000 or rate != rate.quantize(Decimal('0.001'))):
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise CargaError('Objetivo inválido: use un equivalente entre 0,001 y 1000000 pallets/h, con hasta tres decimales (1 pallet = 50 cajones).')
    with repo.transaction() as c:
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (company,))
        catalogo.require_type(c, company, kind)
        previous = next(r for r in objectives(c, company) if r['tipo'] == kind)
        if str(previous['id'] or '') != str(data.get('version', '')):
            raise CargaError('El objetivo cambió. Recargue antes de guardar.', 409)
        repo.insert(c, 'cv_objetivos', dict(empresa_id=company, tipo=kind, pallets_hora=rate,
                    creado_por=actor, creado_at=now_local()))


def elapsed(segment, pauses, end):
    stop = segment.get('fin') or end
    total = max(0, (stop - segment['inicio']).total_seconds())
    paused = sum(max(0, (min(p.get('fin') or stop, stop) - max(p['inicio'], segment['inicio'])).total_seconds()) for p in pauses)
    return total, paused, max(0, total - paused)


def breakdown(task, segments, pauses, now):
    snapshot = json.loads(task.get('objetivos_snapshot') or '[]')
    targets = {r['tipo']: r['pallets_hora'] for r in snapshot}
    result = []
    measured = task.get('modo_registro') in ('tramos', 'por_tipo')
    kinds = dict.fromkeys([*TIPOS, *targets, *[s['tipo'] for s in segments], *([task['tipo']] if task.get('tipo') else [])])
    for kind in kinds:
        selected = [s for s in segments if s['tipo'] == kind]
        total = paused = effective = 0
        for s in selected:
            t, p, e = elapsed(s, [p for p in pauses if p.get('tramo_id') == s['id']], task.get('fin') or now)
            s['metricas'] = dict(segundos_totales=t, segundos_pausa=p, segundos_efectivos=e)
            total += t
            paused += p
            effective += e
        quantity = sum(s['cajones_reales'] or 0 for s in selected) if measured else (task.get('cajones_reales') if task.get('tipo') == kind else None)
        target = targets.get(kind)
        actual = quantity / 50 if quantity is not None else None
        expected = actual / target * 3600 if actual is not None and target else None
        valid = measured and task['estado'] != 'cancelada'
        result.append(dict(tipo=kind, cajones_reales=quantity, pallets_reales=actual,
            segundos_totales=total if measured else None, segundos_pausa=paused if measured else None,
            segundos_efectivos=effective if measured else None, objetivo_pallets_hora=target,
            segundos_esperados=expected if valid else None,
            pallets_hora=actual * 3600 / effective if valid and effective else None,
            cajones_hora=quantity * 3600 / effective if valid and effective else None,
            rendimiento_pct=expected / effective * 100 if valid and expected is not None and effective else None,
            desvio_segundos=effective - expected if valid and expected is not None else None,
            completo=measured and all(s['cajones_reales'] is not None for s in selected)))
    return result
