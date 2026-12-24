# ATTOrganizeIt 2.0 — Contexto para o Codex

Adotar o nome ATTOrganizeIt para a versão 2.0. Evoluir [attagata/ATTOrganizeIt](https://github.com/attagata/ATTOrganizeIt) em Python. Conferir primeiro organizeit.py, batch-organizeit.py e a CLI atual. Preservar compatibilidade com comandos legados e documentar mudanças de segurança. Trabalhar com dados sintéticos em diretórios temporários. Não executar migração no acervo real durante o desenvolvimento.

## 01 — Data e confiança

Continuar o lote mesmo sem data de captura. Prioridade inicial sugerida por formato: EXIF DateTimeOriginal com SubSecTimeOriginal, QuickTime CreationDate, metadados internos, XMP/JSON vinculados, nome original, diretório, criação real do arquivo e última modificação. Não confundir ctime Unix com criação. Registrar fonte, precisão, fuso disponível e confiança no JSONL. Datas do sistema têm baixa confiança. Sem data utilizável, registrar para revisão. Não inventar horários para datas incompletas. Preservar bytes e metadados internos.

## 02 — Nomes ordenáveis

Fotos e vídeos usam YYYYMMDD_HHmmss_SSS_exif.ext quando a data vem de EXIF ou QuickTime, conforme a convenção anterior. Sem essas fontes, omitir o marcador, salvo evidência legada registrada. Usar 000 se faltarem frações e registrar precisão real. Exemplo de colisão: 20270118_143025_123_001_exif.jpg. Templates configuráveis. Sugerido para documentos: YYYYMMDD_HHmmss_original.ext. Manter perfil universal por extensão e destinos independentes para fotos e vídeos.

## 03 — Persistência

YAML para configuração e JSONL incremental por execução, sem banco de dados. Registrar origem e destino completos, nome original, fonte da data, confiança, grupo, ação, estado e erros. O processamento cotidiano independe dos logs. Revisão e reversão dependem dos registros disponíveis.

## 04 — Colisões

Somente se o caminho de destino já existir, comparar tamanho. Tamanhos diferentes geram sequencial. Se iguais, comparar SHA-256 de ambos em fluxo. Hash diferente gera sequencial, hash igual permite substituição por conteúdo idêntico. Repetir a verificação para cada candidato, inclusive em novas execuções. Nunca sobrescrever se a comparação falhar. Sem deduplicação global. Evitar corrida entre workers e operações sobre o próprio arquivo.

## 05 — Pastas

Com GPS usar 2027/01/20270118_PY_Yguazu/ e sem GPS usar 2027/01/20270118/. País ISO de duas letras, cidade sem acentos, espaços convertidos em underscores. Geolocalização offline configurável, sem inferir por fotos vizinhas. Se a base local não resolver, sugerimos usar só a data e registrar a falha.

## 06 — Conjuntos por perfil

No perfil fotográfico manter Live Photos, RAW+JPEG e auxiliares XMP, AAE e JSON com vínculo confirmado. Preservar convenções de nomes exigidas pelos auxiliares. HEIC e MOV de Live Photo compartilham pasta e nome-base. Só vídeos independentes seguem para o destino de vídeos. Identificar conjuntos antes de distribuir arquivos, inclusive entre lotes. Reservar sequencial comum ao conjunto. Não associar só por proximidade de horário.

## 07 — INBOX

Varrer recursivamente apenas as origens indicadas. Consultar destinos pontualmente para colisões. Evitar reentrada de destinos na origem. Em copy, os originais continuam na INBOX e podem voltar a ser processados. Não depender de índice histórico.

## 08 — Execução e segurança

Modo por perfil: dry-run, copy ou move. Na ausência de configuração usar dry-run. Simulação gera relatório sem alterar o acervo. Proposta entre volumes: copiar para temporário, verificar integridade por comparação em fluxo, publicar sem sobrescrita indevida, registrar e só então remover origem em move. Preservar origem em falhas. Reversão via log proposta apenas para operações comprovadamente reversíveis. Não apagar destinos preexistentes ou alterados. Limpeza de pastas vazias opcional.

## 09 — Desempenho

Mac M3 com 8 GB, NAS via SMB e potencial de um milhão de arquivos. Reutilizar processos ExifTool, limitar filas e memória, exibir progresso e aceitar interrupção controlada. Valores iniciais ajustáveis abaixo.

## 10 — Configuração e CLI

Prioridade: CLI > config/profiles/<perfil>.yaml > config/defaults.yaml > padrões internos. Perfis sugeridos: cat1-photos, cat1-videos, cat2-photos, cat2-videos, documents, universal e migration. Exemplos de esquema proposto:

```yaml
# config/defaults.yaml
execution:
  mode: dry-run
performance:
  batch_size: 100
  metadata_workers: 2
  transfer_workers: 1
```

```yaml
# config/profiles/migration.yaml
source: /exemplo/acervo-antigo
destinations:
  photos: /exemplo/novo/fotos
  videos: /exemplo/novo/videos
execution:
  mode: dry-run
```

Interface proposta: organizeit run <perfil> --dry-run, --copy ou --move. Prever validate, profiles, history, review e rollback. Validar caminhos e configuração antes de alterar arquivos.

## 11 — Independência

Operação local, sem IA paga, APIs, hooks, banco ou integração com Immich e attfilekeeper. Não disparar reindexação. Movimentações em acervo já indexado podem afetar associações do catálogo.

## 12 — Migração dedicada

Executar explicitamente com `organizeit run migration --dry-run`. Reconhecer extensão/AAAAMM/AAAAMMDD e nomes legados como 20230803_143025_exif.jpg, 20230803_143025_001.jpg e 20230803_143025_Ferias_exif.jpg. Reler metadados para recuperar precisão e GPS. O 001 antigo pode ser sequencial, nunca presumir milissegundos. Preservar nome, álbum e caminho anteriores no log. Reportar conflitos de datas. Não aplicar migração automaticamente à INBOX cotidiana.

## Critérios de aceite sugeridos

- Testar precedência YAML/CLI, legado, GPS ausente, frações ausentes e fallback de baixa confiança.
- Simular colisões de mesmo tamanho com bytes distintos, arquivos idênticos e sequenciais já ocupados.
- Testar Live Photo com colisão só no MOV, inclusive se o perfil de vídeos rodar primeiro.
- Testar interrupção, falha de escrita e nova execução sem perda de originais.
- Entregar testes, exemplos YAML, documentação dos comandos e resumo das limitações. Distinguir funcionalidades propostas das já implementadas.
