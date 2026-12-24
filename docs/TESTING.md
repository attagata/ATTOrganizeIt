# Testes

Na raiz, com ExifTool disponível e o ambiente virtual ativo:

```sh
python -m pip install '.[test]'
python -m pip check
python -m unittest discover -s tests -v
```

A suíte usa diretórios temporários. Inclui JPEG gerado com Pillow e metadados escritos e lidos pelo ExifTool, datas legadas e parciais, prioridade da CLI, GPS fictício, colisões, falha de cópia, reversão, simulação, compatibilidade e agrupamento com metadados simulados.

Para homologar num NAS, copie uma amostra descartável de HEIC/MOV, RAW/XMP e documentos para uma entrada isolada. Simule, copie, abra as mídias e compare os arquivos. Teste a reversão nessa amostra. Confirme a disponibilidade dos volumes, espaço livre e backup antes de considerar move. Não use o acervo de produção para testes de desconexão.
