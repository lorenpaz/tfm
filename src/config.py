"""
Carga de config.yaml, claves privadas (.env) y resolución de rutas del proyecto

TFM - Máster en Inteligencia Artificial
Autor: Lorenzo Jose de la Paz Suarez
"""

import os

from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "config.yaml"
ENV_FILE = PROJECT_ROOT / ".env"


def get_secret(name, env_file=ENV_FILE):
    """Clave privada (p. ej. AEMET_API_KEY): variable de entorno o, si no existe, el fichero .env.
    El .env de la raíz del proyecto está excluido de git (ver .env.example).
    Devuelve "" si no se encuentra.
    """
    if os.environ.get(name):
        return os.environ[name]

    env_file = Path(env_file)
    if not env_file.exists():
        return ""

    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() == name:
            return value.strip().strip("\"'")
    return ""


@lru_cache(maxsize=1)
def load_config():
    import yaml

    return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))


def _local_storage():
    """[(clave, ruta lógica, ruta real)] de las carpetas de `almacen_local` (fuera de OneDrive)."""
    cfg = load_config()
    return [(key, Path(cfg["rutas"][key]), Path(os.path.abspath(os.path.expanduser(real))))
            for key, real in (cfg.get("almacen_local") or {}).items()]


def _check_available(key, real):
    """Error claro si la unidad de una carpeta de `almacen_local` no está conectada (disco externo).

    Sin esta comprobación, un disco desconectado se vería como una carpeta vacía: 02a guardaría
    una fase frames vacía y la captura fallaría cámara a cámara.
    """
    if not Path(real.anchor).exists():
        raise FileNotFoundError(
            f"almacen_local.{key} apunta a {real}, pero la unidad {real.anchor} no está disponible. "
            "Conecta el disco o cambia almacen_local en config.yaml.")
    return real


def path(key):
    """Ruta absoluta de una entrada de `rutas` en config.yaml (p. ej. path("raw")).

    Si la entrada está en `almacen_local`, devuelve su ubicación real fuera del proyecto
    (y falla si su unidad no está conectada).
    """
    for name, _, real in _local_storage():
        if name == key:
            return _check_available(key, real)
    return PROJECT_ROOT / load_config()["rutas"][key]


def is_available(key):
    """True si la carpeta de `rutas` ya existe en su ubicación real (sin crearla).

    El servicio de captura la usa para escribir solo en el disco externo correcto: si el disco
    no está conectado, o la letra D: la tiene otro disco sin `tfm-datos/raw`, devuelve False y
    la captura se pausa, en lugar de crear raw/ en otro sitio.
    """
    try:
        return path(key).is_dir()
    except FileNotFoundError:
        return False


def relative(p):
    """Ruta lógica, relativa a la raíz del proyecto y en formato POSIX (la que se guarda en las fases).

    Una ruta dentro de una carpeta de `almacen_local` se expresa con su ruta lógica de `rutas`
    (D:/tfm-datos/raw/21547/x.jpg -> data/malaga/raw/21547/x.jpg), así las fases no
    dependen de dónde estén guardadas las imágenes. Usa abspath y no resolve(), que seguiría
    enlaces y sacaría la ruta fuera del proyecto.
    """
    p = Path(os.path.abspath(p))
    for _, logical, real in _local_storage():
        try:
            return (logical / p.relative_to(real)).as_posix()
        except ValueError:
            pass
    return p.relative_to(PROJECT_ROOT).as_posix()


def absolute(relative_path):
    """Ruta real en disco de una ruta lógica guardada en las fases (inversa de relative())."""
    rel = Path(relative_path)
    for key, logical, real in _local_storage():
        try:
            inside = rel.relative_to(logical)
        except ValueError:
            continue
        return _check_available(key, real) / inside
    return PROJECT_ROOT / rel
