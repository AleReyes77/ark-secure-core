import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ErrorDeApi, fecha, guardarLlave, pedir, type Caso, type Completo, type Inicio } from './api';
import { Grafo } from './Grafo';
import { Detalle, Estado, Evidencias, Identidades, Informe, Prueba } from './vistas';

const PESTANAS = ['Investigación', 'Experimentos', 'Identidades', 'Evidencias', 'Informe'] as const;

export function App() {
  const [inicio, setInicio] = useState<Inicio>();
  const [datos, setDatos] = useState<Completo>();
  const [pestana, setPestana] = useState<(typeof PESTANAS)[number]>('Investigación');
  const [elegido, setElegido] = useState('');
  const [creando, setCreando] = useState(false);
  const [sinLlave, setSinLlave] = useState(false);
  const [ocupado, setOcupado] = useState('');
  const [error, setError] = useState('');

  /** Hace una tarea mostrando qué ocurre y, si falla, por qué. */
  const hacer = useCallback(async (aviso: string, tarea: () => Promise<void>) => {
    setOcupado(aviso);
    setError('');
    try {
      await tarea();
    } catch (e) {
      if (e instanceof ErrorDeApi && e.codigo === 401) setSinLlave(true);
      setError(e instanceof Error ? e.message : 'Algo falló.');
    } finally {
      setOcupado('');
    }
  }, []);

  const abrir = useCallback(async (id: string) => {
    const d = await pedir<Completo>(`casos/${id}`);
    setDatos(d);
    setCreando(false);
    setElegido(d.hallazgos[0]?.id ?? d.eventos[0]?.id ?? '');
  }, []);

  const cargar = useCallback(async (id?: string) => {
    const i = await pedir<Inicio>('inicio');
    setInicio(i);
    setSinLlave(false);
    const primero = id ?? i.casos[0]?.id;
    if (primero) await abrir(primero);
  }, [abrir]);

  useEffect(() => { void hacer('Abriendo', () => cargar()); }, [hacer, cargar]);

  if (sinLlave) return <Puerta error={error} entrar={(l) => { guardarLlave(l); void hacer('Abriendo', () => cargar()); }} />;
  const puede = inicio?.rol === 'operador';
  const crear = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const publicos = String(f.get('publicos')).split('\n').map((x) => x.trim()).filter(Boolean);
    void hacer('Creando el caso', async () => {
      const c = await pedir<Caso>('casos', { nombre: f.get('nombre'), activo: f.get('activo') === 'on', autoriza: f.get('autoriza'), publicos: publicos.length ? publicos : null });
      await cargar(c.id);
      setPestana('Evidencias');
    });
  };
  const subir = (archivos: File[]) => void hacer('Leyendo las evidencias', async () => {
    for (const a of archivos) await pedir(`casos/${datos!.caso.id}/evidencias?nombre=${encodeURIComponent(a.name)}`, a);
    await abrir(datos!.caso.id);
  });
  const experimentar = (escenario: string) => void hacer('Repitiendo el incidente en celdas nuevas', async () => {
    await pedir(`casos/${datos!.caso.id}/experimentos`, { escenario });
    await abrir(datos!.caso.id);
  });

  return (
    <div className="marco">
      <nav aria-label="Casos">
        <h1><img src="/icono.svg" alt="" width="28" height="28" />Ark Secure Core</h1>
        {puede && <button onClick={() => setCreando(true)}>Nuevo caso</button>}
        {puede && <button className="suave" disabled={!!ocupado}
          onClick={() => void hacer('Provocando un incidente en el laboratorio', async () => { await cargar((await pedir<Caso>('demostracion', {})).id); setPestana('Investigación'); })}>
          Crear caso de demostración</button>}
        <ul>{inicio?.casos.map((c) => (
          <li key={c.id}><button aria-current={!creando && c.id === datos?.caso.id} onClick={() => void hacer('Abriendo', () => abrir(c.id))}>
            {c.nombre}<small>{fecha(c.creado)}</small></button></li>))}</ul>
      </nav>
      <main>
        <div className="avisos" aria-live="polite">{ocupado && <p className="ocupado">{ocupado}…</p>}{error && <p className="error">{error}</p>}</div>
        {creando ? (
          <form className="nuevo" onSubmit={crear}>
            <h2>Nuevo caso</h2>
            <label>Nombre<input name="nombre" required maxLength={200} autoFocus /></label>
            <label>Rutas públicas, una por línea<textarea name="publicos" rows={3} placeholder="/api/documentos/3" /></label>
            <label className="casilla"><input type="checkbox" name="activo" />Permitir experimentos en el laboratorio</label>
            <label>Quién lo autoriza<input name="autoriza" maxLength={200} /></label>
            <button>Crear caso</button>
          </form>
        ) : !datos ? (!ocupado && <div className="vacio"><h2>Todavía no hay casos</h2><p>Crea el caso de demostración: provoca un fallo real en el laboratorio y lo investiga en unos segundos.</p></div>) : (
          <>
            <header>
              <h2>{datos.caso.nombre}</h2>
              <p>{resumen(datos)} {datos.caso.alcance.activo ? `Autoriza: ${datos.caso.alcance.autoriza}.` : 'Caso pasivo: solo observa.'}</p>
              <div role="tablist">{PESTANAS.map((p) => <button key={p} role="tab" aria-selected={p === pestana} onClick={() => setPestana(p)}>{p}</button>)}</div>
            </header>
            {pestana === 'Investigación' && (datos.eventos.length ? <>
              {datos.hallazgos.length > 1 && <ul className="hallazgos">{datos.hallazgos.map((h) => (
                <li key={h.id}><button aria-pressed={h.id === elegido} onClick={() => setElegido(h.id)}>{h.titulo} <Estado valor={h.estado} /></button></li>))}</ul>}
              <Grafo datos={datos} elegido={elegido} elegir={setElegido} />
              <Detalle datos={datos} elegido={elegido} elegir={setElegido} />
              <Faltantes datos={datos} />
            </> : <div className="vacio"><h2>Este caso no tiene evidencias</h2><p>Añádelas en la pestaña Evidencias: un HAR del navegador, el registro de la aplicación, un PCAP o audit.log.</p></div>)}
            {pestana === 'Experimentos' && <>
              {puede && datos.caso.alcance.activo && <div className="lanzar"><p>Repetir un escenario del laboratorio:</p>
                {inicio?.escenarios.map((e) => <button key={e.id} className="suave" disabled={!!ocupado} title={e.pregunta} onClick={() => experimentar(e.id)}>{e.titulo}</button>)}</div>}
              {datos.experimentos.length ? [...datos.experimentos].reverse().map((x, i) => <Prueba key={i} x={x} />)
                : <p>{datos.caso.alcance.activo ? 'Todavía no hay experimentos.' : 'Este caso es pasivo. Para experimentar, crea uno que lo permita.'}</p>}
            </>}
            {pestana === 'Identidades' && <Identidades datos={datos} />}
            {pestana === 'Evidencias' && <Evidencias datos={datos} tipos={inicio?.tipos ?? {}} subir={puede ? subir : undefined} />}
            {pestana === 'Informe' && <Informe key={datos.bitacora.length} caso={datos.caso.id} />}
          </>
        )}
      </main>
    </div>
  );
}

