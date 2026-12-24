# ATTOrganizeIt 2.0

Organizador offline de arquivos em Python, de Anderson Tagata. A versão 2 mantém a entrada por argumentos da série 1.3 e acrescenta perfis YAML, simulação e histórico JSONL.

## Primeiro uso no Mac

Execute na raiz do repositório com Python 3.10 ou superior. Se já tiver ExifTool no PATH, pule o primeiro comando.

```sh
brew install exiftool
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[test]'
python -m unittest discover -s tests -v
cp -R config config-local
mkdir -p INBOX
organizeit profiles --config config-local
organizeit validate photos --config config-local
organizeit run photos --config config-local --dry-run
```

Coloque cópias de teste em INBOX. Confira os caminhos no JSONL indicado no terminal. Os perfis de exemplo usam ./output e começam em simulação. Para copiar use `organizeit run photos --config config-local --copy`. A opção `--move` remove originais após verificação e exige atenção aos caminhos montados. A CLI legada usa cópia por padrão.

## Guias

- [Decisões de produto e critérios de aceite](docs/SPECIFICATION.md)
- [Perfis, terminal e geolocalização](docs/CONFIGURATION.md)
- [Migração, falhas e reversão](docs/MIGRATION.md)
- [Arquitetura e integridade](docs/ARCHITECTURE.md)
- [Testes reproduzíveis](docs/TESTING.md)
- [Estado da implementação e limites](docs/PROGRESS.md)
- [Mudanças desde a versão anterior](CHANGELOG.md)
