import os
from rich.console import Console

from ui import selecionar_multiplos
from ui import menu_principal
from ui import menu_continuar

from datasus import DataSUSCollector
from conversor import DataConversor
from config import validate_nas_mount

# Inicializa o console do Rich para impressões coloridas e painéis
console = Console()

class Menu:
    def __init__(self):
        self.collector = DataSUSCollector()
        self.conversor = DataConversor()

    # ------------------------------------------------------------------
    # Utilitário de seleção de arquivos (agora com Checkbox)
    # ------------------------------------------------------------------
    def _selecionar_arquivos(self, diretorio, extensao, rotulo):

        if not os.path.isdir(diretorio):
            print("Diretório inexistente.")
            return []

        arquivos = []
        for root, _, filenames in os.walk(diretorio):
            arquivos.extend(
                os.path.relpath(os.path.join(root, filename), diretorio)
                for filename in filenames
                if filename.lower().endswith(extensao)
            )
        arquivos.sort()

        if not arquivos:
            print("Nenhum arquivo encontrado.")
            return []

        return selecionar_multiplos(
            arquivos,
            f"Selecione os {rotulo}:"
        )

    # ------------------------------------------------------------------
    # Sub-menu de continuação (aparece após cada etapa)
    # ------------------------------------------------------------------
    def _perguntar_proxima_etapa(self, opcoes):

        nomes = [x[0] for x in opcoes]

        escolha = menu_continuar(nomes)

        if escolha == "⬅ Voltar ao menu principal":
            return

        for nome, callback in opcoes:
            if nome == escolha:
                callback()
                return

    # ------------------------------------------------------------------
    # Fluxos principais
    # ------------------------------------------------------------------
    def _fluxo_download(self):
        arquivos_baixados = self.collector.get_files()

        if not arquivos_baixados:
            console.print("\n[bold yellow]Nenhum arquivo novo foi baixado.[/bold yellow]")
            input("\nPressione Enter para voltar ao menu...")
            return

        self._perguntar_proxima_etapa([
            ("Converter agora os arquivos baixados", lambda: self._fluxo_conversao(arquivos_baixados)),
        ])

    def _fluxo_conversao(self, arquivos=None):
        if arquivos is None:
            validate_nas_mount()
            arquivos = self._selecionar_arquivos(
                self.conversor.RAW_DIR, ".dbc", "arquivos .dbc"
            )
            if not arquivos:
                return

        convertidos = self.conversor.convert_files(arquivos)

        if not convertidos:
            input("\nPressione Enter para voltar ao menu...")
            return

        # Coloca a pausa aqui para você ver o resultado da conversão se não quiser limpar direto
        self._perguntar_proxima_etapa([
            ("Limpar agora os arquivos convertidos", lambda: self._fluxo_limpeza(convertidos)),
        ])

    def _fluxo_limpeza(self, arquivos=None):
        if arquivos is None:
            validate_nas_mount()
            arquivos = self._selecionar_arquivos(
                self.conversor.PROCESSED_DIR, ".csv", "arquivos .csv"
            )
            if not arquivos:
                return

        self.conversor.limpar_arquivos(arquivos)
        console.print("\n[bold green]Processo de limpeza finalizado![/bold green]")
        input("\nPressione Enter para voltar ao menu principal...")

    def _fluxo_consulta_parquet(self):
        validate_nas_mount()
        arquivos = self._selecionar_arquivos(
            self.conversor.DATA_ROOT, ".parquet", "arquivos Parquet"
        )
        if not arquivos:
            return

        for arquivo in arquivos:
            caminho = os.path.join(self.conversor.DATA_ROOT, arquivo)
            amostra = self.conversor.consultar_parquet(caminho)
            console.print(f"\n[bold]Amostra de {arquivo}[/bold]")
            console.print(amostra.to_string(index=False))
        input("\nPressione Enter para voltar ao menu principal...")
    # ------------------------------------------------------------------
    # Menu principal
    # ------------------------------------------------------------------
    def executar(self):

        while True:

            escolha = menu_principal()

            if escolha is None:
                break

            if escolha.startswith("📥"):
                self._fluxo_download()

            elif escolha.startswith("🔄"):
                self._fluxo_conversao()

            elif escolha.startswith("🧹"):
                self._fluxo_limpeza()

            elif escolha.startswith("🔎"):
                self._fluxo_consulta_parquet()

            elif escolha.startswith("🚪"):
                break


if __name__ == "__main__":
    Menu().executar()