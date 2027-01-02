"""Daily entry coverage for currently active personnel (not current occupancy)."""
from collections import defaultdict
from repositories import carga_repository as repo
from services.carga_service import now_local


def employees(company, day):
    with repo.transaction(read_only=True) as c:
        return repo.all_rows(c, '''SELECT e.id,e.legajo,e.apellido,e.nombre,e.sucursal_id,e.sector_id,
            COALESCE(s.nombre,'Sin sucursal') sucursal,COALESCE(se.nombre,'Sin sector') sector,
            TIME_FORMAT(i.ingreso,'%%H:%%i') ingreso
            FROM empleados e
            LEFT JOIN sucursales s ON s.id=e.sucursal_id AND s.empresa_id=e.empresa_id
            LEFT JOIN sectores se ON se.id=e.sector_id AND se.empresa_id=e.empresa_id
            LEFT JOIN (
                SELECT empleado_id,MIN(hora) ingreso FROM asistencia_marcas_reporte
                WHERE empresa_id=%s AND fecha=%s AND accion='ingreso' AND hora IS NOT NULL
                GROUP BY empleado_id
            ) i ON i.empleado_id=e.id
            WHERE e.empresa_id=%s AND e.activo=1 AND COALESCE(e.requiere_control_asistencia,1)=1
            ORDER BY TRIM(e.apellido),TRIM(e.nombre),e.id''', (company,day,company))


def coverage(rows):
    total = len(rows)
    entered = sum(r['ingreso'] is not None for r in rows)
    return dict(total=total, ingresaron=entered, pendientes=total-entered,
                porcentaje=round(entered*100/total,1) if total else 0)


def snapshot(company, branch=None, sector=None):
    selected_sectors = set(sector) if isinstance(sector, (list, tuple, set)) else ({sector} if sector is not None else set())
    now = now_local()
    all_people = employees(company, now.date())
    branches = {r['sucursal_id'] or 0:r['sucursal'] for r in all_people}
    sectors = {r['sector_id'] or 0:r['sector'] for r in all_people
               if branch is None or (r['sucursal_id'] or 0)==branch}
    rows = [r for r in all_people if (branch is None or (r['sucursal_id'] or 0)==branch)
            and (not selected_sectors or (r['sector_id'] or 0) in selected_sectors)]
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row['sucursal_id'],row['sector_id'])].append(row)
    groups = [dict(sucursal=group[0]['sucursal'],sector=group[0]['sector'],**coverage(group)) for group in grouped.values()]
    return dict(fecha=now.date().isoformat(), actualizado=now.strftime('%H:%M:%S'),
                ingresaron=[r for r in rows if r['ingreso'] is not None],
                pendientes=[r for r in rows if r['ingreso'] is None], resumen=coverage(rows),
                grupos=sorted(groups,key=lambda g:(g['sucursal'].casefold(),g['sector'].casefold())),
                sucursales=sorted(branches.items(),key=lambda item:item[1].casefold()),
                sectores=sorted(sectors.items(),key=lambda item:item[1].casefold()))
