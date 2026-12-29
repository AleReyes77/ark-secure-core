import { useLayoutEffect, useRef, useState } from 'react';
import { hora, NIVELES, type Completo, type Evento, type Nivel, type Relacion } from './api';

const CARRILES = ['Navegador', 'Red', 'Servidor', 'Identidad', 'Sistema', 'Hallazgos'];
const ALTO = 62, IZQUIERDA = 92, RADIO = 10;
const ORDEN: Nivel[] = [4, 3, 2, 1, 0];

function carril(e: Evento): number {
  if (e.tipo === 'http.cliente') return 0;
  return { red: 1, web: 2, identidad: 3, sistema: 4 }[e.capa] ?? 4;
}

/** Una curva entre carriles distintos; un arco por encima cuando los dos puntos comparten carril. */
function trazo(x1: number, y1: number, x2: number, y2: number): string {
  if (y1 === y2) return `M${x1} ${y1 - RADIO}Q${(x1 + x2) / 2} ${y1 - Math.min(40, 14 + Math.abs(x2 - x1) / 8)} ${x2} ${y2 - RADIO}`;
  const s = Math.sign(y2 - y1), a = y1 + s * RADIO, b = y2 - s * (RADIO + 3), m = (a + b) / 2;
  return `M${x1} ${a}C${x1} ${m} ${x2} ${m} ${x2} ${b}`;
}

export function Grafo({ datos, elegido, elegir }: { datos: Completo; elegido: string; elegir: (id: string) => void }) {
  const marco = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(900);
  const [visibles, setVisibles] = useState<Nivel[]>([4, 3, 2, 1, 0]);
  useLayoutEffect(() => {
    const mirar = new ResizeObserver(([m]) => setAncho(m.contentRect.width));
    mirar.observe(marco.current!);
    return () => mirar.disconnect();
  }, []);

  const eventos = datos.eventos.slice(0, 400);
  const separacion = Math.max(27, (ancho - IZQUIERDA - 40) / Math.max(1, eventos.length + 1));
  const total = Math.max(ancho, IZQUIERDA + separacion * (eventos.length + 1) + 20);
  const y = (n: number) => 34 + n * ALTO;
  const lugar = new Map(eventos.map((e, i) => [e.id, [IZQUIERDA + separacion * (i + 0.6), y(carril(e))] as const]));
  datos.hallazgos.forEach((h, i) => {
    const ultimos = h.eventos.map((e) => lugar.get(e)?.[0] ?? 0);
    lugar.set(h.id, [Math.min(total - 24, Math.max(...ultimos) + separacion * (i + 0.5)), y(5)]);
  });

  const hallazgo = datos.hallazgos.find((h) => h.id === elegido);
  const cerca = new Set<string>([elegido, ...Object.keys(hallazgo?.cadena ?? {})]);
  if (!hallazgo) for (const r of datos.relaciones) {
    if (r.origen === elegido) cerca.add(r.destino);
    if (r.destino === elegido) cerca.add(r.origen);
  }
  const resalta = (r: Relacion) => hallazgo ? cerca.has(r.origen) && cerca.has(r.destino) && r.nivel > 1 : r.origen === elegido || r.destino === elegido;
  const flechas = datos.relaciones.filter((r) => visibles.includes(r.nivel) && lugar.has(r.origen) && lugar.has(r.destino));
  const tecla = (id: string) => (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); elegir(id); } };

  return (
    <figure className="grafo">
      <div className="leyenda" role="group" aria-label="Relaciones visibles, de más a menos certeza">
        {ORDEN.map((n) => (
          <label key={n}>
            <input type="checkbox" checked={visibles.includes(n)}
              onChange={() => setVisibles(visibles.includes(n) ? visibles.filter((v) => v !== n) : [...visibles, n])} />
            <svg width="34" height="10" aria-hidden="true"><path className={`flecha n${n}`} d="M1 5H33" /></svg>
            {NIVELES[n]} <b>{datos.relaciones.filter((r) => r.nivel === n).length}</b>
          </label>
        ))}
      </div>
      <div ref={marco} className="lienzo">
        <svg width={total} height={y(5) + 40} role="group" aria-label="Eventos en orden de ocurrencia y sus relaciones">
          {CARRILES.map((c, i) => (
            <g key={c}><path className="carril" d={`M${IZQUIERDA} ${y(i)}H${total}`} /><text className="rotulo" x="0" y={y(i) + 4}>{c}</text></g>
          ))}
          {flechas.map((r) => {
            const a = lugar.get(r.origen)!, b = lugar.get(r.destino)!;
            return <path key={r.origen + r.destino + r.regla} d={trazo(...a, ...b)} className={`flecha n${r.nivel} ${resalta(r) ? '' : 'lejos'}`} />;
          })}
          {eventos.map((e) => {
            const [cx, cy] = lugar.get(e.id)!, paso = /^ark-\D*(\d+)$/.exec(String(e.datos.peticion ?? ''))?.[1];
            return (
              <g key={e.id} role="button" tabIndex={0} aria-label={`${hora(e.ts)} ${e.resumen}`} aria-pressed={e.id === elegido}
                className={`punto ${cerca.has(e.id) ? '' : 'lejos'}`} onClick={() => elegir(e.id)} onKeyDown={tecla(e.id)}>
                <title>{`${hora(e.ts)}  ${e.resumen}`}</title>
                <circle cx={cx} cy={cy} r={RADIO} /><text x={cx} y={cy + 4}>{paso}</text>
              </g>
            );
          })}
          {datos.hallazgos.map((h) => {
            const [cx, cy] = lugar.get(h.id)!;
            return (
              <g key={h.id} role="button" tabIndex={0} aria-label={`Hallazgo: ${h.titulo}`} aria-pressed={h.id === elegido}
                className="hallazgo" onClick={() => elegir(h.id)} onKeyDown={tecla(h.id)}>
                <title>{h.titulo}</title>
                <path d={`M${cx} ${cy - 13}l13 13l-13 13l-13 -13z`} />
                <text x={cx - 20} y={cy + 5} textAnchor="end">{h.titulo}</text>
              </g>
            );
          })}
        </svg>
      </div>
      <figcaption>De izquierda a derecha, en orden de ocurrencia. El número indica el paso de la prueba. Pulsa un punto para ver su origen.</figcaption>
    </figure>
  );
}
