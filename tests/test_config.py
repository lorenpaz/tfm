from pathlib import Path

from config import get_secret


def test_get_secret_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAVE_PRUEBA", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("# comentario\nOTRA=1\nCLAVE_PRUEBA = \"abc.def=\"\n", encoding="utf-8")
    assert get_secret("CLAVE_PRUEBA", env_file) == "abc.def="


def test_environment_variable_takes_precedence(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("CLAVE_PRUEBA=del_fichero\n", encoding="utf-8")
    monkeypatch.setenv("CLAVE_PRUEBA", "del_entorno")
    assert get_secret("CLAVE_PRUEBA", env_file) == "del_entorno"


def test_missing_secret_returns_empty(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAVE_PRUEBA", raising=False)
    assert get_secret("CLAVE_PRUEBA", tmp_path / "no_existe.env") == ""


def _external_raw(tmp_path, monkeypatch):
    """Proyecto con raw/ en una carpeta externa (almacen_local), como en el equipo real."""
    import config

    project, outside = tmp_path / "proyecto", tmp_path / "fuera" / "raw"
    project.mkdir()
    cfg = {"rutas": {"raw": "data/raw", "fases": "data/fases"}, "almacen_local": {"raw": str(outside)}}
    monkeypatch.setattr(config, "PROJECT_ROOT", project)
    monkeypatch.setattr(config, "load_config", lambda: cfg)
    return config, project, outside


def test_path_uses_local_storage(tmp_path, monkeypatch):
    config, project, outside = _external_raw(tmp_path, monkeypatch)
    assert config.path("raw") == outside
    assert config.path("fases") == project / "data" / "fases"


def test_relative_and_absolute_use_logical_path(tmp_path, monkeypatch):
    # Las fases guardan la ruta lógica del proyecto aunque la imagen esté fuera de OneDrive
    config, project, outside = _external_raw(tmp_path, monkeypatch)
    image = outside / "21547" / "20261026T120000Z.jpg"
    assert config.relative(image) == "data/raw/21547/20261026T120000Z.jpg"
    assert config.absolute("data/raw/21547/20261026T120000Z.jpg") == image
    assert config.relative(project / "data" / "fases" / "frames.parquet") == "data/fases/frames.parquet"
    assert config.absolute("data/fases/frames.parquet") == project / "data" / "fases" / "frames.parquet"


def test_path_expands_home(tmp_path, monkeypatch):
    import config

    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(config, "load_config", lambda: {"rutas": {"raw": "data/raw"},
                                                        "almacen_local": {"raw": "~/tfm-datos/raw"}})
    assert config.path("raw") == tmp_path / "tfm-datos" / "raw"


def test_missing_drive_raises_clear_error(tmp_path, monkeypatch):
    # Disco externo desconectado: mejor un error que una carpeta raw/ vacía
    import pytest

    import config

    missing = "Q:/tfm-datos/raw" if not Path("Q:/").exists() else "Z:/tfm-datos/raw"
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "load_config", lambda: {"rutas": {"raw": "data/raw", "fases": "data/fases"},
                                                        "almacen_local": {"raw": missing}})
    with pytest.raises(FileNotFoundError, match="no está disponible"):
        config.path("raw")
    with pytest.raises(FileNotFoundError):
        config.absolute("data/raw/21547/x.jpg")
    assert config.relative(Path(missing) / "21547" / "x.jpg") == "data/raw/21547/x.jpg"
    assert config.path("fases") == tmp_path / "data" / "fases"
    assert not config.is_available("raw")


def test_is_available_requires_existing_folder(tmp_path, monkeypatch):
    # La unidad existe pero sin tfm-datos/raw (otro disco con la misma letra): no se crea nada
    config, _, outside = _external_raw(tmp_path, monkeypatch)
    assert not config.is_available("raw")
    assert not outside.exists()
    outside.mkdir(parents=True)
    assert config.is_available("raw")
