# ETL DataSUS

Aplicação de terminal para baixar microdados do DATASUS, converter DBC para
CSV e Parquet, e consultar arquivos Parquet diretamente no NAS com DuckDB.

## Requisitos e instalação

É necessário Python, acesso ao FTP do DATASUS para downloads e acesso de
leitura e escrita ao NAS. As dependências estão em `requirements.txt`.
Execute a instalação no ambiente virtual do projeto:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

No Windows, a criação e ativação do ambiente pode ser feita com
`python -m venv venv` e `.\venv\Scripts\Activate.ps1`.

## Configuração do NAS

No Linux, por padrão, o diretório de montagem esperado é
`/home/pedro/DATASUS_NAS` e a raiz dos dados é
`/home/pedro/DATASUS_NAS/DATASUS`. No Windows, o padrão é
`%USERPROFILE%\DATASUS_NAS` e a raiz é sua subpasta `DATASUS`. Se o NAS estiver
mapeado em outra unidade ou caminho, configure `DATASUS_MOUNT` e
`DATASUS_ROOT` com caminhos absolutos. Em ambos os sistemas, `DATASUS_ROOT`
deve ficar dentro de `DATASUS_MOUNT`, e o caminho de montagem precisa
corresponder a um NAS realmente montado.

Antes de executar downloads ou conversões, monte o NAS com permissão de
leitura e escrita e confirme essa permissão no próprio servidor. O programa
verifica o ponto de montagem e testa a criação e remoção de um arquivo
temporário na raiz antes de baixar ou processar dados; não coloque credenciais
no código, no Git ou em arquivos versionados.

Exemplo no Linux:

```bash
export DATASUS_MOUNT=/home/pedro/DATASUS_NAS
export DATASUS_ROOT=/home/pedro/DATASUS_NAS/DATASUS
python src/main.py
```

Exemplo no Windows PowerShell, supondo que o NAS esteja mapeado como `Z:`:

```powershell
$env:DATASUS_MOUNT = "Z:\"
$env:DATASUS_ROOT = "Z:\DATASUS"
python src\main.py
```

Também é possível usar o caminho UNC do compartilhamento, por exemplo
`\\servidor\compartilhamento`, em `DATASUS_MOUNT`. O Windows precisa estar
conectado ao NAS com permissão de leitura e escrita antes de executar o
programa.

## Fluxo de dados

Os arquivos mantêm o sistema e a região em diretórios separados:

```text
DATASUS/
  raw/{SIM|SIH}/{UF|BR}/             # DBC originais
  processed/{SIM|SIH}/{UF|BR}/       # CSV e Parquet sem limpeza
  curated/{SIM|SIH}/{UF|BR}/         # CSV e Parquet filtrados
```

No menu de terminal:

1. **Baixar** solicita SIM ou SIH, região e período (`AAAAMM`). O SIM é
   filtrado por ano; o SIH, por ano e mês. São reportados e encaminhados para
   conversão somente os arquivos efetivamente baixados.
2. **Converter** grava CSV e Parquet brutos em `processed`, mantendo os DBCs
   em `raw`. Se apenas um dos formatos de saída estiver faltando, a conversão
   cria o formato ausente sem reprocessar etapas já concluídas. DBFs
   intermediários são removidos mesmo quando a conversão falha.
3. **Limpar** aplica as colunas configuradas em `colunas_desejadas.txt` e a
   opção interativa de remoção de nulos. O resultado vai para `curated`; os
   arquivos de `processed` não são alterados.
4. **Consultar Parquet** executa uma consulta DuckDB limitada a cinco linhas
   sobre o arquivo escolhido, diretamente no NAS.

Quando não há colunas válidas configuradas, todas as colunas são mantidas.
Com remoção de nulos ativada, linhas incompletas são descartadas nas colunas
selecionadas; sem colunas selecionadas, somente linhas totalmente vazias são
removidas.

Comece validando o fluxo com um único DBC e confira os arquivos de saída antes
de processar grandes volumes. Configure `DATASUS_ROOT` em uma área de teste
montada se não quiser gravar na raiz padrão.
