import os
import pandas as pd
from dbctodbf import DBCDecompress
from dbfread import DBF

import duckdb

from config import (
    get_data_root,
    layer_path,
    validate_nas_mount,
    validate_nas_writable,
)


class DataConversor:

    def __init__(self):
        self.DATA_ROOT = get_data_root()
        self.RAW_DIR = os.path.join(self.DATA_ROOT, "raw")
        self.PROCESSED_DIR = os.path.join(self.DATA_ROOT, "processed")
        self.CURATED_DIR = os.path.join(self.DATA_ROOT, "curated")
        self.dbc = DBCDecompress()
        self.remover_nulos = True  # valor padrão, perguntado em limpar_arquivos

    def _carregar_colunas_desejadas(self):
        caminho_config = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__), "..", "colunas_desejadas.txt"
            )
        )

        colunas = []
        if os.path.exists(caminho_config):
            with open(caminho_config, "r", encoding="utf-8") as f:
                for linha in f:
                    linha = linha.strip()
                    if linha and not linha.startswith("#"):
                        colunas.append(linha)
        return colunas

    def _perguntar_remover_nulos(self):
        print("\n" + "=" * 64)
        print("--------------  Remoção de linhas com valores nulos  --------------")
        print("=" * 64)
        print("1. Sim, remover linhas com valores nulos/vazios")
        print("2. Não, manter todas as linhas (nulos ficam como NaN/vazio)")

        while True:
            choice = input("\nDigite o número correspondente (1 ou 2): ").strip()
            if choice == "1":
                self.remover_nulos = True
                print("-> Remoção de nulos ATIVADA.")
                return
            elif choice == "2":
                self.remover_nulos = False
                print("-> Remoção de nulos DESATIVADA. Linhas com nulos serão mantidas.")
                return
            print("Opção inválida. Escolha 1 ou 2.")

    def limpar_e_filtrar(self, df):
        """
        Aplica a lógica de filtragem de colunas e limpeza de registros de forma segura.
        """
        colunas_desejadas = self._carregar_colunas_desejadas()
        usando_filtro_colunas = False
        colunas_existentes = []

        if colunas_desejadas:
            colunas_existentes = [col for col in colunas_desejadas if col in df.columns]
            colunas_nao_encontradas = set(colunas_desejadas) - set(colunas_existentes)

            if colunas_nao_encontradas:
                print(f"   ⚠️ Algumas colunas solicitadas não existem neste arquivo: {list(colunas_nao_encontradas)}")

            if colunas_existentes:
                df = df[colunas_existentes]
                usando_filtro_colunas = True
                print(f"   ➔ Mantidas {len(colunas_existentes)} colunas selecionadas.")
            else:
                print("   ⚠️ Nenhuma das colunas listadas foi encontrada no arquivo. Mantendo todas por segurança.")
        else:
            print("   ℹ Nenhuma coluna especificada em 'colunas_desejadas.txt'. Mantendo todas as colunas originais.")

        total_inicial = len(df)

        for col in df.select_dtypes(include=['object', 'str']).columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace(r'^\s*$', pd.NA, regex=True)

        if self.remover_nulos:
            if usando_filtro_colunas:
                df = df.dropna(subset=colunas_existentes, how='any')
            else:
                df = df.dropna(how='all')
        else:
            print("   ℹ Remoção de nulos desativada. Linhas com valores vazios serão mantidas.")

        total_final = len(df)
        removidos = total_inicial - total_final
        if removidos > 0:
            print(f"   ➔ Limpeza: {removidos} linhas vazias ou inválidas foram removidas ({total_final} restantes).")
        else:
            print(f"   ➔ Limpeza: Nenhuma linha foi removida ({total_final} registros mantidos).")

        return df

    def convert_files(self, file_list=None):
        """Converte DBCs para CSV e Parquet brutos na camada processed."""
        raw_root = validate_nas_writable()
        raw_dir = os.path.join(raw_root, "raw")
        if file_list is None:
            arquivos_para_processar = []
            for root, _, files in os.walk(raw_dir):
                arquivos_para_processar.extend(
                    os.path.join(root, name)
                    for name in files
                    if name.lower().endswith(".dbc")
                )
        else:
            arquivos_para_processar = [
                path if os.path.isabs(path) else os.path.join(raw_dir, path)
                for path in file_list
            ]

        if not arquivos_para_processar:
            print("Nenhum arquivo para processar.")
            return []

        print(f"\nIniciando conversão de {len(arquivos_para_processar)} arquivos...")
        convertidos = []

        for dbc_path in arquivos_para_processar:
            if not dbc_path.lower().endswith(".dbc"):
                continue

            try:
                relative_path = os.path.relpath(dbc_path, raw_dir)
                if relative_path == os.pardir or relative_path.startswith(
                    os.pardir + os.sep
                ):
                    raise ValueError("O arquivo DBC precisa estar dentro da camada raw.")

                output_dir = layer_path(
                    "processed", os.path.dirname(relative_path), create=True
                )
                basename = os.path.splitext(os.path.basename(dbc_path))[0]
                csv_path = os.path.join(output_dir, basename + ".csv")
                parquet_path = os.path.join(output_dir, basename + ".parquet")
                dbf_path = os.path.join(output_dir, basename + ".dbf")

                if os.path.exists(csv_path) and os.path.exists(parquet_path):
                    print(f"Pulando, CSV e Parquet já existem: {csv_path}")
                    convertidos.append(csv_path)
                    continue

                print(f"Processando: {dbc_path}")
                if not os.path.exists(csv_path) or not os.path.exists(parquet_path):
                    if os.path.exists(csv_path):
                        df = pd.read_csv(csv_path, low_memory=False)
                    else:
                        try:
                            self.dbc.decompressFile(dbc_path, dbf_path)
                            table = DBF(dbf_path, encoding="latin1")
                            df = pd.DataFrame(iter(table))
                            df.to_csv(csv_path, index=False)
                        finally:
                            if os.path.exists(dbf_path):
                                os.remove(dbf_path)

                    if not os.path.exists(parquet_path):
                        df.to_parquet(parquet_path, index=False)

                print(f"✔ OK: {csv_path} e {parquet_path}")
                convertidos.append(csv_path)
            except Exception as e:
                print(f"✖ Erro em {dbc_path}: {e}")

        print("Conversão concluída.")
        return convertidos

    def limpar_arquivos(self, file_list=None):
        """Grava arquivos filtrados em curated sem alterar os CSVs de processed."""
        processed_root = validate_nas_writable()
        processed_root = os.path.join(processed_root, "processed")
        if file_list is None:
            arquivos_para_processar = []
            for root, _, files in os.walk(processed_root):
                arquivos_para_processar.extend(
                    os.path.join(root, name)
                    for name in files
                    if name.lower().endswith(".csv")
                )
        else:
            arquivos_para_processar = [
                path if os.path.isabs(path) else os.path.join(processed_root, path)
                for path in file_list
            ]
        arquivos_para_processar = [
            path for path in arquivos_para_processar
            if path.lower().endswith(".csv")
        ]

        if not arquivos_para_processar:
            print("Nenhum arquivo .csv para limpar.")
            return

        self._perguntar_remover_nulos()

        print(f"\nIniciando limpeza de {len(arquivos_para_processar)} arquivos...")

        for csv_path in arquivos_para_processar:
            try:
                if not os.path.exists(csv_path):
                    print(f"✖ Arquivo não encontrado: {csv_path}")
                    continue

                relative_path = os.path.relpath(csv_path, processed_root)
                if relative_path == os.pardir or relative_path.startswith(
                    os.pardir + os.sep
                ):
                    raise ValueError(
                        "O arquivo CSV precisa estar dentro da camada processed."
                    )

                output_dir = layer_path(
                    "curated", os.path.dirname(relative_path), create=True
                )
                basename = os.path.splitext(os.path.basename(csv_path))[0]
                curated_csv = os.path.join(output_dir, basename + ".csv")
                curated_parquet = os.path.join(output_dir, basename + ".parquet")

                print(f"Limpando: {csv_path}")
                df = pd.read_csv(csv_path, low_memory=False)
                df_limpo = self.limpar_e_filtrar(df)
                df_limpo.to_csv(curated_csv, index=False)
                df_limpo.to_parquet(curated_parquet, index=False)

                print(f"✔ OK: {curated_csv} e {curated_parquet}")
            except Exception as e:
                print(f"✖ Erro em {csv_path}: {e}")

        print("Limpeza concluída.")

    def consultar_parquet(self, parquet_path):
        """Exibe uma amostra de um Parquet consultado diretamente com DuckDB."""
        validate_nas_mount()
        if not os.path.isfile(parquet_path):
            raise FileNotFoundError("Arquivo Parquet não encontrado: {}".format(parquet_path))

        with duckdb.connect(database=":memory:") as connection:
            return connection.execute(
                "SELECT * FROM read_parquet(?) LIMIT 5", [parquet_path]
            ).df()


if __name__ == "__main__":
    pass