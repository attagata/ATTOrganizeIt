# Migração e recuperação

1. Reserve uma cópia de segurança independente e teste uma pequena amostra fora da biblioteca ativa. O programa não atualiza referências externas do Immich.
2. Configure migration com três destinos e uma origem fora deles. Simule com `organizeit run migration --dry-run`.
3. Confira datas, localização, agrupamento e conflitos no JSONL. O padrão antigo 20230803_143025_001.jpg usa 001 como sequência. Sem frações reais, o resultado começa em 20230803_143025_000. Se o nome incluía álbum, o caminho original permanece no log.
4. Execute `organizeit run migration --copy` e compare os resultados. Não remova originais durante a validação. O modo move é independente e deve ser escolhido explicitamente no YAML ou na CLI.
5. Examine os erros antes de repetir. Um destino idêntico pode ser reutilizado. Se a pasta antiga separou HEIC e MOV em árvores distintas, o vínculo automático entre essas pastas não é recuperado. Reúna cópias dos pares antes do processamento.

## Reversão

Use somente logs íntegros e confiáveis, no mesmo diretório e com o mesmo perfil, origens e destinos usados na operação. Substitua o nome de exemplo pelo impresso no terminal.

```sh
organizeit rollback migration --log logs/EXEMPLO.jsonl
organizeit rollback migration --log logs/EXEMPLO.jsonl --apply
```

A primeira chamada mostra as operações candidatas. A segunda restaura originais movidos ou remove cópias novas verificadas. Destinos preexistentes são preservados. A execução para diante de alterações detectadas. Não é uma transação global. Uma interrupção pode deixar cópias, arquivos parciais no fallback SMB ou entradas verified sem done. Confira esses caminhos manualmente antes de retomar. Guarde logs privados fora do Git.

## Compatibilidade

`python organizeit.py --src_dir ./INBOX --dst_dir ./output/legacy` usa cópia. --delete-source ativa movimentação. --skip-filename-with-exif ignora nomes com exif. --append_to_filename adiciona texto. --dont_keep_running_at_end continua aceito e a CLI sempre encerra. --delete-temp-files remove .DS_Store e Thumbs.db fora da simulação, sem reversão. O auxiliar batch-organizeit.py continua disponível para subpastas de álbuns. O perfil universal processa todas as extensões individualmente.
