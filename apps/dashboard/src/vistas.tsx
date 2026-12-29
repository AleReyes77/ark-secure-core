import { useEffect, useState, type ReactNode } from 'react';
import { fecha, hora, NIVELES, pedir, type Completo, type Experimento, type Integridad } from './api';

const OCULTOS = new Set(['fin', 'cuerpo', 'fotografia', 'cuentas', 'grupos', 'suid', 'sudo', 'ssh', 'carpetas_abiertas']);

export function Detalle({ datos, elegido, elegir }: { datos: Completo; elegido: string; elegir: (id: string) => void }) {
  const nombres = new Map([...datos.eventos.map((e) => [e.id, e.resumen] as const), ...datos.hallazgos.map((h) => [h.id, h.titulo] as const)]);
  const lista = (titulo: string, filas: { id: string; nivel: keyof typeof NIVELES; porque: string }[]) => filas.length > 0 && (
    <section>
      <h3>{titulo}</h3>
      <ul className="vinculos">
        {filas.sort((a, b) => b.nivel - a.nivel).map((f, i) => (
          <li key={i}><span className={`certeza n${f.nivel}`}>{NIVELES[f.nivel]}</span>
            <button className="enlace" onClick={() => elegir(f.id)}>{nombres.get(f.id)}</button><p>{f.porque}</p></li>
        ))}
      </ul>
    </section>
  );
  const antes = datos.relaciones.filter((r) => r.destino === elegido).map((r) => ({ id: r.origen, ...r }));
  const despues = datos.relaciones.filter((r) => r.origen === elegido).map((r) => ({ id: r.destino, ...r }));
  const h = datos.hallazgos.find((x) => x.id === elegido);
  if (h) return (
    <article className="detalle">
      <section>
        <h2>{h.titulo}</h2>
        <p><Estado valor={h.estado} /></p>
        <p>{h.explicacion}</p>
        <h3>Qué hacer</h3><p>{h.recomendacion}</p>
        {h.faltante.map((f) => <p key={f} className="aviso">{f}</p>)}
      </section>
      {lista('Qué lo provoca y qué lo respalda', antes)}
    </article>
  );
  const e = datos.eventos.find((x) => x.id === elegido);
  if (!e) return null;
  const archivo = datos.evidencias.find((x) => x.huella === e.evidencia);
  return (
    <article className="detalle">
      <section>
        <h2>{e.resumen}</h2>
        <dl>
          <dt>Hora</dt><dd>{hora(e.ts)}, con un margen de {e.precision < 1 ? `${e.precision * 1000} ms` : `${e.precision} s`}</dd>
          <dt>Evidencia</dt><dd>{archivo?.nombre}, {e.posicion}</dd>
          {Object.entries(e.datos).filter(([k]) => !OCULTOS.has(k)).map(([k, v]) => <FilaDato key={k} nombre={k} valor={v} />)}
        </dl>
      </section>
      <div>{lista('Viene de', antes)}{lista('Lleva a', despues)}
        {!antes.length && !despues.length && <p>Ningún registro lo une con otro evento.</p>}</div>
    </article>
  );
}

const FilaDato = ({ nombre, valor }: { nombre: string; valor: unknown }) =>
  <><dt>{nombre.replaceAll('_', ' ')}</dt><dd>{typeof valor === 'boolean' ? (valor ? 'sí' : 'no') : String(valor)}</dd></>;

export function Estado({ valor }: { valor: string }) {
  const clase = valor.startsWith('confirmado') ? 'firme' : valor === 'corroborado' || valor === 'observado' ? 'medio' : 'leve';
  return <span className={`estado ${clase}`}>{valor[0].toUpperCase() + valor.slice(1)}</span>;
}

