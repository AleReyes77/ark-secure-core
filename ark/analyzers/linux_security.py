"""Revisa la fotografía de Linux: cuentas, grupos, sudo, SSH y programas con permisos especiales."""
from ark.core.event_model import Evento, Hallazgo

# Pertenecer a estos grupos equivale a ser root, aunque el nombre no lo diga.
GRUPOS_ROOT = {
    "docker": "puede crear un contenedor que monte todo el disco", "lxd": "puede crear un contenedor con privilegios",
    "disk": "puede leer y escribir el disco directamente", "shadow": "puede leer las contraseñas cifradas",
}
# Con permiso SUID, estos programas permiten abrir una consola o escribir archivos como root.
SUID_PELIGROSOS = {"bash", "sh", "dash", "find", "vim", "vi", "nano", "python3", "perl", "ruby", "node", "cp", "mv",
                   "tar", "env", "awk", "sed", "less", "more", "nmap", "tee", "dd", "rsync", "docker", "gdb", "php"}
SSH = {"permitrootlogin": ("yes", "Se puede entrar por SSH directamente como root.", "Usar PermitRootLogin no."),
       "passwordauthentication": ("yes", "SSH acepta contraseñas, que se pueden adivinar.", "Usar llaves y PasswordAuthentication no."),
       "permitemptypasswords": ("yes", "SSH acepta cuentas sin contraseña.", "Usar PermitEmptyPasswords no.")}


def rutas_a_root(foto: dict) -> list[dict]:
    """Quién puede llegar a ser root y por qué camino."""
    rutas = [{"quien": c["nombre"], "via": "uid 0", "porque": "su número de usuario es el de root"}
             for c in foto["cuentas"] if c["uid"] == 0 and c["nombre"] != "root"]
    for g in foto["grupos"]:
        if g["nombre"] in GRUPOS_ROOT:
            rutas += [{"quien": m, "via": f"grupo {g['nombre']}", "porque": GRUPOS_ROOT[g["nombre"]]} for m in g["miembros"]]
    for linea in foto["sudo"] or []:
        if "NOPASSWD" in linea and not linea.startswith("Defaults"):
            rutas.append({"quien": linea.split()[0], "via": "sudo", "porque": f"no pide contraseña: {linea}"})
    for s in foto["suid"]:
        if s["uid"] == 0 and s["ruta"].rsplit("/", 1)[-1].split(".")[0] in SUID_PELIGROSOS:
            rutas.append({"quien": "cualquier cuenta", "via": s["ruta"], "porque": "se ejecuta como root y permite salir a una consola"})
    return rutas


def analizar(orden: list[Evento], alcance: dict) -> list[Hallazgo]:
    hallazgos = []
    for e in (x for x in orden if x.tipo == "sistema.foto"):
        foto = {"sudo": None, "ssh": None, "suid": [], "carpetas_abiertas": [], "cuentas": [], "grupos": [], **e.datos}
        sin_leer = [f"No se pudo leer {n}." for n, clave in (("/etc/sudoers", "sudo"), ("sshd_config", "ssh")) if foto[clave] is None]

        def anotar(regla: str, titulo: str, clave: str, explicacion: str, remedio: str, e=e, sin_leer=sin_leer) -> None:
            hallazgos.append(Hallazgo(regla, titulo, clave, [e.id], explicacion, remedio, "observado", sin_leer))

        for r in rutas_a_root(foto):
            anotar("ruta-a-root", f"{r['quien']} puede llegar a root por {r['via']}", f"{r['quien']}|{r['via']}",
                   f"{r['quien']} {r['porque']}." if r["via"].startswith("grupo") else f"{r['via']}: {r['porque']}.",
                   "Quitar ese permiso si no es imprescindible y dejar constancia de quién lo necesita.")
        for linea in foto["ssh"] or []:
            opcion, _, valor = linea.partition(" ")
            mala = SSH.get(opcion.lower())
            if mala and valor.strip().lower() == mala[0]:
                anotar("ssh-debil", f"SSH permite {opcion}", opcion, mala[1], mala[2])
        for carpeta in foto["carpetas_abiertas"]:
            anotar("carpeta-abierta", f"Cualquiera puede escribir en {carpeta}", carpeta,
                   "Una cuenta sin privilegios podría cambiar un programa que otros ejecutan.", f"Ejecutar chmod o-w {carpeta}.")
    return hallazgos