function resumen(d: Completo): string {
  const firmes = d.hallazgos.filter((h) => h.estado.startsWith('confirmado')).length, resto = d.hallazgos.length - firmes;
  const partes = [firmes && `${firmes} ${firmes === 1 ? 'fallo confirmado' : 'fallos confirmados'} en laboratorio`, resto && `${resto} por confirmar`].filter(Boolean);
  return `${partes.join(' y ') || 'Ningún hallazgo'}, a partir de ${d.eventos.length} eventos de ${d.evidencias.length} evidencias.`;
}

const Faltantes = ({ datos }: { datos: Completo }) => datos.faltantes.length > 0 && (
  <section className="faltantes"><h2>Lo que este caso no puede responder</h2>
    <ul>{datos.faltantes.map((f) => <li key={f.tema}><b>{f.tema}.</b> {f.efecto} {f.remedio}</li>)}</ul></section>
);

const Puerta = ({ error, entrar }: { error: string; entrar: (llave: string) => void }) => (
  <form className="puerta" onSubmit={(e) => { e.preventDefault(); entrar(String(new FormData(e.currentTarget).get('llave'))); }}>
    <h1>Ark Secure Core</h1><p>Abre la dirección completa que muestra la terminal, o pega aquí la llave.</p>
    <label>Llave<input name="llave" type="password" required autoFocus autoComplete="off" /></label><button>Entrar</button>
    {error && <p className="error" role="alert">{error}</p>}
  </form>
);