/** Cada fila es un cambio; cada punto, una repetición. Lleno: el fallo ocurrió. Vacío: no ocurrió. */
export function Prueba({ x }: { x: Experimento }) {
  const puntos = (si: number, total: number) => (
    <span className="ensayos" role="img" aria-label={`Ocurrió ${si} de ${total} veces`}>
      {Array.from({ length: total }, (_, i) => <i key={i} className={i < si ? 'si' : ''} />)}
    </span>
  );
  return (
    <section className="prueba">
      <h2>{x.pregunta}</h2>
      <p>{x.minima.length > 0
        ? `Bastan ${x.minima.length} de ${x.pasos.length} pasos para provocar el fallo.`
        : 'El fallo no se pudo provocar con estos pasos.'} Se usaron {x.celdas} celdas nuevas en {x.segundos.toLocaleString('es')} segundos.</p>
      <div className="desliza">
        <table>
          <thead><tr><th>Cambio</th><th>El fallo ocurrió</th><th>Resultado</th><th className="cifra">p</th></tr></thead>
          <tbody>
            <tr className="base"><td>Sin cambiar nada</td><td>{puntos(x.base.aciertos, x.base.total)}</td><td>Punto de comparación</td><td /></tr>
            {x.intervenciones.map((i) => (
              <tr key={i.id}><td>{i.texto}</td><td>{puntos(i.aciertos, i.total)}</td>
                <td className={`v ${['necesaria', 'redundante', 'lo evita'].includes(i.veredicto) ? 'pesa' : ''}`}>
                  {i.veredicto[0].toUpperCase() + i.veredicto.slice(1)}</td><td className="cifra">{i.p.toLocaleString('es')}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="nota">Un punto lleno es una repetición en la que ocurrió. «p» es la probabilidad de ver esa diferencia por azar.</p>
      {x.minima.length > 0 && <><h3>Secuencia mínima</h3>
        <ol>{x.minima.map((m) => <li key={m}>{x.pasos.find((p) => p.id === m)?.texto}</li>)}</ol></>}
      {x.correccion && <><h3>Corrección</h3><p>
        {x.correccion.elimina ? 'La versión corregida elimina el fallo' : 'La versión corregida no elimina el fallo'}
        {x.correccion.conserva === null ? '. No se comprobó si rompe algo más.' : x.correccion.conserva
          ? ` y conserva las ${x.correccion.comprobados} acciones legítimas comprobadas.` : `, pero rompe: ${x.correccion.fallas.join(', ')}.`}</p></>}
      <p className="nota">Aislamiento: {x.aislamiento === 'celda' ? 'celda sin salida a Internet' : 'proceso normal, sin celda'}. Estado inicial <code>{x.estado_inicial.slice(0, 16)}</code>.</p>
    </section>
  );
}

export function Identidades({ datos }: { datos: Completo }) {
  const { personas, sesiones } = datos.identidades;
  if (!Object.keys(personas).length) return <p>Este caso no tiene registros de identidad. Importa el registro de la aplicación con sesiones y cambios de rol.</p>;
  return (
    <div className="desliza">
      <h2>Personas</h2>
      <table><thead><tr><th>Persona</th><th>Rol vigente</th><th>Cambios</th><th>Recursos que usó</th></tr></thead>
        <tbody>{Object.entries(personas).map(([n, p]) => (
          <tr key={n}><td>{n}</td><td>{p.rol}</td>
            <td>{p.historia.length ? p.historia.map((c) => `${hora(c.ts)}: ${c.antes} → ${c.despues}, por ${c.por}`).join('; ') : 'Ninguno'}</td>
            <td>{p.recursos.join(', ')}</td></tr>))}</tbody></table>
      <h2>Sesiones</h2>
      <table><thead><tr><th>Sesión</th><th>Persona</th><th>Rol guardado</th><th>Desde</th><th className="cifra">Peticiones</th><th>Estado</th></tr></thead>
        <tbody>{Object.entries(sesiones).map(([n, s]) => (
          <tr key={n}><td><code>{n}</code></td><td>{s.usuario}</td><td>{s.rol}</td><td>{hora(s.desde)}</td><td className="cifra">{s.peticiones}</td>
            <td className={s.estado.startsWith('con') ? 'v alerta' : ''}>{s.estado[0].toUpperCase() + s.estado.slice(1)}</td></tr>))}</tbody></table>
    </div>
  );
}

export function Evidencias({ datos, tipos, subir }: { datos: Completo; tipos: Record<string, string>; subir?: (f: File[]) => void }) {
  const [sana, setSana] = useState<Integridad>();
  useEffect(() => { pedir<Integridad>(`casos/${datos.caso.id}/integridad`).then(setSana); }, [datos]);
  return (
    <div className="desliza">
      {sana && <p className={sana.integra ? 'sello' : 'sello roto'}>
        {sana.integra ? `Todo coincide con sus huellas. Sello de la bitácora: ` : `Algo cambió: ${sana.alteradas.join(', ') || 'la bitácora'}. Sello: `}
        <code>{sana.sello}</code></p>}
      <table><thead><tr><th>Archivo original</th><th>Tipo</th><th className="cifra">Bytes</th><th>SHA-256</th></tr></thead>
        <tbody>{datos.evidencias.map((e) => (
          <tr key={e.huella}><td>{e.nombre}</td><td>{tipos[e.tipo]}</td><td className="cifra">{e.tamano.toLocaleString('es')}</td><td><code>{e.huella}</code></td></tr>))}</tbody></table>
      {subir && <label className="subir">Añadir evidencias
        <input type="file" multiple onChange={(e) => { subir([...(e.target.files ?? [])]); e.target.value = ''; }} /></label>}
      <h2>Bitácora</h2>
      <table><thead><tr><th>Cuándo</th><th>Quién</th><th>Qué hizo</th><th>Huella encadenada</th></tr></thead>
        <tbody>{datos.bitacora.map((r) => (
          <tr key={r.n}><td>{fecha(r.ts)}</td><td>{r.actor}</td><td>{r.accion}</td><td><code>{r.huella.slice(0, 24)}</code></td></tr>))}</tbody></table>
    </div>
  );
}

/** Dibuja el Markdown del informe con elementos de React: el texto de una evidencia nunca se vuelve HTML. */
function dibujar(texto: string): ReactNode[] {
  const limpio = (s: string) => s.replaceAll('\\|', '|').replaceAll('&lt;', '<').replaceAll('&amp;', '&');
  const linea = (s: string) => s.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((t, i) =>
    t.startsWith('**') ? <b key={i}>{limpio(t.slice(2, -2))}</b> : t.startsWith('`') ? <code key={i}>{t.slice(1, -1)}</code> : limpio(t));
  return texto.split(/\n\n+/).map((bloque, i) => {
    const filas = bloque.trim().split('\n');
    const [, marca, titulo] = /^(#{1,3}) (.*)/.exec(filas[0]) ?? [];
    if (marca) { const H = `h${marca.length}` as 'h1'; return <H key={i}>{linea(titulo)}</H>; }
    if (filas[0].startsWith('|')) {
      const celdas = filas.map((f) => f.slice(2, -2).split(/ (?<!\\)\| /));
      return <div className="desliza" key={i}><table><thead><tr>{celdas[0].map((c, j) => <th key={j}>{linea(c)}</th>)}</tr></thead>
        <tbody>{celdas.slice(2).map((f, j) => <tr key={j}>{f.map((c, k) => <td key={k}>{linea(c)}</td>)}</tr>)}</tbody></table></div>;
    }
    if (/^(-|\d+\.) /.test(filas[0])) {
      const L = filas[0].startsWith('-') ? 'ul' : 'ol';
      return <L key={i}>{filas.map((f, j) => <li key={j}>{linea(f.replace(/^(-|\d+\.) /, ''))}</li>)}</L>;
    }
    return <p key={i}>{linea(bloque)}</p>;
  });
}

export function Informe({ caso }: { caso: string }) {
  const [texto, setTexto] = useState('');
  useEffect(() => { pedir<string>(`casos/${caso}/informe`, undefined, true).then(setTexto); }, [caso]);
  const bajar = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([texto], { type: 'text/markdown' }));
    a.download = `${caso}.md`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  return <><button onClick={bajar} disabled={!texto}>Descargar en Markdown</button><article className="informe">{dibujar(texto)}</article></>;
}
