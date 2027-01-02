"""Atomic manual attendance changes. Original values are retained in corrections."""
import json
import hashlib
from extensions import get_db
from repositories import asistencia_repository as summaries
from repositories import asistencia_marca_repository as marks
from utils.asistencia import validar_asistencia
from web.asistencias.planilla_helpers import _to_hhmm, _parse_hhmm


def _lock(cur, asistencia_id):
    cur.execute('SELECT * FROM asistencias WHERE id=%s FOR UPDATE', (asistencia_id,))
    row = cur.fetchone()
    if not row:
        raise ValueError('Asistencia no encontrada.')
    cur.execute('SELECT * FROM asistencia_marcas WHERE asistencia_id=%s ORDER BY hora,id FOR UPDATE', (asistencia_id,))
    return row, cur.fetchall()


def _audit(cur, aid, actor, action, before, after):
    cur.execute('''INSERT INTO asistencia_correcciones
        (asistencia_id,usuario_id,accion,antes,despues) VALUES (%s,%s,%s,%s,%s)''',
        (aid, actor, action, json.dumps(before, default=str, ensure_ascii=False),
         json.dumps(after, default=str, ensure_ascii=False)))


def _new_mark(db, row, action, hour, observation=None):
    return marks.create(empresa_id=row['empresa_id'], empleado_id=row['empleado_id'],
        asistencia_id=row['id'], fecha=str(row['fecha'])[:10], hora=hour,
        accion=action, metodo='manual', tipo_marca='jornada', lat=None, lon=None,
        foto=None, gps_ok=None, gps_distancia_m=None, gps_tolerancia_m=None,
        gps_ref_lat=None, gps_ref_lon=None, estado=row.get('estado'),
        observaciones=observation, _db=db)


def save_manual(data, *, asistencia_id=None, actor=None):
    db=get_db(); cur=db.cursor(dictionary=True)
    try:
        before, previous = (None, []) if asistencia_id is None else _lock(cur, asistencia_id)
        by_action={a:[m for m in previous if m['accion']==a] for a in ('ingreso','egreso')}
        if any(len(v)>1 for v in by_action.values()) or any(m.get('tipo_marca') not in (None,'','jornada') for m in previous):
            raise ValueError('Esta jornada tiene varias marcas o movimientos especiales. Corregi la marca concreta desde la planilla diaria; el resumen no se modifico.')
        # Unlinked or other summaries on the same day need individual review.
        cur.execute('SELECT id FROM asistencia_marcas WHERE empleado_id=%s AND fecha=%s AND (asistencia_id IS NULL OR asistencia_id<>%s) LIMIT 1 FOR UPDATE',
                    (data['empleado_id'],data['fecha'],asistencia_id or 0))
        if cur.fetchone():
            raise ValueError('Hay otras marcas en esa fecha. Corregi la jornada desde la planilla diaria.')
        cur.execute('SELECT id FROM asistencias WHERE empleado_id=%s AND fecha=%s AND id<>%s LIMIT 1 FOR UPDATE',
                    (data['empleado_id'],data['fecha'],asistencia_id or 0))
        if cur.fetchone():
            raise ValueError('Ya existe otra asistencia para esa persona y fecha. Edita el registro existente.')
        payload=dict(data)
        errors,state=validar_asistencia(payload['empleado_id'],payload['fecha'],payload.get('hora_entrada'),payload.get('hora_salida'),manual=True)
        if errors:
            raise ValueError(' '.join(errors))
        payload['estado']=state or ('ok' if payload.get('hora_entrada') or payload.get('hora_salida') else 'ausente')
        for side in ('entrada','salida'):
            if not before:
                payload['metodo_'+side]='manual' if payload.get('hora_'+side) else None
        if asistencia_id is None:
            asistencia_id=summaries.create(payload,_db=db)
        else:
            summaries.update(asistencia_id,payload,_db=db)
        row,_=_lock(cur,asistencia_id)
        for action,side in [('ingreso','entrada'),('egreso','salida')]:
            hour=payload.get('hora_'+side)
            existing=by_action[action][0] if by_action[action] else None
            if not hour:
                if existing: marks.delete_by_id(existing['id'],_db=db)
            elif existing:
                changed = (_to_hhmm(existing['hora'])!=_to_hhmm(hour) or
                           existing['empleado_id']!=row['empleado_id'] or str(existing['fecha'])[:10]!=str(row['fecha'])[:10])
                cur.execute('''UPDATE asistencia_marcas SET hora=%s,empresa_id=%s,empleado_id=%s,fecha=%s,
                    observaciones=%s,corregida_manualmente=CASE WHEN %s THEN 1 ELSE corregida_manualmente END WHERE id=%s''',
                    (hour,row['empresa_id'],row['empleado_id'],row['fecha'],payload.get('observaciones'),int(changed),existing['id']))
            else:
                _new_mark(db,row,action,hour,payload.get('observaciones'))
        summaries.sync_from_asistencia_marcas(asistencia_id,_db=db)
        after,new_marks=_lock(cur,asistencia_id)
        _audit(cur,asistencia_id,actor,'editar' if before else 'crear',{'resumen':before,'marcas':previous},{'resumen':after,'marcas':new_marks})
        db.commit()
        return asistencia_id
    except Exception:
        db.rollback(); raise
    finally:
        cur.close(); db.close()


