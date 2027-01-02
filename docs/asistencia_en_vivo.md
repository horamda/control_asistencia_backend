# Asistencia del día

Acceso en Asistencia → Asistencia del día · En vivo, también desde el listado y la planilla diaria. Ruta `/asistencias/en-vivo`; datos `/asistencias/en-vivo/datos`.

Solo personal actualmente activo de la empresa autorizada. Incluye únicamente personal con `COALESCE(requiere_control_asistencia,1)=1`. Los empleados con “Controla asistencia” desmarcado siguen activos, pero no aparecen en ninguna sección ni cuentan en los indicadores o grupos, incluso si ficharon. El administrador puede seleccionar empresa; otros usuarios permanecen en su empresa. Ambos endpoints exigen permiso `asistencias/ver`.

La grilla separa quienes registraron al menos un ingreso hoy de quienes aún no tienen ingreso. Dentro de cada sección se ordena por apellido y nombre. No es un indicador de presencia física actual: una salida posterior no borra el ingreso del día. Las tarjetas usan personas únicas, no cantidad de marcas. El denominador incluye el personal activo filtrado sujeto a control, sin descontar francos, licencias ni vacaciones. Cero personas muestra 0/0 y 0 %, sin división por cero.

Se usa la vista canónica `asistencia_marcas_reporte`, incluyendo sus registros manuales/históricos de respaldo. Varios ingresos cuentan una sola vez; se muestra el primero. Solo egresos o marcas de otro día no cuentan. La fecha se calcula en Argentina en cada consulta y cambia automáticamente a medianoche.

Actualización automática cada 5 segundos mientras la pestaña esté visible, más actualización al cambiar filtros, volver a la pestaña o recuperar conexión. No se mantienen conexiones largas ni se requieren servicios adicionales. Se cancelan peticiones reemplazadas y se descartan respuestas antiguas. Ante un fallo se advierte que los datos no están actualizados; al vencer la sesión se vacía la grilla y se detiene la consulta. HTML y JSON usan `Cache-Control: private, no-store`.

Sin migraciones ni cambios a las fichadas. Pruebas: `tests/test_asistencia_vivo.py`; comprobación de navegador para ingreso nuevo, porcentajes, cambio de sección, conexión, sesión y anchos de escritorio/celular.

El filtro Sectores permite marcar varios sectores. La URL repite `sector_id` por selección y conserva compatibilidad con enlaces de un solo sector. Sin selección significa todos; `0` corresponde a personal sin sector. La actualización automática preserva las casillas y el foco, y cambiar empresa o sucursal reinicia la selección. Los indicadores suman personas únicas de la unión de sectores seleccionados.
