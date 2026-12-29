// Formas de los datos que entrega el servidor y una sola función para pedirlos.
export type Nivel = 0 | 1 | 2 | 3 | 4;
export interface Evento {
  id: string; ts: number; capa: string; tipo: string; resumen: string;
  evidencia: string; posicion: string; precision: number; datos: Record<string, unknown>;
}
export interface Relacion { origen: string; destino: string; regla: string; nivel: Nivel; porque: string }
export interface Hallazgo {
  id: string; regla: string; titulo: string; estado: string; eventos: string[];
  explicacion: string; recomendacion: string; faltante: string[]; cadena: Record<string, number>;
}
export interface Intervencion { id: string; paso: string | null; texto: string; rival: string; aciertos: number; total: number; p: number; veredicto: string }
export interface Experimento {
  escenario: string; titulo: string; pregunta: string; regla: string; estado: string; veces: number;
  pasos: { id: string; texto: string }[]; minima: string[]; intervenciones: Intervencion[];
  base: { aciertos: number; total: number }; aislamiento: string; celdas: number; segundos: number; estado_inicial: string;
  correccion: { elimina: boolean; conserva: boolean | null; fallas: string[]; comprobados: number } | null;
}
export interface Caso { id: string; nombre: string; creado: number; alcance: { activo: boolean; autoriza: string; publicos: string[] | null } }
export interface Evidencia { huella: string; nombre: string; tipo: string; origen: string; tamano: number; recibida: number }
export interface Registro { n: number; ts: number; actor: string; accion: string; detalle: Record<string, unknown>; huella: string }
export interface Persona { rol: string; recursos: string[]; historia: { ts: number; antes: string; despues: string; por: string }[] }
export interface Sesion { usuario: string; rol: string; desde: number; hasta: number | null; peticiones: number; estado: string }
export interface Completo {
  caso: Caso; evidencias: Evidencia[]; eventos: Evento[]; relaciones: Relacion[]; hallazgos: Hallazgo[];
  experimentos: Experimento[]; faltantes: { tema: string; efecto: string; remedio: string }[]; bitacora: Registro[];
  identidades: { personas: Record<string, Persona>; sesiones: Record<string, Sesion> };
}
export interface Inicio { rol: string; casos: Caso[]; tipos: Record<string, string>; escenarios: { id: string; titulo: string; pregunta: string }[] }
export interface Integridad { integra: boolean; alteradas: string[]; cadena_rota: number | null; registros: number; sello: string }

export const NIVELES: Record<Nivel, string> = {
  4: 'Demostrada', 3: 'Mecanismo registrado', 2: 'Dato compartido', 1: 'Solo cercanía', 0: 'Refutada',
};

// La llave llega en la dirección, después de «#». Se guarda solo en esta pestaña y se borra de la vista.
const enDireccion = new URLSearchParams(location.hash.slice(1)).get('llave');
if (enDireccion) {
  sessionStorage.setItem('llave', enDireccion);
  history.replaceState(null, '', location.pathname);
}
export const guardarLlave = (llave: string) => sessionStorage.setItem('llave', llave.trim());

export class ErrorDeApi extends Error {
  constructor(readonly codigo: number, mensaje: string) { super(mensaje); }
}

export async function pedir<T>(ruta: string, cuerpo?: object | Blob, comoTexto = false): Promise<T> {
  const r = await fetch(`/api/${ruta}`, {
    method: cuerpo ? 'POST' : 'GET',
    headers: {
      Authorization: `Bearer ${sessionStorage.getItem('llave') ?? ''}`,
      ...(cuerpo && !(cuerpo instanceof Blob) ? { 'Content-Type': 'application/json' } : {}),
    },
    body: cuerpo instanceof Blob ? cuerpo : cuerpo && JSON.stringify(cuerpo),
  });
  if (!r.ok) {
    const { detail } = await r.json().catch(() => ({ detail: 'El servidor no respondió.' }));
    throw new ErrorDeApi(r.status, typeof detail === 'string' ? detail : 'Revisa los datos del formulario.');
  }
  return (comoTexto ? r.text() : r.json()) as Promise<T>;
}

export const hora = (ts: number) => new Date(ts * 1000).toLocaleTimeString('es', { hour12: false }) + '.' + String(Math.floor((ts * 1000) % 1000)).padStart(3, '0');
export const fecha = (ts: number) => new Date(ts * 1000).toLocaleString('es', { dateStyle: 'medium', timeStyle: 'short' });