def change_mark(*, marca_id=None, asistencia_id=None, action='editar', hora=None, accion=None, observaciones=None, actor=None, expected=None):
    if action != 'eliminar':
        hora = _parse_hhmm(hora)
    db=get_db();cur=db.cursor(dictionary=True)
    try:
        if marca_id is not None:
            cur.execute('SELECT asistencia_id FROM asistencia_marcas WHERE id=%s',(marca_id,))
            mark=cur.fetchone()
            if not mark or not mark.get('asistencia_id'):
                raise ValueError('Marca sin resumen vinculado. Requiere revision antes de corregirla.')
            asistencia_id=mark['asistencia_id']
        before,previous=_lock(cur,asistencia_id)
        if marca_id is not None and not any(m['id']==marca_id for m in previous):
            raise ValueError('La marca cambio; recarga la planilla.')
        if expected is not None:
            original = next((m for m in previous if m['id'] == marca_id), None)
            if not original or (_to_hhmm(original['hora']), original['accion']) != expected:
                raise ValueError('Otra persona modifico esta fichada. Recarga la planilla antes de corregirla.')
        if action=='eliminar':
            marks.delete_by_id(marca_id,_db=db)
        elif action=='crear':
            # Preserve the other endpoint when editing a virtual legacy summary.
            if not previous:
                for other, side in [('ingreso','entrada'),('egreso','salida')]:
                    if other != accion and before.get('hora_'+side) is not None:
                        legacy_id = _new_mark(db,before,other,_to_hhmm(before['hora_'+side]),before.get('observaciones'))
                        cur.execute('UPDATE asistencia_marcas SET metodo=%s WHERE id=%s',
                                    (before.get('metodo_'+side) or 'manual',legacy_id))
            if accion not in ('ingreso','egreso'): raise ValueError('Accion invalida.')
            marca_id=_new_mark(db,before,accion,hora,observaciones)
            # Ingreso despues de la salida del tramo (ej.: vuelve del almuerzo): es un tramo nuevo, como
            # cuando ficha con la app; si no, el tramo de la manana queda cerrado y la app no deja egresar.
            if (accion=='ingreso' and before.get('hora_salida') is not None
                    and _to_hhmm(hora)>=_to_hhmm(before['hora_salida'])):
                summaries.abrir_tramo_desde_marca(marca_id,_db=db)
        else:
            marks.update_basic(marca_id,hora=hora,accion=accion,observaciones=observaciones,_db=db)
            cur.execute('UPDATE asistencia_marcas SET corregida_manualmente=1 WHERE id=%s',(marca_id,))
        summaries.sync_from_asistencia_marcas(asistencia_id,_db=db)
        after,new_marks=_lock(cur,asistencia_id)
        _audit(cur,asistencia_id,actor,action+'_marca',{'resumen':before,'marcas':previous},{'resumen':after,'marcas':new_marks,'motivo':observaciones})
        db.commit();return marca_id
    except Exception:
        db.rollback();raise
    finally:
        cur.close();db.close()


