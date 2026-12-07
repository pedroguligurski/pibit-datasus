import os
import tempfile


DEFAULT_NAS_MOUNT = (
    os.path.join(os.path.expanduser("~"), "DATASUS_NAS")
    if os.name == "nt"
    else "/home/pedro/DATASUS_NAS"
)
DEFAULT_DATASUS_ROOT = os.path.join(DEFAULT_NAS_MOUNT, "DATASUS")


def get_nas_mount():
    return os.environ.get("DATASUS_MOUNT", DEFAULT_NAS_MOUNT)


def get_data_root():
    return os.environ.get("DATASUS_ROOT", DEFAULT_DATASUS_ROOT)


def validate_nas_mount():
    configured_mount = get_nas_mount()
    configured_root = get_data_root()

    if not os.path.isabs(configured_mount) or not os.path.isabs(configured_root):
        raise ValueError("DATASUS_MOUNT e DATASUS_ROOT devem ser caminhos absolutos.")

    mount_path = os.path.realpath(configured_mount)
    data_root = os.path.realpath(configured_root)

    try:
        inside_mount = os.path.commonpath([mount_path, data_root]) == mount_path
    except ValueError:
        inside_mount = False

    if not inside_mount:
        raise RuntimeError(
            "DATASUS_ROOT precisa estar dentro de DATASUS_MOUNT; "
            "isso evita gravar dados fora do NAS."
        )

    if not os.path.ismount(mount_path):
        raise RuntimeError(
            "O NAS não está montado em {!r}. Monte-o como leitura e escrita "
            "antes de executar operações de dados.".format(mount_path)
        )

    return data_root


def validate_nas_writable():
    data_root = validate_nas_mount()

    if not os.path.isdir(data_root):
        raise FileNotFoundError(
            "A raiz de dados {!r} não existe no NAS.".format(data_root)
        )

    descriptor, test_path = tempfile.mkstemp(
        prefix=".datasus-write-test-", dir=data_root
    )
    try:
        os.close(descriptor)
        os.remove(test_path)
    except OSError as error:
        raise OSError(
            "Não foi possível criar e remover um arquivo de teste em {!r}; "
            "confirme que o NAS está montado com permissão de escrita. "
            "Arquivo de teste: {!r}".format(data_root, test_path)
        ) from error

    return data_root


def layer_path(layer, *parts, create=False):
    root = validate_nas_mount()
    path = os.path.join(root, layer, *parts)

    if create:
        os.makedirs(path, exist_ok=True)

    return path
