"""Exact quantity validation; stored pallet equivalents always represent whole boxes."""
from decimal import Decimal, InvalidOperation
from services.carga_service import CargaError

CAJONES_POR_PALLET = 50
UNIDADES = ('pallets', 'cajones')


def unit(value='pallets'):
    if value not in UNIDADES:
        raise CargaError('Seleccione pallets o cajones.')
    return value


def boxes(value, selected='pallets', *, minimum=0):
    selected = unit(selected)
    try:
        amount = Decimal(str(value))
        total = amount * (50 if selected == 'pallets' else 1)
        if not total.is_finite() or total != total.to_integral_value() or not minimum <= total <= 50000000:
            raise ValueError()
        return int(total)
    except (InvalidOperation, ValueError, TypeError):
        raise CargaError('Cantidad inválida: use cajones enteros o pallets equivalentes a cajones enteros (1 pallet = 50 cajones). Máximo 1.000.000 pallets.')


def pallets(value, selected='pallets', *, minimum=0):
    return boxes(value, selected, minimum=minimum) / 50


def number(value):
    """JSON-compatible numeric values, preserving integers for older clients."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def assignment(row):
    if row and 'pallets_asignados' in row:
        row['unidad_asignacion'] = row.get('unidad_asignacion') or 'pallets'
        row['cajones_asignados'] = round(float(row['pallets_asignados']) * 50)
        row['cantidad_asignada'] = row['cajones_asignados'] if row['unidad_asignacion'] == 'cajones' else row['pallets_asignados']
    return row