def insert_break(asistencia_id, *, salida, reingreso, motivo, expected, actor=None):
    """Split one closed interval atomically, preserving its original endpoint marks."""
    salida, reingreso = _parse_hhmm(salida), _parse_hhmm(reingreso)
    motivo = (motivo or '').strip()
    if not motivo or len(motivo) > 1000:
        raise ValueError('Indique un motivo de hasta 1000 caracteres.')
    db = get_db(); cur = db.cursor(dictionary=True)
    try:
        before, previous = _lock(cur, asistencia_id)
        if len(previous) != 2 or [m['accion'] for m in previous] != ['ingreso', 'egreso']:
            raise ValueError('Este tramo no contiene una entrada y una salida únicas. Corrija sus marcas individualmente.')
        if any(m.get('tipo_marca') not in (None, '', 'jornada') for m in previous):
            raise ValueError('Este tramo tiene movimientos especiales; requiere revisión individual.')
        start, end = [_to_hhmm(m['hora']) for m in previous]
        if (start, end) != expected:
            raise ValueError('El tramo cambió. Recargue la planilla antes de corregirlo.')
        if not start < salida < reingreso < end:
            raise ValueError(f'Las horas deben cumplir: {start} < salida < reingreso < {end}.')
        cur.execute('''SELECT id FROM asistencia_marcas WHERE empleado_id=%s AND fecha=%s
                       AND hora>=%s AND hora<=%s AND (asistencia_id IS NULL OR asistencia_id<>%s) FOR UPDATE''',
                    (before['empleado_id'], before['fecha'], start, end, asistencia_id))
        if cur.fetchone():
            cur.fetchall()
            raise ValueError('Hay otras fichadas dentro del tramo. Recargue y revise los horarios antes de insertar.')
        new_id = summaries.create(dict(empresa_id=before['empresa_id'], empleado_id=before['empleado_id'],
            fecha=str(before['fecha'])[:10], hora_entrada=reingreso, estado='ok', observaciones=motivo), _db=db)
        new_summary = dict(before, id=new_id)
        _new_mark(db, before, 'egreso', salida, motivo)
        _new_mark(db, new_summary, 'ingreso', reingreso, motivo)
        cur.execute('UPDATE asistencia_marcas SET asistencia_id=%s WHERE id=%s', (new_id, previous[1]['id']))
        summaries.sync_from_asistencia_marcas(asistencia_id, _db=db)
        summaries.sync_from_asistencia_marcas(new_id, _db=db)
        after, updated = _lock(cur, asistencia_id)
        new_after, new_marks = _lock(cur, new_id)
        _audit(cur, asistencia_id, actor, 'insertar_pausa', {'resumen':before, 'marcas':previous},
               {'resumen':after, 'marcas':updated, 'nuevo_resumen':new_after, 'nuevas_marcas':new_marks, 'motivo':motivo})
        db.commit()
        return new_id
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close(); db.close()


def delete_manual(asistencia_id, *, actor=None):
    db=get_db();cur=db.cursor(dictionary=True)
    try:
        before,previous=_lock(cur,asistencia_id)
        _audit(cur,asistencia_id,actor,'eliminar',{'resumen':before,'marcas':previous},None)
        cur.execute('DELETE FROM asistencia_marcas WHERE asistencia_id=%s',(asistencia_id,))
        summaries.delete(asistencia_id,_db=db)
        db.commit()
    except Exception:
        db.rollback();raise
    finally:
        cur.close();db.close()


def _day_snapshot(cur, anchor_id):
    cur.execute('SELECT * FROM asistencias WHERE id=%s', (anchor_id,))
    anchor = cur.fetchone()
    if not anchor:
        raise ValueError('La jornada ya no existe. Recargue la planilla.')
    cur.execute('SELECT * FROM asistencias WHERE empleado_id=%s AND fecha=%s ORDER BY id FOR UPDATE',
                (anchor['empleado_id'], anchor['fecha']))
    intervals = cur.fetchall()
    cur.execute('SELECT * FROM asistencia_marcas WHERE empleado_id=%s AND fecha=%s ORDER BY hora,id FOR UPDATE',
                (anchor['empleado_id'], anchor['fecha']))
    records = cur.fetchall()
    ids = {str(r['id']) for r in intervals}
    if any(str(r['empresa_id']) != str(anchor['empresa_id']) for r in intervals + records):
        raise ValueError('La jornada tiene registros de empresas distintas. Requiere revisión individual.')
    if any(str(m.get('asistencia_id')) not in ids or m.get('tipo_marca') not in (None, '', 'jornada')
           or m['accion'] not in ('ingreso', 'egreso') for m in records):
        raise ValueError('Hay marcas especiales o sin jornada vinculada. Corríjalas individualmente antes de editar la fila.')
    for interval in intervals:
        if not any(str(m['asistencia_id']) == str(interval['id']) for m in records) and (
                interval.get('hora_entrada') or interval.get('hora_salida')):
            raise ValueError('Hay horarios históricos sin marcas individuales. Use la edición de asistencia para regularizarlos.')
    snapshot = dict(resumenes=intervals, marcas=records)
    version = hashlib.sha256(json.dumps(snapshot, sort_keys=True, default=str).encode()).hexdigest()
    return anchor, snapshot, version


def day_editor(anchor_id):
    from web.asistencias.planilla_helpers import _build_planilla_pares
    db = get_db(); cur = db.cursor(dictionary=True)
    try:
        anchor, snapshot, version = _day_snapshot(cur, anchor_id)
        pairs, _ = _build_planilla_pares(snapshot['marcas'], 0)
        return dict(version=version, fecha=str(anchor['fecha'])[:10], pares=[{
            side: dict(id=p.get(side + '_marca_id'), hora=p[side]) if p.get(side) else None
            for side in ('ingreso', 'egreso')} for p in pairs])
    finally:
        db.rollback(); cur.close(); db.close()


def save_day_editor(anchor_id, *, pairs, version, reason, actor=None):
    reason = (reason or '').strip() if isinstance(reason, str) else ''
    if not reason or len(reason) > 1000:
        raise ValueError('Indique el motivo de las correcciones (hasta 1000 caracteres).')
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 24:
        raise ValueError('La fila debe contener entre 1 y 24 tramos.')
    parsed, seen, last = [], set(), None
    for index, pair in enumerate(pairs):
        if not isinstance(pair, dict):
            raise ValueError('Tramo inválido.')
        values = {}
        for side in ('ingreso', 'egreso'):
            item = pair.get(side)
            if item is None:
                values[side] = None
                continue
            if not isinstance(item, dict) or not isinstance(item.get('hora'), str):
                raise ValueError('Fichada inválida.')
            hour = _parse_hhmm(item['hora'])
            mid = item.get('id')
            if mid is not None:
                if type(mid) is not int or mid <= 0 or mid in seen:
                    raise ValueError('Una fichada no puede repetirse en dos casillas.')
                seen.add(mid)
            if last is not None and hour <= last:
                raise ValueError('Los horarios deben avanzar de izquierda a derecha, sin superponerse. Revise las horas de cada tramo.')
            last = hour
            values[side] = dict(id=mid, hora=hour)
        if values['ingreso'] is None or (values['egreso'] is None and index != len(pairs) - 1):
            raise ValueError('Complete los huecos intermedios. Solo el último tramo puede quedar abierto, con entrada sin salida.')
        parsed.append(values)
    db = get_db(); cur = db.cursor(dictionary=True)
    try:
        anchor, before, current_version = _day_snapshot(cur, anchor_id)
        if not isinstance(version, str) or version != current_version:
            raise ValueError('La fila cambió desde que la abrió. Cancele y vuelva a abrirla antes de guardar.')
        by_id = {m['id']:m for m in before['marcas']}
        if not seen.issubset(by_id):
            raise ValueError('Una de las fichadas no pertenece a esta persona y fecha.')
        interval_ids = [r['id'] for r in before['resumenes']]
        used = set()
        for index, pair in enumerate(parsed):
            candidates = [int(by_id[item['id']]['asistencia_id']) for item in pair.values()
                          if item and item['id'] is not None]
            aid = next((i for i in candidates if i not in used), None)
            if aid is None:
                reserved = {int(by_id[item['id']]['asistencia_id']) for future in parsed[index + 1:]
                            for item in future.values() if item and item['id'] is not None}
                aid = next((i for i in interval_ids if i not in used and i not in reserved), None)
            if aid is None:
                aid = summaries.create(dict(empresa_id=anchor['empresa_id'], empleado_id=anchor['empleado_id'],
                    fecha=str(anchor['fecha'])[:10], estado='ok', observaciones=reason), _db=db)
            used.add(aid)
            for side, item in pair.items():
                if item is None:
                    continue
                if item['id'] is None:
                    _new_mark(db, dict(anchor, id=aid), side, item['hora'], reason)
                else:
                    old = by_id[item['id']]
                    changed = _to_hhmm(old['hora']) != item['hora'] or old['accion'] != side
                    cur.execute('''UPDATE asistencia_marcas SET asistencia_id=%s,hora=%s,accion=%s,
                                   corregida_manualmente=CASE WHEN %s THEN 1 ELSE corregida_manualmente END WHERE id=%s''',
                                (aid, old['hora'] if _to_hhmm(old['hora']) == item['hora'] else item['hora'], side, int(changed), item['id']))
        for mid in set(by_id) - seen:
            marks.delete_by_id(mid, _db=db)
        for aid in used:
            summaries.sync_from_asistencia_marcas(aid, _db=db)
        for aid in set(interval_ids) - used:
            summaries.delete(aid, _db=db)
        after = []
        for aid in sorted(used):
            summary, records = _lock(cur, aid)
            after.append(dict(resumen=summary, marcas=records))
        _audit(cur, anchor_id, actor, 'corregir_fila', before, dict(tramos=after, motivo=reason))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close(); db.close()
